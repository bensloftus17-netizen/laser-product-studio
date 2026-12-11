"""Single-product quantity quotes using verified catalogue details."""
import base64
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


# Official artwork from https://www.toolconnection.co.uk/Images/logo-laser.svg
LASER_LOGO_PNG = (
    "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"
)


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
    muted = HexColor("#465C70")
    pale = HexColor("#EFF5FA")
    border = HexColor("#C9DAE8")
    gold = HexColor("#FFC72C")
    margin = 36
    inner = width - 2 * margin
    page.setTitle(f"Laser Tools quantity offer {part}")

    def paragraph(value, x, top, max_width, size=12, bold=False, colour=navy, max_height=None):
        style = ParagraphStyle("offer", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size, leading=size * 1.22, textColor=colour)
        item = Paragraph(escape(" ".join(str(value).split())), style)
        _, used = item.wrap(max_width, height)
        while max_height and used > max_height:
            style.fontSize -= 1
            style.leading = style.fontSize * 1.22
            item = Paragraph(item.text, style)
            _, used = item.wrap(max_width, height)
        item.drawOn(page, x, top - used)
        return top - used

    def panel(x, y, w, h, colour):
        page.setFillColor(colour)
        page.roundRect(x, y, w, h, 8, fill=1, stroke=0)

    def money(value, x, baseline, max_width, size, colour):
        text = f"£{value:,.2f}"
        font = "Helvetica-Bold"
        size *= min(1, max_width / page.stringWidth(text, font, size))
        page.setFont(font, size)
        page.setFillColor(colour)
        page.drawString(x, baseline, text)

    # Put the brand and offer type in a compact masthead.
    page.setFillColor(navy)
    page.rect(0, height - 100, width, 100, fill=1, stroke=0)
    page.setFillColor(blue)
    page.rect(0, height - 104, width, 4, fill=1, stroke=0)
    panel(margin, height - 57, 108, 36, white)
    page.drawImage(ImageReader(io.BytesIO(base64.b64decode(LASER_LOGO_PNG))),
                   margin + 9, height - 52, 90, 26, preserveAspectRatio=True,
                   anchor="c", mask="auto")
    paragraph("Special Offer", margin, height - 65, 300, 21, True, white)
    logo = get_brand_image(terms["brand"])
    if logo is not None:
        panel(width - margin - 90, height - 73, 90, 46, white)
        page.drawImage(ImageReader(logo), width - margin - 84, height - 68, 78, 36,
                       preserveAspectRatio=True, anchor="c", mask="auto")

    y = paragraph("PREPARED FOR  " + terms["customer"], margin, height - 125, inner, 11, True, blue)
    title = product["title"][:200]
    title_size = 27 if len(title) <= 75 else 20
    y = paragraph(title, margin, y - 8, inner, title_size, True, max_height=80)
    y = paragraph(f"LASER PART {part}", margin, y - 7, inner, 10, True, muted)

    hero_top = y - 17
    dense_copy = len(title) > 120 or len(terms['customer']) > 70 or len(terms['notes']) > 180
    hero_height = 215 if photo and not dense_copy else 160
    hero_bottom = hero_top - hero_height
    price_width = 205 if photo else inner
    price_x = width - margin - price_width
    if photo:
        photo_width = price_x - margin - 13
        panel(margin, hero_bottom, photo_width, hero_height, pale)
        page.setFillColor(white)
        page.roundRect(margin + 9, hero_bottom + 9, photo_width - 18, hero_height - 18,
                       5, fill=1, stroke=0)
        page.drawImage(ImageReader(io.BytesIO(photo)), margin + 18, hero_bottom + 18,
                       photo_width - 36, hero_height - 36, preserveAspectRatio=True,
                       anchor="c", mask="auto")

    panel(price_x, hero_bottom, price_width, hero_height, navy)
    inset = price_x + 16
    paragraph("TRADE UNIT PRICE", inset, hero_top - 17, price_width - 32, 10, True, white)
    price_band_width = min(price_width - 32, 240)
    panel(inset, hero_top - 86, price_band_width, 52, gold)
    money(terms["unit"], inset + 12, hero_top - 70, price_band_width - 24, 34, navy)
    paragraph("PER UNIT EX VAT", inset, hero_top - 94, price_width - 32, 10, True, white)
    units = "UNIT" if terms["quantity"] == 1 else "UNITS"
    paragraph(f"ORDER {terms['quantity']:,} {units}", inset, hero_top - 123,
              price_width - 32, 16, True, white)

    y = hero_bottom - 19
    features = [str(detail)[:120] for detail in (product.get("features") or [])[:2] if detail]
    if features:
        y = paragraph("PRODUCT HIGHLIGHTS", margin, y, inner, 10, True, blue) - 5
        for detail in features:
            y = paragraph("• " + detail, margin, y, inner, 11, colour=muted) - 4
        y -= 7

    columns = [
        ("Subtotal ex VAT", terms["subtotal"]),
        (f'VAT ({terms["vat_rate"]:g}%)', terms["vat"]),
        ("Total inc VAT", terms["total"]),
    ]
    gap = 8
    column = (inner - 2 * gap) / 3
    for index, (label, value) in enumerate(columns):
        x = margin + index * (column + gap)
        colour = white if index == 2 else navy
        panel(x, y - 62, column, 62, blue if index == 2 else pale)
        paragraph(label, x + 12, y - 11, column - 24, 10, True, colour)
        money(value, x + 12, y - 46, column - 24, 20, colour)
    y -= 77
    if terms["notes"]:
        y = paragraph("DELIVERY / OFFER NOTES", margin, y, inner, 10, True, blue) - 5
        paragraph(terms["notes"], margin, y, inner, 10, colour=muted)

    page.setStrokeColor(border)
    page.line(margin, 94, width - margin, 94)
    if offer_url:
        import qrcode
        qr = qrcode.make(offer_url).convert("RGB")
        page.drawImage(ImageReader(qr), width - margin - 64, 20, 64, 64)
        page.linkURL(offer_url, (margin, 39, width - margin, 84), relative=0)
        paragraph("View this offer online", margin, 65, inner - 80, 12, True, blue)
        paragraph("Scan the QR code or select this link.", margin, 46, inner - 80, 9, colour=muted)
    else:
        paragraph("LASER TOOLS  /  QUANTITY QUOTE", margin, 69, inner, 9, True, muted)
    page.save()
    output.seek(0)
    return output
