import unittest
from unittest.mock import patch

import competitor_finder
from why_choose_laser import _laser_reasons
from why_laser_comparison_poster import _takeaway


class StudioComparisonRegressions(unittest.TestCase):
    def test_sheet_leads_with_verified_price_and_capacity_advantages(self):
        reasons = _laser_reasons(
            "£40.00 including VAT", "£50.00 including VAT", [],
            [{"attribute": "Fluid capacity", "laser": "3 litres",
              "competitor": "2L"}],
        )
        message = _takeaway({}, {"reasons_to_choose": reasons})
        self.assertIn("£10.00 lower", message)
        self.assertIn("3 L versus 2 L", message)

    def test_different_vat_basis_and_missing_specs_do_not_create_advantage(self):
        reasons = _laser_reasons(
            "£40.00 excluding VAT", "£50.00 including VAT",
            ["Works with standard fittings"],
        )
        self.assertIn("Laser publishes: Works with standard fittings.", reasons)
        self.assertFalse(any("lower" in reason for reason in reasons))

    def test_discovery_leaves_room_for_a_second_manufacturer(self):
        signature = competitor_finder.tool_signature({"title": "Fixture for workshop use"})
        hits = [
            {"title": "Fixture", "url": f"https://www.sealey.co.uk/product/{i}"}
            for i in range(competitor_finder.MAX_PAGES + 1)
        ]
        other = "https://www.drapertools.com/product/one"
        with patch.object(competitor_finder, "catalogue_references", return_value=[]), \
             patch.object(competitor_finder, "find_index_candidates", return_value=[]), \
             patch.object(competitor_finder, "rss_search", return_value=(hits, [])), \
             patch.object(competitor_finder, "html_search",
                          return_value=[{"title": "Fixture", "url": other}]) as html, \
             patch.object(competitor_finder, "match_status", return_value=True), \
             patch.object(competitor_finder, "_get_product_page",
                          return_value={"title": "Fixture"}) as page:
            competitor_finder.keyless_discovery(signature)
        html.assert_called_once()
        self.assertIn(other, [call.args[0] for call in page.call_args_list])
        self.assertLessEqual(page.call_count, competitor_finder.MAX_PAGES)


class InsulatedScrewdriverComparisonTests(unittest.TestCase):
    def test_laser_dual_vat_list_price_uses_the_explicit_inclusive_amount(self):
        from app import manufacturer_price_from_html

        self.assertEqual(manufacturer_price_from_html(
            "<h5>List Price: £118.12 ex VAT £141.74 inc VAT</h5>"),
            "£141.74 including VAT")


    def test_9502_compares_complete_sets_and_explains_included_star_sizes(self):
        from competitor_catalogue import catalogue_references
        from why_choose_laser import build_why_choose_laser

        product = {
            "part": "9502",
            "title": "Interchangeable VDE Star SlimBit Screwdriver - 6 bits",
            "source": "https://lasertools.toolconnection.co.uk/product/9502/Interchangeable-VDE-Star-SlimBit-Screwdriver-6-bits",
            "features": ["Sizes: T8, T9, T10, T15, T20 & T25. Shaft length: 55mm shaft."],
        }
        signature = competitor_finder.tool_signature(product)
        self.assertEqual(signature["type"], "insulated interchangeable screwdriver set")
        self.assertIsNone(competitor_finder.match_status(
            signature, "VDE Torx screwdriver fixed blade"))
        self.assertIsNone(competitor_finder.match_status(
            signature, "VDE interchangeable screwdriver replacement bit"))
        entries = catalogue_references(signature["type"])
        rows = [competitor_finder._catalogue_snapshot_result(entry, signature)
                for entry in entries]
        self.assertTrue(all(rows))
        self.assertEqual({row["brand"]: row["price_gbp"] for row in rows},
                         {"Wiha": "55.99", "Wera": "133.50"})
        self.assertTrue(all(row["vat_basis"] == "inc" and row["price_page_url"]
                            and row["image_url"] for row in rows))
        self.assertTrue(all("2026-11-30" in row["price_source"] for row in rows))
        sheet = build_why_choose_laser(product, {
            "laser": {"part": "9502"},
            "checked_at_utc": "2026-11-30T11:00:00+00:00",
            "results": rows,
        })
        by_brand = {rival["brand"]: " ".join(rival["reasons_to_choose"])
                    for rival in sheet["competitors"]}
        wiha = next(rival for rival in sheet["competitors"] if rival["brand"] == "Wiha")
        self.assertEqual(wiha["retailer_price"]["label"], "£55.99–£95.92 inc VAT")
        self.assertEqual([source["seller"] for source in wiha["retailer_price"]["sources"]],
                         ["PrimeTools", "RS"])
        self.assertIn("without buying separate star bits", by_brand["Wiha"])
        from why_choose_laser import _retail_price_comparison
        self.assertIn("£45.82–£85.75 higher",
                      _retail_price_comparison("£141.74 including VAT", wiha["retailer_price"]))
        self.assertIsNone(_retail_price_comparison("£118.12 excluding VAT", wiha["retailer_price"]))
        self.assertIn("6 star sizes", by_brand["Wiha"])
        self.assertIn("T8, T9", by_brand["Wera"])
        self.assertTrue(all(rival["manufacturer_rrp"] is None
                            for rival in sheet["competitors"]))

    def test_discovery_uses_catalogue_urls_even_when_search_finds_nothing(self):
        signature = competitor_finder.tool_signature({
            "title": "Interchangeable VDE Star SlimBit Screwdriver - 6 bits",
        })
        with patch.object(competitor_finder, "rss_search", return_value=([], [])), \
             patch.object(competitor_finder, "find_index_candidates", return_value=[]), \
             patch.object(competitor_finder, "html_search", return_value=[]), \
             patch.object(competitor_finder, "_get_product_page", return_value=None):
            results, _ = competitor_finder.keyless_discovery(signature)
        self.assertEqual({row["brand"] for row in results}, {"Wiha", "Wera"})

    def test_official_page_uses_product_features_instead_of_store_menu(self):
        from app import parse_html
        html = """
        <ul><li>Cutting and drilling trade tools across multiple product categories</li>
        <li>Measuring and marking tools for all workshop departments</li></ul>
        <main><h1>Interchangeable VDE Star SlimBit Screwdriver</h1>
        <div id="pills-EN"><ul><li>Sizes: T8, T9, T10, T15, T20 &amp; T25.</li></ul></div></main>
        """
        product = parse_html(html, "9502", "https://www.lasertools.co.uk/product/9502/demo")
        self.assertEqual(product["features"], ["Sizes: T8, T9, T10, T15, T20 & T25."])
