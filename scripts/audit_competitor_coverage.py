"""Run a reproducible live competitor audit from an official Laser sitemap.

Run outside the web worker. Pass a saved official Laser sitemap XML and
redirect stdout to static/competitor-coverage-audit.json. Only the sample is fetched, with bounded concurrency.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import redirect_stdout
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import re
import sys
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with redirect_stdout(sys.stderr):
    from app import lookup
    from competitor_finder import research_competitors


def sitemap_parts(path):
    parts = set()
    for item in ET.parse(path).getroot().iter():
        if item.tag.rsplit("}", 1)[-1] != "loc" or not item.text:
            continue
        url = urlsplit(item.text.strip())
        if (url.scheme != "https" or url.netloc not in
                {"www.lasertools.co.uk", "lasertools.co.uk", "lasertools.toolconnection.co.uk"}):
            continue
        match = re.match(r"/product/([A-Za-z0-9.-]{3,16})(?:/|$)", url.path)
        if match:
            parts.add(match[1].upper())
    return sorted(parts)


def check_part(part):
    try:
        product, _ = lookup(part, text_only=True)
    except (ValueError, OSError, RuntimeError) as error:
        return {"part": part, "error": str(error)}
    except Exception as error:
        return {"part": part, "error": type(error).__name__}
    result = research_competitors({**product, "part": part}, enable_ai=False)
    supported = [row for row in result["results"] if row["source_type"] in
                 ("retailer/manufacturer page", "manufacturer catalogue reference")
                 and row["brand"] != "Manufacturer unverified"]
    return {
        "part": part, "title": product["title"],
        "live": sum(row["source_type"] == "retailer/manufacturer page" for row in supported),
        "reference": sum(row["source_type"] == "manufacturer catalogue reference" for row in supported),
        "photo": sum(bool(row.get("image_url")) for row in supported),
        "price": sum(bool(row.get("price_gbp")) for row in supported),
        "photo_and_price": sum(bool(row.get("image_url") and row.get("price_gbp")) for row in supported),
        "search_leads": result["search_only_leads"],
    }


def audit_document(metadata, rows):
    complete = [row for row in rows if "error" not in row]
    supported = sum(bool(row["live"] or row["reference"]) for row in complete)
    return {
        "source": "https://lasertools.toolconnection.co.uk/sitemap.xml",
        "method": "Seeded uniform sample of unique product URLs by part number. "
                  "Public sources only; no shopping key or AI review.",
        "summary": {
            "checked_on": metadata["checked_at"][:10],
            "sitemap_parts": metadata["sitemap_parts"], "sample_size": len(rows),
            "supported": supported, "supported_percent": round(100 * supported / len(rows)),
            "live": sum(bool(row["live"]) for row in complete),
            "reference_only": sum(bool(row["reference"]) and not row["live"] for row in complete),
            "photo_and_price": sum(bool(row["photo_and_price"]) for row in complete),
            "leads_only": sum(bool(row["search_leads"]) and not (row["live"] or row["reference"])
                              for row in complete),
            "no_results": sum(not (row["live"] or row["reference"] or row["search_leads"])
                              for row in complete),
            "lookup_errors": len(rows) - len(complete),
        },
        **metadata,
        "products": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sitemap", type=Path)
    parser.add_argument("--sample", type=int, default=24)
    parser.add_argument("--seed", type=int, default=20261207)
    parser.add_argument("--workers", type=int, choices=range(1, 7), default=3)
    args = parser.parse_args()
    os.environ.pop("SERPAPI_KEY", None)
    parts = sitemap_parts(args.sitemap)
    if not 1 <= args.sample <= len(parts):
        parser.error("Sample size must be positive and fit the sitemap.")
    sample = random.Random(args.seed).sample(parts, args.sample)
    metadata = {"sitemap_parts": len(parts), "seed": args.seed, "sample": sample,
                "checked_at": datetime.now(timezone.utc).isoformat()}
    completed = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = {pool.submit(check_part, part): part for part in sample}
        for future in as_completed(pending):
            part = pending[future]
            completed[part] = future.result()
            print(f"Checked {part} ({len(completed)}/{len(sample)})", file=sys.stderr)
    print(json.dumps(audit_document(metadata, [completed[part] for part in sample]), indent=2))


if __name__ == "__main__":
    main()
