"""Build the deployable Launch Watch feed from public manufacturer pages."""
import hashlib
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
    report = scan_launches(enrich_images=True)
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

    # Prioritise rows that haven't been checked, then rotate failed checks
    # without adding per-attempt timestamps that would trigger redeploys.
    hour = report["checked_at"][:13]
    pending = [row for row in rows if not row.get("related_laser") and not row.get("comparison")
               and (row.get("catalogue_review") or {}).get("status") not in {"checked", "insufficient"}]
    pending.sort(key=lambda row: (
        bool(row.get("catalogue_review")),
        hashlib.sha256((hour + row["id"]).encode()).digest(),
    ))
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(assess, pending[:20]))
    # Preserve the last successful catalogue when its source is unavailable.
    live = set(report["live_brands"])
    existing = json.loads(SCHEDULED_FEED.read_text()) if SCHEDULED_FEED.exists() else []
    prior_ids = {row["id"]: row for row in existing}
    prior_brands = {row["brand"] for row in existing if row.get("from_live_catalogue")}
    live_ids = set(report["live_ids"])
    today = datetime.now(ZoneInfo("Europe/London")).date().isoformat()
    output = []
    for row in rows:
        prior = prior_ids.get(row["id"], {})
        if prior.get("first_detected"):
            row["first_detected"] = prior["first_detected"]
        elif (row.get("from_live_catalogue") and row["brand"] in live & prior_brands
              and row["id"] not in prior_ids):
            row["first_detected"] = today
        saved = {key: value for key, value in row.items()
                 if key not in {"idea", "signals", "related_laser", "source_checked_at", "indexed_review", "category", "bundle"}}
        previous = {key: value for key, value in prior.items() if key != "source_checked_at"}
        # Don't turn unchanged hourly checks into perpetual production redeploys.
        if row["id"] in live_ids and (saved != previous or not prior.get("source_checked_at")):
            saved["source_checked_at"] = report["checked_at"]
        elif prior.get("source_checked_at"):
            saved["source_checked_at"] = prior["source_checked_at"]
        output.append(saved)
    # Keep the file deterministic so a scan with no changes does not trigger a deploy.
    output.sort(key=lambda row: row["id"])
    SCHEDULED_FEED.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Launch Watch: {len(output)} saved listings; live sources: {', '.join(sorted(live)) or 'none'}")
    for warning in report["warnings"]:
        print(warning)


if __name__ == "__main__":
    refresh()
