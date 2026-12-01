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

    page.setFillColor(blue)
    page.rect(0, height-70, width, 70, fill=1, stroke=0)
    paragraph("LASER TOOLS", margin, height-19, 255, 25, True, white)
    logo = get_brand_image(terms["brand"])
    if logo is not None:
        page.setFillColor(white)
        page.roundRect(width-178, height-57, 142, 44, 5, fill=1, stroke=0)
        page.drawImage(ImageReader(logo), width-171, height-53, 128, 36,
                       preserveAspectRatio=True, anchor="c")

    page.setFillColor(red)
    page.rect(0, height-137, width, 67, fill=1, stroke=0)
    page.setFillColor(gold)
    edge = page.beginPath()
    edge.moveTo(width-122, height-137)
    edge.lineTo(width-68, height-70)
    edge.lineTo(width, height-70)
    edge.lineTo(width, height-137)
    edge.close()
    page.drawPath(edge, fill=1, stroke=0)
    paragraph("SPECIAL OFFER!", margin, height-78, inner-100, 39, True, white)

    y = paragraph("TRADE OFFER FOR " + terms["customer"], margin, height-153, inner, 11, True, blue)
    title = product["title"][:200]
    y = paragraph(title, margin, y-7, inner, 27 if len(title) <= 70 else 13, True)
    y = paragraph(f"LASER PART {part}", margin, y-7, inner, 10, True, blue)

    offer_top = y-12
    offer_bottom = offer_top-104
    flag = page.beginPath()
    flag.moveTo(margin, offer_bottom+31)
    flag.lineTo(margin+205, offer_bottom+43)
    flag.lineTo(margin+213, offer_top-18)
    flag.lineTo(margin, offer_top-31)
    flag.lineTo(margin+9, offer_top-49)
    flag.close()
    page.setFillColor(navy)
    page.drawPath(flag, fill=1, stroke=0)
    units = "UNIT" if terms["quantity"] == 1 else "UNITS"
    paragraph(f"ORDER {terms['quantity']:,} {units}", margin+18, offer_top-39,
              182, 16 if terms["quantity"] > 999 else 19, True, white)

    bubble_left = margin+218
    bubble_right = width-margin
    bubble_centre = (bubble_left+bubble_right)/2
    page.setFillColor(gold)
    tail = page.beginPath()
    tail.moveTo(bubble_left+57, offer_bottom+19)
    tail.lineTo(bubble_left+34, offer_bottom-2)
    tail.lineTo(bubble_left+104, offer_bottom+10)
    tail.close()
    page.drawPath(tail, fill=1, stroke=0)
    page.ellipse(bubble_left, offer_bottom+5, bubble_right, offer_top, fill=1, stroke=0)
    page.setFillColor(navy)
    page.setFont("Helvetica-Bold", 41 if terms["unit"] < 100000 else 32)
    page.drawCentredString(bubble_centre, offer_bottom+48, f"£{terms['unit']:,.2f}")
    page.setFont("Helvetica-Bold", 10)
    page.drawCentredString(bubble_centre, offer_bottom+27, "PER UNIT EX VAT")

    photo_height = 215 if len(title) <= 70 and len(terms["customer"]) <= 60 else 73
    if photo:
        photo_bottom = offer_bottom-photo_height-10
        page.drawImage(ImageReader(io.BytesIO(photo)), margin+12, photo_bottom+6,
                       inner-24, photo_height-12, preserveAspectRatio=True, anchor="c")
        offer_bottom = photo_bottom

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
