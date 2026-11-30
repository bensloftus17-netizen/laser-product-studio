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
        self.assertIn("No like-for-like advantage verified", reasons[0])
        self.assertFalse(any("lower" in reason for reason in reasons))

    def test_discovery_leaves_room_for_a_second_manufacturer(self):
        signature = {"type": "fixture"}
        hits = [
            {"title": "Fixture", "url": f"https://first.example/product/{i}"}
            for i in range(competitor_finder.MAX_PAGES + 1)
        ]
        other = "https://second.example/product/one"
        with patch.object(competitor_finder, "catalogue_references", return_value=[]), \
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
