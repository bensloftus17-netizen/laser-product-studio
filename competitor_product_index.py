"""Local, read-only product discovery. Listings remain unverified."""
from contextlib import closing
from functools import lru_cache
import gzip
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from threading import Lock

INDEX_FILE = Path(__file__).with_name("data") / "competitor_product_index.sqlite.gz"
_INDEX_LOCK = Lock()
MAX_DB_BYTES = 20_000_000
HOSTS = ("www.sealey.co.uk", "www.drapertools.com", "www.toolden.co.uk")


@lru_cache(maxsize=1)
def _open_index_file():
    directory = TemporaryDirectory(prefix="laser-competitor-index-")
    path = Path(directory.name) / "products.sqlite"
    try:
        with gzip.open(INDEX_FILE, "rb") as source, path.open("wb") as output:
            remaining = MAX_DB_BYTES
            while chunk := source.read(65536):
                remaining -= len(chunk)
                if remaining < 0:
                    raise ValueError("Competitor product index exceeds its size limit")
                output.write(chunk)
    except (OSError, EOFError, ValueError):
        directory.cleanup()
        return None
    return directory, path


def find_index_candidates(category, synonyms, spec, matches, *, limit_per_host=2):
    """Shortlist product URLs by vocabulary, then apply the tool-family rule."""
    terms = list(dict.fromkeys(re.findall(r"[a-z]{3,}", " ".join((category, *synonyms)).casefold())))
    terms = [term for term in terms if term not in {"tool", "tools", "workshop", "set", "kit"}][:10]
    if not terms:
        return []
    with _INDEX_LOCK:
        opened = _open_index_file()
    if not opened:
        return []
    _, path = opened
    weights = [f"%{term}%" for term in terms]
    clauses = " + ".join("(title LIKE ?)" for _ in terms)
    category_phrase = " ".join(re.findall(r"[a-z]{2,}", category.casefold()))
    spec_number = next(iter(re.findall(r"\d+", spec or "")), "")
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            results = []
            for host in HOSTS:
                candidates = db.execute(
                    f"""SELECT path, title, ({clauses}) AS overlap
                        FROM products WHERE host = ? AND overlap > 0
                        ORDER BY (title LIKE ?) DESC, overlap DESC,
                                 (title LIKE ?) DESC, length(title), path LIMIT 100""",
                    (*weights, host, f"%{category_phrase}%", f"% {spec_number} %" if spec_number else ""),
                )
                selected = []
                for path_part, title, _ in candidates:
                    if matches(title):
                        selected.append({"url": f"https://{host}{path_part}", "title": title})
                        if len(selected) >= limit_per_host:
                            break
                results.append(selected)
    except sqlite3.Error:
        return []
    # Interleave sources to avoid one brand using the entire verification budget.
    return [hits[i] for i in range(limit_per_host) for hits in results if i < len(hits)]
