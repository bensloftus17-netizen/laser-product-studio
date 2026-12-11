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
    paragraph("LASER TOOLS", margin, height - 20, 240, 11, True, white)
    paragraph("Special Offer", margin, height - 40, 300, 33, True, white)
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
