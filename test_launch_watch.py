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

    def test_filters_off_range_saved_and_live_listings(self):
        from launch_watch import snapshot_feed

        excluded = {"id": "Example:jacket", "brand": "Example",
                    "title": "M12 HEXON Heated Jacket"}
        relevant = {"id": "Example:tester", "brand": "Example",
                    "title": "Battery Health Starter Kit"}
        with patch("launch_watch._scheduled_rows", return_value=[excluded, relevant]):
            saved_ids = {row["id"] for row in snapshot_feed()["results"]}
        self.assertNotIn(excluded["id"], saved_ids)
        self.assertIn(relevant["id"], saved_ids)

        with patch("launch_watch.CATALOGUES", {"Example": "https://example.com/new"}), \
             patch("launch_watch._download_catalogue", return_value=b""), \
             patch("launch_watch.catalogue_launches", return_value=[excluded]):
            report = scan_launches()
        self.assertNotIn(excluded["id"], {row["id"] for row in report["results"]})
        self.assertEqual(report["live_ids"], [])
        self.assertEqual(report["live_brands"], ["Example"])

    def test_automatic_priority_uses_documented_gap_before_direct_overlap(self):
        from launch_watch import _with_signals

        row = {"id": "Example:case", "title": "Workshop test tool",
               "comparison": {"part": "1234"}}
        source = [("Example product", "https://example.com/tool")]
        gap = ("gap", "Potential gap", "Published feature difference", "Check UK fitment", source)
        direct = ("direct", "Direct overlap", "Same job", "Check dimensions", source)
        with patch.dict("launch_watch._LAUNCH_SIGNALS", {row["id"]: [direct, gap]}):
            idea = _with_signals(row)["idea"]
            self.assertEqual((idea["priority"], idea["next_step"]), ("green", "Check UK fitment"))
        with patch.dict("launch_watch._LAUNCH_SIGNALS", {row["id"]: [direct]}):
            self.assertEqual(_with_signals(row)["idea"]["priority"], "red")
        self.assertEqual(_with_signals(row)["idea"]["priority"], "amber")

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
        with patch("launch_watch._scheduled_rows", return_value=[]), \
             patch("launch_watch._download_catalogue", side_effect=ValueError):
            report = scan_launches()
        self.assertEqual({row["brand"] for row in report["results"]}, {"Sealey", "Draper", "Snap-on", "Wera", "Knipex", "Lisle", "Beta", "GEDORE", "Milwaukee", "Makita", "GEARWRENCH", "Bosch Professional", "FACOM"})
        dated = next(row for row in report["results"] if row["brand"] == "Snap-on")
        self.assertEqual(dated["date"], "2026-10-19")
        self.assertTrue(any(row["brand"] == "Draper" for row in report["results"]))
        self.assertIn("Draper live scan unavailable. Showing last checked listings.", report["warnings"])
        self.assertEqual(len(report["warnings"]), len(__import__("launch_watch").CATALOGUES))

    def test_expanded_launches_include_sources_photos_and_explicit_priorities(self):
        from launch_watch import snapshot_feed

        report = snapshot_feed()
        rows = {row["id"]: row for row in report["results"]}
        self.assertEqual(rows["Makita:GWT09"]["idea"]["priority"], "green")
        self.assertEqual(rows["Makita:GWT09"]["related_laser"][0]["part"], "9415")
        self.assertEqual(rows["Makita:T-09787"]["date"], "2026-12-08")
        self.assertTrue(rows["GEARWRENCH:GWTPMS"]["image_url"].startswith("https://www.gearwrench.com/"))
        self.assertTrue(rows["GEARWRENCH:GWTPMS"]["idea"]["rationale"])
        self.assertIsNone(rows["FACOM:441 series"]["date"])
        for name in ("Makita", "GEARWRENCH", "Bosch Professional", "FACOM"):
            self.assertEqual(next(source["status"] for source in report["sources"] if source["brand"] == name), "curated")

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

        with patch("launch_watch._scheduled_rows", return_value=[]):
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
        self.assertEqual(rows["Lisle:38030"]["idea"]["priority"], "green")
        self.assertIn("angled jaw", rows["Lisle:38030"]["idea"]["rationale"])
        self.assertEqual(rows["Lisle:38030"]["related_laser"][0]["part"], "7859")
        self.assertEqual(rows["Lisle:19992"]["related_laser"][0]["part"], "9493")
        self.assertEqual(rows["Lisle:40150"]["idea"]["priority"], "green")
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
        self.assertNotIn("Draper:31856", rows)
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
        self.assertNotIn("Sealey:DH512", rows)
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

    def test_incomplete_scheduled_feed_keeps_curated_and_offline_brand_cards(self):
        from launch_watch import snapshot_feed

        scheduled = [
            {"id": "Snap-on:ZEUS+ Grab N’ Go", "brand": "Snap-on", "title": "ZEUS+",
             "date": "2026-10-19"},
            {"id": "Sealey:BT105K", "brand": "Sealey", "title": "Tool Kit",
             "from_live_catalogue": True},
        ]
        with patch("launch_watch._scheduled_rows", return_value=scheduled):
            rows = snapshot_feed()["results"]
        ids = [row["id"] for row in rows]
        self.assertIn("Snap-on:APOLLO GEN 4", ids)
        self.assertIn("Knipex:0822185S01", ids)
        self.assertIn("Sealey:AHK06", ids)
        self.assertEqual(ids.count("Sealey:BT105K"), 1)

    def test_search_unavailable_is_not_an_empty_catalogue_result(self):
        from launch_watch import find_laser_launch_candidates

        with patch("launch_watch._download_catalogue",
                   return_value=b"<title>Temporarily unavailable</title>"):
            report = find_laser_launch_candidates({"title": "Air Hose Reel"}, lambda *_: None)
        self.assertEqual(report["status"], "unavailable")
        html = b'<section class="component product-blocks search" data-ajax-container="products-top"></section>'
        with patch("launch_watch._download_catalogue", return_value=html):
            report = find_laser_launch_candidates({"title": "Air Hose Reel"}, lambda *_: None)
        self.assertEqual(report["status"], "checked")
        self.assertEqual(report["candidates"], [])

    def test_insulation_stripper_finds_related_laser_using_public_taxonomy(self):
        from launch_watch import find_laser_launch_candidates

        html = b'<section class="shared product"><a href="/products/pliers/wire-stripping/manual/8785-multi-purpose-stripper-crimper-cutter"><span class="brand"><img alt="Laser"></span></a></section>'
        with patch("launch_watch._download_catalogue", return_value=html) as fetch:
            report = find_laser_launch_candidates(
                {"title": "Precision Insulation Stripper"},
                lambda part, url: {"title": "Multi-Purpose Stripper, Crimper & Cutter"} if part == "8785" else None)
        self.assertIn("q=wire+stripper", fetch.call_args.args[0])
        self.assertEqual(report["candidates"][0]["part"], "8785")
        self.assertEqual(set(report["candidates"][0]["shared_terms"]), {"wire", "stripper"})
        self.assertNotIn("equivalent", str(report))

    def test_lisle_image_is_bound_to_the_exact_product_tile(self):
        html = b"""<h1>New Products</h1>
        <div class="item clickable-item" data-href="/specialty-tools/new-products/83830">
        <a href="/specialty-tools/new-products/83830"><img src="/media/products/83830_example.jpg"></a>
        <h3><a href="/specialty-tools/new-products/83830">83830 Truck Brake Lining Gauge</a></h3></div>"""
        self.assertEqual(catalogue_launches("Lisle", html)[0]["image_url"],
                         "https://www.lislecorp.com/media/products/83830_example.jpg")
        self.assertIsNone(catalogue_launches("Lisle", html.replace(b"/83830_example", b"/00000_example"))[0]["image_url"])

    def test_streaming_returns_bytes_compatible_with_the_catalogue_parser(self):
        from unittest.mock import MagicMock
        from launch_watch import _download_catalogue

        session = MagicMock()
        response = session.get.return_value.__enter__.return_value
        response.status_code = 200
        response.headers = {"Content-Type": "text/html"}
        response.iter_content.return_value = iter([b"<p>", b"example</p>"])
        self.assertEqual(type(_download_catalogue("https://example.test", session)), bytes)

    def test_photo_backfill_rotates_missing_wera_listings(self):
        from launch_watch import photo_backfill_candidates

        rows = [{"id": f"Wera:{index}", "brand": "Wera", "product_url": "https://www.wera.de/en/tools/sample"}
                for index in range(42)]
        rows[0]["image_url"] = "https://www.wera.de/prodimg/416x416/sample.webp"
        first = {row["id"] for row in photo_backfill_candidates(rows, "2026-12-10T15")}
        second = {row["id"] for row in photo_backfill_candidates(rows, "2026-12-10T16")}
        self.assertEqual(len(first), 24)
        self.assertGreater(len(second - first), 0)
        self.assertNotIn("Wera:0", first | second)

    def test_manufacturer_photo_parser_uses_product_media_only(self):
        from launch_supplier_sources import manufacturer_image

        wera = "https://www.wera.de/en/tools/sample"
        html = b'<main><img class="product-image-main" src="/prodimg/416x416/placeholder.webp" data-src="/prodimg/416x416/sample.webp"></main>'
        self.assertEqual(manufacturer_image("Wera", wera, html),
                         "https://www.wera.de/prodimg/416x416/sample.webp")
        lisle = "https://www.lislecorp.com/specialty-tools/new-products/83830-brake-lining"
        wrong = b'<img src="/media/products/83831_related.jpg">'
        self.assertIsNone(manufacturer_image("Lisle", lisle, wrong))
        self.assertEqual(manufacturer_image("Lisle", lisle, wrong.replace(b"83831_related", b"83830_product")),
                         "https://www.lislecorp.com/media/products/83830_product.jpg")

    def test_ahk07_links_both_components_even_when_search_is_unavailable(self):
        from launch_watch import _with_signals

        row = _with_signals({"id": "Sealey:AHK07", "title": "20m retractable air hose reel kit with tyre inflator",
                             "catalogue_review": {"status": "unavailable"}})
        parts = row["related_laser"]
        self.assertEqual([part["part"] for part in parts], ["8864", "9366"])
        self.assertIn("20 m", parts[0]["relationship"])
        self.assertIn("clip-on", parts[1]["relationship"])
        self.assertEqual(row["idea"]["priority"], "green")
        self.assertEqual([part["part"] for part in row["bundle"]["parts"]], ["8864", "9366"])

    def test_future_reel_inflator_bundles_show_component_crossovers(self):
        from launch_watch import _with_signals

        bundle = _with_signals({"id": "Brand:future", "title": "Retractable Air Hose Reel Kit with Digital Tire Inflator"})
        reel = _with_signals({"id": "Brand:reel", "title": "Retractable Air Hose Reel Kit"})
        self.assertEqual([part["part"] for part in bundle["related_laser"]], ["8864", "9366"])
        self.assertEqual(reel["related_laser"], [])
        self.assertEqual(bundle["idea"]["priority"], "green")
        self.assertIsNone(reel["bundle"])

    def test_index_bundle_needs_a_distinct_part_for_each_component(self):
        from launch_laser_index import bundle_parts

        title = "Circuit Tester Kit with Battery Charger"
        parts = [{"part": "1234", "component": "circuit tester kit"},
                 {"part": "5678", "component": "battery charger"}]
        self.assertEqual(bundle_parts(title, parts), parts)
        self.assertEqual(bundle_parts(title, parts[:1]), [])
        self.assertEqual(bundle_parts(title, [parts[0], {**parts[1], "part": "1234"}]), [])

    def test_cta_shopify_product_photo_is_selected_without_using_a_logo(self):
        from launch_supplier_sources import manufacturer_image

        page = "https://ctatools.com/products/9376"
        card = b'<meta property="og:image" content="//ctatools.com/cdn/shop/files/9376.jpg?v=2">'
        self.assertEqual(manufacturer_image("CTA Tools", page, card),
                         "https://ctatools.com/cdn/shop/files/9376.jpg?v=2")
        self.assertIsNone(manufacturer_image("CTA Tools", page, card.replace(b"9376.jpg", b"CTA-logo.jpg")))

    def test_public_laser_index_parser_excludes_other_brands_and_links(self):
        from launch_laser_index import CATALOGUE, public_catalogue_page

        html = b"""<a href="/products/workshop/air-tools">Air tools</a>
        <section class="shared product"><div class="brand"><img alt="Laser"></div>
        <a href="/products/workshop/air-tools/8864-air-hose-reel">Reel</a></section>
        <section class="shared product"><div class="brand"><img alt="Kamasa"></div>
        <a href="/products/workshop/air-tools/2222-air-hose-reel">Reel</a></section>
        <section class="shared product"><div class="brand"><img alt="Laser"></div>
        <a href="https://example.com/products/workshop/2223-air-hose-reel">Reel</a></section>"""
        products, categories = public_catalogue_page(html, CATALOGUE)
        self.assertEqual(list(products), ["8864"])
        self.assertEqual(categories, {"https://www.toolconnection.co.uk/products/workshop/air-tools"})

    def test_index_matches_components_and_rejects_loose_overlaps(self):
        from launch_laser_index import index_candidates

        products = [
            {"part": "1", "title": "Retractable air hose reel", "source": "https://example.com/1"},
            {"part": "2", "title": "Digital workshop tyre inflator", "source": "https://example.com/2"},
            {"part": "3", "title": "HGV brake pad thickness gauge", "source": "https://example.com/3"},
            {"part": "4", "title": "Torx screwdriver bit set", "source": "https://example.com/4"},
        ]
        def parts(title):
            return [entry["part"] for entry in index_candidates({"title": title}, products)]
        self.assertEqual(parts("Retractable hose reel with tyre inflator"), ["1", "2"])
        self.assertEqual(parts("Brake pad thickness gauge"), ["3"])
        self.assertEqual(parts("Torx screwdriver bits"), ["4"])
        self.assertEqual(parts("Shower enclosure and tray bundle"), [])
        self.assertEqual(parts("Textile box Torx screwdriver bits without tools"), [])

    def test_report_preserves_exact_photos_on_lisle_launches(self):
        from launch_watch import snapshot_feed

        rows = {row["id"]: row for row in snapshot_feed()["results"]}
        for sku in ("19992", "35290", "38030", "38500", "39880", "40150"):
            self.assertIn("/media/products/" + sku + "_", rows["Lisle:" + sku]["image_url"])

    def test_detail_photo_accepts_exact_product_media_and_rejects_share_logos(self):
        from launch_supplier_sources import manufacturer_image

        lisle = "https://www.lislecorp.com/specialty-tools/new-products/38030-electrical"
        self.assertEqual(manufacturer_image("Lisle", lisle, b'<a href="/media/products/38030_exact.jpg">Photo</a>'),
                         "https://www.lislecorp.com/media/products/38030_exact.jpg")
        sealey = "https://www.sealey.co.uk/glass-seal-cutter-with-handle-12-wk25/"
        media = "https://cdn11.bigcommerce.com/s-4koocm6ozh/images/stencil/590x590/products/123/456/photo.jpg"
        self.assertEqual(manufacturer_image("Sealey", sealey, f'<meta property="og:image" content="{media}">'.encode()), media)
        self.assertIsNone(manufacturer_image("Sealey", sealey, b'<meta property="og:image" content="/sealey-logo.jpg">'))

    def test_catalogue_check_rejects_unrecognised_listing_id(self):
        import app as studio

        result = studio.app.test_client().get("/api/launch-watch/laser-candidates?id=outside")
        self.assertEqual(result.status_code, 404)
