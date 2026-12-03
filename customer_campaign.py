"""Short-lived customer offer snapshots. Studio itself remains owner-only."""
import json
import re
import secrets
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from disk_campaign_store import _atomic_file

OFFER_TTL = 24 * 60 * 60
OFFER_LIMIT = 40
OFFER_FOLDER = Path(tempfile.gettempdir()) / "laser-customer-offers"
_LOCK = threading.Lock()
_TOKEN = re.compile(r"[A-Za-z0-9_-]{32}")


def demo_video(raw):
    if not raw:
        return None
    parts = urlsplit(raw)
    if parts.scheme == "https" and parts.netloc in {"youtube.com", "www.youtube.com"}:
        if parts.path == "/watch":
            video = parse_qs(parts.query).get("v", [""])[0]
        else:
            video = parts.path.removeprefix("/shorts/") if parts.path.startswith("/shorts/") else ""
    elif parts.scheme == "https" and parts.netloc == "youtu.be":
        video = parts.path.removeprefix("/")
    else:
        video = ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
        raise ValueError("Enter a reviewed HTTPS YouTube video link.")
    return "https://www.youtube.com/watch?v=" + video


def publish_offer(offer, render):
    """Create a bounded, immutable snapshot after the downloadable PDF exists."""
    token = secrets.token_urlsafe(24)
    data = render(token)
    with _LOCK:
        OFFER_FOLDER.mkdir(mode=0o700, exist_ok=True)
        now = time.time()
        active = 0
        for path in OFFER_FOLDER.glob("*.json"):
            try:
                if now - path.stat().st_mtime >= OFFER_TTL:
                    path.unlink(missing_ok=True)
                else:
                    active += 1
            except FileNotFoundError:
                continue
        if active >= OFFER_LIMIT:
            raise ValueError("The shared offer limit has been reached. Try again after older offers expire.")
        record = {**offer, "expires": now + OFFER_TTL}
        _atomic_file(OFFER_FOLDER / f"{token}.json", json.dumps(record).encode())
    return token, data


def read_offer(token):
    if not _TOKEN.fullmatch(token):
        return None
    try:
        data = json.loads((OFFER_FOLDER / f"{token}.json").read_bytes())
        return data if data["expires"] > time.time() else None
    except (OSError, ValueError, KeyError):
        return None
