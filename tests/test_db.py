import sqlite3, pytest, sys, tempfile, os
sys.path.insert(0, '..')
from data.db import init_db, get_conn

@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test.db")
    monkeypatch.setattr("data.db.DB_PATH", db_file)
    return db_file

def test_init_db_creates_all_tables(tmp_db):
    init_db()
    conn = sqlite3.connect(tmp_db)
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    required = {
        "channels", "channel_groups", "videos", "video_metrics",
        "traffic_sources", "playlist_metrics", "retention_curves",
        "channel_daily_summary", "cms_daily_summary", "sync_log"
    }
    assert required.issubset(tables), f"Missing: {required - tables}"

def test_videos_fts_created(tmp_db):
    init_db()
    conn = sqlite3.connect(tmp_db)
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    assert "videos_fts" in tables

def test_wal_mode(tmp_db):
    init_db()
    conn = get_conn()
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode == "wal"
    conn.close()

def test_fts_search_returns_inserted_video(tmp_db):
    init_db()
    conn = sqlite3.connect(tmp_db)
    conn.execute("INSERT INTO videos (video_id, channel_id, title, published_at) VALUES ('v1','ch1','How to learn Python fast','2026-01-01')")
    conn.commit()
    rows = conn.execute("SELECT video_id FROM videos_fts WHERE videos_fts MATCH 'python'").fetchall()
    assert len(rows) == 1
    assert rows[0][0] == 'v1'
    conn.close()

def test_migrate_adds_missing_columns(tmp_db):
    # Simulate v56 video_metrics (missing 16 columns)
    conn = sqlite3.connect(tmp_db)
    conn.execute("""CREATE TABLE video_metrics (
        video_id TEXT, channel_id TEXT, date_from TEXT, date_to TEXT,
        views INTEGER DEFAULT 0, watch_time_mins REAL DEFAULT 0,
        avg_view_duration_s REAL DEFAULT 0, retention_pct REAL DEFAULT 0,
        revenue REAL DEFAULT 0, impressions INTEGER DEFAULT 0,
        ctr_pct REAL DEFAULT 0, likes INTEGER DEFAULT 0,
        comments INTEGER DEFAULT 0, updated_at TEXT,
        PRIMARY KEY (video_id, date_from, date_to)
    )""")
    conn.execute("""CREATE TABLE dashboard_channels (
        channel_id TEXT PRIMARY KEY, title TEXT, source TEXT, added_at TEXT
    )""")
    conn.execute("INSERT INTO dashboard_channels VALUES ('UC123','Test Channel','manual',datetime('now'))")
    conn.commit()
    conn.close()

    from data.db import migrate_from_v56
    migrate_from_v56()

    conn = sqlite3.connect(tmp_db)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(video_metrics)").fetchall()}
    assert "engaged_views" in cols
    assert "ad_revenue" in cols
    assert "subscribers_gained" in cols

    # dashboard_channels migrated to channels
    ch = conn.execute("SELECT channel_id, channel_name FROM channels WHERE channel_id='UC123'").fetchone()
    assert ch is not None
    assert ch[1] == "Test Channel"

    # Verify idempotency — second call must not raise or duplicate rows
    migrate_from_v56()
    ch_count = conn.execute("SELECT COUNT(*) FROM channels WHERE channel_id='UC123'").fetchone()[0]
    assert ch_count == 1

    # Verify sync_log got error_msg column
    sl_cols = {r[1] for r in conn.execute("PRAGMA table_info(sync_log)").fetchall()}
    assert "error_msg" in sl_cols
