import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import launch_watch
from launch_supplier_sources import EXTRA_CATALOGUES, manufacturer_image, parse_extra_catalogue
from scripts import refresh_launch_watch

WERA = b'''<title>New Products - Innovations | Wera</title><main>
  <a href="/en/tools/nav-product">Navigation product</a>
  <ul class="fallback-list" data-title="5 Tools / Sets">
    <li><a href="/en/tools/kraftform-kompakt-vde-go-ra-2">Kraftform Kompakt VDE GO RA 2</a></li>
    <li><a href="/en/tools/kraftform-kompakt-vde-go-ra-1?tracking=yes">Kraftform Kompakt VDE GO RA 1</a></li>
    <li><a href="/en/tools/kraftform-kompakt-vde-go-ra-1">Kraftform duplicate</a></li>
    <li><a href="https://unverified.example/en/tools/fake">Injected link</a></li>
    <li><a href="/en/tools/advent-calendar-2026">Advent calendar 2026</a></li>
    <li><a href="/en/tools/bicycle-set-3-a">Bicycle Set 3 A</a></li>
  </ul></main>'''
GEDORE = b'''<title>News and Press | GEDORE</title>
  <a class="news-card" href="/en-de/gedore/brand/news-and-press/article/the-new-spring-compressor-kl-5901/">
    <span class="news-card__tag">Automotive</span><span itemprop="headline">The new Spring Compressor KL-5901</span>
    <time itemprop="datePublished" datetime="2026-09-09T13:27:00+02:00">09.09.2026</time></a>
  <a class="news-card" href="/en-de/gedore/brand/news-and-press/article/award/">
    <span class="news-card__tag">Company</span><span itemprop="headline">The new company award</span>
    <time itemprop="datePublished" datetime="2026-09-09T13:27:00+02:00">09.09.2026</time></a>'''
MILWAUKEE = b'''<div class="NewProductCardsstyles__Inner-test"><h2>New Products</h2>
  <a class="ProductCardstyles__CardContent-test" href="/en-gb/m18-jump-starter/m18-js2000/">
    <span data-product-model-code="M18 JS2000">M18 JS2000</span>
    <span class="ProductCardstyles__Name-test">M18 Jump starter</span>
    <img data-product-image="https://static.milwaukeetool.eu/images/js2000.jpg?v=123&amp;width=337"></a>
  </div>'''


