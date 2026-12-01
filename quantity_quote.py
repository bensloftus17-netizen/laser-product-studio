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
    page.setTitle(f"Laser Tools quantity quote {part}")
    page.setFillColor(navy)
    page.rect(0, height-112, width, 112, fill=1, stroke=0)
    page.setFillColor(white)
    page.setFont("Helvetica-Bold", 25)
    page.drawString(36, height-44, "LASER TOOLS")
    page.setFont("Helvetica-Bold", 16)
    page.drawString(36, height-77, "QUANTITY QUOTE")
    logo = get_brand_image(terms["brand"])
    if logo is not None:
        page.roundRect(width-166, height-82, 130, 49, 5, fill=1, stroke=0)
        page.drawImage(ImageReader(logo), width-157, height-77, 112, 39, preserveAspectRatio=True, anchor="c")

    def paragraph(value, x, top, max_width, size=12, bold=False):
        style = ParagraphStyle("quote", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size, leading=size*1.3, textColor=navy)
        item = Paragraph(escape(" ".join(str(value).split())), style)
        _, used = item.wrap(max_width, top)
        item.drawOn(page, x, top-used)
        return top-used

    paragraph("Prepared for " + terms["customer"], 36, height-138, width-72, 15, True)
    y = paragraph(product["title"][:200], 36, height-188, width-72, 23, True)
    y = paragraph(f"Laser part {part}", 36, y-12, width-72, 12, True)
    if photo:
        page.drawImage(ImageReader(io.BytesIO(photo)), 36, y-161, 190, 150,
                       preserveAspectRatio=True, anchor="c")
    feature_x = 245 if photo else 36
    feature_y = y-12
    for feature in (product.get("features") or [])[:3]:
        feature_y = paragraph("• " + str(feature)[:110], feature_x, feature_y,
                              width-feature_x-36) - 7
    table_y = min(feature_y, y-165 if photo else y-75)-17
    rows = [
        ("Quantity", f'{terms["quantity"]:,}'),
        ("Unit price ex VAT", f'£{terms["unit"]:,.2f}'),
        ("Subtotal ex VAT", f'£{terms["subtotal"]:,.2f}'),
        (f'VAT ({terms["vat_rate"]:g}%)', f'£{terms["vat"]:,.2f}'),
        ("Total inc VAT", f'£{terms["total"]:,.2f}'),
    ]
    for index, (label, value) in enumerate(rows):
        y = table_y-index*32
        total = index == len(rows)-1
        page.setFillColor(blue if total else pale)
        page.rect(36, y-23, width-72, 31, fill=1, stroke=0)
        page.setFillColor(white if total else navy)
        page.setFont("Helvetica-Bold" if total else "Helvetica", 15 if total else 12)
        page.drawString(49, y-11, label)
        page.drawRightString(width-49, y-11, value)
    if terms["notes"]:
        paragraph("Delivery / offer notes", 36, y-38, width-72, bold=True)
        paragraph(terms["notes"], 36, y-57, width-72)
    page.save()
    output.seek(0)
    return output
