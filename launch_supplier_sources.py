"""Conservative parsers for public manufacturer launch pages."""
from datetime import date
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

EXTRA_CATALOGUES = {
    "CTA Tools": "https://ctatools.com/collections/new-products?sort_by=created-descending",
    "GripEdge": "https://www.gripedgetools.com/collections/new-releases?view=72",
    "Knipex": "https://www.knipex.com/en-uk/products/new-products",
    "Wera": "https://www.wera.de/en/tools/new-products-innovations",
    "GEDORE": "https://www.gedore.com/en-de/gedore/brand/news-and-press/",
    "Milwaukee": "https://uk.milwaukeetool.eu/",
}
_WERA_GROUPS = {
    "kraftform-kompakt-vde-go-ra": (
        "05006620001", "Kraftform Kompakt VDE GO RA",
    ),
    "kraftform-kompakt-vde-safe-torque-speed-switch-cabinet-set-basic": (
        "family-vde-safe-torque-speed-basic", "Kraftform Kompakt VDE Safe-Torque Speed Basic",
    ),
}


def _safe_href(base, value, path_pattern, *, media_hosts=()):
    if not isinstance(value, str) or not value or len(value) > 1400:
        return None
    try:
        parts = urlsplit(urljoin(base, value))
        domains = {urlsplit(base).hostname, *media_hosts}
        if (parts.scheme != "https" or parts.hostname not in domains or
                parts.username or parts.password or parts.port not in (None, 443) or
                not re.fullmatch(path_pattern, parts.path)):
            return None
        return parts._replace(fragment="", query=parts.query if media_hosts else "").geturl()
    except ValueError:
        return None


def _row(brand, key, title, product_url, *, model=None, published=None, image=None, evidence):
    return {
        "id": f"{brand}:{key}", "brand": brand, "model": model,
        "title": " ".join(title.split())[:150], "date": published, "evidence": evidence,
        "source": EXTRA_CATALOGUES[brand], "product_url": product_url, "image_url": image,
    }


def _wera(root, source):
    # The dedicated innovations index contains a manufacturer-owned product
    # list. Do not scan the global navigation for anything labelled "new".
    listing = root.select_one('main ul.fallback-list[data-title$="Tools / Sets"]')
    if not listing or not any("innovations" in h.get_text(" ", strip=True).lower()
                              for h in root.select("h1, title")):
        raise ValueError("Expected Wera's public innovations list")
    rows = {}
    for anchor in listing.select("li > a[href]")[:120]:
        title = anchor.get_text(" ", strip=True)
        product = _safe_href(source, anchor["href"], r"/en/tools/[a-z0-9-]{2,170}/?")
        if not product or not title:
            continue
        slug = urlsplit(product).path.rstrip("/").split("/")[-1]
        # Keep seasonal merchandising out, but don't drop ordinary tools
        # just because the same site also sells a special edition.
        if re.search(r"\b(advent calendar|counter display)\b", title, re.I):
            continue
        family = slug.rsplit("-", 1)[0]
        if family in _WERA_GROUPS and re.fullmatch(r"[1-3]", slug.rsplit("-", 1)[-1]):
            key, family_title = _WERA_GROUPS[family]
            row = rows.setdefault(key, _row(
                "Wera", key, family_title, product, evidence="Product family in Wera's innovations catalogue"))
            variant = {"title": title[:150], "url": product}
            if all(old["url"] != product for old in row.setdefault("variants", [])):
                row["variants"].append(variant)
            if slug.endswith("-1"):
                row["product_url"] = product
            continue
        model_match = re.match(r"^([0-9]{3,7}(?:/[0-9]{1,4})?)\s", title)
        rows.setdefault(slug, _row("Wera", slug, title, product,
                                  model=model_match[1] if model_match else None,
                                  evidence="Listed in Wera's innovations catalogue"))
    return list(rows.values())


def _gedore(root, source):
    if not any("news and press" in h.get_text(" ", strip=True).lower()
               for h in root.select("h1, title")):
        raise ValueError("Expected GEDORE's public press index")
    rows = {}
    cards = root.select("a.news-card[href]")
    if not cards:
        raise ValueError("GEDORE article cards unavailable")
    for anchor in cards[:80]:
        heading = anchor.select_one('[itemprop="headline"]')
        section = anchor.select_one(".news-card__tag")
        stamp = anchor.select_one('time[itemprop="datePublished"]')
        title = heading.get_text(" ", strip=True) if heading else ""
        if not section or section.get_text(" ", strip=True).casefold() not in {"automotive", "industry", "trades"}:
            continue
        if not re.match(r"^(?:the\s+)?new\s+", title, re.I) or not stamp:
            continue
        try:
            published = date.fromisoformat(stamp["datetime"][:10]).isoformat()
        except (KeyError, ValueError):
            continue
        product = _safe_href(source, anchor["href"], r"/en-de/gedore/brand/news-and-press/article/[a-z0-9-]{2,170}/?")
        if not product:
            continue
        key = urlsplit(product).path.rstrip("/").split("/")[-1]
        model = re.search(r"\bKL-\d{3,6}(?:-[A-Z0-9]+)?\b", title)
        rows.setdefault(key, _row("GEDORE", key, title, product,
                                 model=model[0] if model else None, published=published,
                                 evidence="Dated GEDORE product announcement"))
    return list(rows.values())


