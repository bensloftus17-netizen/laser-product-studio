"""Why Choose Laser? Evidence-led, per-part comparison sales sheet (V72).

Only official Laser product facts and product-page verified competitor specifications
are eligible for factual claims. Missing competitor evidence is never interpreted
as a competitor weakness. UK retailer pricing and manufacturer RRP are not
silently compared. Produces a review-labelled one-page-or-more A4 PDF.
"""
from __future__ import annotations

from decimal import Decimal
import html
import io
import re
from datetime import datetime, timezone
from urllib.parse import urlparse
from xml.sax.saxutils import escape as xml_escape

from PIL import Image as PILImage, ImageOps
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image,
    KeepTogether, HRFlowable,
)

from competitor_finder import safe_url, safe_image_url, tool_signature

INK = colors.HexColor("#0B2745")
BLUE = colors.HexColor("#006EB9")
PALE = colors.HexColor("#EAF5FD")
MUTED = colors.HexColor("#51677C")
BORDER = colors.HexColor("#D9E6F0")
YELLOW = colors.HexColor("#F5C400")


def _clean(value, limit=240):
    raw = " ".join(str(value or "").split())
    raw = "".join(c for c in raw if ord(c) >= 32)
    return raw[:limit].strip()


def _safe_official(url):
    if not isinstance(url, str) or not url.startswith("https://"):
        return None
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if (not parsed.username and not parsed.password and
            host in ("www.toolconnection.co.uk", "toolconnection.co.uk",
                     "lasertools.toolconnection.co.uk",
                     "www.lasertools.co.uk", "lasertools.co.uk")):
        return url
    return None


def _normal_key(key):
    key = re.sub(r"[^a-z0-9]+", " ", str(key or "").lower()).strip()
    aliases = {
        "number of pieces": "piece count", "pieces": "piece count",
        "no of pieces": "piece count", "piece count": "piece count",
        "weight": "weight", "product weight": "weight",
        "length": "length", "overall length": "length",
        "drive size": "drive size", "square drive": "drive size",
        "maximum capacity": "fluid capacity", "capacity": "fluid capacity",
        "tank capacity": "fluid capacity", "container capacity": "fluid capacity",
        "reservoir capacity": "fluid capacity", "fluid capacity": "fluid capacity",
        "operating pressure": "operating pressure",
        "maximum pressure": "maximum pressure",
        "maximum pressure rating": "maximum pressure",
        "max pressure": "maximum pressure",
        "pressure gauge": "gauge range", "gauge range": "gauge range",
        "euro adaptor neck": "adaptor neck",
        "adapter neck": "adaptor neck", "adaptor neck": "adaptor neck",
    }
    return aliases.get(key, key)


def _strengths(product):
    """Prioritise specific manufacturer features without AI embellishment."""
    facts = []
    for value in product.get("features") or []:
        if not isinstance(value, str):
            continue
        fact = _clean(value, 320)
        if len(fact) < 9 or fact.lower() in {x.lower() for x in facts}:
            continue
        # Avoid bare slogans and source-reference URLs masquerading as facts.
        if fact.startswith(("http://", "https://")):
            continue
        facts.append(fact)
    ranks = (
        (r"\b(?:suitable|compatible|applications?|sprinter|crafter|audi|bmw|mercedes)\b", 5),
        (r"\b(?:include[sd]?|supplied|pieces?|adapters?|heads?|sizes?|bars?)\b", 4),
        (r"\b(?:remove|install|press|test|inspect|repair|adjust|measure|access)\b", 3),
        (r"\b(?:mm|kg|nm|bar|volts?|watts?|lumens?|tonne|mAh)\b", 2),
    )
    def score(feature):
        hits = sum(weight for expression, weight in ranks
                   if re.search(expression, feature, re.I))
        return (-hits, len(feature))
    chosen = sorted(facts, key=score)[:5]
    # The current product title is a genuine official fact but not a feature.
    # Never substitute an invented advantage if manufacturer features are blank.
    return chosen


