# YouTube Analytics Dashboard

Real-time YouTube channel analytics platform with automated data synchronization, performance tracking, and revenue intelligence.

## What It Does

### 1. **Automated Data Fetching**
- Creates background jobs using APScheduler
- Continuously fetches data from YouTube Data API v3
- Sync operations:
  - Video durations and metadata
  - Published dates for all videos
  - Channel statistics (subscribers, views, uploads)
  - Revenue data (RPM, earnings, estimated revenue)
  - Playlist information
  - Livestream metrics

### 2. **Database Management**
- Creates SQLite database (`reporting_data.db`)
- Stores all YouTube metrics in normalized tables:
  - Videos (ID, title, duration, published date, view count)
  - Channels (metadata, subscriber count, total views)
  - Revenue (RPM, earnings, CPM data)
  - Anchors/creators (performance metrics)
  - Playlists (structure and content)

### 3. **Multi-Channel Reporting**
- Track multiple YouTube channels simultaneously
- Compare performance across channels
- Group-level analytics and aggregations
- Network-wide health monitoring

### 4. **Real-Time Dashboard**
- 12-page Streamlit web interface
- Live metric updates
- Interactive visualizations (Plotly)
- Video search and filtering
- Revenue intelligence & forecasting
- Anchor/creator performance tracking

---

## Key Features

| Feature | Purpose |
|---------|---------|
| **Network Overview** | Channel KPIs, growth trends, real-time metrics |
| **Group Analysis** | Multi-channel comparison, portfolio analysis |
| **Channel Drilldown** | Deep dive into single channel performance |
| **Content Intelligence** | Video performance ranking, trending content |
| **Revenue Intelligence** | RPM analysis, earnings forecasting, revenue trends |
| **Network Health** | System diagnostics, sync status, data freshness |
| **Video Search** | Full-text search, metadata filtering |
| **Video Detail** | Comprehensive video statistics and engagement |
| **Playlist Analytics** | Playlist performance and content organization |
| **Livestream Metrics** | Live broadcast data and audience metrics |
| **Anchor Performance** | Creator/anchor individual metrics and reach |
| **Settings** | Configuration, channel management, data refresh |

---

## How It Works

### Data Flow
```
YouTube API (YouTube Data API v3)
    ↓
Background Jobs (APScheduler)
    ↓
Fetch Functions (sync_durations.py, sync_published_dates.py)
    ↓
SQLite Database (reporting_data.db)
    ↓
Streamlit Dashboard (Web UI)
    ↓
Analytics & Reporting
```

### Background Jobs
Jobs run on schedule to:
1. Fetch video durations from YouTube
2. Sync published dates
3. Update channel statistics
4. Refresh revenue data
5. Maintain data freshness

Progress is tracked in:
- `.duration_sync_progress.json`
- `.published_date_sync_progress.json`

### Database Schema
Videos table:
- video_id, title, channel_id, duration_secs, view_count, published_date

Revenue table:
- date, channel_id, views, estimated_revenue, rpm, cpm

Channels table:
- channel_id, title, subscriber_count, total_views, upload_count

---

## Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Google OAuth
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create project → Enable YouTube Data API v3
3. Create OAuth 2.0 credentials (Desktop app)
4. Download JSON file

### 3. Add Credentials
```bash
cd app
mkdir -p credentials
cp /path/to/oauth.json credentials/client_secrets.json
```

### 4. Run Dashboard
```bash
cd app
streamlit run app.py
```

Dashboard opens at: `http://localhost:8501`

### 5. Run Data Sync Scripts
```bash
# Sync video durations
python sync_durations.py

# Sync published dates
python sync_published_dates.py
```

---

## File Structure

```
yt_analytics/
├── app/                          # Main application
│   ├── app.py                   # Streamlit entry point
│   ├── auth/oauth.py           # Google OAuth handler
│   ├── pages/                  # Dashboard pages (1-12)
│   ├── config/                 # Configuration files
│   │   ├── category_keywords.json
│   │   └── promo_keywords.json
│   ├── sync_durations.py       # Background job: video durations
│   ├── sync_published_dates.py # Background job: published dates
│   ├── requirements.txt        # Python dependencies
│   ├── tests/                  # Unit tests
│   └── credentials/            # OAuth tokens (gitignored)
├── db/                          # SQLite database
│   └── reporting_data.db       # Main analytics database
├── data/                        # Raw data exports
└── README.md                    # This file
```

---

## Database

**SQLite database:** `../db/reporting_data.db`

Tables created on first run:
- `videos` - Video metadata and metrics
- `channels` - Channel information
- `revenue` - Daily revenue data
- `anchors` - Creator/anchor performance
- `playlists` - Playlist information

---

## Environment Variables

Optional:
- `STREAMLIT_SERVER_PORT` - Port (default: 8501)
- `STREAMLIT_SERVER_ADDRESS` - Address (default: localhost)

---

## Development

Run tests:
```bash
pytest tests/
```

---

## Tech Stack

- **Backend:** Python 3.8+
- **Frontend:** Streamlit
- **API:** YouTube Data API v3
- **Database:** SQLite
- **Scheduling:** APScheduler
- **Visualization:** Plotly
- **Auth:** Google OAuth 2.0
- **Data:** Pandas, NumPy

---

## Important Notes

- Requires valid YouTube Data API credentials
- Database is created automatically on first run
- Sync jobs require active API quota
- All data is stored locally in SQLite
- No data is sent to external services

---

## License

MIT
