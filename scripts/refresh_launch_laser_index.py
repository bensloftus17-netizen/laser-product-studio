"""Refresh a bounded portion of Tool Connection's public Laser product index."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json

import requests

from launch_laser_index import CATALOGUE, INDEX_PATH, load_public_index, public_catalogue_page
from launch_watch import _download_catalogue


def read_page(url):
    try:
        return public_catalogue_page(_download_catalogue(url, requests), url)
    except (requests.RequestException, ValueError):
        return {}, set()


def main():
    rows, categories = read_page(CATALOGUE)
    hour = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H")
    selected = sorted(categories, key=lambda url: hashlib.sha256((hour + url).encode()).digest())[:40]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for products, _ in pool.map(read_page, selected):
            rows.update(products)
    print(f"Launch Laser index: {len(selected)} category pages attempted; {len(rows)} Laser products read")
    if not rows:
        return
    previous = {row["part"]: row for row in load_public_index()}
    previous.update(rows)
    entries = sorted(previous.values(), key=lambda row: row["part"])
    INDEX_PATH.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