def _spec_value(value):
    """Normalise only equivalent unit spelling, without unit conversion.

    2L, 2 L and 2 litres are the same published capacity. Never classify a
    different value as an advantage just because its printed format differs.
    """
    text = _clean(value, 100).lower().replace("–", "-").replace("—", "-")
    text = re.sub(r"(\d)\s*lit(?:re|er)s?\b", r"\1 l", text)
    text = re.sub(r"(\d)\s*l\b", r"\1 l", text)
    text = re.sub(r"(\d)\s*psi\b", r"\1 psi", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _official_specs(product):
    """Merge official technical specification fields with literal features.

    Many Tool Connection listings publish fluid capacity and pressures only
    in feature bullets, while the technical table contains only *packaged*
    dimensions. Extract narrowly labelled numeric values without guessing.
    """
    output = {}
    raw = product.get("specs") or {}
    if isinstance(raw, dict):
        for key, value in list(raw.items())[:36]:
            label, detail = _clean(key, 70), _clean(value, 100)
            if (label and detail and not detail.startswith(("http://","https://"))
                and not re.search(r"packaged|barcode|ean|shipping|carton",label,re.I)):
                output[_normal_key(label)] = (label, detail)
    count = tool_signature(product).get("bit_count")
    if count:
        output.setdefault("piece count", ("Piece count", str(count)))
    features = " ".join(str(x) for x in product.get("features", [])
                        if isinstance(x, str))
    runtime = re.search(r"\b(?:working|operating|run)\s*time:\s*(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*hours?\b", features, re.I)
    if runtime:
        output.setdefault("working time", ("Working time", f"{runtime[1]}–{runtime[2]} hours"))
    peak = re.search(r"\bBrightness:\s*COB\s*\d+\s*[-–]\s*(\d+)\s*lumens?\b", features, re.I)
    if peak:
        output.setdefault("maximum light output", ("Maximum light output", f"{peak[1]} lm (COB)"))
    if re.search(r"\bvde\b.*\bstar\b.*\bscrewdriver\b", _clean(product.get("title"), 180), re.I):
        sizes = re.search(r"\bSizes:\s*([Tt0-9,& ]+)", features)
        if sizes:
            star_sizes = re.findall(r"\bT\d+\b", sizes[1], re.I)
            if star_sizes:
                output["included star sizes"] = ("Included star sizes", ", ".join(star_sizes).upper())
        if re.search(r"six.{0,70}bits stored in (?:its|the) pop[ -]open handle",
                     features, re.I):
            output["bit storage"] = ("Bit storage", "Six bits in the handle")
    if re.search(r"double[ -]ended.{0,120}upper split hubs.{0,70}lower ball joint split joints",features,re.I):
        output.setdefault("spreader design",("Spreader design",
            "Double-ended for upper split hubs and lower ball joint split joints"))
    if re.search(r"\bbrake.{0,45}\bbleed",_clean(product.get("title"),180),re.I):
        checks = (
            ("fluid capacity", r"(\d+(?:\.\d+)?)\s*(?:l|litres?|liters?)\s+(?:capacity|tank|reservoir)",
             "Fluid capacity"),
            ("fluid capacity", r"(?:tank|reservoir|container|fluid)\s+(?:holds?\s+)?(?:capacity\s+)?(?:of\s+)?(\d+(?:\.\d+)?)\s*(?:l|litres?|liters?)\b",
             "Fluid capacity"),
            ("operating pressure", r"operating\s+pressure\s*(?:rating\s*)?(?:of\s*)?(\d+(?:\.\d+)?)\s*psi",
             "Operating pressure"),
            ("maximum pressure", r"max(?:imum)?\s+pressure\s*(?:rating\s*)?(?:of\s*)?(\d+(?:\.\d+)?)\s*psi",
             "Maximum pressure"),
            ("gauge range", r"pressure\s+gauge\s*(?:from\s*)?(\d+\s*[-–]\s*\d+\s*psi)",
             "Gauge range"),
        )
        for key, pattern, label in checks:
            if key not in output:
                m = re.search(pattern,features,re.I)
                if m:
                    detail = m.group(1).strip()
                    if key in ("operating pressure","maximum pressure"):
                        detail+=" psi"
                    elif key=="fluid capacity":
                        detail+=" L"
                    output[key]=(label,detail)
    return output

def _rival_list_price(item, laser_rrp):
    prices = item.get("manufacturer_list_prices") or {}
    if not isinstance(prices, dict):
        return None
    preferred = "excluding" if "excluding VAT" in (laser_rrp or "") else "including"
    return _clean(prices.get(preferred) or prices.get("including") or prices.get("excluding") or prices.get("unknown"),70) or None


def _capacity_advantage(differences):
    """Explain higher published fluid capacity when both values use litres."""
    for spec in differences:
        if _normal_key(spec["attribute"]) != "fluid capacity":
            continue
        laser = re.fullmatch(r"(\d+(?:\.\d+)?) l", _spec_value(spec["laser"]))
        rival = re.fullmatch(r"(\d+(?:\.\d+)?) l", _spec_value(spec["competitor"]))
        if laser and rival and Decimal(laser[1]) > Decimal(rival[1]) > 0:
            return (f"Laser holds {laser[1]} L versus {rival[1]} L, giving you "
                    "more fluid between refills when reservoir capacity matters.")
    return None


def retailer_price_evidence(item, source_url):
    """Show a range only when multiple exact-product offers share a VAT basis."""
    if item.get("listing_condition") in ("Used", "Refurbished") and not item.get("retailer_offers"):
        return None
    offers = list(item.get("retailer_offers") or [])
    current = {
        "url": item.get("price_page_url") or source_url,
        "seller": item.get("seller"),
        "price_gbp": item.get("price_gbp"),
        "vat_basis": item.get("vat_basis"),
    }
    if (current["price_gbp"] and item.get("listing_condition") not in ("Used", "Refurbished")
            and not str(item.get("price_source")).startswith("UK advertised price checked")):
        offers = [current, *(offer for offer in offers if offer["url"] != current["url"])]
    checked = []
    for offer in offers:
        value = str(offer.get("price_gbp") or "")
        if (safe_url(offer.get("url")) and re.fullmatch(r"\d{1,8}(?:\.\d{1,2})?", value)
                and Decimal(value) > 0):
            checked.append((Decimal(value), offer))
    if not checked:
        return None
    amount, first = checked[0]
    basis = first.get("vat_basis")
    comparable = sorted((pair for pair in checked if pair[1].get("vat_basis") == basis),
                        key=lambda pair: pair[0]) if basis in ("inc", "ex") else [checked[0]]
    low, high = comparable[0][0], comparable[-1][0]
    vat = {"inc": "inc VAT", "ex": "ex VAT"}.get(basis, "VAT unconfirmed")
    label = f"£{low:,.2f}–£{high:,.2f}" if low != high else f"£{amount:,.2f}"
    return {"label": f"{label} {vat}", "vat_basis": basis,
            "low": str(low), "high": str(high),
            "sources": [{"url": offer["url"], "seller": _clean(offer.get("seller"), 40) or "Retailer",
                         "checked_on": _clean(offer.get("checked_on"), 10),
                         "price": f"£{value:,.2f}"} for value, offer in comparable]}


def _retail_price_comparison(laser_rrp, retail):
    laser = re.fullmatch(r"£([\d,]+(?:\.\d{1,2})?) (including|excluding) VAT", laser_rrp or "")
    if not laser or not retail:
        return None
    if retail["vat_basis"] != {"including": "inc", "excluding": "ex"}[laser[2]]:
        return None
    amount = Decimal(laser[1].replace(",", ""))
    low, high = Decimal(retail["low"]), Decimal(retail["high"])
    if low <= amount <= high:
        return "Laser’s list price sits within the rival’s advertised range."
    gaps = sorted((abs(amount - low), abs(amount - high)))
    difference = f"£{gaps[0]:,.2f}"
    if gaps[0] != gaps[1]:
        difference += f"–£{gaps[1]:,.2f}"
    direction = "higher" if amount > high else "lower"
    return f"Laser’s list price is {difference} {direction} than the rival’s advertised price."


def _laser_reasons(laser_rrp, rival_rrp, strengths, differences=()):
    reasons = []
    higher = None
    pattern = r"£([\d,]+(?:\.\d{1,2})?) (including|excluding) VAT"
    laser = re.fullmatch(pattern, laser_rrp or "")
    rival = re.fullmatch(pattern, rival_rrp or "")
    if laser and rival and laser[2] == rival[2]:
        saving = Decimal(rival[1].replace(",", "")) - Decimal(laser[1].replace(",", ""))
        if saving > 0:
            reasons.append(f"Laser's manufacturer RRP is £{saving:,.2f} lower ({laser[2]} VAT).")
        elif saving < 0:
            higher = f"Laser's manufacturer RRP is £{-saving:,.2f} higher ({laser[2]} VAT)."
    for spec in differences:
        if spec["attribute"] == "Working time":
            ranges = [re.fullmatch(r"(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*hours?", spec[side], re.I)
                      for side in ("laser", "competitor")]
            laser_range, rival_range = ranges
            if laser_range and rival_range and Decimal(laser_range[2]) > Decimal(rival_range[2]):
                reasons.insert(0, f"Choose Laser if longer published runtime matters: up to "
                               f"{laser_range[2]} hours versus {rival_range[2]} hours. "
                               "Runtime varies by light setting.")
        if spec["attribute"] == "Included star sizes":
            laser_sizes = set(re.findall(r"\bT\d+\b", spec["laser"]))
            rival_sizes = set(re.findall(r"\bT\d+\b", spec["competitor"]))
            extra = sorted(laser_sizes - rival_sizes, key=lambda size: int(size[1:]))
            if laser_sizes and spec["competitor"] == "None in supplied set":
                reasons.append("Choose Laser for star-drive fasteners. "
                               f"It includes {len(laser_sizes)} star sizes out of the box, "
                               "so you can start without buying separate star bits.")
            elif rival_sizes and extra:
                reasons.append("Choose Laser if you need " + ", ".join(extra) +
                               " star bits. Those sizes come in the Laser kit, "
                               "so there’s no need to source them separately.")
        if spec["attribute"] == "Camera head diameter":
            laser_mm = Decimal(spec["laser"].split()[0])
            rival_mm = Decimal(spec["competitor"].split()[0])
            if 0 < laser_mm < rival_mm:
                reasons.append(f"Laser's {laser_mm} mm camera head fits through smaller "
                               f"inspection openings than the rival's {rival_mm} mm head.")
    capacity = _capacity_advantage(differences)
    if capacity:
        reasons.append(capacity)
    if reasons:
        return reasons + ([higher] if higher else [])

    # Laser's own published features can still help the buyer decide.
    use = next((fact for fact in strengths if re.search(
        r"\b(?:allows?|designed|remov(?:al|e|ing)|install(?:ation|ing)?|double ended)\b", fact, re.I)), None)
    if any(re.search(r"extraction\s*(?:&|and)\s*insertion clamshells", fact, re.I)
           for fact in strengths):
        reasons.append("For the listed vehicles, Laser includes clamshells for both bearing removal and fitting.")
    elif use:
        reasons.append("For this job, Laser offers the following. " + use.rstrip(".") + ".")
    elif strengths:
        reasons.append("Laser publishes: "+strengths[0].rstrip(".")+".")
    reasons.append("Check kit contents and fitment before choosing.")
    if higher:
        reasons.append(higher)
    return reasons


def _verified_competitor_rows(report, product, max_rows=4):
    rows = []
    laser_specs = _official_specs(product)
    unique_products = set()
    items = [item for item in report.get("results") or [] if isinstance(item, dict)]
    for item in sorted(items, key=lambda row: (
            not bool(retailer_price_evidence(row, row.get("price_page_url") or row.get("url"))),
            not bool(safe_image_url(row.get("image_url"),
                                   row.get("image_page_url") or row.get("product_url") or row.get("url"))))):
        # Search-index text, unrelated product classes, and unsupported URLs
        # are leads but cannot be used as verified comparative evidence.
        source = item.get("source_type")
        url = item.get("product_url") or item.get("url")
        if source not in ("retailer/manufacturer page",
                          "manufacturer catalogue reference") or not safe_url(url):
            continue
        brand = _clean(item.get("brand"), 55)
        title = _clean(item.get("title"), 180)
        if not brand or not title or brand == "Manufacturer unverified":
            continue
        status = _clean(item.get("match_status"), 170)
        partial = status.startswith("Lighting-only alternative")
        if not partial and "verify" not in status.lower() and "similar" not in status.lower():
            status = "Comparable tool category; fitment and equivalence not proven"
        competitor_specs = item.get("verified_specs") or {}
        if not isinstance(competitor_specs, dict):
            competitor_specs = {}
        normalised = {
            _normal_key(key): (_clean(key, 70), _clean(value, 100))
            for key, value in competitor_specs.items()
            if isinstance(key, str) and isinstance(value, (str, int, float))
            and _clean(key) and _clean(value)
        }
        differences, shared = [], []
        for key, (label, laser_value) in laser_specs.items():
            rival = normalised.get(key)
            if not rival:
                continue
            competitor_value = rival[1]
            claim = {"attribute": label, "laser": laser_value,
                     "competitor": competitor_value,
                     "laser_source": _safe_official(product.get("source")),
                     "competitor_source": url}
            if _spec_value(laser_value) == _spec_value(competitor_value):
                shared.append(claim)
            else:
                differences.append(claim)
        if re.search(r"endoscope|borescope", str(product.get("title")), re.I):
            facts = " ".join(str(fact) for fact in product.get("features", []))
            laser_tip = re.search(r"(?:lens|camera head)\s+(?:of\s+)?(?:just\s+)?(\d+(?:\.\d+)?)\s*mm\s+(?:in\s+)?diameter", facts, re.I)
            rival_tip = re.search(r"\b(\d+(?:\.\d+)?)\s*mm\s+camera\b", title, re.I)
            if laser_tip and rival_tip and Decimal(laser_tip[1]) != Decimal(rival_tip[1]):
                differences.insert(0, {"attribute": "Camera head diameter",
                                       "laser": laser_tip[1] + " mm",
                                       "competitor": rival_tip[1] + " mm",
                                       "laser_source": _safe_official(product.get("source")),
                                       "competitor_source": url})
        # One manufacturer can have distinct product lines/capacities.
        # Deduplicate exact product URL/SKU, NOT all Draper or Sealey tools.
        product_key=(brand.casefold(),_clean(item.get("part_number") or url,190).casefold())
        if product_key in unique_products:
            continue
        unique_products.add(product_key)
        rows.append({
            "brand": brand, "title": title,
            "manufacturer_rrp": _rival_list_price(item, product.get("price")),
            "retailer_price": retailer_price_evidence(item, url),
            "rrp_source": item.get("manufacturer_list_source") if safe_url(item.get("manufacturer_list_source")) else None,
            "part_number": _clean(item.get("part_number"), 60) or None,
            "url": url, "match_status": status,
            "image_url": safe_image_url(item.get("image_url"), item.get("image_page_url") or url),
            "image_page_url": item.get("image_page_url") if safe_url(item.get("image_page_url")) else None,
            "evidence_type": ("dated manufacturer catalogue reference"
                              if source=="manufacturer catalogue reference"
                              else "live checked product page"),
            "source_checked_on": _clean(item.get("source_checked_on"),30) or None,
            "comparison_relationship": (_clean(item.get("match_evidence"),155) if partial else
                                        _clean(item.get("comparison_relationship"),100))
                                       or "Comparable category; technical fit unconfirmed",
            "verified_specifications": len(normalised),
            "published_differences": differences[:2],
            "shared_published_specs": shared[:2],
            "finding": ("Explicit published specification difference"
                        if differences else
                        "Shared published specification"
                        if shared else
                        "Direct technical advantage not established"),
        })
        if len(rows) >= max_rows:
            break
    return rows


def build_why_choose_laser(product, report):
    """Evidence-bearing, JSON-serialisable report for a specific official SKU."""
    part = _clean(product.get("part"), 16).upper()
    if not re.fullmatch(r"[A-Z0-9.-]{3,16}", part):
        raise ValueError("A verified Laser part number is required")
    official = _safe_official(product.get("source"))
    if not official:
        raise ValueError("Official Laser product source URL is required")
    title = _clean(product.get("title"), 190)
    if not title:
        raise ValueError("The official Laser product title is missing")
    if str((report.get("laser") or {}).get("part", "")).upper() != part:
        raise ValueError("Competitor research belongs to a different Laser product")
    if not report.get("checked_at_utc"):
        raise ValueError("A time-stamped competitor research report is required")
    strengths = _strengths(product)
    rivals = _verified_competitor_rows(report, product)
    laser_rrp = _clean(product.get("price"), 70) or None
    for rival in rivals:
        if rival["match_status"].startswith("Lighting-only alternative"):
            rival["retail_price_comparison"] = "Different functions; compare prices in context."
            rival["reasons_to_choose"] = [rival["comparison_relationship"],
                                          "A like-for-like advantage is unverified."]
            continue
        rival["retail_price_comparison"] = _retail_price_comparison(laser_rrp, rival["retailer_price"])
        rival["reasons_to_choose"] = _laser_reasons(laser_rrp, rival["manufacturer_rrp"], strengths,
                                                    rival["published_differences"])
        price_comparison = rival["retail_price_comparison"]
        if price_comparison and " lower than " in price_comparison:
            rival["reasons_to_choose"].insert(0, price_comparison)
    comparisons = sum(len(r["published_differences"]) for r in rivals)
    return {
        "part": part, "title": title, "manufacturer": "Laser Tools",
        "official_source": official,
        "manufacturer_rrp": laser_rrp,
        "rrp_source": product.get("price_source") or official,
        "rrp_status": _clean(product.get("price_status"),100),
        "strengths": [{"text": feature, "source": official, "verified": True}
                      for feature in strengths],
        "competitors": rivals,
        "verified_differences": comparisons,
        "competitors_checked": len(rivals),
        "research_checked_at_utc": str(report["checked_at_utc"]),
        "status": ("Some explicit published differences identified"
                   if comparisons else
                   "No defensible technical superiority claim available"),
        "pricing_note": "Manufacturer RRP / list price. Check VAT basis and date before quoting.",
        "caution": ("Dated manufacturer catalogue references are not live "
                    "stock or price verification. An unpublished competitor "
                    "feature is not evidence that the competitor lacks it. "
                    "Different published specifications "
                    "are not automatically proof of better performance. "
                    "Confirm exact compatibility, date and claims before use."),
        "review_required": True,
        "public_claim_approved": False,
    }


def compact_photo(photo):
    """Cache a small genuine official photo for PDF, not the full source bytes."""
    if not isinstance(photo, (bytes, bytearray)) or not photo or len(photo) > 7_000_000:
        return None
    try:
        with PILImage.open(io.BytesIO(photo)) as image:
            image.load()
            image.thumbnail((620, 400), PILImage.Resampling.LANCZOS)
            frame = PILImage.new("RGB", image.size, "white")
            if image.mode in ("RGBA", "LA"):
                frame.paste(image.convert("RGBA"), mask=image.convert("RGBA").getchannel("A"))
            else:
                frame.paste(image.convert("RGB"))
            target = io.BytesIO()
            frame.save(target, "JPEG", quality=82, optimize=True)
            return target.getvalue() if target.tell() < 250_000 else None
    except (OSError, ValueError):
        return None


def _p(text):
    return xml_escape(_clean(text, 360)).replace("\n", " ")


def _link(url, label):
    if not isinstance(url,str) or not url.startswith("https://"):
        return _p(label)
    return '<link href="' + html.escape(url, quote=True) + '" color="#006EB9">' + _p(label) + '</link>'


def render_why_choose_laser_pdf(sheet, photo_bytes=None):
    """Render the V76 reference-inspired landscape comparison PDF.

    A distinct blue Laser vs red competitor sheet is created for each
    source-checked rival. The engine shares exactly the JSON evidence shown
    in the browser, and never invents methods, images or pricing.
    """
    from why_laser_comparison_poster import render_visual_comparison_pdf
    return render_visual_comparison_pdf(sheet, photo_bytes)
