import time
import unittest
from unittest.mock import patch

import requests

import competitor_finder as finder


class SourcesOffline:
    def get(self, *args, **kwargs):
        raise requests.Timeout("Fixture: sources unavailable")


class CompetitorDiscoveryTests(unittest.TestCase):
    def test_all_five_catalogue_models_are_found_for_matching_bearing_tools(self):
        title = "Front Wheel Bearing Kit - for Mercedes-Benz Sprinter & VW Crafter"
        for part in ("9395", "12345"):
            with self.subTest(part=part):
                report = finder.research_competitors(
                    {"part": part, "title": title}, session=SourcesOffline(), enable_ai=False
                )
                self.assertTrue({"5596", "KL-0041-510", "02-00015", "V7133", "400 6199 10"}
                                <= {row["part_number"] for row in report["results"]})
                self.assertTrue(all(not row["price_gbp"] for row in report["results"]))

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
