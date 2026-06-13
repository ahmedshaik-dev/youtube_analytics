import streamlit as st
import plotly.express as px
import pandas as pd
from data.db import get_conn
from data.queries import get_video_metrics_all_time, get_video_revenue_decay

st.set_page_config(page_title="Video Detail", layout="wide")
st.title("Video Detail")

video_id = st.query_params.get("video_id", "")
if not video_id:
    st.info("Select a video from Video Search.")
    st.stop()

conn  = get_conn()
video = conn.execute("""
    SELECT v.*, c.channel_name FROM videos v
    JOIN channels c ON c.channel_id=v.channel_id WHERE v.video_id=?
""", (video_id,)).fetchone()

if not video:
    st.warning("Video not found in database.")
    conn.close()
    st.stop()

video = dict(video)
st.subheader(video["title"])
st.caption(
    f"{video['channel_name']} · Published: {video.get('published_at', '')} · "
    + ("🎬 Live " if video.get("is_live") else "")
    + ("📢 Promo " if video.get("is_promotional") else "")
    + ("⚓ Anchor" if video.get("is_anchor") else "")
)

kpis = get_video_metrics_all_time(conn, video_id)
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Views",     f"{int(kpis.get('views', 0) or 0):,}")
k2.metric("Revenue",   f"${kpis.get('revenue', 0) or 0:,.2f}")
k3.metric("CTR",       f"{kpis.get('ctr', 0) or 0:.2f}%")
k4.metric("Retention", f"{kpis.get('retention', 0) or 0:.1f}%")
k5.metric("RPM",       f"${(kpis.get('revenue', 0) or 0) / max(kpis.get('views', 1) or 1, 1) * 1000:.2f}")

decay = get_video_revenue_decay(conn, video_id)
if decay:
    df_d = pd.DataFrame(decay)
    fig  = px.bar(df_d, x="date_from", y="revenue", title="Revenue Decay Over Time")
    st.plotly_chart(fig, use_container_width=True)

if st.button("Load Retention Curve"):
    from auth.oauth import get_service
    from data.analytics_api import get_or_fetch_retention
    svc   = get_service("youtubeAnalytics", "v2")
    curve = get_or_fetch_retention(conn, svc, video_id)
    if curve:
        df_c = pd.DataFrame(curve)
        fig  = px.area(df_c, x="segment_ratio", y="audience_watch_ratio",
                       title="Audience Retention Curve")
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No retention data available.")

conn.close()
