"""Audited manufacturer catalogue leads for unreliable keyless search (V74).

Entries use public manufacturer or supplier product pages, with the source check date recorded per entry. These are bounded, dated discovery snapshots, not live
retailer offers or proof of stock, price, fitment, availability or relative
superiority. Live product page data overrides a snapshot whenever available.

The catalogue is structured by *tool family*, never by Laser part number;
new product categories can be added without changing the comparison engine.
"""
from __future__ import annotations
from copy import deepcopy

CHECKED_DATE = "2026-11-23"
REFERENCES = {
    "EV immobiliser plug": [
        {"brand": "Vimpex", "sku": "DIABLo",
         "title": "Vimpex DIABLo EV Immobiliser Plug, Type 1 and Type 2",
         "url": "https://www.vimpex.co.uk/products/detail/p401-diablo-ev-immobilser",
         "verified_specs": {"Connectors": "Type 1 and Type 2"},
         "relationship": "Rescue-oriented EV immobilisation device; verify compatibility and intended use",
         "source_checked_on": "2026-12-08"},
    ],
    "offset drive extension": [
        {"brand": "Tite-Reach", "sku": "TR38V1",
         "title": "Tite-Reach 3/8 Professional Extension Wrench",
         "url": "https://tite-reach.com/products/3-8-professional-tite-reach-extension-wrench",
         "verified_specs": {"Drive size": "3/8 inch", "Power-tool use": "Manufacturer lists impact-driver compatibility"},
         "relationship": "Same restricted-access job; check drive, mechanism and torque ratings",
         "source_checked_on": "2026-12-07"},
    ],
    "impact screwdriver bit set": [
        {"brand": "Draper", "sku": "05724", "title": "Draper Expert Impact Screwdriver Bit Set 32 Piece",
         "url": "https://www.drapertools.com/product/05724/draper-expert-impact-screwdriver-bit-set-32-piece/",
         "verified_specs": {"Piece count": "32", "Shank": "1/4 inch hex"},
         "relationship": "Rated for impact drivers; compare included bit profiles",
         "source_checked_on": "2026-12-07"},
    ],
    "screwdriver bit set": [
        {"brand": "Wera", "sku": "05056440001", "title": "Wera Bit-Check 30 Universal 1",
         "url": "https://www.wera.de/en/tools/bit-check-30-universal-1",
         "verified_specs": {"Piece count": "30"},
         "relationship": "Mixed bit assortment with a holder; check profiles and lengths",
         "source_checked_on": "2026-12-07"},
        {"brand": "Draper", "sku": "82387", "title": "Draper Screwdriver Bit Set 32 Piece",
         "url": "https://www.drapertools.com/product/82387/screwdriver-bit-set-32-piece/",
         "verified_specs": {"Piece count": "32", "Shank": "1/4 inch", "Bit length": "50 mm"},
         "relationship": "Mixed screwdriver bit assortment; check profile coverage",
         "source_checked_on": "2026-12-07"},
    ],

    "hose clip tool": [
        {"brand": "Sealey", "sku": "VS1675", "title": "Sealey Remote Action Hose Clamp Pliers",
         "url": "https://www.sealey.co.uk/interchangeable-remote-action-hose-clamp-pliers-vs1675/",
         "verified_specs": {"Design": "Flexible cable and three interchangeable heads"},
         "relationship": "Same hose clamp removal task; confirm clip type and access",
         "source_checked_on": "2026-12-07"},
    ],
    "breaker bar": [
        {"brand": "Sealey", "sku": "AK7318", "title": "Sealey Extendable Breaker Bar 3/4 inch Square Drive",
         "url": "https://www.sealey.co.uk/premier-extendable-breaker-bar-3-4-sq-drive-ak7318/",
         "verified_specs": {"Drive size": "3/4 inch square", "Length range": "540–800 mm"},
         "relationship": "Single-drive alternative; check square drive and length",
         "source_checked_on": "2026-12-07"},
    ],
    "wheel cleaning brush": [
        {"brand": "Wheel Woolies", "sku": "WW-RK3DG2", "title": "Wheel Woolies 3 Piece Wheel Brush Kit",
         "url": "https://www.cleanyourcar.co.uk/wheel-woolies/wheel-woolies-wheel-brush-set-d-kit",
         "verified_specs": {"Piece count": "3", "Brush material": "Polypropylene fibre"},
         "relationship": "Same wheel-cleaning task; brush materials and shapes differ",
         "source_checked_on": "2026-12-07"},
    ],
    "air engraver": [
        {"brand": "Sealey", "sku": "SA96", "title": "Sealey SA96 Air Engraver",
         "url": "https://www.sealey.co.uk/air-engraver-sa96/",
         "verified_specs": {"Tip": "Tungsten carbide"},
         "relationship": "Pneumatic engraving tool; compare operating requirements",
         "source_checked_on": "2026-12-07"},
    ],
    "metal polishing kit": [
        {"brand": "Sealey", "sku": "BGPW08", "title": "Sealey BGPW08 Polishing Wheel Set 8pc",
         "url": "https://www.sealey.co.uk/polishing-wheel-set-8pc-bgpw08/",
         "verified_specs": {"Piece count": "8", "Shank": "6 mm"},
         "relationship": "Drill-mounted polishing set; compare wheel shapes and contents",
         "source_checked_on": "2026-12-07"},
    ],
    "inspection penlight": [
        {
            "brand": "Sealey", "sku": "LED126",
            "title": "Sealey LED126 Rechargeable Penlight and Touchscreen Stylus",
            "url": "https://www.sealey.co.uk/rechargeable-penlight-touchscreen-stylus-4w-cob-led-led126/",
            "verified_specs": {"Maximum light output": "200 lm", "Working time": "1–2 hours", "Charging": "USB-C"},
            "relationship": "Rechargeable pocket inspection penlight",
            "source_checked_on": "2026-12-07",
        },
        {
            "brand": "Draper", "sku": "31098",
            "title": "Draper 31098 USB Rechargeable Pen Light",
            "url": "https://www.drapertools.com/product/31098/smd-led-usb-rechargeable-pen-light-1w-150-lumens-usb-c-cable-supplied/",
            "verified_specs": {"Maximum light output": "150 lm", "Charging": "USB-C"},
            "relationship": "Rechargeable pocket inspection penlight",
            "source_checked_on": "2026-12-07",
        },
    ],
    "work light with fan": [
        {
            "brand": "Sealey", "sku": "SCF8WL",
            "title": 'Sealey SCF8WL Portable Clip Fan with Worklight',
            "url": "https://www.sealey.co.uk/4-speed-portable-clip-fan-with-worklight-8-scf8wl/",
            "verified_specs": {"Functions": "Four-speed fan and worklight",
                               "Mounting": "Clip and magnetic base"},
            "relationship": "Combined fan and worklight",
            "source_checked_on": "2026-12-07",
        },
        {
            "brand": "Durofix", "sku": "RZ1290-PM",
            "title": "Durofix RZ1290-PM G12 Portable Fan with LED Work Light",
            "url": "https://acdelco-tools.co.uk/products/durofix-rz1290-pm-g12-fan-with-4ah-battery-and-charger",
            "verified_specs": {"Lighting": "Integrated LED work light with three brightness settings"},
            "relationship": "Combined fan and worklight; listed with battery and charger",
            "source_checked_on": "2026-12-07",
        },
    ],
    "wheel bearing": [
        {
            "brand": "Condor", "sku": "5596",
            "title": "Condor Wheel Bearing Tool Set Front Axle, Mercedes and VW Transporter",
            "url": "https://www.condorwerkzeug.de/en/Wheel-Bearing-Tool-Set-Front-Axle-Mercedes-and-VW-Transporter-with-rear-wheel/5596",
            "applications": ["sprinter", "crafter"],
            "verified_specs": {"Published applications": "Mercedes Sprinter (906) and VW Crafter (2E 30–50), rear-wheel drive"},
            "source_checked_on": "2026-11-30",
        },
        {
            "brand": "Gedore Automotive", "sku": "KL-0041-510",
            "title": "GEDORE KL-0041-510 Wheel Bearing Tool, Mercedes / VW",
            "url": "https://shop.gedore.com/en-de/3283690/",
            "applications": ["sprinter", "crafter"],
            "verified_specs": {"Published applications": "Mercedes Sprinter (906) and VW Crafter (2E/2F), rear-wheel drive"},
            "source_checked_on": "2026-11-30",
        },
        {
            "brand": "Wallmek", "sku": "02-00015",
            "title": "Wallmek 02-00015 Front wheel bearing set",
            "url": "https://www.wallmektools.com/p/front-wheel-bearing-set?p=02-00015",
            "applications": ["sprinter", "crafter"],
            "verified_specs": {"Published applications": "Selected Sprinter and Crafter with generation 2 bearings, up to 3.5 tonnes"},
            "source_checked_on": "2026-11-30",
        },
        {
            "brand": "VIGOR", "sku": "V7133",
            "title": "VIGOR V7133 Compact wheel bearing removal / installation set",
            "url": "https://www.vigor-equipment.com/en/product-worlds/motor-commercial-vehicle-chassis-speciality-tools/multibox-motor-vehicle/motor-vehicle-wheel-bearing-tool/ean-4047728071338",
            "applications": ["sprinter"],
            "verified_specs": {"Published applications": "Broad compact bearing coverage including Sprinter"},
            "source_checked_on": "2026-11-30",
        },
        {
            "brand": "Schaeffler/FAG", "sku": "400 6199 10",
            "title": "FAG 400 6199 10 Wheel hub / wheel bearing mounting tool set",
            "url": "https://vehiclelifetimesolutions.schaeffler.com/medias/FAG-0021-en.PDF?context=bWFzdGVyfGRvY3VtZW50c3w0NzQ4OTd8YXBwbGljYXRpb24vcGRmfGRvY3VtZW50cy9oYzAvaDNlLzkzMDYyNTYxNDY0NjIucGRmfGVmNjgwM2ZlM2FlNTA1NGZiMTg5ZjZhMGI3OTJmYzY4ODQxZGIxM2JmZjVhZGQzMzlmNzZkZjFmZGNjYTVlMTc",
            "applications": ["sprinter", "crafter"],
            "verified_specs": {"Published applications": "Special wheel bearing tool referenced in Schaeffler transporter repair bulletin"},
            "retailer_offer": {
                "url": "https://www.autodoc.co.uk/fag/2330781",
                "seller": "AUTODOC", "price_gbp": "2272.00", "vat_basis": "inc",
                "checked_on": "2026-12-01",
            },
            "source_checked_on": "2026-11-30",
        },
    ],
    "insulated interchangeable screwdriver set": [
        {
            "brand": "Wiha", "sku": "38611",
            "title": "Wiha LiftUp electric VDE screwdriver with 6-bit magazine",
            "url": "https://digicat.wiha.com/gb/en/tools/screwdrivers/interchangeable-screwdrivers/magazine-bit-holder/liftup/screwdriver-with-bit-magazine-liftup-electric/38611",
            "verified_specs": {"Included star sizes": "None in supplied set",
                               "Bit storage": "Six bits in the handle"},
            "relationship": "Similar in-handle magazine; supplied Phillips, PlusMinus and slotted bits",
            "retailer_offer": {
                "url": "https://www.primetools.co.uk/product/wiha-2831-liftup-electric-vde-interchangeable-screwdriver-set/",
                "seller": "PrimeTools", "price_gbp": "55.99", "vat_basis": "inc",
                "image_url": "https://www.primetools.co.uk/wp-content/uploads/2026/05/38611.png", "checked_on": "2026-11-30",
            },
            "additional_retailer_offers": [{
                "url": "https://uk.rs-online.com/web/p/screwdriver-sets/2498809",
                "seller": "RS", "price_gbp": "95.92", "vat_basis": "inc",
                "checked_on": "2026-11-30",
            }],
            "source_checked_on": "2026-11-30",
        },
        {
            "brand": "Wera", "sku": "05059030001",
            "title": "Wera Kraftform Kompakt VDE 17 Universal 1 interchangeable screwdriver set",
            "url": "https://hybris-media.wera.de/download/pdfgenerator-datasheets/se/05059030001.pdf",
            "verified_specs": {"Included star sizes": "T10, T15, T20, T25"},
            "relationship": "Broader mixed-profile kit with four supplied star sizes",
            "retailer_offer": {
                "url": "https://www.caswellsgroup.com/Hand%2C-Power%2C-Cutting-Tools-%26-Abrasives/Hand-Tools/Screwdrivers/Screwdriver-Sets/Wera-17-Piece-Twin-Handle-Kraftform-Kompakt-VDE-Interchangeable-Screwdriver-Set",
                "seller": "Caswells Group", "price_gbp": "133.50", "vat_basis": "inc",
                "image_url": "https://www.caswellsgroup.com/Content/Images/Product/500px/images/uploaded/05059030001.jpg", "checked_on": "2026-11-30",
            },
            "source_checked_on": "2026-11-30",
        },
    ],
    "insulated key set": [
        {
            "brand":"Sealey", "sku":"AK7177",
            "title":"Sealey Premier Extra-Long Hex Key Set 6pc - VDE Approved",
            "url":"https://www.sealey.co.uk/premier-extra-long-hex-key-set-6pc-vde-approved-ak7177/",
            "verified_specs":{"Number of pieces":"6","Profile":"Hex"},
            "relationship":"Hex-profile alternative; compare key sizes and profiles",
            "source_checked_on":"2026-11-26",
        },
        {
            "brand":"Sealey", "sku":"AK7178",
            "title":"Sealey Premier Extra-Long TRX-Star Key Set 9pc - VDE Approved",
            "url":"https://www.sealey.co.uk/premier-extra-long-trx-star-key-set-9pc-vde-approved-ak7178/",
            "verified_specs":{"Number of pieces":"9","Profile":"TRX-Star"},
            "relationship":"Star-profile alternative; compare key sizes and profiles",
            "source_checked_on":"2026-11-26",
        },
    ],
    "hub nut socket set": [{
        "brand": "Sealey",
        "sku": "SX053",
        "title": "Sealey Impact Hub Socket & Socket Bit Set, 1/2 in Drive, 12-Point, 5pc",
        "url": "https://www.sealey.co.uk/impact-hub-socket-socket-bit-set-1-2-sq-drive-12-point-5pc-sx053/",
        "verified_specs": {"Drive": "1/2 in", "Number of pieces": "5", "Profile": "12-point"},
        "relationship": "Related five-piece hub socket set; compare bit coverage and vehicle applications",
        "source_checked_on": "2026-11-25",
    }],
    # Independently checked official manufacturer pages, 23 Nov 2026.
    # These international sources establish competing pneumatic scraper
    # products, NOT UK stock, prices or interchangeable accessories.
    "pneumatic gasket scraper": [
        {
            "brand": "Astro Pneumatic",
            "sku": "1750K",
            "title": "Astro Pneumatic Air Scraper Kit - Includes 4 Specialty Blades (1750K)",
            "url": "https://www.astrotools.com/product/air-scraper-kit-includes-4-specialty-blades/",
            "verified_specs": {
                "Included blades": "4 specialty blades",
                "Air consumption": "3 CFM",
                "Maximum air pressure": "90 psi",
                "Sound level": "93 dB(A)",
                "Vibration": "9 m/s²",
                "Air inlet": "1/4 in",
            },
            "method": "Pneumatic scraper kit",
            "relationship": "Related air-powered gasket/paint scraper; verify blade fit and use",
            "source_checked_on": CHECKED_DATE,
        },
        {
            "brand": "Beswell",
            "sku": "BW-CH06",
            "title": "Beswell Straight Air Gasket Scraper (BW-CH06)",
            "url": "https://beswellpowertools.com/products/straight-air-gasket-scraper",
            "verified_specs": {
                "Blows per minute": "4000",
                "Operating pressure": "90 psi",
                "Air inlet": "1/4 in",
                "Tool length": "248 mm",
                "Tool weight": "0.7 kg",
            },
            "method": "Pneumatic straight gasket scraper",
            "relationship": "Related air-powered gasket scraper; accessories and application unverified",
            "source_checked_on": CHECKED_DATE,
        },
    ],
    "brake bleeder": [
        {
            "brand": "Draper",
            "sku": "22495",
            "title": "Draper Manual Pressure Brake Bleeder 2L (22495)",
            "url": "https://www.drapertools.com/product/22495/pump-action-brake-bleeder/",
            "verified_specs": {
                "Fluid capacity": "2 L",
                "Operating pressure": "10 psi",
                "Maximum pressure": "30 psi",
                "Gauge range": "0–70 psi",
            },
            "method": "manual hand-pump pressure bleeder",
            "relationship": "Close manual 2L alternative",
            "source_checked_on": CHECKED_DATE,
        },
        {
            "brand": "Hilka",
            "sku": "12724211",
            "title": "Hilka 2L Manual Pressure Brake Bleeder (12724211)",
            "url": "https://hilka.co.uk/2l-manual-pressure-brake-bleeder-12724211.html",
            "verified_specs": {
                "Fluid capacity": "2 L",
                "Operating pressure": "10 psi",
                "Maximum pressure": "30 psi",
                "Adaptor neck": "44 mm",
            },
            "method": "manual hand-pump pressure bleeder",
            "relationship": "Close manual 2L alternative",
            "source_checked_on": CHECKED_DATE,
        },
        {
            "brand": "Sealey",
            "sku": "VS820",
            "title": "Sealey Brake & Clutch Bleeding System 2.5L (VS820)",
            "url": "https://www.sealey.co.uk/brake-clutch-bleeding-system-2-5l-vs820/",
            "verified_specs": {
                "Fluid capacity": "2.5 L",
                "Maximum pressure": "30 psi",
                "Adaptor neck": "45 mm",
            },
            "method": "manual hand-pump pressure bleeder",
            "relationship": "Related manual pressure system (2.5L)",
            "source_checked_on": CHECKED_DATE,
        },
        {
            "brand": "Draper",
            "sku": "29358",
            "title": "Draper Clutch and Brake Bleeding Kit 3L (29358)",
            "url": "https://www.drapertools.com/product/29358/clutch-and-brake-bleeding-kit/",
            "verified_specs": {
                "Fluid capacity": "3 L",
                "Maximum pressure": "80 psi",
                "Waste oil capacity": "1 L",
            },
            "method": "manual hand-pump pressure bleeder",
            "relationship": "Related manual pressure system (3L)",
            "source_checked_on": CHECKED_DATE,
        },
    ],
}


def catalogue_references(tool_type):
    """Give defensive copies of verified manufacturer search pointers."""
    return deepcopy(REFERENCES.get(str(tool_type or ""), []))
