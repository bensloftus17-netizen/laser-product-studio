"""Find recurring workshop tool requests in public discussion indexes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup
import re
import requests


TOPICS = (
    ("hub-clearance", "Wheel bearings", "Puller clearance behind the hub",
     "A lower-profile hub puller or jaws that can seat in the available space.",
     "hub puller", r"\b(?:hub|wheel bearing)\b",
     r"\b(?:no (?:room|clearance)|not enough (?:room|space|clearance)|clearance|too (?:thick|bulky)|won.t (?:fit|seat)|can.t (?:fit|seat))\b",
     r"\b(?:puller|jaws?)\b"),
    ("injector-removal", "Fuel system", "Seized injectors",
     "A purpose-made puller or adaptor for removing a seized injector.",
     "stuck injector", r"\binjectors?\b",
     r"\b(?:seized|stuck|jammed|won.t (?:come|pull) out|can.t (?:remove|get))\b",
     r"\b(?:puller|remov\w*|extract\w*|slide hammer|pull\w* out)\b"),
    ("caliper-access", "Brakes", "Limited access to caliper bolts",
     "A socket or wrench that reaches caliper bolts where access is restricted.",
     "caliper bolt", r"\bcaliper\b",
     r"\b(?:no (?:room|clearance)|not enough (?:room|space|clearance)|clearance|won.t fit|can.t (?:reach|fit)|limited access)\b",
     r"\b(?:bolts?|sockets?|wrench|spanner|ratchet)\b"),
)
SOURCES = {
    "Motor Vehicle Maintenance & Repair": (
        "https://mechanics.stackexchange.com", "https://api.stackexchange.com/2.3/search/advanced"),
    "Car Talk Community": (
        "https://community.cartalk.com", "https://community.cartalk.com/search.json"),
    "Reddit workshop communities": (
        "https://www.reddit.com/r/MechanicAdvice+AskMechanics+DieselTechs/",
        "https://www.reddit.com/r/MechanicAdvice+AskMechanics+DieselTechs/search.rss"),
}
REDDIT_COMMUNITIES = {"mechanicadvice", "askmechanics", "dieseltechs"}
# A difficult job alone is insufficient. Look for an explicit request for
# tooling and a stated shortfall, or an explicit wish for someone to make it.
_TOOL_REQUEST = re.compile(
    r"\b(?:is there|does anyone (?:make|sell|know of|have)|has anyone (?:made|found)|"
    r"looking for|(?:i|we) need|(?:what|which) (?:tool|puller|socket|wrench|adaptor|adapter))\b",
    re.I,
)
_UNMET = re.compile(
    r"\b(?:can(?:not|['’]t) (?:find|locate)|couldn['’]t find|no (?:such |suitable )?(?:tool|puller|socket|wrench|adaptor|adapter)|"
    r"doesn['’]t exist|nobody makes|not made|nothing (?:fits|works)|"
    r"(?:my|our|existing|standard|this|that|the) (?:\w+ ){0,3}(?:tool|puller|jaws?|socket|wrench|adaptor|adapter)"
    r" (?:doesn['’]t|won['’]t|don['’]t|can['’]t) (?:fit|reach|seat|work))\b",
    re.I,
)
_WISH = re.compile(
    r"\b(?:i wish (?:someone|somebody|they) (?:would make|made)|"
    r"(?:someone|somebody|they) should make|why (?:does no one|doesn['’]t anyone) make)\b",
    re.I,
)
_RESOLVED = re.compile(r"\b(?:found|bought|ordered) (?:the|a) (?:right |correct )?(?:tool|puller|socket|wrench|adaptor|adapter) that (?:works|fits)\b", re.I)
HTTP_HEADERS = {"User-Agent": "LaserProductStudio DemandWatch/1.0"}
CACHE_TTL = 1800
_LOCK = Lock()
_CACHE = None


def _text(value):
    return " ".join(BeautifulSoup(unescape(str(value or "")), "html.parser").get_text(" ", strip=True).split())


def _download(session, url, params):
    with session.get(url, params=params, headers=HTTP_HEADERS, stream=True,
                     timeout=(3, 5), allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError("Public source unavailable")
        data = bytearray()
        deadline = monotonic() + 8
        for chunk in response.iter_content(32768):
            data.extend(chunk)
            if len(data) > 750_000 or monotonic() > deadline:
                raise ValueError("Public response exceeded scan limit")
        return bytes(data)


def _stackoverflow(data):
    import json
    report = json.loads(data)
    if not isinstance(report.get("items"), list):
        raise ValueError("Invalid Stack Exchange response")
    for item in report["items"]:
        yield item.get("title"), item.get("body"), item.get("link"), None


def _cartalk(data):
    import json
    report = json.loads(data)
    if not isinstance(report.get("topics"), list):
        raise ValueError("Invalid Car Talk response")
    posts = {post.get("topic_id"): post.get("blurb") for post in report.get("posts", [])}
    for topic in report["topics"]:
        slug, topic_id = topic.get("slug", ""), str(topic.get("id", ""))
        if re.fullmatch(r"[a-z0-9-]+", slug) and topic_id.isdigit():
            yield topic.get("title"), posts.get(topic.get("id")), (
                f"https://community.cartalk.com/t/{slug}/{topic_id}"), None


def _reddit(data):
    ns = "{http://www.w3.org/2005/Atom}"
    root = ElementTree.fromstring(data)
    if root.tag != ns + "feed" or root.findtext(ns + "title", "").strip().casefold() == "not found":
        raise ValueError("Invalid Reddit feed")
    for entry in root.findall(ns + "entry"):
        link = entry.find(ns + "link")
        if link is not None:
            yield entry.findtext(ns + "title"), entry.findtext(ns + "content"), link.get("href"), None


def _evidence_url(source, url):
    try:
        parsed = urlsplit(url or "")
        if parsed.scheme != "https" or parsed.netloc.lower() not in {
                "mechanics.stackexchange.com", "community.cartalk.com", "www.reddit.com"}:
            return None
        if source == "Motor Vehicle Maintenance & Repair":
            match = re.match(r"^/questions/(\d+)(?:/|$)", parsed.path)
            return f"https://mechanics.stackexchange.com/questions/{match[1]}" if match and parsed.hostname == "mechanics.stackexchange.com" else None
        if source == "Car Talk Community":
            return parsed._replace(query="", fragment="").geturl() if (
                parsed.hostname == "community.cartalk.com" and re.fullmatch(r"/t/[a-z0-9-]+/\d+/?", parsed.path)) else None
        match = re.match(r"^/r/([a-zA-Z0-9_]+)/comments/([a-z0-9]+)(?:/|$)", parsed.path)
        if parsed.hostname == "www.reddit.com" and match and match[1].lower() in REDDIT_COMMUNITIES:
            return f"https://www.reddit.com/r/{match[1]}/comments/{match[2]}/"
    except (TypeError, ValueError):
        pass
    return None


def _search(source, endpoint, query, session):
    if source == "Motor Vehicle Maintenance & Repair":
        params = {"site": "mechanics", "q": query, "sort": "relevance", "pagesize": 12, "filter": "withbody"}
        parser = _stackoverflow
    elif source == "Car Talk Community":
        params, parser = {"q": query}, _cartalk
    else:
        params, parser = {"q": query, "restrict_sr": "on", "sort": "relevance", "limit": 12}, _reddit
    return list(parser(_download(session, endpoint, params)))[:12]


def _unmet_tool_request(text, subject, complaint, tool):
    if _RESOLVED.search(text):
        return None
    segments = re.split(r"(?<=[.!?])\s+", text)
    for index in range(len(segments)):
        window = " ".join(segments[index:index + 3])
        if len(window) > 650 or not all(re.search(pattern, window, re.I)
                                       for pattern in (subject, complaint, tool)):
            continue
        matching_sentences = segments[index:index + 3]
        request = next((line for line in matching_sentences
                        if _WISH.search(line) or _TOOL_REQUEST.search(line)), "")
        shortfall = next((line for line in matching_sentences if _UNMET.search(line)), "")
        if request and (_WISH.search(window) or shortfall):
            def quote(line):
                words = line.split()
                return " ".join(words[:20]) + ("…" if len(words) > 20 else "")

            return {"request_excerpt": quote(request),
                    "shortfall_excerpt": quote(shortfall) if shortfall != request else ""}
    return None


def scan_demand(session=requests):
    """Attempt every configured community and publish only source-linked evidence."""
    def scan_source(entry):
        source, (home, endpoint) = entry
        matches = []
        checked = 0
        for key, _, _, _, query, subject, complaint, tool in TOPICS:
            try:
                posts = _search(source, endpoint, query, session)
            except (requests.RequestException, ValueError, ElementTree.ParseError):
                continue
            checked += 1
            for title, body, href, _ in posts:
                url = _evidence_url(source, href)
                title = _text(title)
                if not title or not url:
                    continue
                searchable = f"{title}. {_text(body)[:4000]}"
                match = _unmet_tool_request(searchable, subject, complaint, tool)
                if match:
                    matches.append((key, {"title": title[:140], "url": url, "source": source, **match}))
        return matches, {"name": source, "url": home, "queries_checked": checked, "queries_total": len(TOPICS)}

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(scan_source, SOURCES.items()))
    topics = {key: {} for key, *_ in TOPICS}
    for matches, _ in results:
        for key, post in matches:
            topics[key][post["url"]] = post
    items = []
    for key, category, title, request, *_ in TOPICS:
        evidence = list(topics[key].values())
        if evidence:
            items.append({
                "id": key, "category": category, "title": title, "request": request,
                "strength": "Recurring reports" if len(evidence) >= 2 else "Single report",
                "evidence": evidence,
            })
    items.sort(key=lambda item: -len(item["evidence"]))
    return {"results": items, "sources": [coverage for _, coverage in results],
            "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def demand_feed(*, refresh=False):
    global _CACHE
    if _CACHE and (not refresh and monotonic() < _CACHE[0]):
        return _CACHE[1]
    if not _LOCK.acquire(blocking=False):
        return _CACHE[1] if _CACHE else None
    try:
        # Coalesce repeated requests on the same worker, including refresh clicks.
        now = monotonic()
        if _CACHE and (now < _CACHE[0] - CACHE_TTL + 60 or not refresh and now < _CACHE[0]):
            return _CACHE[1]
        report = scan_demand()
        if _CACHE and not any(source["queries_checked"] for source in report["sources"]):
            report = {**report, "results": _CACHE[1]["results"], "saved": True}
        _CACHE = (monotonic() + CACHE_TTL, report)
        return report
    finally:
        _LOCK.release()
