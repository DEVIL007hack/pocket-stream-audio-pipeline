import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import time
import random
import concurrent.futures
from typing import List
from engine.streaming_server import AudioStreamingEngine
from engine.telemetry_tracker import PlaybackTelemetryTracker

def run_benchmark(num_concurrent_listeners: int = 1000, chunks_per_listener: int = 20):
    server = AudioStreamingEngine(cache_size=2000)
    telemetry = PlaybackTelemetryTracker()

    # Pre-register episodes
    for ep in range(20):
        server.register_episode(f"EP_{ep:03d}", f"Pocket FM Hit Series Episode {ep}", duration_sec=180.0)

    print("============================================================")
    print("[*] RUNNING POCKET STREAM AUDIO PIPELINE BENCHMARK")
    print(f" - Simulated Listeners  : {num_concurrent_listeners:,}")
    print(f" - Chunks per Listener  : {chunks_per_listener}")
    print(f" - Total Stream Requests: {num_concurrent_listeners * chunks_per_listener:,}")
    print("============================================================")

    ttfb_latencies_ms: List[float] = []
    chunk_latencies_ms: List[float] = []
    total_bytes = 0

    def simulate_listener(user_idx: int):
        nonlocal total_bytes
        user_id = f"user_{user_idx:05d}"
        ep_id = f"EP_{random.randint(0, 19):03d}"
        network_speed = random.choice([250, 500, 1000])  # kbps
        
        sess_id = f"sess_{user_idx}"
        sess = server.start_session(sess_id, user_id, ep_id, network_speed)

        # First chunk (TTFB)
        t0 = time.perf_counter()
        res = server.fetch_next_chunk(sess_id, client_bandwidth_kbps=network_speed)
        ttfb = (time.perf_counter() - t0) * 1000.0
        ttfb_latencies_ms.append(ttfb)

        if res:
            total_bytes += res[0].size_bytes
            chunk_latencies_ms.append(res[1])

        # Stream subsequent chunks
        for c in range(1, chunks_per_listener):
            t_chunk = server.fetch_next_chunk(sess_id, client_bandwidth_kbps=network_speed)
            if t_chunk:
                total_bytes += t_chunk[0].size_bytes
                chunk_latencies_ms.append(t_chunk[1])
            
            # Send telemetry heartbeat
            telemetry.record_heartbeat(user_id, ep_id, position_sec=(c+1)*2.0, duration_sec=180.0, delta_sec=2.0)

    start_total = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as executor:
        futures = [executor.submit(simulate_listener, i) for i in range(num_concurrent_listeners)]
        concurrent.futures.wait(futures)

    total_duration = time.perf_counter() - start_total
    total_chunks = len(chunk_latencies_ms)
    throughput_chunks_per_sec = total_chunks / total_duration

    ttfb_latencies_ms.sort()
    chunk_latencies_ms.sort()

    p50_ttfb = ttfb_latencies_ms[int(len(ttfb_latencies_ms) * 0.50)]
    p99_ttfb = ttfb_latencies_ms[int(len(ttfb_latencies_ms) * 0.99)]

    p50_chunk = chunk_latencies_ms[int(len(chunk_latencies_ms) * 0.50)]
    p99_chunk = chunk_latencies_ms[int(len(chunk_latencies_ms) * 0.99)]

    metrics = telemetry.get_global_telemetry_metrics()

    print("\n[+] BENCHMARK RESULTS:")
    print("------------------------------------------------------------")
    print(f" - Total Duration            : {total_duration:.2f} s")
    print(f" - Streaming Throughput      : {throughput_chunks_per_sec:,.1f} Chunks/sec")
    print(f" - Data Streamed             : {total_bytes / (1024*1024):,.2f} MB")
    print(f" - Time-To-First-Byte (P50)  : {p50_ttfb:.3f} ms")
    print(f" - Time-To-First-Byte (P99)  : {p99_ttfb:.3f} ms")
    print(f" - Median Chunk Latency (P50): {p50_chunk:.3f} ms ({p50_chunk*1000:.1f} us)")
    print(f" - P99 Chunk Latency         : {p99_chunk:.3f} ms")
    print(f" - Edge Cache Hit Ratio      : {server.cache.hit_ratio() * 100:.1f}%")
    print(f" - Telemetry Stream Sessions : {metrics['total_stream_sessions']:,}")
    print(f" - Total Streamed Hours      : {metrics['total_hours_streamed']} Hours")
    print("============================================================\n")

if __name__ == "__main__":
    run_benchmark(num_concurrent_listeners=500, chunks_per_listener=20)
