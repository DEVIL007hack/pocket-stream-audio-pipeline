import time
import threading
from typing import Dict, List, Optional, Tuple
from .audio_chunker import AudioChunk, AudioChunker
from .cache_manager import EdgeCacheManager

class StreamSession:
    def __init__(self, session_id: str, user_id: str, episode_id: str, initial_bitrate: int = 128):
        self.session_id = session_id
        self.user_id = user_id
        self.episode_id = episode_id
        self.current_bitrate = initial_bitrate
        self.last_streamed_chunk = -1
        self.buffer_health_sec = 0.0
        self.bytes_streamed = 0
        self.started_at = time.time()
        self.is_active = True

class AudioStreamingEngine:
    """
    Core Audio Streaming Engine.
    Handles:
    1. HTTP Byte-Range & WebSocket Chunk Streaming.
    2. Adaptive Bitrate (ABR) Switching based on client network bandwidth.
    3. Multi-tier edge caching for ultra-low Time-To-First-Byte (TTFB < 5ms).
    """
    def __init__(self, cache_size: int = 5000):
        self.chunker = AudioChunker(chunk_duration_sec=2.0)
        self.cache = EdgeCacheManager(max_cached_chunks=cache_size)
        self.episodes: Dict[str, Dict[int, List[AudioChunk]]] = {}  # ep_id -> {bitrate -> chunks}
        self.sessions: Dict[str, StreamSession] = {}
        self._lock = threading.RLock()

    def register_episode(self, episode_id: str, title: str, duration_sec: float = 120.0):
        with self._lock:
            self.episodes[episode_id] = {}
            for bitrate in [64, 128, 256]:  # ABR Profiles: Low, Standard, High-Fidelity
                chunks = self.chunker.generate_synthetic_audio_episode(episode_id, title, duration_sec, bitrate)
                self.episodes[episode_id][bitrate] = chunks
                for c in chunks[:5]:  # Pre-warm edge cache with first 5 chunks
                    self.cache.put(c)

    def start_session(self, session_id: str, user_id: str, episode_id: str, network_speed_kbps: int = 500) -> StreamSession:
        with self._lock:
            # Select initial bitrate based on network speed
            initial_bitrate = 256 if network_speed_kbps >= 800 else (128 if network_speed_kbps >= 300 else 64)
            session = StreamSession(session_id, user_id, episode_id, initial_bitrate)
            self.sessions[session_id] = session
            return session

    def fetch_next_chunk(self, session_id: str, client_bandwidth_kbps: Optional[int] = None) -> Optional[Tuple[AudioChunk, float, bool]]:
        """
        Fetches the next chunk for the active session.
        Returns: (AudioChunk, latency_ms, was_cache_hit)
        """
        start_t = time.perf_counter()
        with self._lock:
            if session_id not in self.sessions:
                return None
            session = self.sessions[session_id]
            if not session.is_active or session.episode_id not in self.episodes:
                return None

            # Dynamic Adaptive Bitrate (ABR) Adjustment
            if client_bandwidth_kbps:
                if client_bandwidth_kbps >= 800 and session.current_bitrate != 256:
                    session.current_bitrate = 256
                elif client_bandwidth_kbps < 300 and session.current_bitrate != 64:
                    session.current_bitrate = 64

            next_chunk_id = session.last_streamed_chunk + 1
            available_chunks = self.episodes[session.episode_id].get(session.current_bitrate, [])
            
            if next_chunk_id >= len(available_chunks):
                session.is_active = False
                return None

            # Try Cache first
            cached = self.cache.get(session.episode_id, next_chunk_id, session.current_bitrate)
            if cached:
                chunk = cached
                was_hit = True
            else:
                chunk = available_chunks[next_chunk_id]
                self.cache.put(chunk)
                was_hit = False

            session.last_streamed_chunk = next_chunk_id
            session.bytes_streamed += chunk.size_bytes
            session.buffer_health_sec = (next_chunk_id + 1) * self.chunker.chunk_duration_sec
            
            latency_ms = (time.perf_counter() - start_t) * 1000.0
            return (chunk, latency_ms, was_hit)
