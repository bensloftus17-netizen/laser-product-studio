import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import competitor_finder as finder
import competitor_product_index as index


class IndexDiscoveryTests(unittest.TestCase):
    def test_uses_index_when_public_search_returns_nothing(self):
        source = "https://www.drapertools.com/product/12345/tyre-lever/"
        signature = finder.tool_signature({"title": "Professional Tyre Lever"})
        with TemporaryDirectory() as directory:
            db_path = Path(directory) / "products.sqlite"
            with sqlite3.connect(db_path) as db:
                db.execute("CREATE TABLE products (host TEXT, path TEXT, title TEXT)")
                db.executemany("INSERT INTO products VALUES (?, ?, ?)", [
                    ("www.drapertools.com", "/product/12345/tyre-lever/", "tyre lever"),
                    ("www.sealey.co.uk", "/tyre-inflator/", "tyre inflator"),
                ])
            with (
                patch.object(index, "_open_index_file", return_value=(None, db_path)),
                patch.object(finder, "rss_search", return_value=([], [])),
                patch.object(finder, "html_search", return_value=[]),
                patch.object(finder, "_get_product_page", return_value=None) as fetch,
            ):
                rows, _ = finder.keyless_discovery(signature)
        fetch.assert_called_once()
        self.assertEqual(fetch.call_args.args[0], source)
        row, = rows
        self.assertEqual(row["source_type"], "unverified search-index title")
        self.assertIn("sitemap", row["match_evidence"])
        self.assertIsNone(row["price_gbp"])
        self.assertIsNone(row["image_url"])
