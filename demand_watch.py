"""Find recurring workshop tool requests in public discussion indexes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from html import unescape
import json
import os
from pathlib import Path
from threading import Lock
from time import monotonic
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup
import re
import requests
import demand_social as social


DISCOVERY_QUERIES = (
    '"wish there was" tool',
    '"wish someone made" tool',
    '"can\'t find" tool',
    '"does anyone make" tool',
)
SOURCES = {
    "Motor Vehicle Maintenance & Repair": (
        "https://mechanics.stackexchange.com", "https://api.stackexchange.com/2.3/search/advanced"),
    "Car Talk Community": (
        "https://community.cartalk.com", "https://community.cartalk.com/search.json"),
    **{
        f"Reddit · r/{community}": (f"https://www.reddit.com/r/{community}/",
                                    f"https://www.reddit.com/r/{community}/search.rss")
        for community in ("MechanicAdvice", "AskMechanics", "DieselTechs", "Tools", "BmwTech")
    },
}
# A difficult job alone is insufficient. Look for an explicit request for
# tooling and a stated shortfall, or an explicit wish for someone to make it.
_TOOL_REQUEST = re.compile(
    r"\b(?:is there|does anyone (?:make|sell|know of|have)|has anyone (?:made|found)|"
    r"can(?:not|['’]t) find|looking for|(?:i|we) need|(?:what|which) (?:tool|puller|socket|wrench|adaptor|adapter))\b",
    re.I,
)
_UNMET = re.compile(
    r"\b(?:can(?:not|['’]t) (?:find|locate)|couldn['’]t find|no (?:such |suitable )?(?:tool|puller|socket|wrench|adaptor|adapter)|"
    r"doesn['’]t exist|nobody makes|not made|nothing (?:fits|works)|"
    r"(?:puller|socket|wrench|spanner|tool|extractor) (?:is |was )?too (?:wide|thick|long|big|bulky|short)|"
    r"(?:can(?:not|['’]t)|could(?:not|n['’]t)) (?:get|fit|use) (?:a |an |my |the )?(?:conventional |traditional |standard )?"
    r"(?:metal band|band(?: wrench)?|strap(?: wrench)?|socket|wrench|tool)|"
    r"\b(?:headers?|frame|bracket|lines?) (?:get|gets|is|are) in the way\b|"
    r"(?:my|our|existing|standard|this|that|the) (?:\w+ ){0,3}(?:tool|puller|jaws?|socket|wrench|adaptor|adapter)"
    r" (?:doesn['’]t|won['’]t|don['’]t|can['’]t) (?:fit|reach|seat|work))\b",
    re.I,
)
_WISH = re.compile(
    r"\b(?:i wish (?:there (?:was|were)|someone (?:made|would make)|somebody (?:made|would make)|they (?:made|would make))|"
    r"(?:someone|somebody|they) should make|why (?:does no one|doesn['’]t anyone) make)\b",
    re.I,
)
_RESOLVED = re.compile(r"\b(?:found|bought|ordered) (?:the|a) (?:right |correct )?(?:tool|puller|socket|wrench|adaptor|adapter) that (?:works|fits)\b", re.I)
class SourceRateLimited(ValueError):
    """The public source asked the scanner to slow down."""


HTTP_HEADERS = {"User-Agent": "LaserProductStudio DemandWatch/1.0"}
CACHE_TTL = 1800
EVIDENCE_FILE = Path(__file__).with_name('data') / 'demand_watch_evidence.json'
EVIDENCE_LIMIT = 400
REVIEWED_EVIDENCE = EVIDENCE_FILE.with_name("demand_watch_reviewed.json")
RSS_FORUMS = {
    "CorvetteForum": ("https://www.corvetteforum.com/forums/c5-general/",
                      "https://www.corvetteforum.com/forums/external.php?type=RSS2&forumids=103"),
    "IH8MUD": ("https://forum.ih8mud.com/", "https://forum.ih8mud.com/forums/-/index.rss"),
}
THREAD_FORUMS = {
    "forums.bmwmoa.org": ("BMW MOA", r"/threads/[a-z0-9-]+\.\d+/?"),
    "www.ukgser.com": ("UKGSer", r"/community/threads/[a-z0-9-]+\.\d+/?"),
    "www.pistonheads.com": ("PistonHeads", r"/gassing/topic\.asp"),
    "www.corvetteforum.com": ("CorvetteForum", r"/forums/[a-z0-9-]+/\d+-[a-z0-9-]+\.html"),
    "forum.ih8mud.com": ("IH8MUD", r"/threads/[a-z0-9-]+\.\d+/?"),
    "forums.yesterdaystractors.com": ("Yesterday's Tractors", r"/threads/[a-z0-9-]+\.\d+/?"),
    "www.garagejournal.com": ("The Garage Journal", r"/forum/threads/[a-z0-9-]+\.\d+/?"),
    "bobistheoilguy.com": ("Bob Is The Oil Guy", r"/forums/threads/[a-z0-9-]+\.\d+/?"),
    "www.lrukforums.com": ("Land Rover UK Forums", r"/threads/[a-z0-9-]+\.\d+/?"),
    "www.t6forum.com": ("VW T6 Forum", r"/threads/[a-z0-9-]+\.\d+/?"),
}
INDEX_SEARCH = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
_LOCK = Lock()
_CACHE = None


def _text(value):
    return " ".join(BeautifulSoup(unescape(str(value or "")), "html.parser").get_text(" ", strip=True).split())


def _download(session, url, params, *, headers=None):
    with session.get(url, params=params, headers={**HTTP_HEADERS, **(headers or {})}, stream=True,
                     timeout=(3, 5), allow_redirects=False) as response:
        if response.status_code == 429:
            raise SourceRateLimited("Public source rate limited")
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
    report = json.loads(data)
    if not isinstance(report.get("items"), list):
        raise ValueError("Invalid Stack Exchange response")
    for item in report["items"]:
        yield item.get("title"), item.get("body"), item.get("link"), (item.get("owner") or {}).get("user_id")


def _cartalk(data):
    report = json.loads(data)
    if not isinstance(report.get("topics"), list):
        raise ValueError("Invalid Car Talk response")
    topics = {topic.get("id"): topic for topic in report["topics"]}
    for post in report.get("posts", []):
        topic = topics.get(post.get("topic_id"))
        if not topic:
            continue
        slug, topic_id = topic.get("slug", ""), str(topic.get("id", ""))
        if re.fullmatch(r"[a-z0-9-]+", slug) and topic_id.isdigit():
            yield topic.get("title"), post.get("blurb"), (
                f"https://community.cartalk.com/t/{slug}/{topic_id}"), post.get("username")


def _reddit(data):
    ns = "{http://www.w3.org/2005/Atom}"
    root = ElementTree.fromstring(data)
    if root.tag != ns + "feed" or root.findtext(ns + "title", "").strip().casefold() == "not found":
        raise ValueError("Invalid Reddit feed")
    for entry in root.findall(ns + "entry"):
        link = entry.find(ns + "link")
        if link is not None:
            author = entry.findtext(f"{ns}author/{ns}name")
            yield entry.findtext(ns + "title"), entry.findtext(ns + "content"), link.get("href"), author


def _evidence_url(source, url):
    try:
        parsed = urlsplit(url or "")
        if parsed.scheme != "https":
            return None
        if source in social.SOCIAL:
            return social.canonical(source, url)
        forum = THREAD_FORUMS.get(parsed.netloc.lower())
        if forum and source == forum[0] and re.fullmatch(forum[1], parsed.path, re.I):
            path = parsed.path.rstrip("/")
            if source == "PistonHeads":
                thread = parse_qs(parsed.query).get("t", [""])[0]
                return f"https://www.pistonheads.com/gassing/topic.asp?t={thread}" if re.fullmatch(r"\d+", thread) else None
            if not path.endswith(".html"):
                path += "/"
            return parsed._replace(path=path, query="", fragment="").geturl()
        if parsed.netloc.lower() not in {"mechanics.stackexchange.com", "community.cartalk.com", "www.reddit.com"}:
            return None
        if source == "Motor Vehicle Maintenance & Repair":
            match = re.match(r"^/questions/(\d+)(?:/|$)", parsed.path)
            return f"https://mechanics.stackexchange.com/questions/{match[1]}" if match and parsed.hostname == "mechanics.stackexchange.com" else None
        if source == "Car Talk Community":
            return parsed._replace(query="", fragment="").geturl() if (
                parsed.hostname == "community.cartalk.com" and re.fullmatch(r"/t/[a-z0-9-]+/\d+/?", parsed.path)) else None
        match = re.match(r"^/r/([a-zA-Z0-9_]+)/comments/([a-z0-9]+)(?:/|$)", parsed.path)
        if parsed.hostname == "www.reddit.com" and match and source.casefold() == f"Reddit · r/{match[1]}".casefold():
            return f"https://www.reddit.com/r/{source.split('/')[1]}/comments/{match[2]}/"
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


_TOOL = re.compile(r"\b(?:tools?|pullers?|extractors?|adapt[oe]rs?|sockets?|wrench(?:es)?|spanners?|"
                   r"pliers|drivers?|gauges?|testers?|clamps?|jaws?|fixtures?|jigs?|kits?)\b", re.I)
_OPERATIONS = {
    "removal": r"\b(?:remov\w*|extract\w*|pullers?|pull\w* out|undo\w*)\b",
    "installation": r"\b(?:install\w*|fitt?ing|press\w* in)\b",
    "holding": r"\b(?:hold\w*|secur\w*|align\w*|lock\w*)\b",
    "testing": r"\b(?:test\w*|measur\w*|diagnos\w*|gauges?)\b",
}
_FEATURES = {
    "restricted access": r"\b(?:too wide|too thick|too long|too big|doesn['’]t fit|low[- ]profile|slim\w*|thinn?er|tight (?:space|access)|clearance|"
                         r"won['’]t (?:fit|reach|seat)|too bulky|no room|limited access|get in the way|not much room)\b",
    "extra reach": r"\b(?:extra[- ]long|longer reach|deep[- ]reach|extended reach)\b",
    "grip": r"\b(?:rounded|stripped|slip\w*|damaged threads?)\b",
}
_PARTS = {
    "wheel bearings": r"\b(?:wheel bearings?|wheel hubs?|hub bearings?|hubs?)\b",
    "injectors": r"\binjectors?\b",
    "brake calipers": r"\b(?:brake )?calipers?\b",
    "spark plugs": r"\bspark plugs?\b",
    "glow plugs": r"\bglow plugs?\b",
    "oil filters": r"\boil filters?\b",
    "fuel lines": r"\bfuel (?:lines?|hoses?|pipes?)\b",
    "suspension bushes": r"\b(?:suspension )?bush(?:es|ings?)?\b",
    "oil seals": r"\b(?:oil|crankshaft|axle) seals?\b",
    "brake pipes": r"\bbrake (?:lines?|pipes?|hoses?)\b",
    "ball joints": r"\bball joints?\b",
    "oxygen sensors": r"\b(?:lambda|oxygen|o2) sensors?\b",
    "track rod ends": r"\b(?:tie|track) rod ends?\b",
    "driveshafts": r"\b(?:drive ?shafts?|cv joints?)\b",
    "belt tensioners": r"\bbelt tensioners?\b",
    "hose clamps": r"\bhose (?:clamps?|clips?)\b",
    "sump plugs": r"\b(?:sump|oil drain) plugs?\b",
    "trim clips": r"\b(?:trim|panel|body) clips?\b",
    "hex-drive sockets": r"\bhex(?:[- ]drive| end)?\b.{0,32}\bsockets?\b|\bsockets?\b.{0,32}\bhex(?:[- ]drive| end)?\b",
}
_STOP = set("""about after again anyone because before better can cannot change could does doesnt find
for from have instead job just know like looking made make makes need never one only someone something
suitable than that the their them there these thing this those tool tools tried using want was were what
which will wish with wont would your remove removal fit puller pullers adapter adaptor socket sockets
wrench spanner extractor kit thin thinner slim slimmer profile behind wheel limited clearance""".split())


def _matched_labels(text, patterns):
    return {label for label, pattern in patterns.items() if re.search(pattern, text, re.I)}


def _unmet_tool_request(text):
    if _RESOLVED.search(text):
        return None
    segments = re.split(r"(?<=[.!?])\s+", text)
    for index, line in enumerate(segments):
        failure = _TOOL.search(line) and _UNMET.search(line) and _matched_labels(line, _PARTS)
        if not _TOOL.search(line) or not (failure or _WISH.search(line) or _TOOL_REQUEST.search(line)):
            continue
        nearby = segments[max(0, index - 1):index + 2]
        shortfall = next((sentence for sentence in nearby if _UNMET.search(sentence)), "")
        if not (_WISH.search(line) or shortfall):
            continue
        context = " ".join(nearby)
        words = set(re.findall(r"[a-z]{3,}", context.casefold())) - _STOP
        parts = _matched_labels(context, _PARTS)
        operations = _matched_labels(context, _OPERATIONS)
        features = _matched_labels(context, _FEATURES)
        if not ((parts or len(words) >= 2) and (operations or features)):
            continue

        def quote(sentence):
            words = sentence.split()
            return " ".join(words[:20]) + ("…" if len(words) > 20 else "")

        inferred = {}
        if failure and not (_WISH.search(line) or _TOOL_REQUEST.search(line)):
            job = sorted(parts)[0]
            inferred = {"evidence_type": "Reported tool problem",
                        "request_summary": f"A tool that fits the available space around {job}." if "restricted access" in features else f"An alternative tool for {job}.",
                        "reason_summary": quote(line)}
        return {
            **inferred,
            "request_excerpt": quote(line), "shortfall_excerpt": quote(shortfall) if shortfall != line else "",
            "words": words, "parts": parts, "operations": operations, "features": features,
            "fingerprint": sha256(" ".join(re.findall(r"[a-z0-9]+", line.casefold())).encode()).hexdigest(),
        }
    return None


def _same_request(left, right):
    for field in ("parts", "operations", "features"):
        if left[field] and right[field] and not left[field] & right[field]:
            return False
    if left["parts"] & right["parts"]:
        return bool(left["features"] & right["features"] or left["operations"] & right["operations"])
    shared = left["words"] & right["words"]
    return len(shared) >= 2 and len(shared) * 2 >= min(len(left["words"]), len(right["words"]))


def _recurring_requests(posts):
    groups = []
    known_urls, known_posts, threads = set(), set(), set()
    for post in posts:
        thread = post.get("discussion") or post["url"]
        if thread in threads or post["url"] in known_urls or post["fingerprint"] in known_posts:
            continue
        threads.add(thread)
        known_urls.add(post["url"])
        known_posts.add(post["fingerprint"])
        group = next((group for group in groups if all(_same_request(post, member) for member in group)), None)
        if group is None:
            groups.append([post])
        else:
            group.append(post)

    results = []
    for group in groups:
        evidence, authors = [], set()
        for post in group:
            author = post["author"]
            if author in authors:
                continue
            authors.add(author)
            evidence.append({key: post[key] for key in (
                "title", "url", "source", "request_excerpt", "shortfall_excerpt")}
                            | {key: post[key] for key in ("reported_on", "posted_on", "evidence_type") if post.get(key)})
        if len(evidence) < 2:
            continue
        first = group[0]
        parts = sorted(first["parts"])
        focus = sorted(first["features"] or first["operations"])
        reviewed = next((p for p in group if p.get("summary_title")), None)
        reviewed = reviewed or next((p for p in group if p.get("request_summary")), {})
        request = reviewed.get("request_summary") or evidence[0]["request_excerpt"]
        reason = reviewed.get("reason_summary") or next(
            (p["shortfall_excerpt"] for p in evidence if p["shortfall_excerpt"]), ""
        )
        results.append({
            "id": evidence[0]["url"], "category": (parts or ["Other workshop tools"])[0].capitalize(),
            "title": reviewed.get("summary_title") or (
                " · ".join([parts[0].capitalize(), focus[0]]) if parts and focus else request
            ),
            "reason": reason,
            "request": request, "strength": f"{len(evidence)} independent reports",
            "evidence": evidence,
        })
    return sorted(results, key=lambda result: -len(result["evidence"]))


def _match_post(source, title, body, href, author):
    url = _evidence_url(source, href)
    title = _text(title)
    author = str(author or "").strip().casefold()
    if not title or not url or author in {"", "[deleted]", "/u/[deleted]"}:
        return None
    match = _unmet_tool_request(title.rstrip(".?!") + ". " + _text(body)[:4000])
    if not match:
        return None
    community = "Reddit" if source.startswith("Reddit ·") else source
    return {"title": title[:140], "url": url, "source": source,
            "author": sha256(f"{community}:{author}".encode()).hexdigest(), **match}


def _indexed_thread_urls(payload):
    urls = {}
    for candidate in payload.get("candidates", []):
        grounding = candidate.get("groundingMetadata", {})
        if not grounding.get("groundingChunks"):
            continue
        parts = candidate.get("content", {}).get("parts", [])
        raw = [chunk.get("web", {}).get("uri", "") for chunk in grounding["groundingChunks"]]
        raw.extend(url for part in parts for url in re.findall(r"https://[^\s<>()\]]+", part.get("text", "")))
        for value in raw:
            host = urlsplit(value).netloc.casefold()
            forum = THREAD_FORUMS.get(host)
            if forum:
                canonical = _evidence_url(forum[0], value.rstrip(".,;\"'"))
                if canonical:
                    urls[canonical] = (host, forum[0])
    return urls


def _scan_indexed_forums(session):
    """Use public search for discovery and require original thread evidence."""
    coverage = {"name": "Public web forum discovery", "url": "https://www.google.com/",
                "queries_checked": 0, "queries_total": 1}
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        coverage["unavailable_reason"] = "Public search is not configured in this runtime."
        return [], coverage
    domain_list = ", ".join(THREAD_FORUMS)
    prompt = (
        "Search public automotive forum threads on these hosts: " + domain_list + ". "
        "Find explicit unmet requests for a workshop tool: someone wants a tool made, "
        "cannot find a suitable tool, or asks for a tool that works where a standard one does not. "
        "Look across jobs and vehicle types. Return only direct original forum thread URLs, "
        "one per line, no more than twelve. Do not return stores, articles, or forum homepages."
    )
    try:
        response = session.post(INDEX_SEARCH, headers={"x-goog-api-key": key},
                                json={"contents": [{"parts": [{"text": prompt}]}],
                                      "tools": [{"google_search": {}}],
                                      "generationConfig": {"maxOutputTokens": 1400}},
                                timeout=(3, 12), allow_redirects=False)
        if response.status_code != 200:
            coverage["unavailable_reason"] = f"Search provider returned HTTP {response.status_code}."
            return [], coverage
        data = response.json()
        if not any(candidate.get("groundingMetadata", {}).get("webSearchQueries")
                   or candidate.get("groundingMetadata", {}).get("groundingChunks")
                   for candidate in data.get("candidates", [])):
            raise ValueError("Search metadata unavailable")
        candidates = _indexed_thread_urls(data)
    except (requests.RequestException, ValueError):
        coverage["unavailable_reason"] = "Public web search did not return a confirmed search response."
        return [], coverage
    coverage["queries_checked"] = 1
    coverage["threads_verified"] = 0
    coverage["threads_found"] = len(candidates)
    matches, unavailable = [], set()
    deadline = monotonic() + 10
    for url, (host, source) in list(candidates.items())[:12]:
        if monotonic() >= deadline:
            break
        if host in unavailable:
            continue
        try:
            root = BeautifulSoup(_download(session, url, {}), "html.parser")
        except (requests.RequestException, ValueError):
            unavailable.add(host)
            continue
        thread = root.select_one("article.message--post[data-author]")
        heading = root.select_one("h1.p-title-value")
        body = thread.select_one(".message-body .bbWrapper") if thread else None
        if not heading or not body:
            continue
        coverage["threads_verified"] += 1
        post = _match_post(source, heading.get_text(" ", strip=True),
                           body.get_text(" ", strip=True), url, thread.get("data-author"))
        if post:
            matches.append(post)
    return matches, coverage


def _scan_forum_feed(entry, session):
    name, (home, endpoint) = entry
    coverage = {"name": name, "url": home, "queries_checked": 0, "queries_total": 1}
    try:
        root = ElementTree.fromstring(_download(session, endpoint, {}))
        channel = root.find("channel")
        if channel is None:
            raise ValueError("Forum feed is not RSS")
    except (requests.RequestException, ValueError, ElementTree.ParseError):
        coverage["unavailable_reason"] = "The public forum feed could not be read."
        return [], coverage
    coverage["queries_checked"] = 1
    entries = channel.findall("item")[:30]
    coverage["threads_verified"] = len(entries)
    matches = []
    for item in entries:
        href = item.findtext("guid") if name == "CorvetteForum" else item.findtext("link")
        body = item.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or item.findtext("description")
        author = item.findtext("{http://purl.org/dc/elements/1.1/}creator")
        post = _match_post(name, item.findtext("title"), body, href, author)
        if post:
            matches.append(post)
    return matches, coverage


def scan_public_posts(session=requests):
    """Scan each configured public index and report repeated tool requests."""
    def scan_source(entry):
        source, (home, endpoint) = entry
        matches = []
        checked = 0
        for query in DISCOVERY_QUERIES:
            try:
                posts = _search(source, endpoint, query, session)
            except SourceRateLimited:
                break
            except (requests.RequestException, ValueError, ElementTree.ParseError):
                continue
            checked += 1
            for title, body, href, author in posts:
                post = _match_post(source, title, body, href, author)
                if post:
                    matches.append(post)
        return matches, {"name": source, "url": home, "queries_checked": checked,
                         "queries_total": len(DISCOVERY_QUERIES)}

    with ThreadPoolExecutor(max_workers=len(SOURCES) + len(RSS_FORUMS) + 6) as pool:
        direct = [pool.submit(social.scan, name, session, _download, _match_post, _text)
                  for name in ("Bluesky", "Mastodon", "X")]
        direct.append(pool.submit(social.monitor, session, _download, _match_post))
        direct.append(pool.submit(social.discover, session, INDEX_SEARCH))
        discovery = pool.submit(_scan_indexed_forums, session)
        feeds = [pool.submit(_scan_forum_feed, entry, session) for entry in RSS_FORUMS.items()]
        results = list(pool.map(scan_source, SOURCES.items()))
        results.extend(feed.result() for feed in feeds)
        results.append(discovery.result())
        results.extend(job.result() for job in direct)
    return [post for matches, _ in results for post in matches], [coverage for _, coverage in results]


def _read_evidence(path):
    try:
        posts = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [{**post, **{key: set(post[key]) for key in ("parts", "features", "operations", "words")}}
            for post in posts if _evidence_url(post["source"], post["url"])]


def saved_evidence():
    return _read_evidence(EVIDENCE_FILE)


def merge_evidence(saved, current):
    """Retain unique threads across scans with a bounded history."""
    posts = {post["url"]: post for post in saved}
    for post in current:
        posts.setdefault(post["url"], post)
    return list(posts.values())[-EVIDENCE_LIMIT:]


def scan_demand(session=requests):
    posts, coverage = scan_public_posts(session)
    history = merge_evidence(merge_evidence(_read_evidence(REVIEWED_EVIDENCE), saved_evidence()), posts)
    return {"results": _recurring_requests(history),
            "sources": coverage,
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