def _milwaukee(root, source):
    heading = next((h for h in root.select("h2") if h.get_text(" ", strip=True) == "New Products"), None)
    section = heading.find_parent("div", class_=re.compile("NewProductCardsstyles__Inner")) if heading else None
    if not section:
        raise ValueError("Milwaukee's New Products section unavailable")
    rows = {}
    for anchor in section.select('a[class*="ProductCardstyles__CardContent"][href]')[:100]:
        code = anchor.select_one("[data-product-model-code]")
        title = anchor.select_one('[class*="ProductCardstyles__Name-"]')
        if not code or not title:
            continue
        model = code["data-product-model-code"].strip()
        label = title.get_text(" ", strip=True)
        product = _safe_href(source, anchor["href"], r"/en-gb/[a-z0-9-]+(?:/[a-z0-9-]+)+/?")
        if not product or not label or not re.fullmatch(r"[A-Z0-9][A-Z0-9 .+/-]{2,40}", model):
            continue
        photo = anchor.select_one("img[data-product-image]")
        image = _safe_href(source, photo["data-product-image"], r"/[A-Za-z0-9._%/-]{5,800}\.(?i:jpe?g|webp|png)",
                           media_hosts=("static.milwaukeetool.eu",)) if photo else None
        rows.setdefault(model.casefold(), _row(
            "Milwaukee", model, label, product, model=model, image=image,
            evidence="Listed in Milwaukee UK's New Products section"))
    return list(rows.values())


def _knipex(root, source):
    if not any(h.get_text(" ", strip=True).casefold() == "new products"
               for h in root.select("h1")):
        raise ValueError("Expected Knipex's New Products page")
    rows = {}
    for card in root.select(".knipex-products a[href]"):
        sku = card.select_one(".computed_detail_title_sku")
        name = card.select_one(".computed_detail_title_name, .computed_detail_title_nominal_length_inches_and_name")
        if not sku or not name:
            continue
        model = sku.get_text(" ", strip=True)
        key = re.sub(r"\s+", "", model).upper()
        if not re.fullmatch(r"\d{7}[A-Z0-9]{0,7}", key):
            continue
        path = rf"/en-uk/products/(?:[a-z0-9-]+/){{2,4}}{key.lower()}/?"
        product = _safe_href(source, card["href"], path)
        if not product:
            continue
        extras = card.select_one(".computed_detail_title_extras")
        title = name.get_text(" ", strip=True)
        if extras:
            title += " " + extras.get_text(" ", strip=True)
        image = card.select_one(".field--name-field-preview-picture-url img[src]")
        photo = _safe_href(source, image["src"],
                           r"/square_[a-z]+/product-api-assets/[A-Za-z0-9_/-]+\.(?i:png|jpe?g|webp)",
                           media_hosts=("images.knipex.com",)) if image else None
        rows.setdefault(key, _row("Knipex", key, title, product, model=model, image=photo,
                                  evidence="Listed in Knipex's New Products catalogue"))
    return list(rows.values())


def _gripedge(root, source):
    main = root.select_one("main")
    if not main or not any(h.get_text(" ", strip=True).casefold() == "new releases"
                           for h in main.select("h1")):
        raise ValueError("Expected GripEdge's New Releases collection")
    rows = {}
    for card in main.select(".product-card"):
        anchor = card.select_one(".product-card__title a[href]")
        if not anchor:
            continue
        product = _safe_href(source, anchor["href"], r"/(?:collections/new-releases/)?products/[a-z0-9-]{2,180}/?")
        label = anchor.get_text(" ", strip=True)
        if not product or not re.match(r"GripEdge(?: Tools)?\s*\|", label, re.I):
            continue
        title = label.split("|", 1)[1].strip()
        if not title or re.search(r"\bgift card\b", title, re.I):
            continue
        slug = urlsplit(product).path.rstrip("/").rsplit("/", 1)[-1]
        sku = card.select_one(".product-card__sku")
        model = sku.get_text(" ", strip=True) if sku else None
        image = card.select_one("img[src*='/cdn/shop/files/']")
        photo = _safe_href(source, image["src"], r"/cdn/shop/files/[A-Za-z0-9_%.-]+\.(?i:png|jpe?g|webp)",
                           media_hosts=("cdn.shopify.com",)) if image else None
        rows.setdefault(slug, _row("GripEdge", slug, title, product, model=model, image=photo,
                                   evidence="Listed in GripEdge's New Releases collection"))
    return list(rows.values())


