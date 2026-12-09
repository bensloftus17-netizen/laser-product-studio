"""Representative official-title and catalogue evidence regression fixtures."""
import unittest
from unittest.mock import patch

import fitz
import requests

import competitor_finder as finder
from why_choose_laser import build_why_choose_laser, render_why_choose_laser_pdf


# Product titles and specifications recorded from public Laser catalogues.
SAMPLES = [
    ("2905", "Bit Set 100pc", "screwdriver bit set",
     "Multi-profile kit with tri-wing, torq set and tamperproof star bits.", "72055"),
    ("2552", "Multi-Purpose Bit Set 49pc", "screwdriver bit set",
     "25 mm bits including standard and tamperproof profiles.", "82387"),
    ("9303", "EVIP 2 - Electric Vehicle Immobiliser Plug for Type 2",
     "EV immobiliser plug", "Uses the vehicle Type 2 charge port.", "DIABLo"),
    ("9395", "Front Wheel Bearing Kit - for Mercedes-Benz Sprinter & VW Crafter",
     "wheel bearing", "Gen 2 bearing removal and installation using a workshop press.", "02-00015"),
    ("9502", "Interchangeable VDE Star SlimBit Screwdriver - 6 bits",
     "insulated interchangeable screwdriver set", "Star sizes T8, T9, T10, T15, T20 and T25.", "38611"),
    ("9517", "Multi-Blade Pneumatic Scraper Kit", "pneumatic gasket scraper",
     "Pneumatic scraper for removing old gasket material.", "1750K"),
]


class OfflineSources:
    def get(self, url, **kwargs):
        raise requests.Timeout("Deterministic catalogue fallback test")


def sample_product(sample):
    part, title, _, specs, _ = sample
    return {
        "part": part, "title": title,
        "source": f"https://www.lasertools.co.uk/product/{part}",
        "features": [specs],
    }


def research(sample):
    return finder.research_competitors(
        sample_product(sample), session=OfflineSources(), enable_ai=False)


