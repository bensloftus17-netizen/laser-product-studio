"""Public manufacturer launch evidence for the Studio review feed."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from threading import Lock
from time import monotonic
from urllib.parse import urlencode, urljoin, urlparse

from bs4 import BeautifulSoup
import requests

from competitor_finder import clean_text, safe_image_url
from launch_laser_index import bundle_parts, index_candidates, load_public_index
from official_taxonomy import catalogue_part_index
from launch_supplier_sources import EXTRA_CATALOGUES, manufacturer_image, parse_extra_catalogue

CATALOGUES = {
    "Sealey": "https://www.sealey.co.uk/new-products/",
    "Draper": "https://www.drapertools.com/new-products/",
    "Lisle": "https://www.lislecorp.com/specialty-tools/new-products?recordsPerPage=24&sortBy=newest&view=list",
    **EXTRA_CATALOGUES,
}
SNAP_ON_RELEASES = (
    ("ZEUS+ Grab N’ Go", "ZEUS+ Grab N’ Go Workstation", "2026-10-19",
     "Snap-on-Introduces-the-ZEUS-Grap-N-Go-Workstation.pdf",
     "https://www.snapon.com/EN/US/Diagnostics/Diagnostics-Tools/ZEUS-Mobile-Solutions",
     "https://www.snapon.com/Files/Diagnostics-US-2020/Platforms/ZEUS1/GnG.webp"),
    ("APOLLO GEN 4", "APOLLO GEN 4 Scan Tool", "2026-05-05",
     "Snap-on-Introduces-APOLLO-GEN-4-Scan-Tool.pdf",
     "https://www.snapon.com/EN/US/Diagnostics/Products/APOLLO",
     "https://www.snapon.com/Files/Diagnostics-US-2020/Platforms/APOLLO1/APOLLO-4.webp"),
)
SNAP_ON_BASE = "https://www.snapon.com/Snap-on-Files/News-Business-Units/News-Tools/2026/"
_VERIFIED_RELEASES = (
    {
        "id": "Wera:05006620001", "brand": "Wera", "model": "05006620001",
        "title": "Kraftform Kompakt VDE GO RA 1", "date": "2026-09-17",
        "evidence": "Dated manufacturer product announcement",
        "source": "https://www.wera.de/en-nz/company/press-releases/detail/kraftform-kompakt-vde-go-quick-access-and-one-handed-operation",
        "product_url": "https://www.wera.de/en/tools/kraftform-kompakt-vde-go-ra-1",
        "image_url": "https://www.wera.de/prodimg/416x416/tipp_kraftform_kompakt_vde_go_ra_1_einhand.webp",
    },
    {
        "id": "Knipex:0822185S01", "brand": "Knipex", "model": "08 22 185 S01",
        "title": "Needle-Nose Combination Pliers · 2026 Limited Edition", "date": None,
        "evidence": "Listed in the manufacturer's 2026 new-product range",
        "source": "https://www.knipex.com/en-uk/products/new-products/knipex-needle-nose-combination-pliers-2026",
        "image_url": "https://images.knipex.com/square_md/product-api-assets/fd89784/7205025c-e55d-44cb-9dde-e2c97d49a009.png",
    },
)
# Manufacturer-listed releases with a product-level description and an editorial review.
_LISLE_NEW = "https://www.lislecorp.com/specialty-tools/new-products?recordsPerPage=100&sortBy=price-asc&view=thumbnails"
_LISLE_RELEASES = (
    ("83830", "Truck Brake Lining Gauge",
     "Measures brake lining thickness and drum wear without removing the wheel or drum on supported Class 7 and 8 trucks.",
     "https://www.lislecorp.com/specialty-tools/new-products/83830-truck-brake-lining-gauge"),
    ("35310", "Pocket Bit Driver",
     "A pocket-sized magnetic driver with a double-ended Phillips and slotted 1/4-inch bit.",
     "https://www.lislecorp.com/specialty-tools/new-products/35310-pocket-bit-driver"),
    ("38030", "90-degree electrical connector pliers",
     "Angled pliers reach awkward electrical connector tabs on cars, trucks and heavy-duty vehicles.",
     "https://www.lislecorp.com/specialty-tools/new-products/38030-electrical-connector-pliers-90-degree"),
    ("19992", "Multi-application oil funnel kit",
     "A 20-piece funnel kit with vehicle-specific adapters, including seven additions covering several major vehicle brands.",
     "https://www.lislecorp.com/specialty-tools/new-products/19992-multi-application-oil-funnel-kit-20-pc"),
    ("39880", "Heavy-duty brake caliper support pins",
     "A pair of pins holds heavy air-disc brake calipers during service on supported Class 7 and 8 trucks.",
     "https://www.lislecorp.com/specialty-tools/new-products/39880"),
    ("40150", "Dual wheel separator",
     "Separates seized twin wheels on applications including trucks, buses and trailers.",
     "https://www.lislecorp.com/specialty-tools/suspension/40150-duel-wheel-separator"),
    ("38500", "STC fitting release tool set",
     "Four tools release STC snap-to-connect fittings.",
     "https://www.lislecorp.com/specialty-tools/new-products/38500-stc-fitting-release-tool-set-4-pc"),
    ("35290", "Pocket carbide scraper",
     "A compact scraper for removing gasket residue from steel and aluminium cylinder heads and manifolds.",
     "https://www.lislecorp.com/specialty-tools/new-products/35290"),
)
_BETA_MORPHOS_NEW = "https://www.beta-tools.com/uk/new/screwdrivers-male-end-wrenches-and-bits.html"
_IDEA_REVIEWS = {
    "Lisle:38030": ("green", "An angled jaw addresses a specific access problem for workshop technicians. Laser already sells an offset VAG/Porsche tool, so a broader connector-pliers design is worth comparing.",
                     "Put the tools side by side and test which connector shapes the 90-degree jaws can reach."),
    "Lisle:19992": ("amber", "Laser 9493 already covers this job with a 14-cap kit. The value is in finding additional useful adapters.",
                     "Compare the application lists and identify any UK vehicles worth adding."),
    "Lisle:39880": ("amber", "Supporting a heavy caliper could make HGV service easier, but the published vehicle classes are North American.",
                     "Confirm brake and mounting compatibility on a representative UK fleet."),
    "Lisle:40150": ("green", "Seized twin wheels are a clear commercial-vehicle workshop problem. This is a focused tool concept to review for the Laser HGV range.",
                     "Check the existing HGV range and compare access, wheel sizes and safe loading requirements with fleet technicians."),
    "Lisle:38500": ("amber", "A useful service tool where STC fittings are common. UK fleet use and existing Tool Connection coverage still need checking.",
                     "Ask fleet technicians which STC fittings and sizes they regularly service."),
    "Lisle:35290": ("amber", "Pocket size could improve access around mating faces, but the benefit over existing scrapers needs a comparison.",
                     "Compare reach, blade geometry and surface compatibility with the current range."),
    "Sealey:DH512": ("red", "A shower enclosure and tray serve bathroom installation, outside the automotive and workshop tooling brief.", "Exclude from the New Products shortlist."),
    "Sealey:DG329": ("red", "A barbecue heat-deflector support serves a cooking appliance, outside the workshop tooling brief.", "Exclude from the New Products shortlist."),

    "Beta:1223/S12": ("amber", "The handle design could inspire a grip improvement for general workshop tools. The benefit needs a hands-on comparison.",
                      "Compare grip and control in oily conditions with existing Tool Connection screwdrivers before considering a range change."),
    "Lisle:83830": ("amber", "Avoiding wheel and drum removal could be valuable in an HGV workshop. The manufacturer describes North American truck classes, so UK vehicle coverage is uncertain.",
                     "Check access and dimensions on UK fleet brake assemblies and ask HGV technicians how often the job comes up."),
    "Lisle:35310": ("red", "A general-purpose pocket driver with limited differentiation for a specialist workshop range.",
                     "Revisit if distributors identify a specific application or a strong demand signal."),
    "Sealey:VS0150": ("red", "Laser 9309 already covers the same published Tesla bonnet-release job. The competitor listing is useful for benchmarking.",
                      "Compare model-year coverage and price if Sales needs a competitive response."),
    "Sealey:VS8101": ("amber", "Laser already has an inspection camera. The launch provides a reason to compare what customers value in probe size and display.",
                      "Check whether screen clarity or access matters more to workshop users before specifying a new camera."),
    "Wera:05006620001": ("green", "The ratcheting handle and one-handed blade holster offer a specific access and usability improvement to investigate alongside Laser’s existing insulated set.",
                        "Validate workshop demand and check the applicable insulation requirements before briefing New Products."),
    "Snap-on:APOLLO GEN 4": ("amber", "Guided diagnostics could benefit workshops, but vehicle coverage, software licensing and ongoing support need review.",
                             "Scope UK vehicle coverage and support costs before considering a product."),
}

_EXPANDED_RELEASES = json.loads(Path(__file__).with_name("data")
                                .joinpath("launch_watch_expanded_releases.json").read_text(encoding="utf-8"))
_IDEA_REVIEWS.update({
    row["id"]: (row["idea"]["priority"], row["idea"]["rationale"], row["idea"]["next_step"])
    for row in _EXPANDED_RELEASES
})


LASER_COMPARISONS = {
    ("Sealey", "VS964"): {
        "part": "5648", "title": "Hub Puller & Driveshaft Remover/Press Kit",
        "source": "https://www.toolconnection.co.uk/news/hub-puller-and-driveshaft-remover-press-kit",
        "note": "Overlapping driveshaft removal task. Confirm attachment method, vehicle coverage and installation capability.",
    },
    ("Sealey", "APMTP"): {
        "part": "9519", "title": "Foldable Magnetic Pad",
        "source": "https://lasertools.toolconnection.co.uk/product/9519/Foldable-Magnetic-Pad-50th-Anniversary",
        "note": "Both hold tools and parts. Compare the foldable Laser design and the manufacturer’s stated holding conditions.",
    },
}
# A missing comparison alone is never evidence of a range gap.
# The checked records name the missing configuration and the products reviewed.
_REEL = ("Laser 8864 · Air hose reel",
         "https://lasertools.toolconnection.co.uk/pis/8864_PIS.pdf")
_INFLATOR = ("Laser 9366 · Workshop tyre inflator",
             "https://www.toolconnection.co.uk/products/cars-vans/wheel-tyre/tyre-pressure/tyre-inflation/9366-digital-workshop-tyre-inflator")
_BONNET = ("Laser 9309 · Tesla bonnet release tool",
           "https://www.toolconnection.co.uk/products/cars-vans/bodywork/bonnet-release/9309-bonnet-manual-release-tool-tesla")
_BORESCOPE = ("Laser 9195 · Portable endoscope camera",
              "https://lasertools.toolconnection.co.uk/pis/9195_PIS.pdf")
_VDE_SET = ("Laser 8527 · Insulated interchangeable screwdriver set",
            "https://www.lasertools.co.uk/pis/8527_PIS.pdf")
_CODE_READER = ("Laser 5089 · OBDII/EOBD code reader documentation",
                "https://www.lasertools.co.uk/items/pdf/products/5089_instructions.pdf")
_SHAFT_KIT = ("Laser 5648 · Hub puller and driveshaft remover",
              "https://www.toolconnection.co.uk/news/hub-puller-and-driveshaft-remover-press-kit")
_LAUNCH_SIGNALS = {
    "Sealey:VS8101": [
        ("commercial", "Inspection camera specification difference",
         "Sealey lists an 8 mm probe and a 1920 × 1080 display. Laser 9195 lists a 3.9 mm probe with 360° swivel. The smaller probe may matter more than display resolution when access is tight.",
         "Ask the customer about the smallest access opening and the inspection angle. Compare probe and display specifications separately.",
         [("Sealey VS8101 · Specifications", "https://www.sealey.co.uk/tablet-video-borescope-8mm-camera-vs8101/"),
          _BORESCOPE]),
    ],
    "Sealey:VS964": [
        ("direct", "Overlapping driveshaft removal",
         "Sealey lists a driveshaft removal and installation tool. Laser 5648 also presses out a driveshaft or CV joint and can pull hubs. Published descriptions support overlap in removal.",
         "Confirm the vehicle, mounting method and whether installation is needed before recommending Laser 5648.",
         [_SHAFT_KIT]),
    ],
    "Wera:05006620001": [
        ("gap", "Potential one-handed VDE setup gap",
         "Wera packages a ratcheting insulated driver and four interchangeable blades in a belt holster designed for one-handed changes. The Laser 8527 sheet shows straight and T-handles in a roll-up pouch. Those sources show different ways of changing and carrying the blades.",
         "Check the rest of the public VDE range for a ratcheting handle and one-handed holster. Ask reps whether this setup would solve a meaningful access problem.",
         [("Wera 05006620001 · Product specifications", "https://www.wera.de/en/tools/kraftform-kompakt-vde-go-ra-1"),
          _VDE_SET]),
    ],
    "Snap-on:APOLLO GEN 4": [
        ("gap", "Potential guided diagnostics gap",
         "Snap-on describes vehicle- and fault-code-specific guided diagnostic workflows. Laser 5089 documentation describes OBDII/EOBD code reading, freeze-frame data and live streams. The Laser document reviewed does not establish an equivalent guided workflow.",
         "Check the current Laser diagnostics range and UK positioning before treating this as a range gap. Use 5089 as a related reference only.",
         [_CODE_READER]),
    ],
    "Sealey:AHK07": [
        ("commercial", "Two related Laser components",
         "Sealey bundles the SA85 20 m steel reel, SA371 twin push-on inflator and ACH60 coupling kit. Laser 8864 and 9366 cover the reel and inflation separately.",
         "Compare reel length, inflator connector and fittings before proposing a Laser bundle.",
         [("Sealey AHK07 · Kit contents",
           "https://www.sealey.co.uk/20m-retractable-air-hose-reel-kit-10mm-id-with-tyre-inflator-ahk07/"),
          _REEL, _INFLATOR]),
    ],
    "Sealey:AHK06": [
        ("gap", "Potential bundle gap",
         "Sealey bundles a 10 m retractable reel, tyre inflator and high-flow coupling kit. The Laser catalogue documents a 15 m reel and a digital inflator as separate products. A combined Laser kit still needs checking.",
         "Check for an existing Laser bundle and verify coupling compatibility before proposing a kit to New Products.",
         [_REEL, _INFLATOR]),
    ],
    "Sealey:VS0150": [
        ("direct", "Direct competitor",
         "Both tools are designed to manually open the bonnet on Tesla Model 3 and Model Y.",
         "Check the precise model-year coverage before claiming interchangeability.",
         [_BONNET]),
        ("commercial", "Commercial difference",
         "Sealey published £17.94 inc VAT and Laser published £24.18 inc VAT for their respective tools when checked on 10 December 2026. The published list prices differ by £6.24.",
         "Recheck both list prices before quoting. Use the application details to brief Sales.",
         [("Sealey VS0150 · Published list price", "https://www.sealey.co.uk/bonnet-manual-release-tool-for-tesla-vs0150/"),
          _BONNET]),
    ],
}


_RELATED_LASER = {
    "Makita:XWT20": [
        ("8013", ("Laser 8013 · 1/2-inch cordless impact wrench",
                  "https://www.toolconnection.co.uk/products/general-hand-tools/power-tools-cordless/cordless-impact-wrench/8013-cordless-impact-wrench-1-2-d-20v-w-o-battery"),
         "Same drive size and cordless format · compare tightening modes and measured torque"),
    ],
    "Makita:GWT09": [
        ("9415", ("Laser 9415 · 1-inch composite air impact wrench",
                  "https://www.toolconnection.co.uk/products/workshop/air-tools-accessories/air-tools/impact-wrenches/9415-impact-wrench-1-d-with-composite-body"),
         "Related heavy-duty 1-inch impact application · Laser is pneumatic and Makita uses a battery"),
    ],
    "Bosch Professional:GDS 18V-750 C": [
        ("8013", ("Laser 8013 · 1/2-inch cordless impact wrench",
                  "https://www.toolconnection.co.uk/products/general-hand-tools/power-tools-cordless/cordless-impact-wrench/8013-cordless-impact-wrench-1-2-d-20v-w-o-battery"),
         "Related 1/2-inch cordless format · compare torque, head size and settings"),
    ],

    "Lisle:38030": [
        ("7859", ("Laser 7859 · Offset electrical connector removal tool",
                  "https://www.toolconnection.co.uk/products/cars-vans/electrical-system/terminals-connectors/terminal-tools/7859-connector-removal-tool-long-series-for-vag-porsche"),
         "Both address access to electrical connectors · Laser is published for VAG/Porsche and uses a different head design"),
    ],
    "Lisle:19992": [
        ("9493", ("Laser 9493 · Oil funnel kit with 14 caps",
                  "https://lasertools.toolconnection.co.uk/product/9493/Oil-Funnel-Kit-with-14-Caps"),
         "Same oil-filling task · compare exact adapter and vehicle coverage"),
    ],

    "Knipex:0822185S01": [
        ("6014", ("Laser 6014 · Long nose pliers", "https://lasertools.toolconnection.co.uk/pis/6014_PIS.pdf"),
         "Related gripping and wire-cutting tool; different length"),
    ],
    "Sealey:VS479": [
        ("9429", ("Laser 9429 · Suspension bush removal and fitting kit for Tesla",
                  "https://www.toolconnection.co.uk/products/cars-vans/steering-suspension/suspension-bush/tesla/9429-suspension-bush-removal-fitting-kit-for-tesla"),
         "Related rear suspension remove-and-fit kit for Tesla Model 3 and Model Y · verify the exact joint and model-year coverage"),
    ],
    "Sealey:AK3255": [
        ("8781", ("Laser 8781 · Cable tie fastening tool",
                  "https://www.toolconnection.co.uk/products/general-hand-tools/pliers-grips/specialist-pliers/automotive/8781-cable-tie-fastening-tool"),
         "Related tension-and-cut tool · check permitted tie material and width before substituting"),
    ],
    "Draper:42187": [
        ("61719", ("Laser 61719 · Tool bag tool kit",
                   "https://www.toolconnection.co.uk/products/general-hand-tools/tools-storage/tool-kits/61719-tool-bag-tool-kit"),
         "Related mobile mechanics toolkit · Laser supplies 63 pieces in a carry bag; Draper lists 56 pieces in a backpack"),
    ],
    "Sealey:AHK07": [
        ("8864", _REEL, "Reel crossover · 15 m Laser reel with 10 mm bore versus Sealey’s 20 m steel reel"),
        ("9366", _INFLATOR, "Inflator crossover · Laser uses a digital gauge and clip-on chuck; Sealey uses a twin push-on connector"),
    ],
    "Lisle:83830": [
        ("8258", ("Laser 8258 · HGV brake pad thickness gauge",
                  "https://www.toolconnection.co.uk/products/hgv-psv/brakes/disc-drum/disc-pad-tools/8258-brake-pad-thickness-gauge-for-hgv"),
         "Related HGV brake inspection tool · Laser measures disc pad thickness; Lisle measures lining thickness and drum wear"),
    ],
    "Lisle:35310": [
        ("8675", ("Laser 8675 · Ratchet screwdriver set",
                  "https://www.toolconnection.co.uk/products/general-hand-tools/screwdrivers-bits-keys/bit-drivers-with-bits/mixed-bits/8675-ratchet-screwdriver-set-10-in-1"),
         "Related compact magnetic 1/4-inch driver · Laser adds a ratchet and interchangeable bits"),
    ],
    "Wera:click-torque-lock-c-3-car-wheel-change-set-1": [
        ("9430", ("Laser 9430 · Wheel nut socket set with 110 Nm torque limiter",
                  "https://lasertools.toolconnection.co.uk/product/9430/Wheel-Nut-Socket-Set-with-Torque-Limiter-110Nm"),
         "Socket crossover · both contain 17, 19 and 21 mm wheel sockets. Laser’s impact limiter needs a separate wrench for final tightening"),
    ],
    "Sealey:AHK06": [("8864", _REEL, "Retractable airline · 15 m Laser reel versus the 10 m Sealey kit reel"),
                     ("9366", _INFLATOR, "Tyre inflation · digital gauge, up to 174 psi (12 bar)")],
    "Sealey:VS0150": [("9309", _BONNET, "Same published job and vehicle family")],
    "Sealey:VS8101": [("9195", _BORESCOPE, "Related inspection camera")],
    "Sealey:VS964": [("5648", _SHAFT_KIT, "Removal application overlaps")],
    "Wera:05006620001": [("8527", _VDE_SET, "Related insulated blade set")],
    "Snap-on:APOLLO GEN 4": [("5089", _CODE_READER, "Related code reader documentation")],
}


_VERIFIED_PHOTOS = {
    "Lisle:19992": "https://www.lislecorp.com/media/products/19992_839382667EDAE.jpg?dimensions=800x393",
    "Lisle:35290": "https://www.lislecorp.com/media/products/35290_2E2472FF941E1.jpg?dimensions=800x418",
    "Lisle:38030": "https://www.lislecorp.com/media/products/38030_08EBB80157B18.jpg?dimensions=800x450",
    "Lisle:38500": "https://www.lislecorp.com/media/products/38500_7486A2A85E444.jpg?dimensions=800x541",
    "Lisle:39880": "https://www.lislecorp.com/media/products/39880_31D2A61D3411E.jpg?dimensions=800x482",
    "Lisle:40150": "https://www.lislecorp.com/media/products/40150_581B5D16083E8.jpg?dimensions=565x600",
    "Beta:1223/S12": "https://www.beta-tools.com/media/catalog/product/cache/15/thumbnail/600x/17f82f742ffe127f42dca9de82fb58b1/1/2/1223_slash_s12_foto_01.jpg",
    "Bosch Professional:GDS 18V-750 C": "https://www.bosch-professional.com/gb/en/ocsmedia/465269-117/application-image/1434x828/cordless-impact-driver-wrench-pro-gds-18v-750-c-06019l9001.jpg",
    "FACOM:441 series": "https://bynder.sbdinc.com/asset/c0db0026-e29f-4715-ae84-7dd768734676/Drupal_Large/441-16_A1.jpg",
    "Makita:T-09787": "https://cdn.makitatools.com/apps/cms/img/t09/7686a917-7048-48f9-93f3-c33367997555_t-09787_p_1500px.png",
    "Makita:T-10285": "https://cdn.makitatools.com/apps/wms/pressreleases/userfiles/image/original/Makita_T-10285_Product_Shot.jpg?anchor=middlecenter&bgcolor=ffffff&trim.percentpadding=1&trim.threshold=80",

    "Lisle:83830": "https://www.lislecorp.com/media/products/83830_EA4826A284F7E.jpg?dimensions=800x335",
    "Lisle:35310": "https://www.lislecorp.com/media/products/35310_1E89D0C005DA1.jpg?dimensions=800x458",
}

# Application and specification notes from the public Laser catalogue audit.
# These are comparison candidates; the notes record the limitations.
_CATALOGUE_CROSSOVERS = {
    "CTA Tools:1132": [
        ("8134", ("Laser 8134 · Volvo Petrol Camshaft Setting & Sprocket Locking Tool",
                  "https://lasertools.toolconnection.co.uk/pis/8134_PIS.pdf"),
         "Related Volvo petrol timing tool. Verify the B5 engine code and OEM tool number before considering it for a 48V application."),
    ],
    "CTA Tools:1402": [
        ("9172", ("Laser 9172 · Weighted Socket Set",
                  "https://www.lasertools.co.uk/article/Extra-mass-%3D-extra-bite%3A-Laser-Tools%E2%80%99-new-Weighted-Socket-Set-for-professional-workshops"),
         "Includes an 18 mm socket for high-torque crankshaft pulley bolts. Compare drive size and clearance."),
    ],
    "CTA Tools:2501": [
        ("9185", ("Laser 9185 · Wheel Stud Installer Kit",
                  "https://www.toolconnection.co.uk/news/new-laser-tools-wheel-stud-installer-kit"),
         "Same installation job. Laser supplies four thread sizes and thread chasers; compare kit contents."),
    ],
    "CTA Tools:5172": [
        ("6979", ("Laser 6979 · Volvo Front Strut Top Nut Wrench/Holding Tool",
                  "https://lasertools.toolconnection.co.uk/pis/6979_PIS.pdf"),
         "Same service area on listed older Volvo struts. Verify top nut profile, model and OEM references."),
    ],
    "CTA Tools:5180": [
        ("6979", ("Laser 6979 · Volvo Front Strut Top Nut Wrench/Holding Tool",
                  "https://lasertools.toolconnection.co.uk/pis/6979_PIS.pdf"),
         "Related two-piece service kit for listed older Volvo struts. Compare vehicle coverage and included socket profiles."),
    ],
    "CTA Tools:7125": [
        ("8106", ("Laser 8106 · Universal Radiator Pressure Test Cap Kit",
                  "https://lasertools.toolconnection.co.uk/pis/8106_PIS.pdf"),
         "Related pressure-test connection. The Laser adaptor seals by expansion; verify filler-neck fit and tester interface."),
    ],
    "CTA Tools:7535": [
        ("9088", ("Laser 9088 · Windscreen Wiper Lever Tool",
                  "https://www.toolconnection.co.uk/products/cars-vans/bodywork/wiper-arm/9088-windscreen-wiper-lever-tool"),
         "Same wiper-arm removal job. Compare lever geometry and clearance."),
    ],
    "CTA Tools:9453": [
        ("7578", ("Laser 7578 · Cylinder Head Bolt Socket Set for Toyota, Nissan and Honda",
                  "https://lasertools.toolconnection.co.uk/pis/7578_PIS_FR.pdf"),
         "Includes a 12 mm bi-hex head bolt socket for Toyota. Compare reach and drive requirements."),
    ],
    "Draper:41960": [
        ("8485", ("Laser 8485 · Insulated Pliers Set in Foam Inlay",
                  "https://www.toolconnection.co.uk/products/hybrid-electric-vehicles/hybrid-bev-safety-packages/8485-insulated-pliers-set-in-foam-inlay"),
         "Related VDE pliers assortment in a foam inlay. Compare the tools and insulation specifications."),
    ],
    "Draper:41961": [
        ("8485", ("Laser 8485 · Insulated Pliers Set in Foam Inlay",
                  "https://www.toolconnection.co.uk/products/hybrid-electric-vehicles/hybrid-bev-safety-packages/8485-insulated-pliers-set-in-foam-inlay"),
         "Related insulated pliers assortment. Compare the individual pliers and tray contents."),
    ],
    "Draper:42183": [
        ("8479", ("Laser 8479 · Rapid Adjustment Water Pump Pliers",
                  "https://www.lasertools.co.uk/pis/8479_PIS.pdf"),
         "Related adjustable gripping pliers. Compare jaw capacity and assortment; Laser is a single tool."),
    ],
    "Draper:42190": [
        ("8785", ("Laser 8785 · Multi-purpose Stripper, Crimper and Cutter",
                  "https://www.lasertools.co.uk/pis/8785_PIS.pdf"),
         "Related wire-stripping tool. Compare outer-sheath stripping and wire capacity."),
    ],
    "GEARWRENCH:80302H": [
        ("5961", ("Laser 5961 · 1/4-inch Drive Impact Socket Set",
                  "https://www.lasertools.co.uk/pis/5961_PIS.pdf"),
         "Related 1/4-inch metric socket coverage. Compare profile and sizes; Laser is impact rated."),
    ],
    "GEARWRENCH:84948H": [
        ("6648", ("Laser 6648 · 1/2-inch Drive Metric Impact Socket Set",
                  "https://www.lasertools.co.uk/pis/6648_PIS.pdf"),
         "Same general socket type. Compare the deep/standard configuration and sizes."),
    ],
    "Lisle:35290": [
        ("8631", ("Laser 8631 · Short Carbide Scraper",
                  "https://lasertools.toolconnection.co.uk/pis/8631_PIS.pdf"),
         "Related carbide scraper. Compare blade width and pocket-tool length."),
    ],
    "Makita:T-09787": [
        ("2424", ("Laser 2424 · 3/8-inch Drive Deep Impact Socket Set",
                  "https://lasertools.toolconnection.co.uk/pis/2424_PIS.pdf"),
         "Related metric impact sockets. Check depth, drive and size coverage."),
    ],
    "Makita:T-10285": [
        ("2905", ("Laser 2905 · 100-piece Bit Set",
                  "https://www.lasertools.co.uk/product/2905/Bit-Set-100pc"),
         "Related 100-piece selection. Verify the profiles, lengths and impact rating required."),
    ],
    "Milwaukee:M12 ALIP": [
        ("7650", ("Laser 7650 · Rechargeable LED Work Light",
                  "https://www.lasertools.co.uk/pis/7650_PIS.pdf"),
         "Related rechargeable work light. Compare beam coverage, mounting and battery platform."),
    ],
    "Wera:7515-7-kraftform-safe-torque-speed-bicycle-1": [
        ("8383", ("Laser 8383 · LTR Torque Wrench Set, 4–24 Nm",
                  "https://www.lasertools.co.uk/pis/8383_PIS.pdf"),
         "Related torque-controlled bicycle service set. Compare range, bit selection and mechanism."),
    ],
    "CTA Tools:9415": [
        ("7920", ("Laser 7920 · Wheel Nut & Bolt Extractor Socket Set",
                  "https://www.toolconnection.co.uk/news/your-solution-for-damaged-wheel-nuts-and-bolts"),
         "Related damaged wheel fixing extraction. Check drive, diameter and whether the competitor also covers installation."),
    ],
    "CTA Tools:9417": [
        ("8764", ("Laser 8764 · Damaged Wheel Nut Extractor Socket, 17 mm",
                  "https://www.toolconnection.co.uk/news/your-solution-for-damaged-wheel-nuts-and-bolts"),
         "Related damaged wheel fixing extraction. Check drive, diameter and whether the competitor also covers installation."),
    ],
    "CTA Tools:9419": [
        ("8765", ("Laser 8765 · Damaged Wheel Nut Extractor Socket, 19 mm",
                  "https://www.toolconnection.co.uk/news/your-solution-for-damaged-wheel-nuts-and-bolts"),
         "Related damaged wheel fixing extraction. Check drive, diameter and whether the competitor also covers installation."),
    ],
    "CTA Tools:9421": [
        ("8766", ("Laser 8766 · Damaged Wheel Nut Extractor Socket, 21 mm",
                  "https://www.toolconnection.co.uk/news/your-solution-for-damaged-wheel-nuts-and-bolts"),
         "Related damaged wheel fixing extraction. Check drive, diameter and whether the competitor also covers installation."),
    ],
    "GripEdge:DFRA6572": [
        ("8802", ("Laser 8802 · Low Profile Bit & Socket Set",
                  "https://www.lasertools.co.uk/pis/8802_PIS.pdf"),
         "Related low-profile flex-head driver and bits. Check the head interface and drive sizes."),
    ],
    "GripEdge:DFRB1090": [
        ("6892", ("Laser 6892 · 3/8-inch Low Profile Flexi-Head Ratchet",
                  "https://www.lasertools.co.uk/pis/6892_PIS.pdf"),
         "Related low-profile flex-head ratchet. Check length and GripEdge’s 17 mm hex interface."),
    ],
    "GripEdge:DFRB1890": [
        ("6892", ("Laser 6892 · 3/8-inch Low Profile Flexi-Head Ratchet",
                  "https://www.lasertools.co.uk/pis/6892_PIS.pdf"),
         "Related flex-head ratchet. Compare handle length and the 17 mm hex interface."),
    ],
    "GripEdge:DFRB47590": [
        ("6892", ("Laser 6892 · 3/8-inch Low Profile Flexi-Head Ratchet",
                  "https://www.lasertools.co.uk/pis/6892_PIS.pdf"),
         "Related flex-head ratchet. Compare stubby access and the 17 mm hex interface."),
    ],
    "GripEdge:ADADBOGO": [
        ("8802", ("Laser 8802 · Low Profile Bit & Socket Set",
                  "https://www.lasertools.co.uk/pis/8802_PIS.pdf"),
         "Laser already pairs a low-profile flex-head driver with bits. Compare interfaces and set contents."),
    ],
    "GripEdge:MDDB52S": [
        ("8802", ("Laser 8802 · Low Profile Bit & Socket Set",
                  "https://www.lasertools.co.uk/pis/8802_PIS.pdf"),
         "Both are 52-piece low-profile sets. Compare drive, handle interface and profiles."),
    ],
    "GripEdge:DDSB8S": [
        ("6727", ("Laser 6727 · Low Profile Impact Star Socket Bit Set",
                  "https://www.lasertools.co.uk/pis/6727_PIS.pdf"),
         "Related low-profile Star bits. Compare sizes and mounting interface."),
    ],
    "GripEdge:DDHBM9S": [
        ("6726", ("Laser 6726 · Low Profile Impact Hex Socket Bit Set",
                  "https://www.lasertools.co.uk/pis/6726_PIS.pdf"),
         "Related low-profile metric hex bits. Compare sizes and mounting interface."),
    ],
    "GripEdge:MMH20S": [
        ("6726", ("Laser 6726 · Low Profile Impact Hex Socket Bit Set",
                  "https://www.lasertools.co.uk/pis/6726_PIS.pdf"),
         "Related metric hex socket bits. Compare drive sizes, depth and coverage."),
    ],
    "GripEdge:MIHST46S": [
        ("6726", ("Laser 6726 · Low Profile Impact Hex Socket Bit Set",
                  "https://www.lasertools.co.uk/pis/6726_PIS.pdf"),
         "Related impact hex component; compare drive sizes and reach."),
        ("6727", ("Laser 6727 · Low Profile Impact Star Socket Bit Set",
                  "https://www.lasertools.co.uk/pis/6727_PIS.pdf"),
         "Related impact Star component; compare profiles and size coverage."),
    ],
    "GripEdge:BHM8SLS": [
        ("6765", ("Laser 6765 · Long Ball End Hex Socket Bit Set",
                  "https://www.lasertools.co.uk/pis/6765_PIS.pdf"),
         "Related metric ball-end bits. Compare length, drive and size coverage."),
    ],
    "GripEdge:MBH31SLS": [
        ("6765", ("Laser 6765 · Long Ball End Hex Socket Bit Set",
                  "https://www.lasertools.co.uk/pis/6765_PIS.pdf"),
         "Related metric ball-end subset. Confirm size coverage; SAE coverage is unverified."),
    ],
    "GripEdge:LKHS13LS": [
        ("9244", ("Laser 9244 · Extra Long Colour Coded Hex & Star Key Set",
                  "https://www.lasertools.co.uk/pis/9244_PIS.pdf"),
         "Includes nine imperial hex keys. Compare the SAE size range and access profile."),
    ],
    "GripEdge:LKHM9LS": [
        ("9244", ("Laser 9244 · Extra Long Colour Coded Hex & Star Key Set",
                  "https://www.lasertools.co.uk/pis/9244_PIS.pdf"),
         "Includes nine metric hex keys. Compare length and the anti-rounding profile."),
    ],
    "GripEdge:BST9LS": [
        ("7873", ("Laser 7873 · Colour Coded Star Key Set, Ball End",
                  "https://www.lasertools.co.uk/pis/9244_PIS.pdf"),
         "Related long ball-end Star keys. Compare the handle format and profile."),
    ],
}


def _related_launch_parts(row):
    documented = _RELATED_LASER.get(row["id"])
    if documented is not None:
        return documented
    audited = _CATALOGUE_CROSSOVERS.get(row["id"])
    if audited is None and row.get("brand") == "GripEdge" and row.get("model"):
        audited = _CATALOGUE_CROSSOVERS.get(f"GripEdge:{row['model']}")
    if audited is not None:
        return audited
    title = row["title"].casefold()
    if row.get("brand") == "GripEdge" and "triple square" in title:
        return [
            ("6725", ("Laser 6725 · Low Profile Spline Socket Bit Set",
                      "https://www.lasertools.co.uk/pis/6725_PIS.pdf"),
             "Related XZN triple-square set · verify drive type, sizes, reach and tamper resistance"),
        ]
    if row.get("brand") == "GripEdge" and "socket extractor set" in title:
        return [
            ("6219", ("Laser 6219 · Damaged Nut and Screw Remover Set",
                      "https://lasertools.toolconnection.co.uk/pis/6219_PIS.pdf"),
             "Related damaged-fastener removal kit · check drive size, reach and metric/SAE coverage"),
            ("7524", ("Laser 7524 · Damaged Nut/Bolt Extractor Set",
                      "https://www.toolconnection.co.uk/news/cannot-remove-that-rounded-off-nut-or-bolt-reach-for-the-new-damaged-nut-bolt-extractor-set"),
             "Related external nut and bolt removal · compare its extractor caps with GripEdge's sockets"),
        ]
    if re.search(r"\bhose reel\b.*?\bwith\s+.*?\b(?:tyre|tire) inflator\b", title):
        return [
            ("8864", _REEL, "Related reel component · check the 15 m hose, bore and fittings against the launch"),
            ("9366", _INFLATOR, "Related inflator component · check gauge, range and connector against the launch"),
        ]
    return ()


# Source-linked starting records retained when the live index is unavailable.
_PUBLIC_LASER_REFERENCES = (
    {"part": "9266", "title": "Combination Spanner Set 6–32 mm 25pc",
     "source": "https://www.toolconnection.co.uk/laser/products/general-hand-tools/spanners-wrenches/combination-spanner-sets/metric/9266-combination-spanner-set-6-32mm-25pc-50th-anniversary"},
    {"part": "6396", "title": "Combination Spanner Set 6–32 mm 25pc",
     "source": "https://www.toolconnection.co.uk/products/general-hand-tools/spanners-wrenches/combination-spanner-sets/metric/6396-combination-spanner-set-6-32mm-25pc"},
    {"part": "8485", "title": "Insulated Pliers Set in Foam Inlay",
     "source": "https://www.toolconnection.co.uk/products/hybrid-electric-vehicles/hybrid-bev-safety-packages/8485-insulated-pliers-set-in-foam-inlay"},
    {"part": "9345", "title": "Heavy Duty Jump Starter 12V and 24V",
     "source": "https://www.toolconnection.co.uk/products/cars-vans/electrical-system/battery-tools-testers/battery-test-charge/9345-heavy-duty-jump-starter-12v-24v"},
    {"part": "5275", "title": "Battery Tester with Printer",
     "source": "https://lasertools.toolconnection.co.uk/pis/5275_PIS.pdf"},
    {"part": "5560", "title": "Coil Spring Compressor Kit",
     "source": "https://lasertools.toolconnection.co.uk/pis/5560_PIS.pdf"},
    {"part": "0290", "title": "Heavy Duty Coil Spring Compressor Set",
     "source": "https://lasertools.toolconnection.co.uk/pis/0290_PIS.pdf"},
    {"part": "8479", "title": "Rapid Adjustment Water Pump Pliers",
     "source": "https://lasertools.toolconnection.co.uk/pis/8479_PIS.pdf"},
    {"part": "5987", "title": "Screwdriver Set Flat and Pozidriv",
     "source": "https://lasertools.toolconnection.co.uk/pis/5987_PIS.pdf"},
)


def _indexed_review(row, related, catalogue_urls):
    known = {entry["part"] for entry in related}
    if row.get("comparison"):
        known.add(row["comparison"]["part"])
    index = {entry["part"]: entry for entry in (*load_public_index(), *_PUBLIC_LASER_REFERENCES)}
    for part, source in catalogue_urls.items():
        title = urlparse(source).path.rsplit("/", 1)[-1].split("-", 1)[-1].replace("-", " ")
        index.setdefault(part, {"part": part, "title": title, "source": source})
    for entries in (*_RELATED_LASER.values(), *_CATALOGUE_CROSSOVERS.values()):
        for part, (label, source), _ in entries:
            index.setdefault(part, {"part": part, "title": label.split(" · ", 1)[-1], "source": source})
    candidates = index_candidates(row, index.values(), known)
    if candidates:
        return {"status": "indexed", "candidates": candidates}
    return {"status": "indexed_no_match", "candidates": []}


_WORKSHOP_CATEGORIES = tuple((label, re.compile(pattern, re.I)) for label, pattern in (
    ("Fastener extraction", r"\b(?:extractor|bolt removal|nut removal|damaged fastener|fastener removal|rounded fastener)\b"),
    ("Bearings, steering & suspension", r"\b(?:bearings?|bush(?:es|ing)?|knuckle|strut|spring compressor|driveshaft|ball joint)\b"),
    ("Brakes & wheels", r"\b(?:brakes?|calipe[rs]+|tyres?|tires?|tpms|wheels?|hub)\b"),
    ("Cooling & fluid service", r"\b(?:radiators?|coolant|cooling system|oil fill(?:ing)?|fluid service|leak testers?)\b"),
    ("Bodywork & interior", r"\b(?:bodywork|bumpers?|windscreens?|trim clips?|panel clips?|bonnets?|upholstery)\b"),
    ("Engine & transmission", r"\b(?:engine|timing|transmission|gearbox|stator|injector|spark plug|oil funnel)\b"),
    ("Diagnostics, electrical & EV", r"\b(?:diagnostic\w*|scan tool|borescope|endoscope|battery|jump start\w*|electrical|insulat\w*|vde|crimp\w*|cable|wire|ev)\b"),
    ("Sockets, bits & ratchets", r"\b(?:sockets?|bits?|ratchet\w*|impact wrench|hex keys?|torque wrench|triple square|driver sets?)\b"),
    ("Pliers, spanners & hand tools", r"\b(?:pliers?|spanners?|wrenches?|screwdrivers?|knives|knife|scrapers?|cutters?|shears|hammers?)\b"),
    ("Air tools & workshop equipment", r"\b(?:air hoses?|air hammers?|inflators?|tool ?boxes?|workstations?|cabinets?|tool bags?|backpacks?|lights?|lift|jack)\b"),
))


def _workshop_category(title):
    return next((label for label, pattern in _WORKSHOP_CATEGORIES if pattern.search(title)),
                "Other workshop tools")


def _with_signals(row):
    catalogue_urls = catalogue_part_index()
    signals = [
        {"kind": kind, "title": title, "reason": reason, "next_step": next_step,
         "sources": [{"label": label, "url": url} for label, url in sources]}
        for kind, title, reason, next_step, sources in _LAUNCH_SIGNALS.get(row["id"], ())
    ]
    related = [
        {"part": part, "title": label.split(" · ", 1)[-1], "source": source,
         "product_url": catalogue_urls.get(part), "relationship": relationship}
        for part, (label, source), relationship in _related_launch_parts(row)
    ]
    priority, rationale, next_step = _IDEA_REVIEWS.get(row["id"], (
        "amber", f"{row['title']} needs a workshop application and range comparison before it can be prioritised.",
        "Check the manufacturer’s application and look for an existing Tool Connection product.",
    ))
    review = row.get("catalogue_review") or {}
    indexed_review = _indexed_review(row, related, catalogue_urls)
    bundle = None
    reel_bundle = re.search(r"\bhose reel\b.*?\bwith\s+.*?\b(?:tyre|tire) inflator\b", row["title"], re.I)
    if reel_bundle and {"8864", "9366"}.issubset(item["part"] for item in related):
        bundle = {
            "parts": [item for item in related if item["part"] in {"8864", "9366"}],
            "check": "Check reel length, hose bore, air fittings and inflator connector. Confirm whether a coupling pack is needed and whether Laser already sells a combined kit.",
        }
    elif not any(signal["kind"] == "direct" for signal in signals):
        indexed_parts = bundle_parts(row["title"], indexed_review["candidates"])
        if indexed_parts:
            bundle = {
                "parts": indexed_parts,
                "check": "Confirm each component's specification, compatibility, any extra fittings and whether Laser already offers the assembled kit.",
            }
    if bundle:
        priority = "green"
        rationale = "Existing Laser parts can be reviewed together as a potential bundle for the same workshop job."
        next_step = bundle["check"]
    elif row["id"] not in _IDEA_REVIEWS:
        gap = next((signal for signal in signals if signal["kind"] == "gap" and signal["sources"]), None)
        if gap:
            priority, rationale, next_step = "green", gap["reason"], gap["next_step"]
        elif (related or row.get("comparison")) and any(signal["kind"] == "direct" for signal in signals):
            priority, rationale = "red", "A documented Laser product already covers the published job. Check whether the launch adds a useful feature before pursuing it."
            next_step = "Compare the linked Laser product before taking the launch to Purchasing."
        elif related or row.get("comparison"):
            rationale = "Laser has a documented crossover. Check whether the launch adds a useful feature, application or bundle."
        elif review.get("candidates") or indexed_review["candidates"]:
            rationale = "The public Laser catalogue returned related products. Confirm the published application and kit contents before deciding whether there is a gap."
        elif review.get("status") == "checked":
            rationale = "The public Laser search returned no verified candidates. Confirm the job, UK applicability and range coverage before prioritising."
    return {**row, "image_url": row.get("image_url") or _VERIFIED_PHOTOS.get(row["id"]),
            "signals": signals, "related_laser": related, "indexed_review": indexed_review,
            "category": _workshop_category(row["title"]), "bundle": bundle,
            "description": row.get("description") or row["title"],
            "idea": {"priority": priority, "rationale": rationale, "next_step": next_step}}


_CACHE = None
_LOCK = Lock()
MAX_BYTES = 2_500_000
MAX_PRODUCTS_PER_BRAND = 18
_SNAPSHOT_DATE = "2026-12-09"
_SNAPSHOT = json.loads(Path(__file__).with_name("launch_watch_snapshot.json").read_text(encoding="utf-8"))


def _download_catalogue(url, session):
    timeout = (10, 10) if urlparse(url).hostname == "www.wera.de" else (6, 6)
    with session.get(url, timeout=timeout, stream=True, allow_redirects=False,
                     headers={"User-Agent": "Mozilla/5.0", "Accept": "text/html"}) as response:
        if response.status_code != 200 or "html" not in response.headers.get("Content-Type", ""):
            raise ValueError("Manufacturer catalogue unavailable")
        data = bytearray()
        deadline = monotonic() + 8
        for chunk in response.iter_content(32768):
            data.extend(chunk)
            if len(data) > MAX_BYTES or monotonic() > deadline:
                raise ValueError("Manufacturer catalogue exceeded the scan limit")
        return bytes(data)


def catalogue_launches(brand, content):
    if brand in EXTRA_CATALOGUES:
        return parse_extra_catalogue(brand, content, 60 if brand in {"CTA Tools", "GripEdge", "Knipex", "Wera"} else MAX_PRODUCTS_PER_BRAND)
    source = CATALOGUES[brand]
    root = BeautifulSoup(content, "html.parser")
    if not any(re.search(r"\bnew products\b", heading.get_text(" ", strip=True), re.I)
               for heading in root.select("h1, title")):
        raise ValueError("Expected the manufacturer's New Products page")
    if brand == "Lisle":
        return _lisle_catalogue_launches(root, source)
    products = {}
    for title in root.select(".card-title"):
        card = title.find_parent("article")
        link = title.find("a", href=True)
        if not card or not link:
            continue
        sku_node = title.select_one(".model-info") if brand == "Sealey" else card.select_one(".listItem-sku")
        if not sku_node:
            continue
        sku = sku_node.get_text(strip=True).strip("[]() ").upper()
        product_url = urljoin(source, link["href"])
        parsed = urlparse(product_url)
        if parsed.scheme != "https" or parsed.netloc != urlparse(source).netloc:
            continue
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9./-]{1,24}", sku):
            continue
        # Require the exact catalogue SKU on the linked product URL as well.
        if brand == "Sealey":
            if not parsed.path.rstrip("/").lower().endswith("-" + sku.lower()):
                continue
        elif not parsed.path.startswith(f"/product/{sku.lower()}/"):
            continue
        image = card.select_one(".card-figure img")
        image_url = safe_image_url(image.get("src") or image.get("data-src"), product_url) if image else None
        label = title.get_text(" ", strip=True).removesuffix(sku_node.get_text(" ", strip=True)).strip() if brand == "Sealey" else title.get_text(" ", strip=True)
        products[sku] = {
            "id": f"{brand}:{sku}", "brand": brand, "model": sku,
            "title": clean_text(label, 150), "date": None,
            "evidence": "Listed as new by manufacturer",
            "source": source, "product_url": product_url, "image_url": image_url,
            "comparison": LASER_COMPARISONS.get((brand, sku)),
        }
        if len(products) >= MAX_PRODUCTS_PER_BRAND:
            break
    if not products:
        raise ValueError("No exact product cards recognised")
    return list(products.values())


def _lisle_image(heading, product_url, part):
    tile = heading.find_parent(class_="clickable-item")
    if not tile or not tile.get("data-href"):
        return None
    if urljoin(product_url, tile["data-href"]) != product_url:
        return None
    image = tile.select_one('img[src^="/media/products/"]')
    if not image:
        return None
    src = image["src"]
    if not re.fullmatch(rf"/media/products/{part}[_-][A-Za-z0-9_-]+\.(?:jpe?g|png|webp)(?:\?[A-Za-z0-9=&]+)?",
                        src, flags=re.IGNORECASE):
        return None
    return urljoin(CATALOGUES["Lisle"], src)


def _lisle_catalogue_launches(root, source):
    products = {}
    for heading in root.select("h3"):
        link = heading.find("a", href=True) or heading.find_parent("a", href=True)
        match = re.fullmatch(r"(\d{5})\s+(.+)", heading.get_text(" ", strip=True))
        if not link or not match:
            continue
        part, title = match.groups()
        product_url = urljoin(source, link["href"])
        url = urlparse(product_url)
        if (url.scheme, url.netloc) != ("https", "www.lislecorp.com"):
            continue
        if not re.search(rf"/{part}(?:-|/?$)", url.path):
            continue
        products[part] = {
            "id": f"Lisle:{part}", "brand": "Lisle", "model": part,
            "title": clean_text(title, 150), "date": None,
            "evidence": "Listed as new by the US manufacturer",
            "source": source, "product_url": product_url,
            "image_url": _lisle_image(heading, product_url, part),
        }
        if len(products) >= MAX_PRODUCTS_PER_BRAND:
            break
    if not products:
        raise ValueError("No exact Lisle product cards recognised")
    return list(products.values())


def photo_backfill_candidates(rows, hour):
    limits = {"Wera": 24, "GEDORE": 4, "Lisle": 4, "Beta": 1, "Sealey": 4, "CTA Tools": 26, "GripEdge": 8}
    return [
        row for brand, limit in limits.items()
        for row in sorted(
            (entry for entry in rows if entry["brand"] == brand
             and not entry.get("image_url") and entry["id"] not in _VERIFIED_PHOTOS
             and entry.get("product_url")),
            key=lambda entry: hashlib.sha256((hour + entry["id"]).encode()).digest(),
        )[:limit]
    ]


# Suppliers share these feeds with their clothing, garden and home ranges.
# Match product titles so incidental words in descriptions do not hide tools.
_OFF_RANGE_TITLE = re.compile(
    r"\b(?:jackets?|hoodies|hoodie|gilets?|vests?|shirts?|sweatshirts?|"
    r"trousers|workwear|knee pads?|baseball caps?|beanies|safety footwear|"
    r"brush cutters?|hedge trimmers?|line trimmers?|lawn mowers?|"
    r"leaf blowers?|chainsaws?|garden sprayers?|"
    r"barbecues?|bbqs?|kamado|shower (?:enclosures?|trays?)|"
    r"floor fans?|air fryers?|patio heaters?|"
    r"textile box|holster for the belt|gift cards?|advent calendars?|"
    r"counter displays?|branded merchandise|insulated coolers?)\b"
    r"|\b(?:cross[- ]line|multi[- ]line|superline|superplane|rotary)[ -]laser\b"
    r"|\b\d+\s*(?:litres?|l)\s+heavy duty (?:box|wheeled trunk)\b"
    r"|\b\d+(?:[.,]\d+)?\s*ah battery(?: pack)?\s*$",
    re.IGNORECASE,
)


def _in_laser_range(row):
    return not _OFF_RANGE_TITLE.search(row["title"])


def scan_launches(session=requests, *, enrich_images=False):
    """Scan official new-product pages and include checked dated press releases."""
    def scan(entry):
        brand, source = entry
        try:
            return catalogue_launches(brand, _download_catalogue(source, session)), None
        except (requests.RequestException, ValueError):
            return [], f"{brand} live scan unavailable. Showing last checked listings."

    with ThreadPoolExecutor(max_workers=2) as pool:
        outputs = list(pool.map(scan, CATALOGUES.items()))
    rows = [row for products, _ in outputs for row in products]
    warnings = [warning for _, warning in outputs if warning]
    live_brands = {row["brand"] for row in rows}
    rows = [row for row in rows if _in_laser_range(row)]
    saved = snapshot_feed()["results"]
    previous = {row["id"]: row for row in saved}
    for row in rows:
        row["from_live_catalogue"] = True
        old = previous.get(row["id"], {})
        if not row.get("image_url") and row.get("product_url") == old.get("product_url"):
            row["image_url"] = old.get("image_url")
        if old.get("title") == row["title"]:
            for field in ("description", "catalogue_review", "first_detected"):
                if old.get(field):
                    row[field] = old[field]
    current_ids = {row["id"] for row in rows}
    rows.extend(row for row in saved if row["id"] not in current_ids
                and (row["brand"] not in live_brands or row["id"] in _LAUNCH_SIGNALS or row["id"] in _IDEA_REVIEWS))
    for row in rows:
        if row["id"] == "Beta:1223/S12" and not row.get("image_url"):
            row["product_url"] = "https://www.beta-tools.com/uk/set-of-12-morphos-screwdrivers.html"
    if enrich_images:
        # Backfill saved listings as well as live ones. Rotate misses so the
        # same unavailable Wera pages cannot block the rest of its catalogue.
        hour = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H")
        missing = photo_backfill_candidates(rows, hour)
        def enrich(row):
            try:
                page = row["product_url"]
                image = manufacturer_image(row["brand"], page, _download_catalogue(page, session))
                if image:
                    row["image_url"] = image
            except (requests.RequestException, ValueError):
                pass
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(enrich, missing))
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return {"results": [_with_signals(row) for row in rows], "warnings": warnings,
            "live_brands": sorted(live_brands), "live_ids": sorted(current_ids), "checked_at": now,
            "sources": _source_statuses(rows, live_brands, now, attempted=True)}


_CURATED_SOURCES = {
    "Snap-on": "https://www.snapon.co.uk/news/",
    "Knipex": "https://www.knipex.com/en-uk/products/new-products",
    "Beta": _BETA_MORPHOS_NEW,
    "Makita": "https://makitatools.com/company/press-releases",
    "GEARWRENCH": "https://www.gearwrench.com/support/gearwrench-sema",
    "Bosch Professional": "https://www.bosch-professional.com/gb/en/impact-wrenches-101290-ocs-c/",
    "FACOM": "https://www.facom.com/ogv-grip-combination-wrench",
}


def _source_statuses(rows, live_brands=(), now=None, *, attempted=False):
    report = []
    for brand, source in {**CATALOGUES, **_CURATED_SOURCES}.items():
        source_rows = [row for row in rows if row["brand"] == brand]
        last_saved = max(((row.get("source_checked_at") or "") for row in source_rows), default="")
        live = brand in live_brands
        status = ("live" if live else "curated" if brand not in CATALOGUES else
                  "saved" if source_rows else "unavailable" if attempted else "not_checked")
        report.append({"brand": brand, "source": source, "status": status,
                       "listing_count": len(source_rows), "scan_failed": attempted and brand in CATALOGUES and not live,
                       "checked_at": now if live else last_saved or None})
    return report


def snapshot_feed():
    rows = [{**row, "evidence": f"Listed as new by manufacturer when checked on {_SNAPSHOT_DATE}"}
            for row in _SNAPSHOT]
    for model, title, date, filename, product_url, image_url in SNAP_ON_RELEASES:
        rows.append({
            "id": f"Snap-on:{model}", "brand": "Snap-on", "model": model,
            "title": title, "date": date, "evidence": "Dated US manufacturer announcement",
            "source": SNAP_ON_BASE + filename, "product_url": product_url, "image_url": image_url,
        })
    rows.extend(_VERIFIED_RELEASES)
    rows.extend({key: value for key, value in row.items() if key != "idea"}
                for row in _EXPANDED_RELEASES)
    rows.extend({
        "id": f"Lisle:{model}", "brand": "Lisle", "model": model, "title": title,
        "description": description, "date": None, "evidence": "Listed as new by the US manufacturer",
        "source": _LISLE_NEW, "product_url": product_url, "image_url": None,
    } for model, title, description, product_url in _LISLE_RELEASES)
    rows.append({
        "id": "Beta:1223/S12", "brand": "Beta", "model": "1223/S12",
        "title": "Morphos 12-piece screwdriver set",
        "description": "A hand screwdriver set in Beta’s Morphos range, which uses a multi-material grip and a triangular handle profile.",
        "date": None, "evidence": "Listed as new by the manufacturer",
        "source": _BETA_MORPHOS_NEW,
        "product_url": "https://www.beta-tools.com/uk/set-of-12-morphos-screwdrivers.html",
        "image_url": None,
    })
    baseline = json.loads(Path(__file__).with_name("data").joinpath("launch_watch_supplier_baseline.json")
                          .read_text(encoding="utf-8"))
    existing = {row["id"]: row for row in rows}
    for product in baseline:
        prior = existing.get(product["id"])
        if prior:
            for field in ("variants", "source_checked_at"):
                if field in product:
                    prior[field] = product[field]
            if not prior.get("image_url"):
                prior["image_url"] = product.get("image_url")
        else:
            rows.append(product)
    scheduled = _scheduled_rows()
    # A partial scheduled feed never supersedes editorial cards or the
    # bundled baseline for a source that has not scanned successfully.
    scheduled_by_id = {row["id"]: row for row in scheduled}
    scanned_brands = {row["brand"] for row in scheduled if row.get("from_live_catalogue")}
    baseline_ids = {row["id"] for row in rows}
    rows = [scheduled_by_id.get(row["id"], row) for row in rows
            if (row["id"] in scheduled_by_id or row["brand"] not in scanned_brands
                or row["id"] in _LAUNCH_SIGNALS or row["id"] in _IDEA_REVIEWS)]
    rows.extend(row for row in scheduled if row["id"] not in baseline_ids)
    rows = [row for row in rows if _in_laser_range(row)]
    return {"results": [_with_signals(row) for row in rows],
            "sources": _source_statuses(rows),
            "warnings": ["Showing saved listings. Select Scan public catalogues to check again."
                         if scheduled else f"Showing the bundled catalogue baseline checked on {_SNAPSHOT_DATE}."]}


SCHEDULED_FEED = Path(__file__).with_name("data") / "launch_watch_scheduled.json"


def _scheduled_rows():
    if not SCHEDULED_FEED.exists():
        return []
    return json.loads(SCHEDULED_FEED.read_text(encoding="utf-8"))



def launch_feed():
    global _CACHE
    with _LOCK:
        if _CACHE and monotonic() - _CACHE[0] < 120:
            return _CACHE[1]
        report = scan_launches()
        _CACHE = (monotonic(), report)
        return report


_LASER_SEARCH = "https://www.toolconnection.co.uk/search"
_LASER_WORD_ALIASES = {
    "driveshaft": "driveshaft", "remover": "removal", "extractor": "removal",
    "installation": "install", "installer": "install", "borescope": "endoscope",
    "boroscope": "endoscope", "tire": "tyre", "pliers": "pliers",
}
_LASER_SEARCH_STOP_WORDS = frozenset(
    "laser tools tool kit set piece pieces for with and by the new premier expert pro "
    "launch sealey draper snap wera knipex high heavy duty drive mm pc ltd".split()
)


def _launch_terms(title):
    words = re.findall(r"[a-z]{3,}", re.sub(r"drive[ -]shaft", "driveshaft", title.lower()))
    return list(dict.fromkeys(_LASER_WORD_ALIASES.get(word, word)
                              for word in words if word not in _LASER_SEARCH_STOP_WORDS))


def launch_listing(listing_id):
    # IDs supplied by the browser only select an existing public feed record.
    reports = (_CACHE[1], snapshot_feed()) if _CACHE else (snapshot_feed(),)
    return next((row for report in reports for row in report["results"]
                 if row["id"] == listing_id), None)


def find_laser_launch_candidates(row, load_product, session=requests):
    """Offer checked public product links for manual comparison."""
    terms = _launch_terms(row["title"])
    # Public catalogues describe this tool by application rather than by
    # the precision/blade wording used in a manufacturer's launch title.
    if {"insulation", "stripper"}.issubset(terms) and "wire" not in terms:
        terms.append("wire")
    if len(terms) < 2:
        return {"status": "insufficient", "candidates": []}
    familiar_queries = (
        ({"driveshaft", "removal"}, "driveshaft remover"),
        ({"hose", "reel"}, "air hose reel"),
        ({"endoscope", "camera"}, "endoscope camera"),
        ({"wire", "stripper"}, "wire stripper"),
    )
    query = next((phrase for required, phrase in familiar_queries if required.issubset(terms)),
                 " ".join(terms[:3]))
    url = _LASER_SEARCH + "?" + urlencode({"q": query})
    for attempt in range(2):
        try:
            soup = BeautifulSoup(_download_catalogue(url, session), "html.parser")
            # A maintenance/anti-bot page with HTTP 200 is not a completed
            # catalogue search. Accept actual cards or Tool Connection's
            # real results container, including its genuine no-results state.
            if not soup.select_one('section.shared.product, section.search[data-ajax-container="products-top"]'):
                raise ValueError("Expected the public Laser catalogue search results")
            break
        except (requests.RequestException, ValueError):
            if attempt:
                return {"status": "unavailable", "search_url": url, "candidates": []}

    ranked = {}
    def matched_terms(title, product_url):
        product_terms = set(_launch_terms(title))
        # Combine the verified title with the official product taxonomy.
        if "/wire-stripping/" in urlparse(product_url).path and "stripper" in product_terms:
            product_terms.add("wire")
        return [term for term in terms if term in product_terms]

    for card in soup.select("section.shared.product")[:30]:
        if not card.select_one('.brand img[alt="Laser" i]'):
            continue
        link = card.select_one('a[href^="/products/"]')
        if not link:
            continue
        product_url = urljoin(_LASER_SEARCH, link["href"])
        parsed = urlparse(product_url)
        if parsed.netloc != "www.toolconnection.co.uk" or parsed.scheme != "https":
            continue
        sku = re.fullmatch(r"(\d{3,6})-(.+)", parsed.path.rstrip("/").rsplit("/", 1)[-1])
        if not sku:
            continue
        shared = matched_terms(sku[2], product_url)
        if len(shared) >= 2:
            manual_wire = ("precision" in terms and "/wire-stripping/manual/" in parsed.path)
            ranked.setdefault(sku[1], (len(shared) + int(manual_wire), product_url))

    known = {entry["part"] for entry in row.get("related_laser", [])}
    candidates = []
    unreadable = 0
    ranked_parts = sorted(ranked, key=lambda part: -ranked[part][0])
    for part in [part for part in ranked_parts if part not in known][:3]:
        product_url = ranked[part][1]
        product = load_product(part, product_url)
        if not product:
            unreadable += 1
            continue
        shared = matched_terms(product["title"], product_url)
        if len(shared) >= 2:
            candidates.append({
                "part": part, "title": clean_text(product["title"], 150),
                "source": product_url, "shared_terms": shared,
                "price": product.get("price"),
            })
    status = "partial" if unreadable else "checked"
    return {"status": status, "search_url": url, "candidates": candidates}
