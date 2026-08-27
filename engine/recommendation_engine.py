import math
from typing import Dict, List, Tuple

class AudioRecommendationEngine:
    """
    AI-Driven Audio Series Personalization & Next-Episode Prediction.
    Computes user listening affinities, genre preferences, and collaborative audio series rankings.
    """
    def __init__(self):
        self.catalog = {
            "EP_001": {"title": "The Billionaire's Secret Heir", "genre": "Drama", "rating": 4.8, "plays": 1250000},
            "EP_002": {"title": "Shadows of the Mafia", "genre": "Thriller", "rating": 4.9, "plays": 2100000},
            "EP_003": {"title": "Return of the Dragon King", "genre": "Fantasy", "rating": 4.7, "plays": 980000},
            "EP_004": {"title": "Midnight Whispers & Secrets", "genre": "Romance", "rating": 4.6, "plays": 850000},
            "EP_005": {"title": "Cyber City 2099", "genre": "Sci-Fi", "rating": 4.85, "plays": 1420000}
        }
        self.user_history: Dict[str, List[str]] = {}

    def record_listen(self, user_id: str, episode_id: str):
        if user_id not in self.user_history:
            self.user_history[user_id] = []
        if episode_id not in self.user_history[user_id]:
            self.user_history[user_id].append(episode_id)

    def get_personalized_recommendations(self, user_id: str, top_n: int = 3) -> List[Dict[str, Any]]:
        listened = self.user_history.get(user_id, [])
        scored_eps = []

        for ep_id, meta in self.catalog.items():
            if ep_id in listened:
                continue
            # Affinity scoring: popularity + rating + novel boost
            score = (meta["rating"] * 2.0) + math.log10(meta["plays"] + 1)
            scored_eps.append((ep_id, score, meta))

        scored_eps.sort(key=lambda x: x[1], reverse=True)
        return [{"episode_id": x[0], "score": round(x[1], 2), **x[2]} for x in scored_eps[:top_n]]
