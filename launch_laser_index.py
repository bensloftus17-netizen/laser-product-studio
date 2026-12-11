"""Search manufacturer-identified Laser catalogue listings without a live search."""
from functools import lru_cache
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

CATALOGUE = "https://www.toolconnection.co.uk/laser/products"
INDEX_PATH = Path(__file__).with_name("data") / "launch_laser_index.json"
_PRODUCT = re.compile(r"([0-9]{3,6})-[a-z0-9][a-z0-9-]*")
_WORDS = re.compile(r"[a-z]{3,}")
_SPLIT = re.compile(r"\s+(?:with|including|plus|and)\s+|\s+\+\s+|\s*;\s*")
_STOP = set(("laser tools tool workshop kit set piece pieces new professional pro series "
             "compact heavy duty premium universal extra long short inch drive size "
             "plastic metal steel without digital magnetic multiple assortment").split())
_ALIASES = {
    "tyre": "tire", "pliers": "plier", "sockets": "socket", "wrenches": "wrench",
    "screwdrivers": "screwdriver", "bits": "bit", "reels": "reel",
    "drivers": "driver", "tabs": "tab", "calipers": "caliper",
    "struts": "strut", "brakes": "brake", "pads": "pad", "remover": "removal",
    "extractor": "removal", "installer": "installation", "borescope": "endoscope",
    "measurement": "gauge", "vde": "insulated", "torches": "torch", "stripping": "stripper",
}
_GENERIC = {"auto", "air", "hand", "removal", "installation", "service", "general", "reversible"}


def _catalogue_url(value, base):
    try:
        url = urlsplit(urljoin(base, value))
        if (url.scheme != "https" or url.netloc != "www.toolconnection.co.uk"
                or not re.fullmatch(r"/(?:laser/)?products(?:/[a-z0-9-]+)+/?", url.path)):
            return None
        return url._replace(query="", fragment="").geturl().rstrip("/")
    except ValueError:
        return None


def public_catalogue_page(content, base):
    """Read Laser-branded product cards and public category links."""
    root = BeautifulSoup(content, "html.parser")
    listings = {}
    cards = root.select("section.shared.product")
    for card in cards:
        brand = card.select_one('.brand img[alt="Laser" i]')
        if not brand:
            continue
        for anchor in card.select('a[href]'):
            product = _catalogue_url(anchor["href"], base)
            match = _PRODUCT.fullmatch(product.rsplit("/", 1)[-1]) if product else None
            if not match:
                continue
            part = match[1]
            title = product.rsplit("/", 1)[-1].split("-", 1)[1].replace("-", " ")
            listings[part] = {"part": part, "title": title, "source": product}
            break
    categories = set()
    for anchor in root.select('a[href^="/products/"], a[href^="/laser/products/"]'):
        url = _catalogue_url(anchor["href"], base)
        if url and not _PRODUCT.fullmatch(url.rsplit("/", 1)[-1]):
            categories.add(url)
    return listings, categories


def terms(title):
    return tuple(dict.fromkeys(_ALIASES.get(word, word) for word in _WORDS.findall(title.casefold())
                                if word not in _STOP))


@lru_cache(maxsize=1)
def load_public_index():
    try:
        rows = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ()
    return tuple(row for row in rows if isinstance(row, dict)
                 and all(isinstance(row.get(key), str) for key in ("part", "title", "source")))


@lru_cache(maxsize=2)
def _ranked_index(entries):
    indexed = []
    for part, title, source in entries:
        words = terms(title)
        indexed.append((part, title, source, set(words), set(zip(words, words[1:]))))
    return indexed


def index_candidates(row, entries, known=()):
    """Link catalogue candidates where product-level wording overlaps strongly."""
    title = row["title"]
    if re.search(r"\bwithout tools\b", title, re.I):
        return []
    fragments = [part.strip() for part in _SPLIT.split(title.casefold())]
    if len(fragments) > 1 and not all(len(terms(part)) >= 2 for part in fragments):
        fragments = [title.casefold()]
    candidates = []
    seen = set(known)
    indexed = _ranked_index(tuple((entry["part"], entry["title"], entry["source"]) for entry in entries))
    for fragment in fragments[:4]:
        words = terms(fragment)
        requested = set(words)
        query_pairs = set(zip(words, words[1:]))
        if len(requested - _GENERIC) < 2:
            continue
        ranked = []
        for part, label, source, indexed_terms, pairs in indexed:
            if part in seen:
                continue
            shared = (requested & indexed_terms) - _GENERIC
            if len(shared) < 2 or len(shared) * 3 < len(requested - _GENERIC) * 2:
                continue
            # Two terms must be adjacent in both product names. This filters
            # unrelated applications that happen to share loose vocabulary.
            if not any(all(word in shared for word in pair) for pair in pairs & query_pairs):
                continue
            ranked.append((len(shared), -len(indexed_terms - requested), part, label, source, sorted(shared)))
        for _, _, part, label, source, shared in sorted(ranked, reverse=True)[:1 if len(fragments) > 1 else 2]:
            if part in seen:
                continue
            seen.add(part)
            candidates.append({"part": part, "title": label, "source": source, "shared_terms": shared,
                               "component": fragment if len(fragments) > 1 else None})
    return candidates


def bundle_parts(title, candidates):
    """Require distinct indexed parts for every explicitly listed component."""
    if not re.search(r"\b(?:kit|bundle|set)\b", title, re.I) or not re.search(
            r"\s+(?:with|including|plus)\s+|\s+\+\s+", title, re.I):
        return []
    fragments = [part.strip() for part in _SPLIT.split(title.casefold())]
    if not 2 <= len(fragments) <= 4:
        return []
    by_component = {candidate.get("component"): candidate for candidate in candidates}
    parts = [by_component.get(fragment) for fragment in fragments]
    if any(part is None for part in parts) or len({part["part"] for part in parts}) != len(parts):
        return []
    return parts
