import base64
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup

import fitz
from PIL import Image

import app as studio


class CustomerCampaignTests(unittest.TestCase):
    def setUp(self):
        self.client = studio.app.test_client()
        self.form = {"quantity": "12", "unit_price": "8.00", "vat_rate": "20",
                     "customer": "Example Garage", "notes": "Contact us to confirm delivery",
                     "publish": True, "email": "sales@example.org",
                     "video": "https://youtu.be/q72ppo9INxg"}

    def test_poster_and_mobile_offer_for_any_part_with_owner_only_creation(self):
        photo = io.BytesIO()
        Image.new("RGB", (120, 90), "navy").save(photo, format="JPEG")
        record = {"title": "Workshop tool", "features": ["Verified application"],
                  "source": "https://www.toolconnection.co.uk/products/example"}
        password = "test-owner"
        auth = {"Authorization": "Basic " + base64.b64encode(f"ben:{password}".encode()).decode()}
        with tempfile.TemporaryDirectory() as folder, \
             patch("customer_campaign.OFFER_FOLDER", Path(folder)), \
             patch.dict(studio.environ, {"STUDIO_OWNER_PASSWORD_SHA256": hashlib.sha256(password.encode()).hexdigest(),
                                         "RENDER_EXTERNAL_URL": "https://studio.example.org"}), \
             patch.object(studio, "can_start_heavy", return_value=True), \
             patch.object(studio, "lookup", return_value=(record, photo.getvalue())) as lookup:
            url = "/api/customer-campaign/5658"
            self.assertEqual(self.client.post(url, json=self.form).status_code, 401)
            response = self.client.post(url, json={**self.form, "rep_name": "Ben & Co",
                                                   "whatsapp": "+44 7700 900123"}, headers=auth)
            self.assertEqual(response.status_code, 200, response.get_json())
            data = response.get_json()
            self.assertTrue(data["url"].startswith("https://studio.example.org/offer/"))
            lookup.assert_called_once_with("5658", text_only=True)
            with fitz.open(stream=base64.b64decode(data["pdf"]), filetype="pdf") as pdf:
                self.assertIn("£115.20", pdf[0].get_text())
                self.assertEqual(len(pdf[0].get_images()), 2)
                self.assertIn(data["url"], [link["uri"] for link in pdf[0].get_links()])
            public_url = urlsplit(data["url"]).path
            public = self.client.get(public_url)
            self.assertEqual(public.status_code, 200)
            for value in ("5658", "£115.20", "mailto:sales@example.org",
                          "Watch product demo", "data:image/jpeg;base64"):
                self.assertIn(value, public.get_data(as_text=True))
            page = BeautifulSoup(public.get_data(as_text=True), "html.parser")
            mailto = urlsplit(page.select_one('a[href^="mailto:"]')["href"])
            self.assertEqual(mailto.path, "sales@example.org")
            self.assertNotIn("+", mailto.query)
            draft = parse_qs(mailto.query)
            reference = page.select_one("h1 + p").get_text().split("Offer ")[1]
            self.assertRegex(reference, r"^LPS-[0-9A-F]{12}$")
            self.assertEqual(draft["subject"], [f"Laser trade offer enquiry — part 5658 ({reference})"])
            self.assertIn(
                "I'm interested in the Laser Tools offer for part 5658 (Workshop tool) for 12 units at £8.00 per unit ex VAT.",
                draft["body"][0],
            )
            self.assertIn("availability and delivery times", draft["body"][0])
            whatsapp = urlsplit(page.select_one('a[href^="https://wa.me/"]')["href"])
            self.assertEqual(whatsapp.path, "/447700900123")
            self.assertEqual(parse_qs(whatsapp.query)["text"], draft["body"])
            self.assertTrue(draft["body"][0].startswith("Hi Ben & Co,"))
            updated = self.client.get(public_url, query_string={"quantity": 24})
            self.assertEqual(updated.status_code, 200)
            updated_page = BeautifulSoup(updated.get_data(as_text=True), "html.parser")
            self.assertIn("£230.40", updated_page.get_text())
            self.assertEqual(updated_page.select_one('input[name="quantity"]')["value"], "24")
            for selector, parameter in (('a[href^="mailto:"]', "body"),
                                        ('a[href^="https://wa.me/"]', "text")):
                query = parse_qs(urlsplit(updated_page.select_one(selector)["href"]).query)
                self.assertIn("24 units at £8.00 per unit ex VAT", query[parameter][0])
                self.assertIn(reference, query[parameter][0])
            for bad_quantity in ("11", "12.5", "1000000"):
                self.assertEqual(self.client.get(public_url, query_string={"quantity": bad_quantity}).status_code, 400)
            self.assertEqual(self.client.get(public_url).status_code, 200)
            self.assertEqual(self.client.get("/").status_code, 401)
            self.assertEqual(lookup.call_count, 1)
            with patch("customer_campaign.time.time", return_value=10**12):
                self.assertEqual(self.client.get(public_url).status_code, 404)

    def test_publication_and_reviewed_video_validation(self):
        with patch.object(studio, "lookup") as lookup:
            for invalid in ({"publish": False}, {"video": "https://youtube.example/watch?v=aaaaaaaaaaa"},
                            {"email": "a@example.org?cc=other"}, {"whatsapp": "07700 900123"},
                            {"whatsapp": "+447700900123?text=other"}):
                response = self.client.post("/api/customer-campaign/9395",
                                            json={**self.form, **invalid})
                self.assertEqual(response.status_code, 400)
        lookup.assert_not_called()

    def test_existing_offer_keeps_email_without_whatsapp(self):
        offer = {"part": "5658", "title": "Workshop tool", "quantity": "1 unit",
                 "email": "sales@example.org"}
        with patch.object(studio, "read_offer", return_value=offer):
            response = self.client.get("/offer/existing")
        page = BeautifulSoup(response.get_data(as_text=True), "html.parser")
        self.assertIsNotNone(page.select_one('a[href^="mailto:"]'))
        self.assertIsNone(page.select_one('a[href^="https://wa.me/"]'))

    def test_quote_form_has_opt_in_sharing_and_routes_old_bookmarks(self):
        page = BeautifulSoup(studio.V7_HOME_PAGE, "html.parser")
        self.assertFalse(page.select('[href="#customerCampaignWorkspace"]'))
        self.assertTrue(page.select('[href="#quantityQuoteWorkspace"]'))
        quote, = page.select("#quantityQuoteWorkspace form")
        self.assertEqual(len(quote.select('[name="part"]')), 1)
        self.assertFalse(quote.select_one('[name="share_offer"]').has_attr("checked"))
        fields = quote.select_one("#shareOfferFields")
        self.assertTrue(fields.has_attr("disabled"))
        self.assertTrue(fields.has_attr("hidden"))
        self.assertIsNotNone(fields.select_one('[name="publish"][required]'))
        self.assertIn("hash==='customerCampaignWorkspace'?'quantityQuoteWorkspace'", studio.V7_HOME_PAGE)
