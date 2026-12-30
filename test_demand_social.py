import json
import os
import unittest
from unittest.mock import patch

import demand_social as social
import demand_watch as watch

A = "I wish someone made a slim puller for removing injectors."
B = "I wish there was a low profile extractor for removing injectors."
FB = "https://www.facebook.com/groups/garage/posts/123"
IG = "https://www.instagram.com/p/abc/"


def fixture(source, url, author, text):
    return dict(source=source, url=url, author_id=author, text=text,
                visibility="public", original=True, posted_on="2026-12-10")


class SocialTests(unittest.TestCase):
    @patch.dict(os.environ, {"DEMAND_PUBLIC_FEED_URL": "https://example.org/posts"})
    def feed(self, rows):
        return social.monitor(None, lambda *args: json.dumps(rows), watch._match_post)[0]

    def test_cross_platform(self):
        posts = self.feed([fixture("Facebook Groups", FB, "a", A), fixture("Instagram", IG, "b", B)])
        self.assertEqual(len(posts), 2)
        self.assertEqual(len(watch._recurring_requests(posts)), 1)
        self.assertFalse(watch._recurring_requests(posts[:1]))
        self.assertTrue(all(watch._evidence_url(p["source"], p["url"]) for p in posts))

    def test_exclusions(self):
        base = fixture("Instagram", IG, "a", A)
        for changes in ({"visibility": "private"}, {"original": False}, {"author_id": ""},
                        {"url": "https://www.instagram.com.example.org/p/abc"},
                        {"text": "I love my new slim injector puller."}):
            self.assertFalse(self.feed([dict(base, **changes)]))
        for changes in ({"author_id": "a"}, {"text": A}, {"url": IG + "?tracking=1"},
                        {"text": B.replace("injectors", "oil filters")}):
            other = fixture("Instagram", IG.replace("abc", "xyz"), "b", B)
            self.assertFalse(watch._recurring_requests(self.feed([base, dict(other, **changes)])))

    def test_bsky_conversation(self):
        def sample(n, text):
            did = "did:plc:" + str(n)
            return {"author": {"did": did}, "uri": "at://" + did + "/app.bsky.feed.post/abc",
                    "record": {"text": text, "createdAt": "2026-12-10T12:00:00Z",
                               "reply": {"root": {"uri": "at://one"}}}}
        data = {"posts": [sample(1, A), sample(2, B)]}
        posts, info = social.scan("Bluesky", None, lambda *a: json.dumps(data), watch._match_post, watch._text)
        self.assertTrue(info["queries_checked"])
        self.assertTrue(posts)
        self.assertFalse(watch._recurring_requests(posts))

    def test_missing_access(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(social.scan("X", None, None, None, None)[1]["queries_checked"])
            self.assertFalse(social.discover(None, None)[1]["queries_checked"])

    def test_search_links_not_evidence(self):
        result = {"candidates": [{"groundingMetadata": {"groundingChunks": [
            {"web": {"uri": FB}}, {"web": {"uri": "https://example.com/"}}]},
            "content": {"parts": [{"text": IG}]}}]}
        self.assertEqual(social.indexed_links(result, None), [{"source": "Facebook Groups", "url": FB}])

    def test_tool_problem(self):
        post = watch._match_post("Instagram", "Instagram post",
                                 "My spark plug socket is too wide.", IG, "one")
        self.assertEqual(post["evidence_type"], "Reported tool problem")
        self.assertIn("too wide", post["reason_summary"])

    def test_reviewed(self):
        self.assertGreaterEqual(len(watch._recurring_requests(watch._read_evidence(watch.REVIEWED_EVIDENCE))), 4)
