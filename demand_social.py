"""Read public posts only. Search links alone are never demand evidence."""
from time import monotonic
import json
import os
import re
from urllib.parse import urlsplit

import requests

# Only canonical post paths may appear in saved evidence or discovery links.
SOCIAL = {
    "Bluesky": ("bsky.app", r"/profile/[A-Za-z0-9.:-]+/post/[A-Za-z0-9_-]+"),
    "Mastodon": ("mastodon.social", r"/@[A-Za-z0-9_.-]+/\d+"),
    "X": ("x.com", r"/(?:i|[a-zA-Z0-9_]+)/status/\d+"),
    "Facebook Groups": ("www.facebook.com", r"/groups/[\w.-]+/(?:posts|permalink)/\d+"),
    "Instagram": ("www.instagram.com", r"/(?:p|reel)/[\w-]+"),
    "TikTok": ("www.tiktok.com", r"/@[\w.-]+/video/\d+"),
    "Threads": ("www.threads.com", r"/@[\w.-]+/post/[\w-]+"),
}
ALIASES = {"twitter.com": "x.com", "www.twitter.com": "x.com", "www.x.com": "x.com",
           "facebook.com": "www.facebook.com", "instagram.com": "www.instagram.com",
           "www.threads.net": "www.threads.com"}


def canonical(source, url):
    host, pattern = SOCIAL[source]
    parts = urlsplit(url)
    path = parts.path.rstrip("/")
    if (parts.scheme != "https" or ALIASES.get(parts.netloc.lower(), parts.netloc.lower()) != host
            or not re.fullmatch(pattern, path)):
        return None
    if source == "X":
        path = "/i/status/" + path.split("/")[-1]
    if source == "Facebook Groups":
        path = path.replace("/permalink/", "/posts/")
    return "https://" + host + path


def status(source, total):
    return {"name": source, "url": "https://" + SOCIAL[source][0] + "/",
            "queries_checked": 0, "queries_total": total, "posts_read": 0}


def searches(source):
    if source == "Bluesky":
        for query in ('injector puller', 'spark plug socket',
                      '"does anyone make" puller', 'oil filter wrench'):
            yield "https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts", {
                "q": query, "limit": 40, "sort": "latest"}
    elif source == "Mastodon":
        for tag in ("mechanic", "autorepair", "mechanics", "automotivetools"):
            yield "https://mastodon.social/api/v1/timelines/tag/" + tag, {"limit": 40}
    elif source == "X":
        yield "https://api.x.com/2/tweets/search/recent", {
            "query": '("wish there was" OR "wish someone made" OR "does anyone make" OR "can\'t find") '
                     '(socket OR puller OR wrench OR extractor OR spanner) lang:en -is:retweet -is:quote',
            "tweet.fields": "author_id,created_at,conversation_id", "max_results": 50}


def read_post(source, item):
    if source == "Bluesky":
        did = item["author"]["did"]
        uri = item["uri"]
        if not uri.startswith("at://" + did + "/app.bsky.feed.post/"):
            return
        record = item["record"]
        if "record" in record.get("embed", {}):
            return
        url = "https://bsky.app/profile/" + did + "/post/" + uri.split("/")[-1]
        return url, did, record["text"], record["createdAt"], record.get("reply", {}).get("root", {}).get("uri", uri)
    if source == "Mastodon":
        if item["visibility"] != "public" or item.get("reblog") or item["account"].get("bot"):
            return
        return item["url"], item["account"]["acct"], item["content"], item["created_at"], item["url"]
    return ("https://x.com/i/status/" + item["id"], item["author_id"], item["text"],
            item["created_at"], item.get("conversation_id", item["id"]))


def scan(source, session, download, match, clean):
    queries = list(searches(source))
    info = status(source, len(queries))
    headers = {}
    if source == "X":
        token = os.getenv("X_BEARER_TOKEN", "").strip()
        if not token:
            info["unavailable_reason"] = "Direct search needs X API access."
            return [], info
        headers["Authorization"] = "Bearer " + token
    seen = set()
    posts = []
    for endpoint, params in queries:
        try:
            data = json.loads(download(session, endpoint, params, **({"headers": headers} if headers else {})))
            if source == "Bluesky":
                data = data["posts"]
            elif source == "X":
                data = [] if data.get("meta", {}).get("result_count") == 0 else data["data"]
            if not isinstance(data, list):
                raise ValueError()
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
            info["unavailable_reason"] = "Public search stopped early. Check access or rate limits."
            break
        info["queries_checked"] += 1
        for item in data[:50]:
            try:
                row = read_post(source, item)
                if not row:
                    continue
                url, author, body, date, thread = row
                if not all(isinstance(v, str) and v.strip() for v in row) or not canonical(source, url):
                    continue
                if url in seen:
                    continue
                seen.add(url)
                info["posts_read"] += 1
                body = clean(body)[:4000]
                body = re.sub(r"https?://\S+|(?<!\w)@[\w.-]+", "", body).strip()
                post = match(source, source + " post", body, url, author)
                if post and post["parts"]:
                    post.update(posted_on=date[:10], discussion=source + ":" + thread)
                    posts.append(post)
            except (KeyError, TypeError, ValueError, AttributeError, IndexError):
                continue
    return posts, info


