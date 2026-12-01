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
    pale = HexColor("#EBF4FB")
    page.setTitle(f"Laser Tools quantity offer {part}")
    margin = 36
    inner = width - 2 * margin
    gold = HexColor("#FFD139")

    def paragraph(value, x, top, max_width, size=12, bold=False, colour=navy):
        style = ParagraphStyle("offer", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size, leading=size*1.25, textColor=colour)
        item = Paragraph(escape(" ".join(str(value).split())), style)
        _, used = item.wrap(max_width, height)
        item.drawOn(page, x, top-used)
        return top-used

    page.setFillColor(navy)
    page.rect(0, height-106, width, 106, fill=1, stroke=0)
    page.setFillColor(gold)
    page.rect(0, height-109, width, 3, fill=1, stroke=0)
    paragraph("LASER TOOLS", margin, height-23, 240, 25, True, white)
    paragraph("WORKSHOP QUANTITY OFFER", margin, height-64, 320, 11, True, gold)
    logo = get_brand_image(terms["brand"])
    if logo is not None:
        page.setFillColor(white)
        page.roundRect(width-166, height-81, 130, 49, 5, fill=1, stroke=0)
        page.drawImage(ImageReader(logo), width-157, height-76, 112, 39,
                       preserveAspectRatio=True, anchor="c")

    y = paragraph("Prepared for " + terms["customer"], margin, height-127, inner, 12)
    title = product["title"][:200]
    y = paragraph(title, margin, y-11, inner, 23 if len(title) <= 100 else 13, True)
    y = paragraph(f"LASER PART {part}", margin, y-8, inner, 10, True, blue)

    offer_top = y-17
    offer_width = 230 if photo else inner
    offer_x = width-margin-offer_width
    offer_bottom = offer_top-165
    if photo:
        page.setFillColor(pale)
        page.roundRect(margin, offer_bottom, inner-offer_width-14, 165, 8, fill=1, stroke=0)
        page.drawImage(ImageReader(io.BytesIO(photo)), margin+10, offer_bottom+9,
                       inner-offer_width-34, 147, preserveAspectRatio=True, anchor="c")
    page.setFillColor(navy)
    page.roundRect(offer_x, offer_bottom, offer_width, 165, 8, fill=1, stroke=0)
    paragraph(f"ORDER {terms['quantity']:,} {'UNIT' if terms['quantity'] == 1 else 'UNITS'}",
              offer_x+17, offer_top-19, offer_width-34, 15, True, gold)
    paragraph(f"£{terms['unit']:,.2f}", offer_x+17, offer_top-50, offer_width-34,
              36 if terms["unit"] < 100000 else 30, True, white)
    paragraph("PER UNIT EX VAT", offer_x+18, offer_top-109, offer_width-36, 11, True, white)

    y = offer_bottom-19
    features = [str(detail)[:120] for detail in (product.get("features") or [])[:2] if detail]
    if features:
        y = paragraph("PRODUCT HIGHLIGHTS", margin, y, inner, 10, True, blue)-7
        for detail in features:
            y = paragraph("• " + detail, margin, y, inner, 11)-4
        y -= 8
    y = paragraph("ORDER TOTAL", margin, y, inner, 10, True, blue)-12
    rows = [
        ("Subtotal ex VAT", f'£{terms["subtotal"]:,.2f}'),
        (f'VAT ({terms["vat_rate"]:g}%)', f'£{terms["vat"]:,.2f}'),
        ("Total inc VAT", f'£{terms["total"]:,.2f}'),
    ]
    for index, (label, value) in enumerate(rows):
        total = index == len(rows)-1
        page.setFillColor(navy if total else pale)
        page.rect(margin, y-23, inner, 31, fill=1, stroke=0)
        page.setFillColor(white if total else navy)
        page.setFont("Helvetica-Bold" if total else "Helvetica", 15 if total else 12)
        page.drawString(margin+13, y-11, label)
        page.drawRightString(width-margin-13, y-11, value)
        y -= 32
    if terms["notes"]:
        y = paragraph("DELIVERY / OFFER NOTES", margin, y-10, inner, 10, True, blue)
        paragraph(terms["notes"], margin, y-6, inner, 11 if len(terms["notes"]) < 160 else 9)
    page.save()
    output.seek(0)
    return output
