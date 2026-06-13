import pytest, sqlite3, sys, json
sys.path.insert(0, '..')
from data.reporting_api import (
    parse_basic_a4, parse_reach_a1, parse_revenue_a1,
    parse_traffic_a3, upsert_video_metrics, upsert_traffic_sources
)

BASIC_ROWS = [
    {"date":"20260401","video_id":"vid1","channel_id":"ch1",
     "views":"100","engaged_views":"80","comments":"5","shares":"3",
     "watch_time_minutes":"200","average_view_duration_seconds":"120",
     "average_view_duration_percentage":"60","subscribers_gained":"10",
     "subscribers_lost":"2","likes":"20","dislikes":"1",
     "red_views":"5","red_watch_time_minutes":"10",
     "claimed_status":"claimed","uploader_type":"self",
     "live_or_on_demand":"on_demand","subscribed_status":"not_subscribed","country_code":"IN"},
]

def test_parse_basic_a4_aggregates():
    df = parse_basic_a4(BASIC_ROWS)
    assert len(df) == 1
    assert df.iloc[0]["views"] == 100
    assert df.iloc[0]["engaged_views"] == 80
    assert df.iloc[0]["subscribers_gained"] == 10

def test_parse_basic_a4_multi_row_aggregates():
    rows = BASIC_ROWS + [
        {**BASIC_ROWS[0], "country_code": "US", "views": "50", "engaged_views":"30",
         "subscribers_gained":"5","subscribers_lost":"1","likes":"10","dislikes":"0",
         "comments":"2","shares":"1","watch_time_minutes":"100",
         "average_view_duration_seconds":"110","average_view_duration_percentage":"55",
         "red_views":"2","red_watch_time_minutes":"4"}
    ]
    df = parse_basic_a4(rows)
    assert len(df) == 1  # same video_id, different country — aggregated
    assert df.iloc[0]["views"] == 150

def test_upsert_video_metrics_no_iterrows():
    conn = sqlite3.connect(":memory:")
    conn.executescript("""
        CREATE TABLE video_metrics (
            video_id TEXT, channel_id TEXT, date_from TEXT, date_to TEXT,
            views INTEGER DEFAULT 0, engaged_views INTEGER DEFAULT 0,
            red_views INTEGER DEFAULT 0, watch_time_mins REAL DEFAULT 0,
            red_watch_time_mins REAL DEFAULT 0,
            avg_view_duration_s REAL DEFAULT 0, retention_pct REAL DEFAULT 0,
            impressions INTEGER DEFAULT 0, ctr_pct REAL DEFAULT 0,
            likes INTEGER DEFAULT 0, dislikes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0, shares INTEGER DEFAULT 0,
            subscribers_gained INTEGER DEFAULT 0, subscribers_lost INTEGER DEFAULT 0,
            revenue REAL DEFAULT 0, ad_revenue REAL DEFAULT 0,
            premium_revenue REAL DEFAULT 0, gross_revenue REAL DEFAULT 0,
            cpm REAL DEFAULT 0, playback_cpm REAL DEFAULT 0,
            ad_impressions INTEGER DEFAULT 0, monetized_playbacks INTEGER DEFAULT 0,
            avg_concurrent_viewers INTEGER DEFAULT 0,
            peak_concurrent_viewers INTEGER DEFAULT 0, updated_at TEXT,
            PRIMARY KEY (video_id, date_from, date_to)
        )
    """)
    df = parse_basic_a4(BASIC_ROWS)
    count = upsert_video_metrics(conn, df, "2026-04-01", "2026-04-02")
    assert count == 1
    row = conn.execute("SELECT views, engaged_views FROM video_metrics").fetchone()
    assert row[0] == 100
    assert row[1] == 80
