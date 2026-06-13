import sqlite3, sys, pytest
sys.path.insert(0, '..')
from data.queries import get_cms_kpis, get_top_channels

@pytest.fixture
def mem_db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE channels (channel_id TEXT PRIMARY KEY, channel_name TEXT, group_id INTEGER);
        CREATE TABLE cms_daily_summary (
            summary_date TEXT PRIMARY KEY, total_views INTEGER DEFAULT 0,
            total_revenue REAL DEFAULT 0, total_watch_mins REAL DEFAULT 0,
            total_impressions INTEGER DEFAULT 0, active_channels INTEGER DEFAULT 0,
            total_videos_published INTEGER DEFAULT 0);
        CREATE TABLE channel_daily_summary (
            channel_id TEXT, summary_date TEXT, total_views INTEGER DEFAULT 0,
            total_revenue REAL DEFAULT 0, total_watch_mins REAL DEFAULT 0,
            total_impressions INTEGER DEFAULT 0, avg_ctr REAL DEFAULT 0,
            PRIMARY KEY(channel_id, summary_date));
        INSERT INTO channels VALUES ('ch1','Channel One',NULL),('ch2','Channel Two',NULL);
        INSERT INTO cms_daily_summary VALUES ('2026-04-01',1500,7.0,300,7000,2,0);
        INSERT INTO channel_daily_summary VALUES ('ch1','2026-04-01',1000,5.0,200,5000,0.05);
        INSERT INTO channel_daily_summary VALUES ('ch2','2026-04-01',500,2.0,100,2000,0.04);
    """)
    return conn

def test_get_cms_kpis(mem_db):
    kpis = get_cms_kpis(mem_db, "2026-04-01", "2026-04-02")
    assert kpis["total_views"] == 1500
    assert kpis["total_revenue"] == 7.0

def test_get_top_channels(mem_db):
    top = get_top_channels(mem_db, "2026-04-01", "2026-04-02", metric="revenue", limit=2)
    assert top[0]["channel_name"] == "Channel One"
    assert top[0]["revenue"] == 5.0
