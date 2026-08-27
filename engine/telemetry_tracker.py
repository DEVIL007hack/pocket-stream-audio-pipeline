import time
import threading
from typing import Dict, List, Any, Optional

class PlaybackSession:
    def __init__(self, user_id: str, episode_id: str, total_duration_sec: float):
        self.user_id = user_id
        self.episode_id = episode_id
        self.total_duration_sec = total_duration_sec
        self.current_position_sec = 0.0
        self.completed = False
        self.last_heartbeat = time.time()
        self.total_seconds_listened = 0.0

    def update_progress(self, position_sec: float, delta_sec: float):
        self.current_position_sec = min(self.total_duration_sec, position_sec)
        self.total_seconds_listened += delta_sec
        self.last_heartbeat = time.time()
        if self.current_position_sec >= self.total_duration_sec * 0.95:
            self.completed = True

    def listen_through_rate(self) -> float:
        return min(1.0, self.total_seconds_listened / self.total_duration_sec) if self.total_duration_sec > 0 else 0.0

class PlaybackTelemetryTracker:
    """
    High-Throughput Distributed Telemetry & Resume-State Engine.
    Tracks exact listening positions, computes Listen-Through Rate (LTR), and issues instant resume tokens.
    """
    def __init__(self):
        self._user_positions: Dict[str, Dict[str, PlaybackSession]] = {}  # user_id -> {episode_id -> session}
        self._lock = threading.RLock()

    def record_heartbeat(self, user_id: str, episode_id: str, position_sec: float, duration_sec: float, delta_sec: float = 2.0) -> PlaybackSession:
        with self._lock:
            if user_id not in self._user_positions:
                self._user_positions[user_id] = {}
            if episode_id not in self._user_positions[user_id]:
                self._user_positions[user_id][episode_id] = PlaybackSession(user_id, episode_id, duration_sec)
            
            session = self._user_positions[user_id][episode_id]
            session.update_progress(position_sec, delta_sec)
            return session

    def get_resume_position(self, user_id: str, episode_id: str) -> float:
        with self._lock:
            if user_id in self._user_positions and episode_id in self._user_positions[user_id]:
                return self._user_positions[user_id][episode_id].current_position_sec
            return 0.0

    def get_global_telemetry_metrics(self) -> Dict[str, Any]:
        with self._lock:
            total_sessions = sum(len(eps) for eps in self._user_positions.values())
            total_seconds = sum(s.total_seconds_listened for eps in self._user_positions.values() for s in eps.values())
            completed_count = sum(1 for eps in self._user_positions.values() for s in eps.values() if s.completed)
            avg_ltr = (sum(s.listen_through_rate() for eps in self._user_positions.values() for s in eps.values()) / total_sessions) if total_sessions > 0 else 0.0
            
            return {
                "active_listeners": len(self._user_positions),
                "total_stream_sessions": total_sessions,
                "total_hours_streamed": round(total_seconds / 3600.0, 2),
                "completion_rate_pct": round((completed_count / total_sessions * 100) if total_sessions > 0 else 0.0, 2),
                "average_listen_through_rate_pct": round(avg_ltr * 100, 2)
            }
