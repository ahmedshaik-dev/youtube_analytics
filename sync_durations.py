#!/usr/bin/env python3
"""
Video duration sync with checkpoint & resume capability.
- Saves progress to JSON
- Pauses on network errors
- Resumes from where it left off
"""

import sqlite3
import re
import json
import logging
from pathlib import Path
from datetime import datetime
from urllib.parse import quote
from auth.oauth import get_service
from data.reporting_api import CMS_ID
from googleapiclient.errors import HttpError

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
log = logging.getLogger(__name__)

BATCH_SIZE = 100
PROGRESS_FILE = Path(__file__).parent / ".duration_sync_progress.json"

def _parse_iso_duration(duration: str) -> int:
    """Parse ISO 8601 duration format."""
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration)
    if not m:
        return 0
    h, mn, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mn * 60 + s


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


def get_videos_without_duration(db_path: str) -> list:
    """Get all video IDs where duration_secs = 0."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT video_id FROM videos WHERE duration_secs = 0 ORDER BY video_id")
    video_ids = [row[0] for row in cursor.fetchall()]
    conn.close()
    return video_ids


def fetch_durations_from_youtube(video_ids: list, progress: dict) -> dict:
    """Fetch durations with checkpoint & resume."""
    service = get_service("youtube", "v3")
    durations = {}
    total = len(video_ids)
    total_batches = (total + BATCH_SIZE - 1) // BATCH_SIZE

    progress["status"] = "in_progress"
    progress["total_videos"] = total
    progress["total_batches"] = total_batches
    progress["started_at"] = datetime.now().isoformat()
    save_progress(progress)

    log.info(f"Fetching durations for {total:,} videos ({total_batches} batches)...")

    for i in range(0, len(video_ids), BATCH_SIZE):
        batch_num = i // BATCH_SIZE
        
        # Skip already completed batches
        if batch_num < progress["completed"]:
            continue

        batch = video_ids[i:i+BATCH_SIZE]

        try:
            # Build ID string properly - don't let client double-encode
            id_param = ",".join(batch)
            
            resp = service.videos().list(
                part="contentDetails",
                id=id_param,
                onBehalfOfContentOwner=CMS_ID,
            ).execute()

            for item in resp.get("items", []):
                vid = item["id"]
                dur = item["contentDetails"].get("duration", "PT0S")
                durations[vid] = _parse_iso_duration(dur)

            log.info(f"✓ Batch {batch_num + 1}/{total_batches} - fetched {len(resp.get('items', []))} videos")
            progress["completed"] = batch_num + 1
            save_progress(progress)

        except Exception as e:
            log.error(f"❌ ERROR - Batch {batch_num + 1}/{total_batches}: {e}")
            progress["status"] = "paused"
            save_progress(progress)
            log.warning(f"\nSync paused at batch {batch_num + 1}/{total_batches}")
            log.warning(f"Progress saved. Run again to resume.\n")
            raise

    log.info(f"Fetched {len(durations):,} durations")
    return durations


def update_durations_in_db(db_path: str, durations: dict) -> int:
    """Update only duration_secs in database."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    log.info(f"Updating {len(durations):,} videos in database...")
    updated = 0

    for video_id, duration_secs in durations.items():
        cursor.execute(
            "UPDATE videos SET duration_secs = ? WHERE video_id = ?",
            (duration_secs, video_id)
        )
        updated += cursor.rowcount

    conn.commit()
    conn.close()

    log.info(f"Updated {updated:,} videos")
    return updated


def verify_results(db_path: str):
    """Show results of duration sync."""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            CASE
                WHEN duration_secs = 0 THEN 'Still Missing (0)'
                WHEN duration_secs <= 60 THEN '0-60s (Short)'
                WHEN duration_secs <= 180 THEN '61-180s (Short)'
                ELSE 'Long'
            END as category,
            COUNT(*) as count
        FROM videos
        GROUP BY category
        ORDER BY count DESC
    """)

    log.info("\nDuration Distribution After Sync:")
    log.info("=" * 60)
    for row in cursor.fetchall():
        log.info(f"  {row[0]:30} → {row[1]:10,}")

    conn.close()


def main():
    db_path = Path(__file__).parent.parent / "db" / "reporting_data.db"
    progress = load_progress()

    log.info("DURATION SYNC WITH CHECKPOINT & RESUME")
    log.info("=" * 60)

    if progress["status"] == "paused":
        log.info(f"⏸️  Resuming from batch {progress['completed'] + 1}...")

    # Get videos
    video_ids = get_videos_without_duration(str(db_path))
    if not video_ids:
        log.info("✅ No videos with missing duration. All done!")
        progress["status"] = "completed"
        save_progress(progress)
        return

    log.info(f"Found {len(video_ids):,} videos with missing duration")

    # Fetch durations
    try:
        durations = fetch_durations_from_youtube(video_ids, progress)
    except Exception:
        return

    if not durations:
        log.error("No durations fetched.")
        return

    # Update DB
    updated = update_durations_in_db(str(db_path), durations)

    # Verify
    verify_results(str(db_path))

    progress["status"] = "completed"
    save_progress(progress)

    log.info("\n" + "=" * 60)
    log.info("✅ DURATION SYNC COMPLETE")
    log.info("=" * 60)


if __name__ == "__main__":
    main()
