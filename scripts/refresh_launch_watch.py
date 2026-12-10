"""Build the deployable Launch Watch feed from public manufacturer pages."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from app import LookupErrorPublic, parse_html
from launch_watch import (
    SCHEDULED_FEED, _download_catalogue, find_laser_launch_candidates,
    scan_launches,
)


def read_product(part, source):
    try:
        return parse_html(_download_catalogue(source, requests), part, source)
    except (LookupErrorPublic, requests.RequestException, ValueError):
        return None


def refresh():
    report = scan_launches()
    rows = report["results"]

    def assess(row):
        if row.get("related_laser") or row.get("comparison"):
            return row
        review = row.get("catalogue_review", {})
        if review.get("status") not in {"checked", "insufficient"}:
            result = find_laser_launch_candidates(row, read_product)
            if result["status"] != "unavailable" or not review:
                row["catalogue_review"] = result
        return row

    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(assess, rows))
    # Preserve the last successful catalogue when its source is unavailable.
    live = set(report["live_brands"])
    existing = json.loads(SCHEDULED_FEED.read_text()) if SCHEDULED_FEED.exists() else []
    keep_brands = live | {row["brand"] for row in existing}
    prior_ids = {row["id"]: row for row in existing}
    prior_brands = {row["brand"] for row in existing if row.get("from_live_catalogue")}
    today = datetime.now(ZoneInfo("Europe/London")).date().isoformat()
    output = []
    for row in rows:
        if row["brand"] not in keep_brands and not row.get("catalogue_review"):
            continue
        prior = prior_ids.get(row["id"], {})
        if row["brand"] in live or prior.get("from_live_catalogue"):
            row["from_live_catalogue"] = True
        if prior.get("first_detected"):
            row["first_detected"] = prior["first_detected"]
        elif row["brand"] in live & prior_brands and row["id"] not in prior_ids:
            row["first_detected"] = today
        output.append({key: value for key, value in row.items() if key not in {"idea", "signals", "related_laser"}})
    # Keep the file deterministic so a scan with no changes does not trigger a deploy.
    output.sort(key=lambda row: row["id"])
    SCHEDULED_FEED.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Launch Watch: {len(output)} saved listings; live sources: {', '.join(sorted(live)) or 'none'}")
    for warning in report["warnings"]:
        print(warning)


if __name__ == "__main__":
    refresh()
