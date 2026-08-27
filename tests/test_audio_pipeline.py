import unittest
from engine.audio_chunker import AudioChunker
from engine.cache_manager import EdgeCacheManager
from engine.streaming_server import AudioStreamingEngine
from engine.telemetry_tracker import PlaybackTelemetryTracker
from engine.recommendation_engine import AudioRecommendationEngine

class TestPocketStreamPipeline(unittest.TestCase):
    def setUp(self):
        self.chunker = AudioChunker(chunk_duration_sec=2.0)
        self.cache = EdgeCacheManager(max_cached_chunks=10)
        self.server = AudioStreamingEngine(cache_size=100)
        self.telemetry = PlaybackTelemetryTracker()
        self.recs = AudioRecommendationEngine()

    def test_audio_chunker_generation(self):
        chunks = self.chunker.generate_synthetic_audio_episode("EP_101", "Test Episode", duration_sec=10.0, bitrate_kbps=128)
        self.assertEqual(len(chunks), 5)  # 10s / 2s = 5 chunks
        self.assertEqual(chunks[0].chunk_id, 0)
        self.assertEqual(chunks[0].bitrate_kbps, 128)
        self.assertGreater(chunks[0].size_bytes, 0)

    def test_edge_cache_hit_and_eviction(self):
        chunks = self.chunker.generate_synthetic_audio_episode("EP_101", "Test", duration_sec=20.0, bitrate_kbps=128)
        for c in chunks:
            self.cache.put(c)

        # Retrieve first chunk (Hit)
        cached = self.cache.get("EP_101", 9, 128)
        self.assertIsNotNone(cached)
        self.assertEqual(cached.chunk_id, 9)
        self.assertGreater(self.cache.hits, 0)

    def test_streaming_abr_switching(self):
        self.server.register_episode("EP_001", "Hit Audio Drama", duration_sec=20.0)
        
        # High Bandwidth (800 kbps) -> Bitrate 256 kbps
        session = self.server.start_session("sess_101", "user_1", "EP_001", network_speed_kbps=900)
        self.assertEqual(session.current_bitrate, 256)

        chunk, lat_ms, is_hit = self.server.fetch_next_chunk("sess_101", client_bandwidth_kbps=900)
        self.assertIsNotNone(chunk)
        self.assertEqual(chunk.bitrate_kbps, 256)

        # Network Drop (200 kbps) -> Bitrate degrades to 64 kbps (Zero Buffer Underrun)
        chunk2, lat_ms2, is_hit2 = self.server.fetch_next_chunk("sess_101", client_bandwidth_kbps=200)
        self.assertIsNotNone(chunk2)
        self.assertEqual(session.current_bitrate, 64)

    def test_telemetry_and_resume_token(self):
        # User listens to 30 seconds of 60-second episode
        self.telemetry.record_heartbeat("user_vip", "EP_001", position_sec=30.0, duration_sec=60.0, delta_sec=10.0)
        
        resume_pos = self.telemetry.get_resume_position("user_vip", "EP_001")
        self.assertEqual(resume_pos, 30.0)

        metrics = self.telemetry.get_global_telemetry_metrics()
        self.assertEqual(metrics["active_listeners"], 1)
        self.assertGreater(metrics["average_listen_through_rate_pct"], 0.0)

    def test_ai_audio_recommendation(self):
        self.recs.record_listen("user_vip", "EP_001")
        rec_list = self.recs.get_personalized_recommendations("user_vip", top_n=2)
        self.assertEqual(len(rec_list), 2)
        self.assertNotEqual(rec_list[0]["episode_id"], "EP_001")

if __name__ == "__main__":
    unittest.main()
