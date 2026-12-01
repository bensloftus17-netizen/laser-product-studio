import io
import unittest
from unittest.mock import patch

import fitz
from PIL import Image

import app as studio


class QuantityQuoteTests(unittest.TestCase):
    def setUp(self):
        self.client = studio.app.test_client()
        self.details = {"quantity": "12", "unit_price": "8.00", "vat_rate": "20",
                        "customer": "Example Garage", "notes": "Delivery Friday"}

    def test_private_pdf_uses_agreed_price_and_catalogue_photo(self):
        image = io.BytesIO()
        Image.new("RGB", (100, 60), "navy").save(image, format="JPEG")
        product = {"title": "Workshop knife", "features": ["Compact design"],
                   "price": "£999.99"}
        with patch.object(studio, "can_start_heavy", return_value=True), \
             patch.object(studio, "lookup", return_value=(product, image.getvalue())) as lookup:
            response = self.client.post("/api/quantity-quote/5658", json=self.details)
        lookup.assert_called_once_with("5658", text_only=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/pdf")
        self.assertIn("LASER_5658_Quantity_Quote.pdf", response.headers["Content-Disposition"])
        self.assertIn("no-store", response.headers["Cache-Control"])
        with fitz.open(stream=response.data, filetype="pdf") as pdf:
            self.assertEqual(len(pdf), 1)
            self.assertTrue(pdf[0].get_images())
            text = pdf[0].get_text()
            for expected in ("Example Garage", "Workshop knife", "5658", "£8.00",
                             "£96.00", "£19.20", "£115.20", "Delivery Friday"):
                self.assertIn(expected, text)
            self.assertNotIn("£999.99", text)

    def test_long_customer_details_fit_on_one_offer_sheet(self):
        from quantity_quote import quote_pdf, quote_terms

        image = io.BytesIO()
        Image.new("RGB", (100, 60), "navy").save(image, format="JPEG")
        terms = quote_terms({**self.details, "customer": "W" * 100,
                             "quantity": "999999", "unit_price": "999999.99",
                             "notes": "W" * 270 + " End note"})
        product = {"title": "W" * 200, "features": ["W" * 120] * 2}
        rendered = quote_pdf("5658", product, terms, image.getvalue())
        with fitz.open(stream=rendered.getvalue(), filetype="pdf") as pdf:
            self.assertEqual(len(pdf), 1)
            self.assertIn("Total inc VAT", pdf[0].get_text())
            self.assertIn("End note", pdf[0].get_text())

    def test_invalid_quantity_and_unapproved_logo_fail_before_lookup(self):
        with patch.object(studio, "lookup") as lookup:
            for invalid in ({"quantity": "1.5"}, {"unit_price": "0"},
                            {"brand": "gsf", "brand_approved": False}):
                response = self.client.post("/api/quantity-quote/5658",
                                            json={**self.details, **invalid})
                self.assertEqual(response.status_code, 400)
        lookup.assert_not_called()

    def test_quote_does_not_start_during_artwork(self):
        with patch.object(studio, "lookup") as lookup:
            studio.CAMPAIGN_RENDER_SLOT.acquire()
            try:
                response = self.client.post("/api/quantity-quote/5658", json=self.details)
            finally:
                studio.CAMPAIGN_RENDER_SLOT.release()
        self.assertEqual(response.status_code, 429)
        lookup.assert_not_called()
