"""Public manufacturer launch evidence for the Studio review feed."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
from threading import Lock
from time import monotonic
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
import requests

from competitor_finder import clean_text, safe_image_url

CATALOGUES = {
    "Sealey": "https://www.sealey.co.uk/new-products/",
    "Draper": "https://www.drapertools.com/new-products/",
}
SNAP_ON_RELEASES = (
    ("ZEUS+ Grab N’ Go", "ZEUS+ Grab N’ Go Workstation", "2026-10-19",
     "Snap-on-Introduces-the-ZEUS-Grap-N-Go-Workstation.pdf",
     "https://www.snapon.com/EN/US/Diagnostics/Diagnostics-Tools/ZEUS-Mobile-Solutions",
     "https://www.snapon.com/Files/Diagnostics-US-2020/Platforms/ZEUS1/GnG.webp"),
    ("APOLLO GEN 4", "APOLLO GEN 4 Scan Tool", "2026-05-05",
     "Snap-on-Introduces-APOLLO-GEN-4-Scan-Tool.pdf",
     "https://www.snapon.com/EN/US/Diagnostics/Products/APOLLO",
     "https://www.snapon.com/Files/Diagnostics-US-2020/Platforms/APOLLO1/APOLLO-4.webp"),
)
SNAP_ON_BASE = "https://www.snapon.com/Snap-on-Files/News-Business-Units/News-Tools/2026/"
LASER_COMPARISONS = {
    ("Sealey", "VS964"): {
        "part": "5648", "title": "Hub Puller & Driveshaft Remover/Press Kit",
        "source": "https://www.toolconnection.co.uk/news/hub-puller-and-driveshaft-remover-press-kit",
        "note": "Overlapping driveshaft removal task. Confirm attachment method, vehicle coverage and installation capability.",
    },
    ("Sealey", "APMTP"): {
        "part": "9519", "title": "Foldable Magnetic Pad",
        "source": "https://lasertools.toolconnection.co.uk/product/9519/Foldable-Magnetic-Pad-50th-Anniversary",
        "note": "Both hold tools and parts. Compare the foldable Laser design and the manufacturer’s stated holding conditions.",
    },
}
_CACHE = None
_LOCK = Lock()
MAX_BYTES = 2_500_000
MAX_PRODUCTS_PER_BRAND = 18
_SNAPSHOT_DATE = "2026-12-09"
_SNAPSHOT = json.loads(Path(__file__).with_name("launch_watch_snapshot.json").read_text(encoding="utf-8"))


def _download_catalogue(url, session):
    with session.get(url, timeout=(3, 5), stream=True, allow_redirects=False,
                     headers={"User-Agent": "Mozilla/5.0", "Accept": "text/html"}) as response:
        if response.status_code != 200 or "html" not in response.headers.get("Content-Type", ""):
            raise ValueError("Manufacturer catalogue unavailable")
        data = bytearray()
        deadline = monotonic() + 7
        for chunk in response.iter_content(32768):
            data.extend(chunk)
            if len(data) > MAX_BYTES or monotonic() > deadline:
                raise ValueError("Manufacturer catalogue exceeded the scan limit")
        return data


def catalogue_launches(brand, content):
    source = CATALOGUES[brand]
    root = BeautifulSoup(content, "html.parser")
    if not any(re.search(r"\bnew products\b", heading.get_text(" ", strip=True), re.I)
               for heading in root.select("h1, title")):
        raise ValueError("Expected the manufacturer's New Products page")
    products = {}
    for title in root.select(".card-title"):
        card = title.find_parent("article")
        link = title.find("a", href=True)
        if not card or not link:
            continue
        sku_node = title.select_one(".model-info") if brand == "Sealey" else card.select_one(".listItem-sku")
        if not sku_node:
            continue
        sku = sku_node.get_text(strip=True).strip("[]() ").upper()
        product_url = urljoin(source, link["href"])
        parsed = urlparse(product_url)
        if parsed.scheme != "https" or parsed.netloc != urlparse(source).netloc:
            continue
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9./-]{1,24}", sku):
            continue
        # Require the exact catalogue SKU on the linked product URL as well.
        if brand == "Sealey":
            if not parsed.path.rstrip("/").lower().endswith("-" + sku.lower()):
                continue
        elif not parsed.path.startswith(f"/product/{sku.lower()}/"):
            continue
        image = card.select_one(".card-figure img")
        image_url = safe_image_url(image.get("src") or image.get("data-src"), product_url) if image else None
        label = title.get_text(" ", strip=True).removesuffix(sku_node.get_text(" ", strip=True)).strip() if brand == "Sealey" else title.get_text(" ", strip=True)
        products[sku] = {
            "id": f"{brand}:{sku}", "brand": brand, "model": sku,
            "title": clean_text(label, 150), "date": None,
            "evidence": "Listed as new by manufacturer",
            "source": source, "product_url": product_url, "image_url": image_url,
            "comparison": LASER_COMPARISONS.get((brand, sku)),
        }
        if len(products) >= MAX_PRODUCTS_PER_BRAND:
            break
    if not products:
        raise ValueError("No exact product cards recognised")
    return list(products.values())


def scan_launches(session=requests):
    """Scan official new-product pages and include checked dated press releases."""
    def scan(entry):
        brand, source = entry
        try:
            return catalogue_launches(brand, _download_catalogue(source, session)), None
        except (requests.RequestException, ValueError):
            return [], f"{brand} live scan unavailable. Showing last checked listings."

    with ThreadPoolExecutor(max_workers=2) as pool:
        outputs = list(pool.map(scan, CATALOGUES.items()))
    rows = [row for products, _ in outputs for row in products]
    warnings = [warning for _, warning in outputs if warning]
    live_brands = {row["brand"] for row in rows}
    saved = snapshot_feed()["results"]
    photos = {row["id"]: row.get("image_url") for row in saved}
    for row in rows:
        if not row.get("image_url"):
            row["image_url"] = photos.get(row["id"])
    rows.extend(row for row in saved if row["brand"] not in live_brands)
    return {"results": rows, "warnings": warnings}


def snapshot_feed():
    rows = [{**row, "evidence": f"Listed as new by manufacturer when checked on {_SNAPSHOT_DATE}"}
            for row in _SNAPSHOT]
    for model, title, date, filename, product_url, image_url in SNAP_ON_RELEASES:
        rows.append({
            "id": f"Snap-on:{model}", "brand": "Snap-on", "model": model,
            "title": title, "date": date, "evidence": "Dated US manufacturer announcement",
            "source": SNAP_ON_BASE + filename, "product_url": product_url, "image_url": image_url,
        })
    return {"results": rows, "warnings": [f"Showing catalogue listings checked on {_SNAPSHOT_DATE}."]}


def launch_feed():
    global _CACHE
    with _LOCK:
        if _CACHE and monotonic() - _CACHE[0] < 120:
            return _CACHE[1]
        report = scan_launches()
        _CACHE = (monotonic(), report)
        return report
