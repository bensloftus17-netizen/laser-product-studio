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
    subtotal = int(quantity) * Decimal(unit)
    vat = (subtotal * Decimal(vat_rate) / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {"quantity": int(quantity), "unit": Decimal(unit), "vat_rate": Decimal(vat_rate),
            "subtotal": subtotal, "vat": vat, "total": subtotal + vat,
            "brand": brand, "customer": customer, "notes": notes}


def quote_pdf(part, product, terms, photo=None):
    output = io.BytesIO()
    page = Canvas(output, pagesize=A4)
    width, height = A4
    navy = HexColor("#0A2541")
    blue = HexColor("#096BB0")
    page.setTitle(f"Laser Tools quantity offer {part}")
    margin = 36
    inner = width - 2 * margin
    gold = HexColor("#FFC72C")
    red = HexColor("#C81E2C")

    def paragraph(value, x, top, max_width, size=12, bold=False, colour=navy):
        style = ParagraphStyle("offer", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size, leading=size*1.25, textColor=colour)
        item = Paragraph(escape(" ".join(str(value).split())), style)
        _, used = item.wrap(max_width, height)
        item.drawOn(page, x, top-used)
        return top-used

    paragraph("LASER TOOLS", margin, height-31, 255, 26, True, navy)
    logo = get_brand_image(terms["brand"])
    if logo is not None:
        page.drawImage(ImageReader(logo), width-149, height-63, 112, 32,
                       preserveAspectRatio=True, anchor="e")
    page.setStrokeColor(HexColor("#D3E1EE"))
    page.line(margin, height-76, width-margin, height-76)

    paragraph("SPECIAL OFFER!", margin, height-94, inner, 30, True, red)
    y = paragraph("PREPARED FOR " + terms["customer"], margin, height-139, inner, 10, True, blue)
    title = product["title"][:200]
    y = paragraph(title, margin, y-10, inner, 27 if len(title) <= 70 else 14, True)
    y = paragraph(f"LASER PART {part}", margin, y-8, inner, 10, True, blue)

    if photo:
        photo_height = 207 if len(title) <= 70 and len(terms["customer"]) <= 60 else 76
        photo_bottom = y-photo_height-9
        page.drawImage(ImageReader(io.BytesIO(photo)), margin+12, photo_bottom+3,
                       inner-24, photo_height-6, preserveAspectRatio=True, anchor="c")
        y = photo_bottom
    offer_top = y-13
    offer_bottom = offer_top-85
    page.setFillColor(navy)
    page.roundRect(margin, offer_bottom, inner, 85, 25, fill=1, stroke=0)
    units = "UNIT" if terms["quantity"] == 1 else "UNITS"
    paragraph(f"ORDER {terms['quantity']:,} {units}", margin+23, offer_top-27,
              186, 15 if terms["quantity"] > 999 else 20, True, white)
    page.setStrokeColor(HexColor("#48627D"))
    page.line(margin+208, offer_bottom+18, margin+208, offer_top-18)
    paragraph(f"£{terms['unit']:,.2f}", margin+228, offer_top-8, inner-247,
              38 if terms["unit"] < 100000 else 31, True, gold)
    paragraph("PER UNIT EX VAT", margin+231, offer_top-58, inner-250, 10, True, white)

    y = offer_bottom-19
    features = [str(detail)[:120] for detail in (product.get("features") or [])[:2] if detail]
    if features:
        y = paragraph("PRODUCT DETAILS", margin, y, inner, 10, True, blue)-7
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
    y -= 54
    if terms["notes"]:
        y = paragraph("DELIVERY / OFFER NOTES", margin, y-10, inner, 10, True, blue)
        paragraph(terms["notes"], margin, y-6, inner, 11 if len(terms["notes"]) < 160 else 9)
    page.save()
    output.seek(0)
    return output
