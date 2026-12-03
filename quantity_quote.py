"""Single-product quantity quotes using verified catalogue details."""
import io
import re
from decimal import Decimal, ROUND_HALF_UP
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from brand_assets import BRAND_LABELS, get_brand_image


def quote_totals(quantity, unit_price, vat_rate):
    subtotal = quantity * unit_price
    vat = (subtotal * vat_rate / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {"subtotal": subtotal, "vat": vat, "total": subtotal + vat}


def quote_terms(form):
    quantity = str(form.get("quantity", "")).strip()
    unit = str(form.get("unit_price", "")).strip()
    vat_rate = str(form.get("vat_rate", "")).strip()
    if not re.fullmatch(r"[1-9][0-9]{0,5}", quantity):
        raise ValueError("Enter a whole quantity from 1 to 999,999.")
    if not re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,2})?", unit) or Decimal(unit) <= 0:
        raise ValueError("Enter a positive unit price in pounds with up to two decimal places.")
    if not re.fullmatch(r"[0-9]{1,2}(?:\.[0-9]{1,2})?", vat_rate):
        raise ValueError("Enter the VAT rate as a percentage with up to two decimal places.")
    brand = form.get("brand", "none")
    if not isinstance(brand, str) or brand not in BRAND_LABELS:
        raise ValueError("Choose an available logo.")
    if brand != "none" and form.get("brand_approved") is not True:
        raise ValueError("Confirm you have approval to use the logo.")
    customer = str(form.get("customer", "")).strip()
    notes = str(form.get("notes", "")).strip()
    if not customer or len(customer) > 100 or len(notes) > 280:
        raise ValueError("Enter a customer name and keep the offer notes within 280 characters.")
    quantity, unit, vat_rate = int(quantity), Decimal(unit), Decimal(vat_rate)
    return {"quantity": quantity, "unit": unit, "vat_rate": vat_rate,
            **quote_totals(quantity, unit, vat_rate),
            "brand": brand, "customer": customer, "notes": notes}


def quote_pdf(part, product, terms, photo=None, *, offer_url=None):
    output = io.BytesIO()
    page = Canvas(output, pagesize=A4)
    width, height = A4
    navy = HexColor("#0A2541")
    blue = HexColor("#096BB0")
    page.setTitle(f"Laser Tools quantity offer {part}")
    margin = 36
    inner = width - 2 * margin
    gold = HexColor("#FFC72C")
    panel_blue = HexColor("#144975")

    def paragraph(value, x, top, max_width, size=12, bold=False, colour=navy):
        style = ParagraphStyle("offer", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size, leading=size*1.25, textColor=colour)
        item = Paragraph(escape(" ".join(str(value).split())), style)
        _, used = item.wrap(max_width, height)
        item.drawOn(page, x, top-used)
        return top-used

    # A single dark header keeps the offer readable across a trade stand.
    page.setFillColor(navy)
    page.rect(0, height-153, width, 153, fill=1, stroke=0)
    paragraph("LASER TOOLS", margin, height-23, 255, 25, True, white)
    logo = get_brand_image(terms["brand"])
    if logo is not None:
        page.setFillColor(white)
        page.roundRect(width-119, height-61, 83, 46, 5, fill=1, stroke=0)
        page.drawImage(ImageReader(logo), width-114, height-57, 73, 38,
                       preserveAspectRatio=True, anchor="c")
    page.setStrokeColor(panel_blue)
    page.line(margin, height-71, width-margin, height-71)
    paragraph("SPECIAL OFFER!", margin, height-82, inner if not offer_url else inner-96,
              46 if not offer_url else 39, True, gold)
    if offer_url:
        import qrcode
        qr = qrcode.make(offer_url).convert("RGB")
        page.drawImage(ImageReader(qr), width-108, height-146, 72, 72)
        page.linkURL(offer_url, (width-108, height-146, width-36, height-74), relative=0)
        paragraph("SCAN TO VIEW", width-208, height-127, 95, 8, True, white)
    page.setFillColor(panel_blue)
    page.rect(0, height-157, width, 4, fill=1, stroke=0)

    y = paragraph("TRADE OFFER FOR " + terms["customer"], margin, height-174, inner, 10, True, blue)
    title = product["title"][:200]
    y = paragraph(title, margin, y-6, inner, 25 if len(title) <= 70 else 13, True)
    y = paragraph(f"LASER PART {part}", margin, y-6, inner, 10, True, blue)

    if photo:
        photo_height = 230 if len(title) <= 70 and len(terms["customer"]) <= 60 else 64
        photo_bottom = y-photo_height-6
        page.drawImage(ImageReader(io.BytesIO(photo)), margin, photo_bottom,
                       inner, photo_height, preserveAspectRatio=True, anchor="c")
        y = photo_bottom

    offer_top = y-10
    offer_bottom = offer_top-90
    page.setFillColor(gold)
    page.roundRect(margin, offer_bottom, inner, 90, 7, fill=1, stroke=0)
    units = "UNIT" if terms["quantity"] == 1 else "UNITS"
    paragraph(f"ORDER {terms['quantity']:,} {units}", margin+20, offer_top-27,
              192, 16 if terms["quantity"] > 999 else 22, True)
    page.setStrokeColor(HexColor("#BC8B19"))
    page.line(margin+211, offer_bottom+17, margin+211, offer_top-17)
    paragraph(f"£{terms['unit']:,.2f}", margin+229, offer_top-3, inner-247,
              45 if terms["unit"] < 100000 else 35, True)
    paragraph("PER UNIT EX VAT", margin+232, offer_top-60, inner-250, 11, True)

    y = offer_bottom-16
    features = [str(detail)[:120] for detail in (product.get("features") or [])[:2] if detail]
    if features:
        y = paragraph("PRODUCT DETAILS", margin, y, inner, 10, True, blue)-4
        for detail in features:
            y = paragraph("• " + detail, margin, y, inner, 11)-4
        y -= 8
    rows = [
        ("Subtotal ex VAT", f'£{terms["subtotal"]:,.2f}'),
        (f'VAT ({terms["vat_rate"]:g}%)', f'£{terms["vat"]:,.2f}'),
        ("Total inc VAT", f'£{terms["total"]:,.2f}'),
    ]
    column = (inner-12)/3
    page.setStrokeColor(HexColor("#D3E1EE"))
    page.line(margin, y, width-margin, y)
    for index, (label, value) in enumerate(rows):
        total = index == len(rows)-1
        x = margin + index*(column+6)
        colour = blue if total else navy
        paragraph(label, x+10, y-8, column-20, 10, True, colour)
        paragraph(value, x+10, y-26, column-20, 15 if len(value) < 15 else 12, True, colour)
    y -= 49
    if terms["notes"]:
        y = paragraph("DELIVERY / OFFER NOTES", margin, y-10, inner, 10, True, blue)
        paragraph(terms["notes"], margin, y-6, inner, 11 if len(terms["notes"]) < 160 else 9)
    page.save()
    output.seek(0)
    return output
