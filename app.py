import streamlit as st
from apscheduler.schedulers.background import BackgroundScheduler
from data.db import init_db, migrate_from_v56, get_conn
from data.sync import run_sync


@st.cache_resource
def get_shared_conn():
    """Single shared read connection reused across all pages."""
    return get_conn()

st.set_page_config(
    page_title="YT Analytics v2",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _sync_job():
    try:
        run_sync()
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Scheduled sync failed: {e}")


@st.cache_resource
def _start_scheduler():
    init_db()
    migrate_from_v56()
    scheduler = BackgroundScheduler()
    scheduler.add_job(_sync_job, "cron", hour="*/6", minute=0, id="periodic_sync")
    scheduler.start()
    return scheduler


_start_scheduler()

st.title("📊 YouTube Analytics Dashboard v2")
st.markdown("Use the sidebar to navigate between pages.")

col1, col2, col3, col4 = st.columns(4)
from data.db import get_conn
conn = get_conn()
total_channels = conn.execute("SELECT COUNT(*) FROM channels").fetchone()[0]
total_videos   = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
last_sync      = conn.execute("SELECT MAX(synced_at) FROM sync_log WHERE status='success'").fetchone()[0]
conn.close()

col1.metric("Channels", total_channels)
col2.metric("Videos", f"{total_videos:,}")
col3.metric("Last Sync", last_sync or "Never")

if col4.button("🔄 Sync Now", use_container_width=True):
    with st.spinner("Syncing..."):
        result = run_sync()
        st.success(f"✅ Synced {result['rows_loaded']} rows")
