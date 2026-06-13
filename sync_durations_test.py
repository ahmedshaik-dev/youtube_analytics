#!/usr/bin/env python3
"""Test script - fetch durations for first 50 videos only."""

import sqlite3
import re
import logging
from pathlib import Path
from auth.oauth import get_service
from data.reporting_api import CMS_ID

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
log = logging.getLogger(__name__)

def _parse_iso_duration(duration: str) -> int:
    """Parse ISO 8601 duration."""
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration)
    if not m:
        return 0
    h, mn, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mn * 60 + s


def main():
    db_path = Path(__file__).parent.parent / "db" / "reporting_data.db"
    
    # Get first 50 videos without duration
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    cursor.execute("SELECT video_id FROM videos WHERE duration_secs = 0 LIMIT 50")
    video_ids = [row[0] for row in cursor.fetchall()]
    conn.close()
    
    log.info(f"TEST: Fetching durations for {len(video_ids)} videos...")
    
    # Call YouTube API
    service = get_service("youtube", "v3")
    
    try:
        resp = service.videos().list(
            part="contentDetails",
            id=",".join(video_ids),
            onBehalfOfContentOwner=CMS_ID,
        ).execute()
        
        log.info(f"✅ API call successful!")
        log.info(f"Returned {len(resp.get('items', []))} videos")
        
        # Show sample data
        for item in resp.get('items', [])[:5]:
            vid = item["id"]
            dur = item["contentDetails"].get("duration", "PT0S")
            dur_secs = _parse_iso_duration(dur)
            log.info(f"  {vid}: {dur} → {dur_secs} secs")
        
        if len(resp.get('items', [])) > 5:
            log.info(f"  ... and {len(resp.get('items', [])) - 5} more")
        
        log.info("\n" + "=" * 60)
        log.info("TEST PASSED - Ready for full sync")
        log.info("=" * 60)
        
    except Exception as e:
        log.error(f"❌ API call failed: {e}")
        log.info("\n" + "=" * 60)
        log.info("TEST FAILED - Need alternative approach")
        log.info("=" * 60)


if __name__ == "__main__":
    main()