class CatalogueCoverage(unittest.TestCase):
    def test_known_models_across_catalogue_families(self):
        for sample in SAMPLES:
            part, _, category, _, model = sample
            with self.subTest(part=part):
                report = research(sample)
                self.assertEqual(report["laser"]["tool_type"], category)
                rival = next(row for row in report["results"] if row["part_number"] == model)
                self.assertEqual(rival["source_type"], "manufacturer catalogue reference")
                self.assertTrue(finder.safe_url(rival["product_url"]))
                self.assertTrue(rival["verified_specs"])

    def test_bit_profiles_and_piece_count_prioritise_a_close_match(self):
        signature = finder.tool_signature(sample_product(SAMPLES[0]))
        self.assertIn("100 piece security", finder.search_queries(signature)[0])
        results = research(SAMPLES[0])["results"]
        self.assertEqual({row["part_number"] for row in results[:2]}, {"72055", "S0473"})
        draper = next(row for row in results if row["part_number"] == "72055")
        self.assertIn("tri-wing", draper["verified_specs"]["Bit profiles"])
        self.assertEqual((draper["price_gbp"], draper["vat_basis"]), ("10.81", "inc"))
        self.assertIn("raygrahams.com", draper["price_page_url"])
        self.assertIn("2026-12-09", draper["price_source"])
        self.assertEqual(finder.safe_image_url(draper["image_url"], draper["url"]), draper["image_url"])
        self.assertIsNone(finder.match_status(signature, "100pc Metal Drill Bit Set"))
        self.assertIsNone(finder.match_status(signature, "100pc Socket Bit Set"))
        self.assertIsNone(finder.match_status(signature, "100pc Screwdriver Bit Holder Only"))

    def test_9303_rejects_conflicting_connectors_and_unrelated_jobs(self):
        signature = finder.tool_signature(sample_product(SAMPLES[2]))
        for name in ["EV immobiliser plug Type 1", "Type 2 EV charging adapter", "Glow Plug Socket Set"]:
            with self.subTest(name=name):
                self.assertIsNone(finder.match_status(signature, name))
        diablo = next(row for row in research(SAMPLES[2])["results"] if row["part_number"] == "DIABLo")
        self.assertIsNone(diablo["price_gbp"])
        self.assertIn("rescue", diablo["comparison_relationship"].lower())
        self.assertEqual(diablo["verified_specs"]["Connectors"], "Type 1 and Type 2")

    def test_9395_rejects_rear_service_and_discloses_press_method(self):
        signature = finder.tool_signature(sample_product(SAMPLES[3]))
        self.assertIsNone(finder.match_status(signature, "Rear Wheel Bearing Kit VW Crafter"))
        self.assertIsNotNone(finder.match_status(
            signature, "Wheel Bearing Tool for rear wheel drive Mercedes Sprinter VW Crafter"))
        self.assertIn("service method", finder.match_status(
            signature, "Front Wheel Bearing Tool Mercedes Sprinter VW Crafter")[0])
        wallmek = next(row for row in research(SAMPLES[3])["results"] if row["part_number"] == "02-00015")
        self.assertIn("2006–2016", wallmek["verified_specs"]["Published applications"])
        self.assertIn("hydraulic", wallmek["verified_specs"]["Service method"])
        self.assertIsNone(wallmek["price_gbp"])

    def test_live_page_with_different_model_cannot_override_catalogue_identity(self):
        url = "https://www.drapertools.com/product/72055/screwdriver-bit-set-100-piece/"
        signature = finder.tool_signature(sample_product(SAMPLES[0]))
        wrong = finder._build_result("Draper Screwdriver Bit Set 100 Piece", url, signature,
                                     sku="72056", price="99.99", brand="Draper")
        with patch.object(finder, "_get_product_page", side_effect=lambda source, *_:
                          wrong if source == url else None):
            rows = research(SAMPLES[0])["results"]
        draper = next(row for row in rows if row["part_number"] == "72055")
        self.assertEqual(draper["price_gbp"], "10.81")
        self.assertEqual(draper["source_type"], "manufacturer catalogue reference")

    def test_shopping_price_and_photo_require_product_source_evidence(self):
        signature = finder.tool_signature(sample_product(SAMPLES[0]))
        item = finder._build_result("Draper Screwdriver Bit Set 100 Piece",
                                    "https://www.ebay.co.uk/itm/72055", signature, sku="72055",
                                    price="0.01", price_origin="Google Shopping listing",
                                    image_url="https://encrypted-tbn0.gstatic.com/unchecked.jpg")
        with patch.object(finder, "shopping_search", return_value=([item], None)):
            result = research(SAMPLES[0])
        self.assertTrue(all(row["price_gbp"] != "0.01" for row in result["results"]))
        self.assertTrue(all(row["image_url"] != "https://encrypted-tbn0.gstatic.com/unchecked.jpg"
                            for row in result["results"]))

    def test_pdf_keeps_price_and_clickable_sources_on_the_comparison_page(self):
        sheet = build_why_choose_laser(sample_product(SAMPLES[0]), research(SAMPLES[0]))
        with patch("why_laser_comparison_poster._genuine_rival_photo", return_value=None):
            pdf = render_why_choose_laser_pdf(sheet)
        with fitz.open(stream=pdf, filetype="pdf") as document:
            page = document[0]
            self.assertEqual(round(page.rect.width), 842)
            self.assertIn("72055", page.get_text())
            self.assertIn("£9.00–£10.81", page.get_text())
            self.assertIn("Piece count", page.get_text())
            self.assertTrue(any("raygrahams.com" in link.get("uri", "") for link in page.get_links()))
            self.assertTrue(any("drapertools.com" in link.get("uri", "") for link in page.get_links()))
            self.assertTrue(all(page.rect.contains(fitz.Rect(word[:4])) for word in page.get_text("words")))

    def test_api_returns_the_same_dated_range_as_the_pdf(self):
        import app as studio

        sample = SAMPLES[0]
        self.addCleanup(studio.COMPETITOR_REPORT_CACHE.pop, sample[0], None)
        with patch.object(studio, "lookup", return_value=(sample_product(sample), None)), \
             patch.object(studio, "can_start_heavy", return_value=True), \
             patch.object(studio, "research_competitors", side_effect=lambda _: research(sample)), \
             patch("why_laser_comparison_poster._genuine_rival_photo", return_value=None):
            reply = studio.app.test_client().get("/api/competitors/2905?refresh=1")
        self.assertEqual(reply.status_code, 200)
        data = reply.get_json()
        draper = next(row for row in data["results"] if row["part_number"] == "72055")
        price_range = draper["retailer_price_range"]
        self.assertEqual(price_range["label"], "£9.00–£10.81 inc VAT")
        self.assertEqual({offer["seller"] for offer in price_range["sources"]},
                         {"White Rose Tools", "Ray Grahams"})
        self.assertIsNotNone(data["why_laser_pack"]["pdf_base64"])

    def test_8977_only_returns_tools_for_flare_nuts(self):
        product = {
            "part": "8977",
            "title": 'Flare Nut Torque Adaptor Set 3/8"D 10pc',
            "features": ['3/8"D x Bi-Hex (12pt) profile; length range: 68–76mm.',
                         "Sizes: 10mm through 19mm."],
        }
        signature = finder.tool_signature(product)
        self.assertEqual(signature["type"], "flare nut torque adaptor")
        self.assertEqual(signature["drive"], "3/8")
        self.assertTrue(any("crowfoot" in query for query in finder.search_queries(signature)))
        false_matches = [
            ('1/4" BSP Male Nut PCL Euro Coupling Adaptor (Sold Loose)',
             "https://www.drapertools.com/product/54415/"),
            ('1/8" BSP Male Nut PCL Euro Coupling Adaptor (Sold Loose)',
             "https://www.drapertools.com/product/54414/"),
            ("Adaptor nut [SMIG180V3.14L]", "https://www.sealey.co.uk/adapter-nut/"),
            ("Rivet Nut Adaptor Drill Powered [DRA02]", "https://www.sealey.co.uk/drill-rivet-nut/"),
        ]
        for title, url in false_matches:
            with self.subTest(title=title):
                self.assertIsNone(finder.match_status(signature, title))
                self.assertIsNone(finder.parse_product_page(
                    f"<html><h1>{title}</h1></html>".encode(), url, signature))
        for title in ['1/2" Drive Metric Flare Nut Crowfoot Set',
                      '3/8" Drive SAE Flare Nut Crowfoot Set',
                      '3/8" Drive Metric Flare Nut Crowfoot Wrench',
                      "Metric Flare Nut Spanner Set"]:
            self.assertIsNone(finder.match_status(signature, title), title)
        leads = [{"title": title, "url": url} for title, url in false_matches]
        with patch.object(finder, "rss_search", return_value=(leads, [])):
            report = finder.research_competitors(product, session=OfflineSources(), enable_ai=False)
        self.assertTrue(report["results"])
        self.assertEqual([row["part_number"] for row in report["results"]
                          if row["source_type"] == "manufacturer catalogue reference"],
                         ["SCHBM10H"])
        mac = next(row for row in report["results"] if row["part_number"] == "SCHBM10H")
        self.assertTrue(mac["image_url"])
        self.assertIsNone(mac["price_gbp"])
        self.assertIn("shorter geometry", mac["comparison_relationship"])
        self.assertFalse({row["url"] for row in report["results"]} &
                         {url for _, url in false_matches})

    def test_derived_adaptor_matches_need_the_functional_qualifiers(self):
        signature = finder.tool_signature({"title": "Coolant Vacuum Filling Adaptor"})
        self.assertEqual(signature["category_source"], "official-title-derived")
        self.assertIsNone(finder.match_status(signature, "Coolant Hose Adaptor"))
        self.assertIsNotNone(finder.match_status(signature, "Coolant Vacuum Filling Adapter"))

    def test_9519_manufacturer_list_price_from_exact_sealey_catalogue_entry(self):
        signature = finder.tool_signature({"title": "Foldable Magnetic Pad - 50th Anniversary"})
        content = b"""<h1>Magnetic Tool Pad 12kg Capacity [APMTP]</h1>
        <script type="application/ld+json">
        {"@type":"Product","name":"Magnetic Tool Pad 12kg Capacity [APMTP]","sku":"APMTP"}
        </script>"""
        source = "https://www.sealey.co.uk/magnetic-tool-pad-12kg-capacity-apmtp/"
        row = finder.parse_product_page(content, source, signature)
        self.assertEqual(row["manufacturer_list_prices"],
                         {"including": "£33.54 including VAT", "excluding": "£27.95 excluding VAT"})
        self.assertEqual(row["manufacturer_list_source"], source)
        self.assertEqual(row["manufacturer_list_checked_on"], "2026-12-09")
        self.assertIsNone(row["price_gbp"])
        wrong = finder.parse_product_page(content.replace(b'"sku":"APMTP"', b'"sku":"OTHER"'),
                                          source, signature)
        self.assertIsNone(wrong["manufacturer_list_prices"])
        report = {"results": [row, wrong],
                  "laser": {"part": "9519", "title": "Foldable Magnetic Pad"},
                  "checked_at_utc": "2026-12-09"}
        export = finder.report_csv(report).decode("utf-8-sig")
        self.assertIn("£33.54 including VAT", export)
        self.assertIn("No verified UK RRP", export)

    def test_competitor_table_includes_a_dedicated_rrp_column(self):
        from pathlib import Path

        source = Path(__file__).with_name("app.py").read_text()
        self.assertIn("<th>Manufacturer UK RRP</th><th>UK advertised price</th>", source)
        self.assertIn("rrp.including||rrp.excluding||rrp.unknown||'No verified UK RRP'", source)

    def test_manufacturer_rrp_detection_is_not_tied_to_a_brand_or_a_tool_family(self):
        from bs4 import BeautifulSoup

        scenarios = [
            ("https://www.drapertools.com/product/72055/",
             '<div class="productView-details"><div class="productView-price">'
             'Recommended retail price £20.00 including VAT</div></div>',
             {"including": "£20.00 including VAT"}),
            ("https://www.mactools.com/products/schbm10h",
             '<div class="product__info-container"><div class="price">RRP £150.00</div></div>',
             {"unknown": "£150.00 (VAT unconfirmed)"}),
            ("https://www.mactools.com/products/schbm10h",
             '<div class="product__info-container"><div class="price">MSRP $314.99</div></div>',
             {}),
            ("https://www.drapertools.com/product/72055/",
             '<div class="productView-details"><div class="productView-price">'
             'Our price £12 inc VAT</div></div><aside>RRP £40 inc VAT</aside>',
             {}),
            ("https://www.toolden.co.uk/example",
             '<div data-product-price>RRP £20.00 inc VAT</div>',
             None),
        ]
        for url, html, expected in scenarios:
            with self.subTest(url=url, expected=expected):
                self.assertEqual(finder._manufacturer_list_price(
                    BeautifulSoup(html, "html.parser"), url), expected)

    def test_6648_keeps_impact_sockets_and_finds_sealey_list_price(self):
        product = {"part": "6648", "title": 'Impact Socket Set 1/2"D 18pc',
                   "features": ["Metric sockets from 10mm to 32mm"]}
        signature = finder.tool_signature(product)
        self.assertEqual(signature["type"], "impact socket set")
        for wrong in ("Glow Plug Socket Set 3pc [SX4033]",
                      "Draper Glow Plug Socket Set (3 Piece)",
                      "Window Socket Set 6pc [SX0412]",
                      "Sealey Impact Socket Set 3/8 Sq Drive 32 Pieces",
                      '1/2" Drive Impact Socket Set SAE'):
            self.assertIsNone(finder.match_status(signature, wrong), wrong)
        self.assertIsNotNone(finder.match_status(
            signature, 'Draper HI-TORQ Impact Socket Set, 3/8" & 1/2" Sq. Dr. (32 Piece)'))
        report = finder.research_competitors(product, session=OfflineSources(), enable_ai=False)
        sealey = next(row for row in report["results"] if row["part_number"] == "AK5625M")
        self.assertEqual(sealey["manufacturer_list_prices"]["including"], "£94.74 including VAT")
        self.assertEqual(sealey["manufacturer_list_source"], sealey["product_url"])
        self.assertIsNone(sealey["price_gbp"])

    def test_laser_photo_and_rrp_are_returned_with_competitor_report(self):
        import base64
        import io
        from unittest.mock import MagicMock
        from PIL import Image
        import app as studio

        image_url = "https://www.lasertools.co.uk/items/large/2905.jpg"
        stream = io.BytesIO()
        Image.new("RGB", (120, 120), "blue").save(stream, "JPEG")
        download = MagicMock(status_code=200)
        download.__enter__.return_value = download
        download.iter_content.return_value = iter([stream.getvalue()])
        product = sample_product(SAMPLES[0])
        product.update(price="£25.00 including VAT", price_source=product["source"],
                       image_candidates=[image_url])
        report = research(SAMPLES[0])
        self.addCleanup(studio.COMPETITOR_REPORT_CACHE.pop, product["part"], None)
        with patch.object(studio, "lookup", return_value=(product, None)), \
             patch.object(studio, "can_start_heavy", return_value=True), \
             patch.object(studio, "research_competitors", return_value=report), \
             patch.object(studio.requests, "get", return_value=download) as fetch, \
             patch("why_laser_comparison_poster._genuine_rival_photo", return_value=None):
            response = studio.app.test_client().get("/api/competitors/2905?refresh=1")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["laser"]["price_source"], product["source"])
        self.assertEqual(data["laser"]["photo_source"], image_url)
        self.assertTrue(base64.b64decode(data["why_laser_pack"]["photo_base64"]).startswith(b"\xff\xd8"))
        fetch.assert_called_once()
        self.assertTrue(fetch.call_args.kwargs["stream"])

    def test_exact_model_enrichment_can_find_rrp_when_photo_and_retail_price_exist(self):
        product = sample_product(SAMPLES[0])
        signature = finder.tool_signature(product)
        official = "https://www.drapertools.com/product/72055/screwdriver-bit-set-100-piece/"
        url = "https://www.toolden.co.uk/p/draper-72055/"
        retailer = finder._build_result("Draper Screwdriver Bit Set 100 Piece", url,
                                        signature, sku="72055", price="15.00",
                                        image_url="https://www.toolden.co.uk/72055.jpg")
        manufacturer = finder._build_result("Draper Screwdriver Bit Set 100 Piece", official,
                                            signature, sku="72055")
        manufacturer.update(manufacturer_list_prices={"including": "£20.00 including VAT"},
                            manufacturer_list_source=official)
        import time
        with patch.object(finder, "rss_search",
                          return_value=([{"title": "Draper 72055", "url": official}], [])), \
             patch.object(finder, "_get_product_page", return_value=manufacturer):
            finder._enrich_retail_prices(signature, [retailer], OfflineSources(),
                                         deadline=time.monotonic() + 20)
        self.assertEqual(retailer["manufacturer_list_source"], official)
        self.assertEqual(retailer["manufacturer_list_prices"]["including"], "£20.00 including VAT")
        self.assertEqual(retailer["price_gbp"], "15.00")