def indexed_links(data, session):
    """Use only Google search citations. Never fetch model-proposed URLs."""
    deadline = monotonic() + 5
    links = {}
    for candidate in data.get("candidates", []):
        chunks = candidate.get("groundingMetadata", {}).get("groundingChunks", [])
        for chunk in chunks[:20]:
            if monotonic() > deadline:
                break
            url = chunk.get("web", {}).get("uri", "")
            try:
                if re.fullmatch(r"https://vertexaisearch\.cloud\.google\.com/grounding-api-redirect/[\w=-]+", url):
                    with session.get(url, allow_redirects=False, stream=True, timeout=(1, 1)) as response:
                        url = response.headers.get("Location", "") if response.is_redirect else ""
                for source in SOCIAL:
                    link = canonical(source, url)
                    if link:
                        links[link] = source
                        break
            except (ValueError, TypeError, requests.RequestException):
                continue
    return [{"url": url, "source": source} for url, source in links.items()]


def discover(session, endpoint):
    """Look for public social links, keeping search output out of the evidence pool."""
    info = {"name": "Public social links · Facebook Groups, Instagram, X, Bluesky, TikTok and Threads",
            "url": "https://www.google.com/", "queries_checked": 0, "queries_total": 1, "links": []}
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        info["unavailable_reason"] = "Public web search is not configured."
        return [], info
    prompt = (
        "Search Google for recent public posts in Facebook groups, Instagram captions, X, Bluesky, TikTok "
        "and Threads. Find mechanics asking for a tool that does not exist or saying a socket, "
        "puller or other tool cannot fit or reach a particular vehicle part. Search across platforms. "
        "Cite direct post links only, up to 10. Skip shops, ads and private content."
    )
    try:
        response = session.post(endpoint, headers={"x-goog-api-key": key},
                                json={"contents": [{"parts": [{"text": prompt}]}],
                                      "tools": [{"google_search": {}}],
                                      "generationConfig": {"maxOutputTokens": 1200}},
                                timeout=(3, 10), allow_redirects=False)
        response.raise_for_status()
        data = response.json()
        if not any(c.get("groundingMetadata", {}).get("webSearchQueries")
                   or c.get("groundingMetadata", {}).get("groundingChunks") for c in data["candidates"]):
            raise ValueError()
        info["links"] = indexed_links(data, session)
        info["queries_checked"] = 1
    except (requests.RequestException, KeyError, ValueError, AttributeError, TypeError):
        info["unavailable_reason"] = "No confirmed web search response."
    return [], info


def monitor(session, download, match):
    """Optional approved listening provider. Require original public text and stable author IDs."""
    info = {"name": "Authorised public social feed", "url": "https://www.facebook.com/groups/",
            "queries_checked": 0, "queries_total": 1, "posts_read": 0}
    endpoint = os.getenv("DEMAND_PUBLIC_FEED_URL", "").strip()
    if not endpoint.startswith("https://"):
        info["unavailable_reason"] = "Connect a public listening feed to count Facebook and Instagram posts."
        return [], info
    posts = []
    try:
        data = json.loads(download(session, endpoint, {}))
        if not isinstance(data, list):
            raise ValueError()
        info["queries_checked"] = 1
    except (requests.RequestException, ValueError, TypeError):
        info["unavailable_reason"] = "Public feed unavailable or invalid."
        return [], info
    for row in data[:300]:
        if not isinstance(row, dict) or row.get("visibility") != "public" or row.get("original") is not True:
            continue
        if not all(isinstance(row.get(k), str) and row[k].strip() for k in
                   ("source", "url", "author_id", "text", "posted_on")):
            continue
        source = row["source"]
        if source not in SOCIAL or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["posted_on"]):
            continue
        try:
            url = canonical(source, row["url"])
        except ValueError:
            continue
        if not url:
            continue
        info["posts_read"] += 1
        body = re.sub(r"https?://\S+|(?<!\w)@[\w.-]+", "", row["text"][:4000])
        post = match(source, source + " post", body, url, row["author_id"])
        if post and post["parts"]:
            post["posted_on"] = row["posted_on"]
            posts.append(post)
    return posts, info