class SupplierCoverageTests(unittest.TestCase):
    def test_cta_keeps_exact_linked_models_only(self):
        html = b"""<h1>New Products</h1>
          <h2><a href="/collections/new-products/products/9376">9376 - Radiator Pressure Tester Kit</a></h2>
          <h2><a href="/products/9999">9377 - Mismatched Tool</a></h2>"""
        rows = parse_extra_catalogue("CTA Tools", html, 60)
        self.assertEqual([row["id"] for row in rows], ["CTA Tools:9376"])
        self.assertEqual(launch_watch._workshop_category(rows[0]["title"]), "Cooling & fluid service")

    def test_gripedge_live_collection_has_verified_parts_and_workshop_category(self):
        card = b"""<main><h1>New Releases</h1><div class="product-card">
          <h3 class="product-card__title"><a href="/collections/new-releases/products/gripedge-extractor">
          GripEdge | Deep Metric Socket Extractor Set</a></h3>
          <div class="product-card__sku">MXC13DS</div>
          <img src="//www.gripedgetools.com/cdn/shop/files/MXC13DS.jpg?v=1">
          </div></main>"""
        row = parse_extra_catalogue("GripEdge", card, 60)[0]
        self.assertEqual(row["model"], "MXC13DS")
        self.assertTrue(row["image_url"].startswith("https://www.gripedgetools.com/cdn/shop/files/"))
        self.assertEqual(launch_watch._workshop_category(row["title"]), "Fastener extraction")
        self.assertEqual([part for part, _, _ in launch_watch._related_launch_parts(row)], ["6219", "7524"])

    def test_knipex_scans_only_exact_products_in_official_new_list(self):
        card = b"""<a href="/en-uk/products/pliers/twingrip/twingrip/8200100">
          <div class="computed_detail_title_sku">82 00 100</div>
          <div class="computed_detail_title_name">KNIPEX TwinGrip XS</div>
          <div class="computed_detail_title_extras">Compact gripping pliers</div>
          <div class="field--name-field-preview-picture-url">
            <img src="https://images.knipex.com/square_md/product-api-assets/abc/product.png">
          </div></a>"""
        wrong = card.replace(b"/8200100", b"/8200101")
        html = b"<h1>New Products</h1><div class='knipex-products'>" + card + card + wrong + b"</div>"
        rows = parse_extra_catalogue("Knipex", html, 60)
        self.assertEqual([row["id"] for row in rows], ["Knipex:8200100"])
        self.assertIn("Compact gripping pliers", rows[0]["title"])
        self.assertTrue(rows[0]["image_url"].startswith("https://images.knipex.com/"))

    def test_wera_families_keep_separate_source_links_and_deduplicate_exact_listing(self):
        rows = parse_extra_catalogue("Wera", WERA, 18)
        row = rows[0]
        self.assertEqual(row["id"], "Wera:05006620001")
        self.assertEqual(row["product_url"], "https://www.wera.de/en/tools/kraftform-kompakt-vde-go-ra-1")
        self.assertEqual(len({variant["url"] for variant in row["variants"]}), 2)
        self.assertEqual(len(row["variants"]), 2)
        self.assertEqual(len(rows), 2)
        self.assertIsNone(row["date"])

    def test_gedore_requires_explicit_product_announcement_and_published_date(self):
        rows = parse_extra_catalogue("GEDORE", GEDORE, 18)
        self.assertEqual([(row["model"], row["date"]) for row in rows], [("KL-5901", "2026-09-09")])

    def test_milwaukee_deduplicates_slider_clones_and_restricts_image_hosts(self):
        rows = parse_extra_catalogue("Milwaukee", MILWAUKEE * 2, 18)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["model"], "M18 JS2000")
        self.assertTrue(rows[0]["image_url"].startswith("https://static.milwaukeetool.eu/"))
        changed = MILWAUKEE.replace(b"static.milwaukeetool.eu", b"unverified.example")
        self.assertIsNone(parse_extra_catalogue("Milwaukee", changed, 18)[0]["image_url"])

    def test_missing_sections_are_unavailable_not_zero_live_launches(self):
        for brand in EXTRA_CATALOGUES:
            with self.subTest(brand=brand), self.assertRaises(ValueError):
                parse_extra_catalogue(brand, b"<title>Just a moment</title>", 18)

    def test_image_comes_from_the_exact_official_product_page(self):
        page = "https://www.wera.de/en/tools/kraftform-kompakt-vde-go-ra-2"
        html = b'<main><img src="/a.jpg"><img class="product-image-main" src="/prodimg/218x218/actual.webp"></main>'
        self.assertEqual(manufacturer_image("Wera", page, html),
                         "https://www.wera.de/prodimg/218x218/actual.webp")

    def test_scan_and_home_report_failed_sources_and_saved_brand_freshness(self):
        import app as studio

        stored = parse_extra_catalogue("GEDORE", GEDORE, 18)[0]
        stored["source_checked_at"] = "2026-12-10T14:00:00+00:00"
        def download(url, session):
            if url == EXTRA_CATALOGUES["Milwaukee"]:
                return MILWAUKEE
            raise ValueError("Unavailable")
        with patch("launch_watch._scheduled_rows", return_value=[stored]), \
             patch("launch_watch._download_catalogue", side_effect=download):
            home = studio.app.test_client().get("/")
            self.assertIn(b'id="launchCoverage"', home.data)
            self.assertIn(b"2026-12-10T14:00:00+00:00", home.data)
            with patch("launch_watch._CACHE", None):
                response = studio.app.test_client().get("/api/launch-watch")
        self.assertEqual(response.status_code, 200)
        report = response.get_json()
        sources = {item["brand"]: item for item in report["sources"]}
        self.assertEqual(sources["Milwaukee"]["status"], "live")
        self.assertTrue(sources["GEDORE"]["scan_failed"])
        self.assertEqual(sources["GEDORE"]["checked_at"], stored["source_checked_at"])
        self.assertEqual(sources["Knipex"]["status"], "saved")
        self.assertTrue(sources["Knipex"]["scan_failed"])
        self.assertIn("Milwaukee:M18 JS2000", report["live_ids"])

    def test_unchanged_hourly_scan_does_not_change_file(self):
        row = parse_extra_catalogue("Milwaukee", MILWAUKEE, 18)[0]
        row.update(from_live_catalogue=True, catalogue_review={"status":"checked","candidates":[]})
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "scheduled.json"
            with patch.object(refresh_launch_watch, "SCHEDULED_FEED", target), \
                 patch.object(refresh_launch_watch, "scan_launches") as scan:
                base = {"results":[row.copy()],"live_brands":["Milwaukee"],"live_ids":[row["id"]],"warnings":[]}
                scan.return_value = {**base,"checked_at":"2026-12-10T13:00:00+00:00"}
                refresh_launch_watch.refresh()
                first = target.read_bytes()
                self.assertEqual(json.loads(first)[0]["source_checked_at"], scan.return_value["checked_at"])
                scan.return_value = {**base,"checked_at":"2026-12-10T14:00:00+00:00"}
                refresh_launch_watch.refresh()
                self.assertEqual(target.read_bytes(), first)
