#!/usr/bin/env python3
"""
Video published date sync with checkpoint & resume capability.
- Saves progress to JSON
- Pauses on network errors
- Resumes from where it left off
"""

import sqlite3
import json
import logging
from pathlib import Path
from datetime import datetime
from auth.oauth import get_service
from data.reporting_api import CMS_ID
from googleapiclient.errors import HttpError

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
log = logging.getLogger(__name__)

BATCH_SIZE = 50
PROGRESS_FILE = Path(__file__).parent / ".published_date_sync_progress.json"


def load_progress() -> dict:
    """Load or create progress checkpoint."""
    if PROGRESS_FILE.exists():
        data = json.loads(PROGRESS_FILE.read_text())
        log.info(f"Loaded progress: {data['completed']} batches completed")
        return data
    return {
        "status": "idle",
        "total_videos": 0,
        "total_batches": 0,
        "completed": 0,
        "last_update": None,
        "started_at": None,
    }


def save_progress(progress: dict):
    """Save progress to checkpoint file."""
    progress["last_update"] = datetime.now().isoformat()
    PROGRESS_FILE.write_text(json.dumps(progress, indent=2))


def get_videos_without_published_date(db_path: str) -> list:
    """Get all video IDs where published_at is NULL or empty."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        SELECT video_id FROM videos
        WHERE published_at IS NULL OR published_at = ''
        ORDER BY video_id
    """)
    video_ids = [row[0] for row in cursor.fetchall()]
    conn.close()
    return video_ids


def fetch_published_dates_from_youtube(video_ids: list, progress: dict, db_path: str) -> int:
    """Fetch & update published dates with per-batch commits."""
    service = get_service("youtube", "v3")
    total = len(video_ids)
    total_batches = (total + BATCH_SIZE - 1) // BATCH_SIZE
    total_updated = 0

    progress["status"] = "in_progress"
    progress["total_videos"] = total
    progress["total_batches"] = total_batches
    progress["started_at"] = datetime.now().isoformat()
    save_progress(progress)

    log.info(f"Fetching published dates for {total:,} videos ({total_batches} batches)...")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    for i in range(0, len(video_ids), BATCH_SIZE):
        batch_num = i // BATCH_SIZE

        # Skip already completed batches
        if batch_num < progress["completed"]:
            continue

        batch = video_ids[i:i+BATCH_SIZE]

        try:
            id_param = ",".join(batch)

            resp = service.videos().list(
                part="snippet",
                id=id_param,
                onBehalfOfContentOwner=CMS_ID,
            ).execute()

            # Update immediately after each batch
            batch_updated = 0
            for item in resp.get("items", []):
                vid = item["id"]
                pub_date = item["snippet"].get("publishedAt", "")
                if pub_date:
                    pub_date = pub_date[:10]
                    cursor.execute(
                        "UPDATE videos SET published_at = ? WHERE video_id = ?",
                        (pub_date, vid)
                    )
                    batch_updated += cursor.rowcount

            conn.commit()
            total_updated += batch_updated

            log.info(f"✓ Batch {batch_num + 1}/{total_batches} - updated {batch_updated} videos (total: {total_updated:,})")
            progress["completed"] = batch_num + 1
            save_progress(progress)

        except Exception as e:
            log.error(f"❌ ERROR - Batch {batch_num + 1}/{total_batches}: {e}")
            progress["status"] = "paused"
            save_progress(progress)
            log.warning(f"\nSync paused at batch {batch_num + 1}/{total_batches}")
            log.warning(f"Progress saved. Run again to resume.\n")
            conn.close()
            raise

    conn.close()
    log.info(f"Fetched & updated {total_updated:,} published dates")
    return total_updated


def verify_results(db_path: str):
    """Show results of published date sync."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            CASE
                WHEN published_at IS NULL OR published_at = '' THEN 'Still Missing'
                ELSE 'With Date'
            END as category,
            COUNT(*) as count
        FROM videos
        GROUP BY category
        ORDER BY count DESC
    """)

    log.info("\nPublished Date Distribution After Sync:")
    log.info("=" * 60)
    for row in cursor.fetchall():
        log.info(f"  {row[0]:30} → {row[1]:10,}")

    # Show date range
    cursor.execute("""
        SELECT MIN(published_at), MAX(published_at), COUNT(DISTINCT published_at)
        FROM videos
        WHERE published_at IS NOT NULL AND published_at != ''
    """)
    min_date, max_date, unique_dates = cursor.fetchone()
    log.info(f"\nDate Range: {min_date} to {max_date}")
    log.info(f"Unique Dates: {unique_dates:,}")

    conn.close()


def main():
    db_path = Path(__file__).parent.parent / "db" / "reporting_data.db"
    progress = load_progress()

    log.info("PUBLISHED DATE SYNC WITH CHECKPOINT & RESUME")
    log.info("=" * 60)

    if progress["status"] == "paused":
        log.info(f"⏸️  Resuming from batch {progress['completed'] + 1}...")

    # Get videos
    video_ids = get_videos_without_published_date(str(db_path))
    if not video_ids:
        log.info("✅ No videos with missing published date. All done!")
        progress["status"] = "completed"
        save_progress(progress)
        return

    log.info(f"Found {len(video_ids):,} videos with missing published date")

    # Fetch & update published dates (commits per batch)
    try:
        updated = fetch_published_dates_from_youtube(video_ids, progress, str(db_path))
    except Exception:
        return

    if updated == 0:
        log.error("No published dates synced.")
        return

    # Verify
    verify_results(str(db_path))

    progress["status"] = "completed"
    save_progress(progress)

    log.info("\n" + "=" * 60)
    log.info("✅ PUBLISHED DATE SYNC COMPLETE")
    log.info("=" * 60)


if __name__ == "__main__":
    main()