def _cta(root, source):
    if not any(h.get_text(" ", strip=True).casefold() == "new products"
               for h in root.select("h1")):
        raise ValueError("Expected CTA's New Products catalogue")
    rows = {}
    for heading in root.select("h2, h3"):
        text = heading.get_text(" ", strip=True)
        label = re.fullmatch(r"([A-Z0-9]{3,15})\s+[-–]\s+(.+)", text)
        if not label:
            continue
        model, title = label.groups()
        if not any(char.isdigit() for char in model):
            continue
        anchor = heading.find("a", href=True) or heading.find_parent("a", href=True)
        if not anchor:
            continue
        path = rf"/(?:collections/new-products/)?products/{model.lower()}/?"
        product = _safe_href(source, anchor["href"], path)
        if product:
            card = heading.find_parent(class_="productgrid--item") or heading.find_parent("li")
            image = card.select_one("img[src*='/files/'], img[src*='/products/']") if card else None
            photo = _shopify_product_image(source, image["src"]) if image else None
            rows.setdefault(model, _row("CTA Tools", model, title, product, model=model, image=photo,
                                        evidence="Listed in CTA's New Products catalogue"))
    return list(rows.values())


def parse_extra_catalogue(brand, content, max_products):
    """Return records only from a source-specific, recognisable public page."""
    root = BeautifulSoup(content, "html.parser")
    parser = {"Wera": _wera, "GEDORE": _gedore, "Milwaukee": _milwaukee, "Knipex": _knipex,
              "GripEdge": _gripedge, "CTA Tools": _cta}[brand]
    rows = parser(root, EXTRA_CATALOGUES[brand])
    if not rows:
        raise ValueError("No product launches recognised on the public source")
    if brand == "Wera":
        # Retain grouped families within the bounded crawl even when the
        # manufacturer puts optional accessories at the top of its index.
        rows.sort(key=lambda row: (not row.get("variants"), "without tools" in row["title"].lower()))
    return rows[:max_products]


def _shopify_product_image(page_url, image):
    path = (r"/(?:cdn/shop/(?:files|products)|s/files/(?:\d+/)+"
            r"(?:files|products))/(?!.*(?:logo|placeholder|no[-_]?image|banner))"
            r"[A-Za-z0-9_%./-]+\.(?i:png|jpe?g|webp)")
    return _safe_href(page_url, image, path, media_hosts=("cdn.shopify.com",))


def manufacturer_image(brand, page_url, content):
    """Use exact product media; a page's generic share logo isn't evidence."""
    root = BeautifulSoup(content, "html.parser")
    if brand in {"CTA Tools", "GripEdge"}:
        image = root.select_one('meta[property="og:image"][content]')
        return _shopify_product_image(page_url, image["content"]) if image else None
    if brand == "Wera":
        path = r"/prodimg/\d+x\d+/(?!.*(?:placeholder|no[-_]?image|logo))[A-Za-z0-9_.%-]+\.(?i:jpe?g|webp|png)"
        for image in root.select("main img.product-image-main, main .product-image-main img"):
            for attribute in ("data-src", "src"):
                url = _safe_href(page_url, image.get(attribute), path)
                if url:
                    return url
        return None
    if brand == "Lisle":
        part = re.search(r"/(\d{5})(?:-|$)", urlsplit(page_url).path.rstrip("/"))
        if part:
            path = rf"/media/products/(?:[^/]+/)*{part[1]}(?!\d)[A-Za-z0-9_.%-]*\.(?i:jpe?g|webp|png)"
            for image in root.select('meta[property="og:image"], main img, img[src^="/media/products/"], a[href^="/media/products/"]'):
                for attribute in ("content", "data-src", "src", "href"):
                    url = _safe_href(page_url, image.get(attribute), path)
                    if url:
                        return url
        return None
    if brand == "Sealey":
        image = root.select_one('meta[property="og:image"][content]')
        if image:
            return _safe_href(page_url, image["content"],
                              r"/s-4koocm6ozh/images/(?:stencil/[^/]+/)?products/\d+/\d+/[A-Za-z0-9_.%-]+\.(?i:jpe?g|webp|png)",
                              media_hosts=("cdn11.bigcommerce.com",))
        return None
    if brand == "Beta":
        image = root.select_one('meta[property="og:image"][content]')
        return _safe_href(page_url, image["content"],
                          r"/media/catalog/product/(?!.*(?:logo|placeholder|no[-_]?image))[A-Za-z0-9_%./-]+\.(?i:jpe?g|webp|png)") if image else None
    if brand == "GEDORE":
        src = root.select_one('meta[property="og:image"][content]')
        return _safe_href(page_url, src["content"], r"/(?:fileadmin|_assets)/(?!.*(?:logo|icon|default))[A-Za-z0-9_%./-]+\.(?i:jpe?g|webp|png)") if src else None
    return None
