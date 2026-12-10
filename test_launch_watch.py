import unittest
from unittest.mock import patch

from launch_watch import catalogue_launches, scan_launches


class LaunchWatchTests(unittest.TestCase):
    def test_catalogue_requires_the_new_product_page_and_exact_product_link(self):
        cards = b"""
        <h1>New Products</h1>
        <article><p class="card-title"><a href="/tool-pad-apmtp/">Magnetic Tool Pad
        <span class="model-info">[APMTP]</span></a></p></article>
        <article><p class="card-title"><a href="https://example.com/tool-pad-apmxx/">Other
        <span class="model-info">[APMXX]</span></a></p></article>
        <article><p class="card-title"><a href="/other-tool-not-apmtp/">Other
        <span class="model-info">[WRONG]</span></a></p></article>
        """
        rows = catalogue_launches("Sealey", cards)
        self.assertEqual([row["model"] for row in rows], ["APMTP"])
        self.assertEqual(rows[0]["comparison"]["part"], "9519")
        self.assertIsNone(rows[0]["date"])
        with self.assertRaises(ValueError):
            catalogue_launches("Sealey", cards.replace(b"New Products", b"Clearance"))

    def test_draper_cards_are_deduplicated(self):
        card = b"""<article><h3 class="card-title"><a href="/product/31856/fan/">Floor Fan</a></h3>
        <p class="listItem-sku">(31856)</p></article>"""
        rows = catalogue_launches("Draper", b"<title>New Products</title>" + card * 2)
        self.assertEqual([row["id"] for row in rows], ["Draper:31856"])

    def test_lisle_new_product_cards_require_exact_manufacturer_links(self):
        html = b"""
        <h1>New Products</h1>
        <a href="/specialty-tools/83830"><h3>83830 Truck Brake Lining Gauge</h3></a>
        <h3><a href="/specialty-tools/new-products/35310-pocket-bit-driver">35310 Pocket Bit Driver</a></h3>
        <h3><a href="https://example.com/83831">83831 Unrelated reference</a></h3>
        <h3><a href="/specialty-tools/12345">83832 Mismatched SKU</a></h3>
        """
        rows = catalogue_launches("Lisle", html)
        self.assertEqual([row["model"] for row in rows], ["83830", "35310"])
        self.assertTrue(all(row["date"] is None for row in rows))

    def test_scheduled_candidates_indicate_overlap_without_claiming_equivalence(self):
        from launch_watch import _with_signals

        row = {"id": "Draper:99999", "title": "Example launch"}
        covered = _with_signals({**row, "catalogue_review": {
            "status": "checked", "candidates": [{"part": "1234"}],
        }})
        self.assertEqual(covered["idea"]["priority"], "amber")
        self.assertIn("related products", covered["idea"]["rationale"])
        empty = _with_signals({**row, "catalogue_review": {"status": "checked", "candidates": []}})
        self.assertEqual(empty["idea"]["priority"], "amber")
        self.assertIn("no verified candidates", empty["idea"]["rationale"])
        self.assertFalse(empty["signals"])

    def test_source_failure_keeps_dated_announcements_and_exposes_warning(self):
        with patch("launch_watch._download_catalogue", side_effect=ValueError):
            report = scan_launches()
        self.assertEqual({row["brand"] for row in report["results"]}, {"Sealey", "Draper", "Snap-on", "Wera", "Knipex", "Lisle", "Beta"})
        dated = next(row for row in report["results"] if row["brand"] == "Snap-on")
        self.assertEqual(dated["date"], "2026-10-19")
        self.assertTrue(any("2026-12-09" in row["evidence"] for row in report["results"]
                            if row["brand"] == "Draper"))
        self.assertEqual(len(report["warnings"]), 3)

    def test_api_returns_launch_report(self):
        import app as studio

        with patch.object(studio, "launch_feed", return_value={"results": [], "warnings": []}):
            response = studio.app.test_client().get("/api/launch-watch")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"results": [], "warnings": []})


    def test_home_contains_source_linked_sealey_and_draper_before_live_scan(self):
        import app as studio
        from bs4 import BeautifulSoup
        import json

        response = studio.app.test_client().get("/")
        page = BeautifulSoup(response.data, "html.parser")
        snapshot = json.loads(page.select_one("#launchSnapshot").string)
        self.assertIn("Draper", {row["brand"] for row in snapshot["results"]})
        self.assertIn("Sealey", {row["brand"] for row in snapshot["results"]})
        self.assertTrue(all(row.get("image_url", "").startswith("https://")
                            for row in snapshot["results"] if row["brand"] in {"Sealey", "Draper"}))

    def test_new_product_priorities_and_descriptions(self):
        from launch_watch import snapshot_feed

        rows = {row["id"]: row for row in snapshot_feed()["results"]}
        for row in rows.values():
            self.assertTrue(row["description"])
            self.assertIn(row["idea"]["priority"], {"green", "amber", "red"})
            self.assertTrue(row["idea"]["next_step"])
        self.assertEqual(rows["Sealey:AHK06"]["idea"]["priority"], "green")
        self.assertEqual(rows["Lisle:83830"]["idea"]["priority"], "amber")
        self.assertEqual(rows["Lisle:35310"]["idea"]["priority"], "red")
        self.assertTrue(rows["Lisle:83830"]["source"].startswith("https://www.lislecorp.com/"))
        self.assertIsNone(rows["Lisle:83830"]["date"])
        self.assertIn("multi-material grip", rows["Beta:1223/S12"]["description"])

    def test_range_gap_requires_checked_evidence_and_identifies_missing_bundle(self):
        from launch_watch import snapshot_feed

        rows = {row["id"]: row for row in snapshot_feed()["results"]}
        gap = rows["Sealey:AHK06"]["signals"][0]
        self.assertEqual(gap["kind"], "gap")
        self.assertIn("separate products", gap["reason"])
        self.assertEqual(len(gap["sources"]), 2)
        reel, inflator = rows["Sealey:AHK06"]["related_laser"]
        self.assertEqual((reel["part"], inflator["part"]), ("8864", "9366"))
        self.assertIn("15 m", reel["relationship"])
        self.assertIn("174 psi", inflator["relationship"])
        self.assertTrue(all(item["title"] and item["source"].startswith("https://")
                            for item in (reel, inflator)))
        self.assertEqual(rows["Draper:31856"]["signals"], [])
        self.assertEqual([flag["kind"] for flag in rows["Sealey:VS0150"]["signals"]],
                         ["direct", "commercial"])
        self.assertIn("£6.24", rows["Sealey:VS0150"]["signals"][1]["reason"])

    def test_offline_catalogue_results_do_not_create_a_first_seen_baseline(self):
        with patch("launch_watch._download_catalogue", side_effect=ValueError):
            self.assertEqual(scan_launches()["live_brands"], [])

    def test_expanded_flags_link_exact_laser_models_and_do_not_promote_unchecked_items(self):
        from launch_watch import snapshot_feed

        rows = {row["id"]: row for row in snapshot_feed()["results"]}
        self.assertGreaterEqual(sum(any(s["kind"] == "gap" for s in row["signals"])
                                    for row in rows.values()), 3)
        self.assertEqual(rows["Wera:05006620001"]["related_laser"][0]["part"], "8527")
        self.assertEqual(rows["Sealey:VS8101"]["related_laser"][0]["part"], "9195")
        self.assertEqual(rows["Snap-on:APOLLO GEN 4"]["related_laser"][0]["part"], "5089")
        self.assertEqual(rows["Sealey:DH512"]["signals"], [])
        self.assertEqual(rows["Knipex:0822185S01"]["signals"], [])

    def test_related_laser_search_checks_brand_exact_page_and_shared_terms(self):
        from launch_watch import find_laser_launch_candidates

        def card(sku, slug, brand):
            return f'<section class="shared product"><a href="/products/cars-vans/test/{sku}-{slug}">' \
                   f'<aside class="brand"><img alt="{brand}"></aside></a></section>'

        html = (
            card("9322", "drive-shaft-impact-removal-adaptor", "Laser")
            + card("5648", "hub-puller-driveshaft-remover", "Laser")
            + card("9888", "driveshaft-remover", "Kamasa")
            + card("9402", "driveshaft-removal-kit", "Laser")
        ).encode()
        row = {"title": "Driveshaft Removal/Installation Tool for BMW",
               "related_laser": [{"part": "5648"}]}

        def read(part, url):
            return {"title": "Drive Shaft Impact Removal Adaptor Set"} if part == "9322" else {
                "title": "Wheel Hub Bolts"}
        with patch("launch_watch._download_catalogue", return_value=html):
            response = find_laser_launch_candidates(row, read)
        self.assertEqual(response["status"], "checked")
        self.assertEqual([candidate["part"] for candidate in response["candidates"]], ["9322"])
        self.assertEqual(response["candidates"][0]["shared_terms"], ["driveshaft", "removal"])
        self.assertIn("?q=", response["search_url"])

    def test_streaming_returns_bytes_compatible_with_the_catalogue_parser(self):
        from unittest.mock import MagicMock
        from launch_watch import _download_catalogue

        session = MagicMock()
        response = session.get.return_value.__enter__.return_value
        response.status_code = 200
        response.headers = {"Content-Type": "text/html"}
        response.iter_content.return_value = iter([b"<p>", b"example</p>"])
        self.assertEqual(type(_download_catalogue("https://example.test", session)), bytes)

    def test_catalogue_check_rejects_unrecognised_listing_id(self):
        import app as studio

        result = studio.app.test_client().get("/api/launch-watch/laser-candidates?id=outside")
        self.assertEqual(result.status_code, 404)
