"""Build a read-only competitor product index from approved public sitemaps."""
import argparse
import gzip
import shutil
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlsplit
import xml.etree.ElementTree as ET

import requests

SOURCES = {
    "www.sealey.co.uk": "Sealey",
    "www.drapertools.com": "Draper",
    "www.toolden.co.uk": "Toolden",
}
MAX_XML = 3_000_000


def read_locations(url):
    for attempt in range(3):
        try:
            return _read_locations(url)
        except requests.RequestException:
            if attempt == 2:
                raise


def _read_locations(url):
    with requests.get(url, timeout=(15, 20), stream=True, allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError(f"Sitemap unavailable: {url} ({response.status_code})")
        data = bytearray()
        for chunk in response.iter_content(32768):
            if len(data) + len(chunk) > MAX_XML:
                raise ValueError(f"Oversized sitemap: {url}")
            data.extend(chunk)
    root = ET.fromstring(data)
    return [item.text.strip() for item in root.iter()
            if item.tag.rsplit("}", 1)[-1] == "loc" and item.text]


def products(host):
    root = f"https://{host}/xmlsitemap.php"
    children = [url for url in read_locations(root)
                if urlsplit(url).netloc == host and urlsplit(url).scheme == "https"
                and urlsplit(url).path == "/xmlsitemap.php"
                and parse_qs(urlsplit(url).query).get("type") == ["products"]]
    if not children or len(children) > 24:
        raise ValueError(f"Unrecognised product sitemap: {host}")
    rows = {}
    with ThreadPoolExecutor(max_workers=3) as workers:
        batches = list(workers.map(read_locations, children))
    for batch in batches:
        for url in batch:
            parts = urlsplit(url)
            path = parts.path.strip("/").split("/")
            if parts.scheme != "https" or parts.netloc != host or parts.query or parts.fragment:
                continue
            if host == "www.drapertools.com" and (len(path) != 3 or path[0] != "product"):
                continue
            if host == "www.sealey.co.uk" and len(path) != 1:
                continue
            slug = path[-1]
            if len(slug) > 180 or not slug.isascii():
                continue
            if host == "www.sealey.co.uk" and slug.rsplit("-", 1)[-1].isdigit():
                # Sealey parts for larger products often end with a numeric
                # drawing position. Treat ambiguous entries as live-search only.
                continue
            title = slug.replace("-", " ")
            rows[url] = title
    if not rows:
        raise ValueError(f"Empty product sitemap: {host}")
    return [(host, urlsplit(url).path, title) for url, title in sorted(rows.items())]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/competitor_product_index.sqlite.gz"))
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(products, SOURCES))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.output.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    with sqlite3.connect(tmp) as db:
        db.execute("CREATE TABLE products (host TEXT NOT NULL, path TEXT NOT NULL, title TEXT NOT NULL)")
        db.execute("CREATE TABLE metadata (indexed_on TEXT NOT NULL)")
        db.execute("INSERT INTO metadata VALUES (?)", (datetime.now(timezone.utc).date().isoformat(),))
        for rows in results:
            db.executemany("INSERT INTO products VALUES (?, ?, ?)", rows)
            print(rows[0][0], len(rows))
    compressed = args.output.with_suffix(".gz.tmp")
    with tmp.open("rb") as source, compressed.open("wb") as target:
        with gzip.GzipFile(filename="", fileobj=target, mode="wb", mtime=0) as archive:
            shutil.copyfileobj(source, archive)
    compressed.replace(args.output)
    tmp.unlink()


if __name__ == "__main__":
    main()
