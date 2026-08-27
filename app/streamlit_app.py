import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import streamlit as st
import time
import pandas as pd
import plotly.express as px
from engine.streaming_server import AudioStreamingEngine
from engine.telemetry_tracker import PlaybackTelemetryTracker
from engine.recommendation_engine import AudioRecommendationEngine

st.set_page_config(page_title="Pocket FM Audio Stream Studio", layout="wide", page_icon="🎧")

st.markdown("""
<style>
    .reportview-container { background: #0b0f19; }
    .audio-card { background: #1a2234; border-radius: 8px; padding: 15px; border-left: 4px solid #ff2d55; }
    .metric-card { background: #1a2234; border-radius: 8px; padding: 12px; border-top: 3px solid #007aff; }
</style>
""", unsafe_allow_html=True)

st.title("🎧 Pocket FM High-Throughput Audio Streaming & Telemetry Studio")
st.caption("Chunked Audio Delivery, Adaptive Bitrate (ABR) Switching, Edge Caching & AI Personalization Engine")

if "server" not in st.session_state:
    st.session_state.server = AudioStreamingEngine(cache_size=1000)
    st.session_state.telemetry = PlaybackTelemetryTracker()
    st.session_state.recs = AudioRecommendationEngine()
    
    # Register audio drama series
    series_catalog = [
        ("EP_001", "The Billionaire's Secret Heir", 180.0),
        ("EP_002", "Shadows of the Mafia", 240.0),
        ("EP_003", "Return of the Dragon King", 200.0),
        ("EP_004", "Cyber City 2099", 150.0)
    ]
    for ep_id, title, dur in series_catalog:
        st.session_state.server.register_episode(ep_id, title, dur)

    st.session_state.stream_history = []
    st.session_state.active_session = None

col1, col2, col3, col4 = st.columns(4)
metrics = st.session_state.telemetry.get_global_telemetry_metrics()
with col1:
    st.metric("📻 Active Stream Sessions", f"{metrics['total_stream_sessions']} Sessions")
with col2:
    st.metric("⚡ Edge Cache Hit Ratio", f"{st.session_state.server.cache.hit_ratio() * 100:.1f}%")
with col3:
    st.metric("⏳ Total Streamed Hours", f"{metrics['total_hours_streamed']} Hrs")
with col4:
    st.metric("🎯 Avg Listen-Through Rate", f"{metrics['average_listen_through_rate_pct']:.1f}%")

st.divider()

col_left, col_right = st.columns([1, 1])

with col_left:
    st.subheader("🎵 Select Series & Stream Audio Chunks")
    ep_choice = st.selectbox(
        "Select Audio Episode",
        ["EP_001 - The Billionaire's Secret Heir", "EP_002 - Shadows of the Mafia", "EP_003 - Return of the Dragon King", "EP_004 - Cyber City 2099"]
    )
    selected_ep_id = ep_choice.split(" - ")[0]
    
    bandwidth_slider = st.slider("Client Simulated Bandwidth (kbps)", min_value=100, max_value=1200, value=600, step=50)
    
    if st.button("▶️ Start / Resume Audio Stream Session", use_container_width=True):
        sess_id = f"sess_{int(time.time())}"
        session = st.session_state.server.start_session(sess_id, "user_demo", selected_ep_id, bandwidth_slider)
        st.session_state.active_session = session
        st.session_state.recs.record_listen("user_demo", selected_ep_id)
        st.success(f"Started Session `{sess_id}` at **{session.current_bitrate} kbps** ABR profile!")

    if st.session_state.active_session:
        sess = st.session_state.active_session
        st.markdown(f"**Session:** `{sess.session_id}` | **Bitrate:** `{sess.current_bitrate} kbps` | **Buffer Health:** `{sess.buffer_health_sec:.1f}s`")
        
        if st.button("⏩ Fetch Next Audio Chunk", use_container_width=True):
            res = st.session_state.server.fetch_next_chunk(sess.session_id, client_bandwidth_kbps=bandwidth_slider)
            if res:
                chunk, lat_ms, is_hit = res
                st.session_state.telemetry.record_heartbeat("user_demo", selected_ep_id, position_sec=chunk.end_sec, duration_sec=180.0, delta_sec=2.0)
                st.session_state.stream_history.append({
                    "Time": time.strftime("%H:%M:%S"),
                    "Chunk ID": chunk.chunk_id,
                    "Bitrate (kbps)": chunk.bitrate_kbps,
                    "Size (Bytes)": chunk.size_bytes,
                    "Latency (ms)": round(lat_ms, 3),
                    "Cache Hit": is_hit
                })
                st.info(f"Chunk #{chunk.chunk_id} streamed in {lat_ms:.3f} ms (Cache: {'HIT' if is_hit else 'MISS'})")
            else:
                st.warning("Reached end of audio episode!")
            st.rerun()

with col_right:
    st.subheader("📊 Live Streaming Telemetry & Buffer Health")
    if st.session_state.stream_history:
        df_hist = pd.DataFrame(st.session_state.stream_history)
        st.dataframe(df_hist.tail(8), use_container_width=True)
        fig = px.line(df_hist, x="Chunk ID", y="Latency (ms)", markers=True, title="Chunk Delivery Latency (ms)", template="plotly_dark")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.write("No active stream. Start a session to view real-time latency graphs and telemetry metrics.")

    st.markdown("### 🤖 AI Personalized Next-Episode Recommendations")
    recs = st.session_state.recs.get_personalized_recommendations("user_demo", top_n=2)
    for r in recs:
        st.markdown(f"⭐ **{r['title']}** ({r['genre']}) — Rating: {r['rating']} | Affinity Score: `{r['score']}`")
