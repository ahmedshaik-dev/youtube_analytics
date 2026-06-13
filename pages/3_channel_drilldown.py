import json
import streamlit as st
import pandas as pd
from datetime import date, timedelta
from pathlib import Path
from data.db import get_conn
from data.queries import get_channel_list, get_channel_kpis, get_video_list


def _ensure_video_metadata(conn, channel_id: str):
    """Fetch and upsert metadata for any videos in this channel that lack titles."""
    missing = [r[0] for r in conn.execute("""
        SELECT DISTINCT vm.video_id
        FROM video_metrics vm
        LEFT JOIN videos v ON v.video_id = vm.video_id
        WHERE vm.channel_id = ?
          AND (v.title IS NULL OR v.title = '')
        LIMIT 5000
    """, (channel_id,)).fetchall()]

    if not missing:
        return 0

    from auth.oauth import get_service
    from data.youtube_data_api import fetch_video_metadata, upsert_videos

    kw_path = Path(__file__).parent.parent / "config" / "promo_keywords.json"
    promo_kw = json.loads(kw_path.read_text())

    svc  = get_service("youtube", "v3")
    meta = fetch_video_metadata(svc, missing)
    if meta:
        upsert_videos(conn, meta, promo_kw)
    return len(meta)


st.set_page_config(page_title="Channel Drilldown", layout="wide")
st.title("Channel Drilldown")

conn     = get_conn()
channels = get_channel_list(conn)
names    = [c["channel_name"] for c in channels]
id_map   = {c["channel_name"]: c["channel_id"] for c in channels}

if not names:
    st.warning("No channels loaded yet. Run a sync first.")
    st.stop()

selected   = st.selectbox("Channel", names)
channel_id = id_map[selected]

today = date.today()
c1, c2 = st.columns(2)
df_from = str(c1.date_input("From", today - timedelta(30)))
df_to   = str(c2.date_input("To", today))

# Fetch missing video metadata on demand
needs_fetch = conn.execute("""
    SELECT COUNT(*) FROM video_metrics vm
    LEFT JOIN videos v ON v.video_id = vm.video_id
    WHERE vm.channel_id = ? AND (v.title IS NULL OR v.title = '')
""", (channel_id,)).fetchone()[0]

if needs_fetch > 0:
    with st.spinner(f"Fetching metadata for {needs_fetch:,} videos…"):
        fetched = _ensure_video_metadata(conn, channel_id)
    if fetched:
        st.cache_data.clear()

kpis = get_channel_kpis(conn, channel_id, df_from, df_to)
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Views",   f"{int(kpis.get('views', 0) or 0):,}")
k2.metric("Revenue", f"${kpis.get('revenue', 0) or 0:,.2f}")
k3.metric("CTR",     f"{kpis.get('ctr', 0) or 0:.2f}%")
k4.metric("Subs +",  f"{int(kpis.get('subs_gained', 0) or 0):,}")
k5.metric("Subs -",  f"{int(kpis.get('subs_lost', 0) or 0):,}")

promo_filter = st.radio("Videos", ["All", "Organic only", "Promo only"], horizontal=True)
promo_map    = {"All": None, "Organic only": 0, "Promo only": 1}

videos = get_video_list(conn, channel_id, df_from, df_to,
                        promo_only=promo_map[promo_filter], limit=200)
if videos:
    df_v = pd.DataFrame(videos)
    df_v["title"] = df_v["title"].fillna(df_v["video_id"])
    st.dataframe(
        df_v[["title", "published_at", "views", "revenue", "ctr", "retention",
              "is_promotional", "is_anchor"]],
        use_container_width=True,
    )
else:
    st.info("No video data for selected range.")
conn.close()
