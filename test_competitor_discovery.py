import time
import unittest
from unittest.mock import patch

import requests

import competitor_finder as finder


class SourcesOffline:
    def get(self, *args, **kwargs):
        raise requests.Timeout("Fixture: sources unavailable")


class CompetitorDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("competitor_finder.find_index_candidates", return_value=[]))

    def test_all_five_catalogue_models_are_found_for_matching_bearing_tools(self):
        title = "Front Wheel Bearing Kit - for Mercedes-Benz Sprinter & VW Crafter"
        for part in ("9395", "12345"):
            with self.subTest(part=part):
                report = finder.research_competitors(
                    {"part": part, "title": title}, session=SourcesOffline(), enable_ai=False
                )
                self.assertTrue({"5596", "KL-0041-510", "02-00015", "V7133", "400 6199 10"}
                                <= {row["part_number"] for row in report["results"]})
                fag = next(row for row in report["results"] if row["part_number"] == "400 6199 10")
                self.assertEqual(fag["price_gbp"], "2272.00")
                self.assertEqual(fag["price_page_url"], "https://www.autodoc.co.uk/fag/2330781")
                self.assertIn("2026-12-01", fag["price_source"])

    def test_ball_joint_search_targets_other_makers_and_excludes_replacement_joints(self):
        signature = finder.tool_signature({"title": "Ball Joint Separator for JLR"})
        queries = finder.search_queries(signature)
        for maker in ("Sykes-Pickavant", "BGS Technic", "Hazet"):
            self.assertTrue(any(maker in query for query in queries))
        self.assertIsNotNone(finder.match_status(signature, "Hazet ball-joint puller"))
        self.assertIsNone(finder.match_status(signature, "Front upper ball joint for JLR"))

    def test_brand_metadata_and_result_diversity(self):
        signature = finder.tool_signature({"title": "Ball Joint Separator"})
        self.assertEqual(finder.detect_brand("Works with Sealey tools", explicit="Hazet"), "Hazet")
        rows = [finder._build_result(f"{brand} ball joint separator {sku}",
                                    f"https://www.toolden.co.uk/tool-{sku}/", signature,
                                    brand=brand, sku=sku)
                for brand, sku in (("Draper", "1000"), ("Draper", "1001"), ("Hazet", "1002"))]
        with patch.object(finder, "MAX_RESULTS", 2):
            self.assertEqual([row["brand"] for row in finder._distinct(rows)], ["Draper", "Hazet"])

    def test_work_light_with_fan_discovers_combined_products_and_labels_partial_matches(self):
        title = "Multi-Function Work Lamp with Built-in 3 Speed Fan"
        signature = finder.tool_signature({"title": title})
        self.assertEqual(signature["type"], "work light with fan")
        self.assertIsNone(finder.match_status(signature, "Cordless workshop fan"))
        partial = finder.match_status(signature, "Rechargeable LED Worklight")
        self.assertTrue(partial[0].startswith("Lighting-only alternative"))
        report = finder.research_competitors(
            {"part": "9476", "title": title}, session=SourcesOffline(), enable_ai=False
        )
        rows = {row["part_number"]: row for row in report["results"]}
        self.assertEqual(set(rows), {"SCF8WL", "RZ1290-PM"})
        self.assertTrue(all(row["price_gbp"] is None for row in rows.values()))

    def test_official_specs_supplement_search_and_partial_match_stays_labelled(self):
        product = {"title": "Cooling System Pressure Tester", "features": ["Up to 30 psi"]}
        signature = finder.tool_signature(product)
        self.assertTrue(any("30 psi" in query for query in finder.search_queries(signature)))
        self.assertTrue(any("UK" in query and "30 psi" not in query
                            for query in finder.search_queries(signature)))
        product = {
            "part": "9197", "title": "Under Bonnet Work Light",
            "source": "https://www.toolconnection.co.uk/products/9197",
            "price": "£30.00 including VAT",
        }
        signature = finder.tool_signature(product)
        row = finder._build_result("Sealey LED999 Rechargeable Work Light",
                                   "https://www.sealey.co.uk/worklight-led999/", signature,
                                   sku="LED999", price="55.00", vat="inc")
        self.assertIsNone(finder.match_status(signature, "Sealey Replacement Work Light Charger"))
        from why_choose_laser import build_why_choose_laser
        sheet = build_why_choose_laser(product, {"laser": {"part": "9197"},
                                      "checked_at_utc": "2026-12-07", "results": [row]})
        rival, = sheet["competitors"]
        self.assertIn("mounting", rival["comparison_relationship"])
        self.assertIn("like-for-like advantage is unverified", " ".join(rival["reasons_to_choose"]))
        self.assertNotIn("lower", " ".join(rival["reasons_to_choose"]))

    def test_penlight_models_are_found_by_family_when_search_is_blocked(self):
        for part in ("8597", "12345"):
            report = finder.research_competitors(
                {"part": part, "title": "Aluminium Rechargeable Penlight"},
                session=SourcesOffline(), enable_ai=False,
            )
            self.assertEqual({row["part_number"] for row in report["results"]},
                             {"LED126", "31098"})
        signature = finder.tool_signature({"title": "Rechargeable Penlight"})
        self.assertIsNotNone(finder.match_status(signature, "USB LED pen torch"))
        self.assertIsNone(finder.match_status(signature, "Replacement pen light charger"))

    def test_material_and_presentation_do_not_hide_other_tool_families(self):
        for original, rival in (("Compact Aluminium Magnetic Pickup Tool", "Magnetic Pickup Tool"),
                                ("Professional Heavy-Duty Oil Filter Pliers", "Oil Filter Pliers")):
            signature = finder.tool_signature({"title": original})
            self.assertIsNotNone(finder.match_status(signature, rival))
            self.assertNotIn("professional", finder.search_queries(signature)[0].lower())
            self.assertNotIn("aluminium", finder.search_queries(signature)[0].lower())

    def test_penlight_sheet_explains_runtime_and_confirmed_vat(self):
        from why_choose_laser import build_why_choose_laser
        from why_laser_comparison_poster import _comparison_rows
        product = {
            "part": "8597", "title": "Aluminium Rechargeable Penlight",
            "source": "https://www.toolconnection.co.uk/products/8597",
            "price": "£41.66 including VAT",
            "features": ["Working time: 2 - 4 hours; charging time: 2.5 - 3 hours."],
        }
        signature = finder.tool_signature(product)
        entry = finder.catalogue_references(signature["type"])[0]
        row = finder.parse_product_page(
            "<h1>Sealey LED126 Rechargeable Penlight</h1>"
            '<section class="productView-details"><div class="productView-price">'
            "<p>Now: £13.14 Inc. VAT</p><p>List Price: £17.94 Inc. VAT</p></div></section>",
            entry["url"], signature,
        )
        self.assertEqual((row["price_gbp"], row["vat_basis"]), ("13.14", "inc"))
        row["verified_specs"].update(entry["verified_specs"])
        sheet = build_why_choose_laser(product, {"laser": {"part": "8597"},
                                      "checked_at_utc": "2026-12-07", "results": [row]})
        rival, = sheet["competitors"]
        self.assertIn("up to 4 hours versus 2 hours", rival["reasons_to_choose"][0])
        self.assertEqual(rival["retailer_price"]["label"], "£13.14 inc VAT")
        price_row = _comparison_rows(rival)[1]
        self.assertEqual(price_row["laser"], "Retail price unverified")

    def test_catalogue_reference_families_work_for_other_part_numbers(self):
        cases = [
            ("Hose Clip Remover for Renault Espace", "VS1675", "Replacement hose clips"),
            ("Twin Head Extendable Breaker Bar", "AK7318", "Replacement breaker bar head"),
            ("Wheel Brush Set 3pc", "WW-RK3DG2", "Windscreen cleaning brush"),
            ("Air Pencil Engraver - 50th Anniversary", "SA96", "Air engraver replacement tip"),
            ("Contour Metal Polishing Set 5pc", "BGPW08", "Metal polish compound"),
        ]
        for title, model, unrelated in cases:
            with self.subTest(title=title):
                product = {"part": "12345", "title": title}
                self.assertIsNone(finder.match_status(finder.tool_signature(product), unrelated))
                report = finder.research_competitors(product, session=SourcesOffline(), enable_ai=False)
                self.assertIn(model, {row["part_number"] for row in report["results"]})

    def test_offset_drive_and_bit_family_results_when_public_search_is_blocked(self):
        cases = [
            ('Power Driver Extension Ratchet 3/8"D', {"TR38V1"}, "3/8 Drive Extension Bar"),
            ("90 Degree Power Tool Extension 3/8", {"TR38V1"}, "Cordless Ratchet"),
            ("Screwdriver Bit Set 32pc", {"82387", "05056440001"}, "Drill Bit Set 32pc"),
            ("Impact Driver Bit Set 28pc", {"05724"}, "Standard Screwdriver Bit Set"),
        ]
        for title, models, unrelated in cases:
            for part in ("9478", "12345"):
                with self.subTest(title=title, part=part):
                    product = {"part": part, "title": title}
                    self.assertIsNone(finder.match_status(finder.tool_signature(product), unrelated))
                    report = finder.research_competitors(product, session=SourcesOffline(), enable_ai=False)
                    self.assertEqual(models, {row["part_number"] for row in report["results"]})

    def test_ev_immobiliser_is_not_classified_from_charge_socket_description(self):
        for part in ("9303", "12345"):
            product = {
                "part": part, "title": "EVIP 2 - Electric Vehicle Immobiliser Plug for Type 2",
                "description": "Plugs into the Type 2 charge socket while the ignition is on.",
            }
            signature = finder.tool_signature(product)
            self.assertEqual(signature["type"], "EV immobiliser plug")
            for unrelated in ("Glow Plug Socket Set", "Socket Set 35 Piece",
                              "Type 2 EV charging plug", "EV immobiliser plug replacement adapter"):
                self.assertIsNone(finder.match_status(signature, unrelated))
            report = finder.research_competitors(product, session=SourcesOffline(), enable_ai=False)
            self.assertIn("DIABLo", {row["part_number"] for row in report["results"]})
        self.assertEqual(finder._derived_type("XYZ 2 - Ceramic Coating Thickness Tester"),
                         "ceramic coating thickness tester")

    def test_sealey_price_ignores_other_product_cards_and_list_only_metadata(self):
        url = "https://www.sealey.co.uk/aluminium-penlight-0-5w-led-led043/"
        signature = finder.tool_signature({"title": "Rechargeable Penlight"})
        html = """<h1>Sealey LED043 Aluminium Penlight</h1>
        <section class="productView-details"><div class="productView-price">
        <p>List Price: £11.94 Inc. VAT</p></div></section>
        <meta property="product:price:currency" content="GBP">
        <meta property="product:price:amount" content="11.94">
        <article><p>Now: £191.94 Inc. VAT</p><p>List Price: £200.00 Inc. VAT</p></article>"""
        row = finder.parse_product_page(html, url, signature)
        self.assertIsNone(row["price_gbp"])
        self.assertEqual(row["manufacturer_list_prices"], {"including": "£11.94 including VAT"})

    def test_exact_autodoc_offer_uses_our_price_instead_of_rrp(self):
        signature = finder.tool_signature({"title": "Front Wheel Bearing Tool"})
        html = """<h1>FAG 400 6199 10 wheel bearing mounting tool set</h1>
        <p>Our price: £2,272.00</p><p>Compared to RRP £4,164.18</p>
        <p>Price incl. 20% VAT</p><p>Condition: New</p>"""
        result = finder.parse_product_page(html, "https://www.autodoc.co.uk/fag/2330781", signature)
        self.assertEqual(result["price_gbp"], "2272.00")
        self.assertEqual(result["vat_basis"], "inc")
        self.assertIsNone(result["manufacturer_list_prices"])

    def test_generic_product_metadata_requires_gbp(self):
        signature = finder.tool_signature({"title": "Automotive brake bleeder"})
        html = """<h1>Sealey VS820 Brake Bleeder</h1>
        <meta property="product:price:currency" content="GBP">
        <meta property="product:price:amount" content="54.95">"""
        url = "https://www.toolden.co.uk/brake-bleeder-vs820/"
        self.assertEqual(finder.parse_product_page(html, url, signature)["price_gbp"], "54.95")
        self.assertIsNone(finder.parse_product_page(html.replace("GBP", "EUR"), url, signature)["price_gbp"])

    def test_why_laser_leads_with_price_and_specific_job_benefit(self):
        from why_choose_laser import build_why_choose_laser

        product = {"part": "9395", "title": "Front Wheel Bearing Kit for Sprinter and Crafter",
                   "source": "https://www.toolconnection.co.uk/products/9395",
                   "price": "£630.79 including VAT",
                   "features": ["Kit includes extraction & insertion clamshells."]}
        report = finder.research_competitors(product, session=SourcesOffline(), enable_ai=False)
        sheet = build_why_choose_laser(product, report)
        fag = next(row for row in sheet["competitors"] if row["part_number"] == "400 6199 10")
        self.assertIn("£1,641.21 lower", fag["reasons_to_choose"][0])
        self.assertTrue(any("both bearing removal and fitting" in r for r in fag["reasons_to_choose"]))

    def test_vehicle_specific_references_do_not_leak_into_other_applications(self):
        report = finder.research_competitors(
            {"part": "12345", "title": "Front Wheel Bearing Tool for Ford Transit"},
            session=SourcesOffline(), enable_ai=False,
        )
        self.assertFalse({"5596", "KL-0041-510", "02-00015", "V7133", "400 6199 10"}
                         & {row["part_number"] for row in report["results"]})

    def test_non_bearing_model_gets_exact_sku_price_from_uk_retailer(self):
        product = {"part": "12345", "title": "Automotive brake bleeder"}
        signature = finder.tool_signature(product)
        source = "https://www.sealey.co.uk/brake-bleeder-vs820/"
        wrong_url = "https://www.toolden.co.uk/brake-bleeder-vs820-1/"
        exact_url = "https://www.toolden.co.uk/brake-bleeder-vs820/"
        row = finder._build_result("Sealey VS820 Brake Bleeder", source, signature)
        exact_offer = finder._build_result(
            row["title"], exact_url, signature, price="54.95", vat="inc", sku="VS820",
        )
        hits = [{"title": "Sealey VS820-1 Brake Bleeder", "url": wrong_url},
                {"title": row["title"], "url": exact_url}]
        with patch.object(finder, "rss_search", return_value=(hits, [])) as search, \
                patch.object(finder, "_get_product_page", return_value=exact_offer) as fetch:
            finder._enrich_retail_prices(
                signature, [row], SourcesOffline(), deadline=time.monotonic() + 30
            )
        self.assertIn('"VS820"', search.call_args.kwargs["queries"][0])
        self.assertEqual(fetch.call_args.args[0], exact_url)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(row["url"], source)
        self.assertEqual(row["price_page_url"], exact_url)
        self.assertEqual(row["price_gbp"], "54.95")
        self.assertEqual(row["vat_basis"], "inc")


if __name__ == "__main__":
    unittest.main()
