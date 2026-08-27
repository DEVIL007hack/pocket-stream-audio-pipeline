import math
import struct
from typing import List, Dict, Any, Optional

class AudioChunk:
    def __init__(self, chunk_id: int, episode_id: str, start_sec: float, end_sec: float, data: bytes, bitrate_kbps: int):
        self.chunk_id = chunk_id
        self.episode_id = episode_id
        self.start_sec = start_sec
        self.end_sec = end_sec
        self.data = data
        self.bitrate_kbps = bitrate_kbps
        self.size_bytes = len(data)

class AudioChunker:
    """
    High-Performance Audio Chunker & Adaptive Bitrate Stream Generator.
    Splits audio episodes into byte-ranged chunks for seamless streaming with zero buffer underruns.
    """
    def __init__(self, chunk_duration_sec: float = 2.0):
        self.chunk_duration_sec = chunk_duration_sec

    def generate_synthetic_audio_episode(self, episode_id: str, title: str, duration_sec: float = 120.0, bitrate_kbps: int = 128) -> List[AudioChunk]:
        """
        Generates simulated audio stream chunks representing Pocket FM audio series episodes.
        """
        chunks = []
        num_chunks = math.ceil(duration_sec / self.chunk_duration_sec)
        bytes_per_second = (bitrate_kbps * 1000) // 8
        chunk_size_bytes = int(bytes_per_second * self.chunk_duration_sec)

        for i in range(num_chunks):
            start = i * self.chunk_duration_sec
            end = min(duration_sec, (i + 1) * self.chunk_duration_sec)
            actual_chunk_size = int((end - start) * bytes_per_second)
            
            # Generate simulated audio PCM byte frame
            frame_header = f"PKT_AUDIO_EP_{episode_id}_CHK_{i:04d}".encode("utf-8")
            padding_len = max(0, actual_chunk_size - len(frame_header))
            chunk_bytes = frame_header + (b"\x00\x7F\xFF\x80" * (padding_len // 4 + 1))[:padding_len]

            chunk = AudioChunk(
                chunk_id=i,
                episode_id=episode_id,
                start_sec=start,
                end_sec=end,
                data=chunk_bytes,
                bitrate_kbps=bitrate_kbps
            )
            chunks.append(chunk)
        return chunks
