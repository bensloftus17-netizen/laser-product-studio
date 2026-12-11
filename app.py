"""Laser Product Studio: official-source data -> authentic-photo marketing assets.
Public-site pilot. Not affiliated with the official Laser Tools website.
"""
from __future__ import annotations
import io, re, json, time, zipfile, hashlib, logging, html, base64, secrets, threading, gc, tempfile, shutil
from datetime import datetime, timezone
from os import environ
from urllib.parse import urljoin, urlparse, quote, unquote, parse_qs
from functools import lru_cache
from typing import Any
from pathlib import Path
from official_photo_gallery import (
    gallery_urls_from_html, distinct_gallery, store_gallery,
    load_gallery, discard_gallery, _signature as gallery_signature)
from memory_guard import can_start_heavy, try_release_heap, current_memory
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import fitz
import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageOps
from langdetect import detect_langs, DetectorFactory, LangDetectException
from english_numeric_specs import (translate_known_numeric_labels,
                                   normalise_numeric_spec_row, RAW_GERMAN_TECH)
DetectorFactory.seed = 0
from flask import Flask, request, jsonify, send_file, render_template_string, url_for

from poster import create_posters, create_fact_sheet_pdf, create_marketing_copy, render_hero, render_technical, render_price, technical_layout_mode
from brand_assets import BRAND_LABELS, get_brand_image
from marketing_intelligence import strategy_for
from official_taxonomy import (apply_official_taxonomy, taxonomy_snapshot,
                               catalogue_url_for_part)
from ai_concepts import propose as propose_ai_concepts, suggest_headlines as suggest_ai_headlines
from ai_promo_renderer import render_promo as render_ai_promo, FAMILIES as AI_PROMO_FAMILIES
from promo_scene_library import find_scene, classify_product, scene_reference as stock_scene_reference
from promo_art_direction import normalise_art_direction, editor_preferences, scene_treatment
from promo_selling_points import focus_concept
from promo_copy import compose_promotional_copy, normalise_copy_direction
from campaign_hub import build_campaign
from disk_campaign_store import store_campaign, StoredCampaign, _atomic_file, reopen_campaign
from copy_rewriter import rewrite_copy, SUPPORTED_MODES, AUDIENCES
from competitor_finder import research_competitors, report_csv
from demand_watch import demand_feed
from launch_watch import (find_laser_launch_candidates, launch_feed, launch_listing,
                          snapshot_feed, _download_catalogue)
from why_choose_laser import (
    build_why_choose_laser, compact_photo, render_why_choose_laser_pdf, retailer_price_evidence,
)
from why_laser_comparison_poster import prepare_photo_comparison
from quantity_quote import LASER_LOGO_PNG, quote_terms, quote_pdf, quote_totals
from customer_campaign import demo_video, publish_offer, read_offer

V7_HOME_PAGE = r'''
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Laser Product Studio | Official product data to marketing assets</title>
<link rel="stylesheet" href="/static/styles.css?design=v52-responsive-recovery-v58-competitor-photos-v61-copy-intent-english-v64-workshop-promo-v80-visual-editor-v90-briefing-v94-quantity-quotes-competitor-packshot-launch-watch-v14-demand-watch-v1">
</head><body>
<svg xmlns="http://www.w3.org/2000/svg" class="hub-icon-sprite" aria-hidden="true" focusable="false">
 <symbol id="hub-home" viewBox="0 0 24 24"><path d="m3 10 9-7 9 7M5 9v12h14V9M9 21v-7h6v7"/></symbol>
 <symbol id="hub-campaign" viewBox="0 0 24 24"><path d="M3 10 17 5v14L3 14zM7 15l2 6h3l-2-7M20 8v8"/></symbol>
 <symbol id="hub-saved" viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h5l3 3h6a2 2 0 0 1 2 2v10H3zM12 11l1.2 2.4 2.8.4-2 2 .5 2.7-2.5-1.5-2.5 1.5.5-2.7-2-2 2.8-.4z"/></symbol>
 <symbol id="hub-image" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8" cy="8" r="1.4"/><path d="m3 18 5-5 4 4 3-3 6 6"/></symbol>
 <symbol id="hub-stack" viewBox="0 0 24 24"><path d="m12 3 9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5"/></symbol>
 <symbol id="hub-spark" viewBox="0 0 24 24"><path d="m12 2 2.3 7.7L22 12l-7.7 2.3L12 22l-2.3-7.7L2 12l7.7-2.3z"/></symbol>
 <symbol id="hub-chart" viewBox="0 0 24 24"><path d="M3 20V11h4v9M10 20V5h4v15M17 20v-8h4v8M2 20h20"/></symbol>
 <symbol id="hub-copy" viewBox="0 0 24 24"><path d="M8 4h11a2 2 0 0 1 2 2v14H8zM3 8h3M3 12h3M3 16h3"/></symbol>
 <symbol id="hub-download" viewBox="0 0 24 24"><path d="M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4"/></symbol>
</svg>
<header class="studio-topbar">
 <a class="studio-brand" href="#builder" aria-label="Laser Tools Marketing Hub home">
  <span class="studio-mark">LASER<span>TOOLS</span></span>
  <span class="studio-brand-accent" aria-hidden="true"></span>
  <span class="studio-brand-title">Laser Product Studio<small>Marketing Hub for Laser Tools products</small></span>
 </a>
 <nav class="studio-top-links" aria-label="Primary navigation">
  <a href="#builder" class="active"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-home"></use></svg> Home</a><a href="#studioWorkspace"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-campaign"></use></svg> Campaigns</a><a href="#assetWorkspace"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-image"></use></svg> Assets</a>
  <details class="studio-mobile-workspace" id="studioMobileWorkspace">
   <summary>Workspace</summary>
   <a href="#competitorWorkspace">Competitor Finder</a>
   <a href="#launchWatch">Launch Watch</a>
   <a href="#demandWatch">Demand Watch</a>
   <a href="#salesAssistant">Sales Assistant</a>
   <a href="#repShareWorkspace">Rep Share Pack</a>
   <a href="#quantityQuoteWorkspace">Quantity Quotes</a>
  </details>
  <a href="#savedPromotions"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-saved"></use></svg> Saved Promotions</a>
  <span title="Reports are planned for a future release"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-chart"></use></svg> Reports <small>Soon</small></span>
 </nav>
 <span class="studio-pilot-tag">INTERNAL PILOT · REVIEW REQUIRED</span>
</header>
<aside class="studio-sidebar" aria-label="Workspace navigation">
 <div class="sidebar-label">MARKETING WORKSPACE</div>
 <nav class="sidebar-menu">
  <a class="active" href="#builder"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-home"></use></svg> Dashboard</a>
  <a href="#builder"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-campaign"></use></svg> Create Campaign</a>
  <a href="#savedPromotions"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-saved"></use></svg> Saved Promotions <small>Soon</small></a>
  
  <a href="#assetWorkspace"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-image"></use></svg> Asset Library</a><a href="#salesAssistant"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-campaign"></use></svg> Sales Assistant</a>
  
  <a href="#competitorWorkspace"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-stack"></use></svg> Competitor Finder</a>
  <a href="#launchWatch"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-chart"></use></svg> Launch Watch</a>
  <a href="#demandWatch"><svg class="hub-icon" aria-hidden="true"><use href="#hub-chart"></use></svg> Demand Watch</a>
  <a href="#quantityQuoteWorkspace"><svg class="hub-icon" aria-hidden="true"><use href="#hub-campaign"></use></svg> Quantity Quotes</a>
  <a href="#repShareWorkspace"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-image"></use></svg> Rep Share Pack</a>
  <span class="sidebar-future" title="Reports are a planned feature"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-chart"></use></svg> Reports <small>Soon</small></span>
 </nav>
 <div class="sidebar-section"><b>CAMPAIGN WORKFLOW</b><p>Enter a part number, generate assets, review your copy and download a complete draft pack.</p></div>
 <div class="sidebar-bottom">Laser Product Studio <span>Internal pilot · V88 Shared catalogue lookup</span></div>
</aside>
<main class="studio-main">
<div class="wrap app-shell" id="builder">
<div class="steps-panel" hidden><div class="steps-heading"><b>Three simple steps</b><span>From product lookup to marketing materials</span></div><ol class="steps" aria-label="Poster creation steps"><li class="step active" data-step="1" aria-current="step"><span class="step-num">1</span><div><b>Find your product</b><small>Enter a part number</small></div></li><li class="step" data-step="2"><span class="step-num">2</span><div><b>Review the details</b><small>Check imagery and RRP</small></div></li><li class="step" data-step="3"><span class="step-num">3</span><div><b>Download the posters</b><small>Three ready-to-review drafts</small></div></li></ol></div>
<section class="searchpanel"><div class="lookup-heading"><div><div class="sectioncap">ONE-CLICK PRODUCT MARKETING</div><h2>Build a Unique Product Campaign</h2><p>Enter a part number to build a detailed technical sheet, workshop price promotion and AI-led product poster, plus social artwork and editable copy.</p></div><span class="lookup-chip">OFFICIAL SOURCE CONTENT</span></div>
<form id="searchForm"><label class="inputlabel" for="part">LASER TOOLS PART NUMBER</label><div class="searchrow"><input id="part" type="text" pattern="[0-9A-Za-z.\-]{3,16}" maxlength="16" value="9395" placeholder="e.g. 9395" required autocomplete="off"><button class="campaign-start" id="campaignBtn" type="button">✦ Build Campaign</button></div></form>
<div class="studio-hero-art" aria-hidden="true"><img id="heroProductPhoto" src="/api/photo/9395?cached_only=1" loading="lazy" decoding="async" alt="" onload="this.hidden=false" onerror="this.hidden=true"></div>
<p id="campaignStatus" class="campaign-feedback" role="status" aria-live="polite">Enter a part number to begin. Generated marketing requires review before publication.</p>
<div id="campaignRecovery" class="campaign-mobile-recovery" hidden>
 <span id="campaignRecoveryText">Your last campaign may still be available.</span>
 <button type="button" id="campaignResume">Reopen campaign</button>
</div>
<details id="campaignSettings" class="campaign-settings">
 <summary>Distributor branding, product lookup and pricing settings <span>Optional</span></summary>
 <div class="campaign-settings-content">
<div class="promo-layout-setting"><small>The price promo uses the Workshop Showcase layout. Studio attempts an AI workbench scene from the official product photos, with an official-photo fallback.</small></div>
<div class="examples"><span>Try an example:</span><button class="linkchip" type="button" data-part="9364">9364 · Ratchet set</button><button class="linkchip" type="button" data-part="9395">9395 · Bearing kit</button><button class="linkchip" type="button" data-part="9365">9365 · 4pc set</button><button class="linkchip" type="button" data-part="9372">9372 · 50t press</button><button class="linkchip" type="button" data-part="8324">8324 · Hub spreader</button></div>
<div class="distributor-config">
 <div class="distributor-label"><label for="distributorBrand">Customer / distributor branding <span>(optional)</span></label><small>Show a customer's logo alongside Laser Tools on all three posters.</small></div>
 <div class="distributor-controls">
  <select id="distributorBrand" name="distributor_brand" aria-label="Customer or distributor branding">
   <option value="none" selected>None — Laser Tools only</option>
   <option value="gsf">GSF Car Parts</option>
   <option value="euro">Euro Car Parts</option>
   <option value="mpd">Motor Parts Direct</option>
  </select>
  <div id="distributorPreview" class="distributor-logo-preview" aria-live="polite"><span>LASER TOOLS ONLY</span></div>
 </div>
 <small class="brand-disclaimer">Demo customer logos. Obtain approval to use each company's brand before publishing externally.</small>
</div>
<details class="advanced-options"><summary>Need to enter a price or official product URL? <span>Advanced options</span></summary><div class="advanced-content">
<div class="advanced-field"><label for="officialUrl">Official UK product URL (optional)</label><input id="officialUrl" type="url" placeholder="https://www.toolconnection.co.uk/products/..."><small>Use this when a product is difficult to find.</small></div>
<div class="advanced-field"><label for="staffRrp">Staff-reviewed UK RRP</label><div class="price-entry"><input id="staffRrp" type="number" min="0.01" max="500000" step="0.01" placeholder="e.g. 114.70"><select id="staffRrpBasis" aria-label="VAT status"><option value="ex">Ex VAT</option><option value="inc">Inc VAT</option></select></div><label class="check-label"><input id="staffReview" type="checkbox"> I've checked this price</label><button type="button" class="secondary" id="applyRrp">Update poster prices</button><small>Staff-entered prices are drafts and need company approval.</small></div>
</div></details>
<button class="studio-preview-trigger secondary" id="searchBtn" type="button" hidden>Look up manufacturer details</button>
 </div>
</details>
<p id="status" class="status" role="status" aria-live="polite">Ready to find a Laser Tools product.</p></section>

<section id="launchWatch" class="saved-promotions studio-tool-view" hidden aria-labelledby="launchWatchTitle">
 <div class="saved-heading">
  <div><h2 id="launchWatchTitle">Launch Watch</h2><p>Review competitor launches and find products Laser could bundle or develop.</p></div>
  <button id="launchScan" type="button" class="secondary">Scan public catalogues</button>
 </div>
 <script id="launchSnapshot" type="application/json">{{ launch_snapshot | tojson }}</script>
 <div class="launch-toolbar launch-desk-toolbar">
  <div class="launch-desk-search">
   <label><span class="launch-visually-hidden">Search</span><input type="search" id="launchSearch" placeholder="Product or part number"></label>
   <label>Workshop job <select id="launchCategory"><option value="">All workshop jobs</option></select></label>
   <details class="launch-desk-filters">
    <summary>Filters</summary>
    <div class="launch-desk-options">
     <label>Brand <select id="launchBrand"><option value="">All brands</option></select></label>
     <label>Priority <select id="launchPriority"><option value="">All priorities</option><option value="green">Green · Investigate</option><option value="amber">Amber · Validate</option><option value="red">Red · Low priority</option></select></label>
     <label>Flag <select id="launchFlag"><option value="">All launches</option><option value="flagged">Flagged launches</option><option value="gap">Potential range gaps</option><option value="direct">Direct competitors</option><option value="commercial">Commercial differences</option><option value="new">Newly spotted</option><option value="shortlist">Shortlisted</option></select></label>
     <label>Status <select id="launchStatusFilter"><option value="all">All listings</option><option value="open">Needs review</option><option value="reviewed">Reviewed</option></select></label>
    </div>
   </details>
  </div>
  <div id="launchQueue" class="launch-toolbar-summary" role="group" aria-label="Launch Watch review queues">
  <button type="button" class="secondary" data-queue="green">Green ideas</button>
  <button type="button" class="secondary" data-queue="gap">Potential gaps</button>
  <button type="button" class="secondary" data-queue="shortlist">Shortlist</button>
 </div>
  <div class="launch-toolbar-summary launch-desk-summary"><p id="launchGapSummary" aria-live="polite"></p>
   <button id="launchReset" type="button" class="secondary" hidden>Clear filters</button></div>
 </div>
 <div class="launch-grid" id="launchGrid">
  <div id="launchResults" role="region" aria-label="Competitor launches"></div>
  <div id="launchDetail" role="region" aria-label="Selected launch"></div>
 </div>
 <details class="launch-supplier-coverage">
  <summary>Supplier coverage <span id="launchCoverageSummary"></span></summary>
  <p id="launchStatus" role="status" aria-live="polite"></p>
  <ul id="launchCoverage"></ul>
 </details>
</section>
<section id="demandWatch" class="saved-promotions studio-tool-view" hidden aria-labelledby="demandTitle">
 <div class="saved-heading"><div><h2 id="demandTitle">Demand Watch</h2>
 <p>Find public requests for workshop tools that technicians say they cannot find.</p></div>
 <button type="button" class="secondary" id="demandScan">Scan public sources</button></div>
 <div class="launch-toolbar demand-toolbar">
  <label>Workshop job <select id="demandCategory"><option value="">All workshop jobs</option></select></label>
  <p id="demandStatus" role="status" aria-live="polite">Open Demand Watch to check sources.</p>
 </div>
 <div class="launch-grid" id="demandGrid">
  <div id="demandResults" role="region" aria-label="Workshop problems"></div>
  <div id="demandDetail" role="region" aria-label="Selected workshop problem"></div>
 </div>
 <details class="launch-supplier-coverage">
  <summary>Public source coverage</summary><ul id="demandSources"></ul>
 </details>
</section>
<section id="competitorWorkspace" class="saved-promotions competitor-workspace studio-tool-view" hidden aria-labelledby="competitorWorkspaceTitle">
 <div class="saved-heading"><div><h2 id="competitorWorkspaceTitle">Competitor Finder</h2><p>Compare similar tools and source-checked UK prices.</p></div></div>
 <form id="competitorForm" class="competitor-form">
  <div><label for="competitorPart">Laser part number</label><input id="competitorPart" type="text" maxlength="16" placeholder="e.g. 9380" autocomplete="off"></div>
  <button type="submit" id="competitorBtn" class="competitor-launch-button">Find competitors</button>
  <details><summary>Use an official product URL</summary><label for="competitorOfficialUrl">Official product URL</label><input id="competitorOfficialUrl" type="url" maxlength="2048"></details>
 </form>
<section id="competitorPanel" class="competitor-panel" aria-label="Competitor comparison results" hidden>
 <div class="competitor-panel-heading"><div><span class="sectioncap">SALES RESEARCH / PRODUCT BENCHMARKING</span>
  <h3 id="competitorTitle">Find comparable products</h3>
  <p id="competitorStatus" role="status" aria-live="polite">Enter a Laser Tools part number to search.</p></div>
  <div class="competitor-panel-actions">
   <button type="button" id="competitorRefresh" class="secondary">Refresh results</button>
   <a id="competitorExport" class="competitor-export" download hidden>Export comparison CSV</a>
   <button type="button" id="whyLaserBtn" class="why-laser-action" disabled>✦ Why Choose Laser? Sheet</button>

  </div></div>
 <div id="competitorStats" class="competitor-stats"></div>
 <div id="competitorResults" class="competitor-results"></div>
 <div id="competitorSources" class="competitor-sources"></div>
 <section id="whyLaserPanel" class="why-laser-panel" hidden aria-label="Why Choose Laser sales evidence sheet">
  <div class="why-laser-heading"><div><span class="sectioncap">PRODUCT VS COMPETITOR · VERIFIED EVIDENCE</span><h4>WHY CHOOSE LASER?</h4></div>
  <span>INTERNAL DRAFT · APPROVAL REQUIRED</span>
  <a id="whyLaserPdf" class="why-laser-export" download hidden>Download comparison PDF</a>
  <button type="button" id="whyLaserClose" class="why-compare-close" aria-label="Close comparison sheet">Close ×</button></div>
  <p id="whyLaserStatus" role="status" aria-live="polite"></p>
  <div id="whyLaserContent"></div>
 </section>
 <p class="competitor-disclaimer">Competitor matches are research leads, not guaranteed interchangeable tools. Check each manufacturer's specifications. Used/pre-owned and new prices must not be compared as equivalent. Advertised retailer prices are not RRPs, and VAT treatment may be unconfirmed. Review all data before using it in customer marketing.</p>
</section>
</section>
<section id="salesAssistant" class="saved-promotions sales-assistant studio-tool-view" hidden aria-label="AI Sales Assistant">
 <div class="saved-heading"><div><h2>AI Sales Assistant</h2><p>Build a briefing from verified Laser product details.</p></div></div>
 <form id="salesForm" class="sales-controls" novalidate>
  <div><label for="salesPart">Laser part number</label><input id="salesPart" maxlength="16" placeholder="e.g. 9395" autocomplete="off"></div>
  <div><label for="salesAudience">Customer type</label><select id="salesAudience"><option value="workshop">Independent workshop</option><option value="distributor">Tool distributor</option><option value="fleet">Fleet maintenance</option><option value="van">Mobile tool van</option><option value="dealer">Main dealership</option></select></div>
  <button type="submit" id="salesBuild">Build briefing</button>
  <details class="sales-source-option"><summary>Use an official product URL</summary>
   <label for="salesOfficialUrl">Official product URL</label><input id="salesOfficialUrl" type="url" maxlength="2048" placeholder="https://www.toolconnection.co.uk/products/…">
  </details>
 </form>
 <p id="salesStatus" class="sales-status" role="status" aria-live="polite"></p>
 <div id="salesOutput" class="sales-output" hidden></div>
</section>
<section id="repShareWorkspace" class="saved-promotions studio-tool-view" hidden aria-labelledby="repShareTitle">
 <div class="saved-heading"><div><h2 id="repShareTitle">Rep Share Pack</h2><p>Choose a campaign graphic and a message to share.</p></div></div>
 <div id="repShareEmpty" class="rep-share-pack"><p>Build a campaign to prepare your share pack.</p><a href="#builder">Go to campaign builder</a></div>
<div id="repSharePack" class="rep-share-pack" hidden>
 <div class="rep-share-fields">
  <div><label for="repShareAsset">Graphic</label><select id="repShareAsset"></select></div>
  <div><label for="repShareChannel">Message format</label><select id="repShareChannel"><option value="short_message">WhatsApp</option><option value="email_body">Email</option></select></div>
 </div>
 <label for="repShareText">Review or edit message</label>
 <textarea id="repShareText" rows="5"></textarea>
 <div class="rep-share-actions">
  <button type="button" id="campaignShareSocial" class="asset-share-button share-primary" data-share-url="" data-share-filename="">Share graphic and message</button>
  <button type="button" id="repShareCopy" class="secondary">Copy message</button>
  <a id="repShareDownload" download>Download graphic</a>
 </div>
 <p id="repShareStatus" role="status" aria-live="polite"></p>
</div>
</section>
<section id="quantityQuoteWorkspace" class="saved-promotions studio-tool-view" hidden aria-labelledby="quantityQuoteTitle">
 <div class="saved-heading"><div><h2 id="quantityQuoteTitle">Quantity Quotes</h2><p>Create a meeting-ready offer sheet showing the order quantity, unit price and total.</p></div></div>
 <form id="quantityQuoteForm" class="quantity-quote-form">
  <div class="quantity-quote-fields">
   <label>Laser part number<input name="part" required maxlength="16" pattern="[0-9A-Za-z.\-]{3,16}" placeholder="e.g. 5658"></label>
   <label>Customer / company<input name="customer" required maxlength="100"></label>
   <label>Quantity<input name="quantity" type="number" min="1" max="999999" step="1" inputmode="numeric" required></label>
   <label>Agreed unit price ex VAT (£)<input name="unit_price" inputmode="decimal" placeholder="e.g. 8.00" maxlength="9" required></label>
   <label>VAT rate (%)<input name="vat_rate" inputmode="decimal" value="20" maxlength="5" required></label>
   <label>Approved distributor logo<select name="brand"></select></label>
  </div>
  <label id="quantityQuoteBrandApproval" hidden><input name="brand_approved" type="checkbox"> I have permission to use this logo.</label>
  <label>Delivery / offer notes <small>(optional)</small><textarea name="notes" maxlength="280" rows="3" placeholder="e.g. Delivery subject to confirmation"></textarea></label>
  <label><input name="share_offer" type="checkbox"> Make this a shareable offer</label>
  <fieldset id="shareOfferFields" hidden disabled style="margin:0;min-width:0;padding:0;border:0">
  <div class="quantity-quote-fields">
   <label>Rep name<input name="rep_name" maxlength="80" autocomplete="name" required></label>
   <label>Rep enquiry email<input name="email" type="email" maxlength="120" autocomplete="email" required></label>
   <label>Rep WhatsApp number <small>(optional)</small><input name="whatsapp" type="tel" maxlength="32" autocomplete="tel" placeholder="+44 7700 900123"><small>Include the country code. This number is shared with anyone who opens the offer.</small></label>
   <label>Reviewed product demo link <small>(optional)</small><input name="video" type="url" maxlength="300" placeholder="https://youtu.be/…"></label>
  </div>
  <p id="customerCampaignDeal" class="hero-inline-note" aria-live="polite"></p>
  <label><input type="checkbox" name="publish" required> I approve sharing these offer details with anyone who has the link for up to 24 hours.</label>
  <small>Shared links may expire sooner if the server is replaced.</small>
  </fieldset>
  <button class="sales-submit" type="submit">Download offer sheet</button>
  <p id="quantityQuoteStatus" role="status" aria-live="polite"></p>
  <div id="customerCampaignResult" hidden>
   <a id="customerCampaignPage" target="_blank" rel="noopener noreferrer">Open mobile offer</a>
   <button type="button" id="customerCampaignCopy" class="secondary">Copy offer link</button>
   <a id="customerCampaignPdf" download>Download poster with QR code</a>
  </div>
 </form>
</section>
<section class="studio-quickbar" aria-label="Campaign formats and quick actions">
 <div class="quickbar-item"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-campaign"></use></svg><b>3</b><small>Technical · Price · Product-selected</small></div>
 <div class="quickbar-item"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-image"></use></svg><b>9</b><small>Core artwork files</small></div>
 <div class="quickbar-item"><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-download"></use></svg><b>1</b><small>Complete ZIP download</small></div>
 <div class="quickbar-actions"><strong>QUICK ACTIONS</strong>
  <a href="#assetWorkspace">View campaign assets</a><a href="#copyWorkspace">Edit campaign copy</a>
 </div>
</section>
<section class="studio-workspace" id="studioWorkspace" aria-label="Campaign workspace">
 <section class="asset-workspace" id="assetWorkspace" aria-label="Campaign asset previews">
  <div class="workspace-heading"><div><h2><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-image"></use></svg> Campaign Asset Preview</h2><p id="assetWorkspaceStatus">Three unique posters, Instagram Story and banners will appear after Build Campaign.</p></div><span class="workspace-secondary-note">One campaign builder</span></div>
 </section>
 <section class="copy-workspace" id="copyWorkspace" aria-label="Marketing copy editor">
  <div class="workspace-heading"><div><h2><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-copy"></use></svg> Copy Editor</h2><p>Choose a channel, refine wording and copy it in one place.</p></div></div>
  <div id="copyEmpty" class="studio-empty-copy"><span aria-hidden="true">✎</span><b>Marketing copy ready when you are</b><p>Generate a campaign to preview social, LinkedIn, email and web copy here.</p></div>
 </section>
</section>
<section class="saved-promotions" id="savedPromotions" aria-label="Saved promotions future feature">
 <div class="saved-heading"><div><h2><svg class="hub-icon" aria-hidden="true" focusable="false"><use href="#hub-saved"></use></svg> Saved Promotions Library <span>Coming soon</span></h2><p>Save, reopen, duplicate and organise promotions in a future release.</p></div></div>
 <div class="saved-not-yet"><span aria-hidden="true">☆</span><div><b>Saved campaigns are not enabled yet</b><p>Your finished campaigns can be downloaded as ZIP files today. A searchable library will be added later — no campaigns are being stored by this demo.</p></div></div>
</section>
<details class="taxonomy-explorer" id="taxonomyExplorer">
 <summary>Browse Laser Tools categories &amp; preferred marketing strategies
 <small>Official website hierarchy · product-aware marketing plans</small></summary>
 <div class="taxonomy-explorer-content">
  <label for="taxonomySearch">Find a category or subcategory</label>
  <input id="taxonomySearch" type="search" placeholder="e.g. Engine Timing, Socket Sets, Battery Tools" autocomplete="off">
  <p id="taxonomyCoverage" class="taxonomy-coverage">Full part-number catalogue import not yet completed.</p>
  <p id="taxonomyCount" role="status" aria-live="polite">Open this section to load the category directory.</p>
  <div id="taxonomyMatches"></div>
  <p class="taxonomy-accuracy">Category names are a dated snapshot of the official Laser navigation. A part number is only shown as website-classified when its exact official product URL confirms that path. Suggested audiences and channels need sales-team review.</p>
 </div>
</details>
<details class="studio-deep-tools" id="productStudio" hidden aria-hidden="true">
 <summary>Legacy product poster tools (not part of unified campaign flow)</summary>
 <div id="productRecordSlot" class="record-dock"></div>
 <div id="advancedStudioSlot" class="advanced-dock"></div>
</details>
<div class="content"><aside class="record-panel"><div class="panel-heading"><span class="panel-step">02</span><div><div class="sectioncap">OFFICIAL PRODUCT RECORD</div><h2>Review product details</h2><p>Check the information before sharing.</p></div></div><div id="record" class="record"><div class="placeholder"><div class="placeholder_icon">⌕</div><b>Search for a product</b><p>Official details and photography appear here.</p></div></div></aside>
<section class="right"><div class="previewtop"><div class="panel-heading"><span class="panel-step">03</span><div><div class="sectioncap">YOUR MARKETING ASSETS</div><h2>Campaign posters</h2><p>Three different roles, layouts and verified selling points for this specific tool.</p></div></div><span class="formats-chip">3 FORMATS</span></div>
<div id="previewCampaignCallout" class="preview-campaign-callout" hidden>
 <p><b>These are only three quick previews.</b> To generate the complete AI marketing campaign, including all nine graphics and the downloadable pack, choose Build Full Campaign.</p>
 <button type="button" id="previewBuildFull">Build All 9 Graphics</button>
</div>
<section id="campaignProgress" class="campaign-progress" aria-label="Live artwork generation progress" hidden>
 <div class="campaign-progress-heading">
  <h3>Live campaign artwork</h3>
  <span id="campaignProgressCount" role="status" aria-live="polite">0 of 9 graphics ready</span>
 </div>
 <p id="campaignProgressStage" role="status" aria-live="polite">Verifying the product…</p>
 <div id="campaignProgressGrid" class="campaign-progress-grid"></div>
 <p id="campaignProgressZip" class="campaign-progress-zip">Full ZIP preparing — individual graphics will become available after quality checks.</p>
</section>
<div id="previews" class="previews"><div class="posterempty"><b>Your posters will appear here</b><p>Enter a part number to create three branded previews.</p></div></div>
<section class="campaign-dashboard" id="campaignResults" hidden aria-label="Complete marketing campaign">
<div class="campaign-results-heading"><div><span class="sectioncap">ONE-CLICK CAMPAIGN / READY TO REVIEW</span><h3 id="campaignTitle">Your campaign pack</h3><p id="campaignSummary">Review all copy, image rights and prices before publishing. Nothing downloads automatically.</p><p id="campaignQuality" class="campaign-quality" aria-live="polite"></p></div><div class="campaign-download-choice">
 <a id="campaignDownload" class="campaign-download" href="#" download>Download complete ZIP ↓</a>
 <button type="button" id="campaignShareZip" class="asset-share-button" data-share-url="" data-share-filename="">↗ Share complete ZIP</button>
 </div></div>

<section class="marketing-strategy-panel" id="marketingStrategyPanel" hidden aria-label="Product-specific AI marketing strategy">
 <div class="marketing-strategy-heading"><div><span class="sectioncap">PRODUCT-SPECIFIC MARKETING INTELLIGENCE</span><h4>Recommended marketing approach</h4></div><span id="strategyMethod" class="strategy-method"></span></div>
 <div class="marketing-strategy-grid">
  <div class="strategy-field"><small id="strategyCategoryLabel">Product category</small><b id="strategyCategory"></b><span class="strategy-category-source" id="strategyCategorySource"></span></div>
  <div class="strategy-field"><small>Suggested target audience</small><b id="strategyAudience"></b></div>
  <div class="strategy-field"><small>Recommended sales angle</small><b id="strategyFocus"></b></div>
  <div class="strategy-field"><small>Recommended channels</small><b id="strategyChannels"></b></div>
 </div>
 <div class="marketing-proof"><small>Category-specific marketing strategy</small><p id="strategyLens"></p><small>Why this is recommended</small><p id="strategyReason"></p><small>Verified manufacturer selling point</small><p id="strategyProof"></p></div>
 <p class="strategy-warning">Audience and channel recommendations are marketing hypotheses, not verified prospects. The team must approve the approach and all manufacturer claims before publication.</p>
</section>
<div class="campaign-angle-cards" id="campaignAngles"></div>
<div class="campaign-role-note">These posters serve different purposes: technical/application, price promotion and a third category-specific marketing angle. The actual Laser Tools product photo is always genuine.</div>
<h4>Three posters · Story · Social · Banners</h4><p id="campaignAssetCount" class="campaign-count" role="status" aria-live="polite"></p><p class="share-lead">Share an image directly from the website — no need to save it to Files first. Your phone's share sheet lets you choose an installed app.</p><div class="campaign-asset-grid" id="campaignAssets"></div><p class="share-help">Tap <b>Share to apps</b> and select WhatsApp, Instagram, Facebook or another compatible option in your phone's share sheet. App availability and supported formats vary. Suggested captions are in the Copy Editor.</p>

<section class="campaign-poster-editor" id="campaignPosterEditor" hidden aria-label="Edit selected poster">
 <div class="poster-edit-heading"><div><span class="sectioncap">EDIT VERIFIED CAMPAIGN POSTER</span><h4 id="posterEditTitle">Edit one poster</h4><p>Choose from verified manufacturer photos; part number, source facts and RRP remain protected.</p></div><button type="button" id="posterEditClose" class="ai-secondary">Close</button></div>
 <div class="poster-edit-layout">
  <div class="poster-edit-visual">
   <img id="posterEditPreview" alt="Selected full-quality Laser poster; click the controls below to edit it" loading="lazy">
   <div class="poster-edit-hotspots" aria-label="Edit a specific poster element">
    <button type="button" data-editor-focus="posterEditHeadline">Headline</button>
    <button type="button" data-editor-focus="posterEditPhotoPicker">Product photo</button>
    <button type="button" data-editor-focus="posterEditFeature">Selling point</button>
    <button type="button" data-editor-focus="posterEditVariant">Layout</button>
   </div>
   <small>The source product photo and verified selling points are preserved. Save to re-render only this poster.</small>
  </div>
  <div class="poster-edit-controls">
   <label for="posterEditHeadline">Headline (official product name)<input id="posterEditHeadline" maxlength="120" autocomplete="off"></label>
   <label for="posterEditFeature">Manufacturer-verified featured fact<select id="posterEditFeature"></select></label>
   <label for="posterEditVariant">Layout variation<select id="posterEditVariant"><option value="0">Layout 1</option><option value="1">Layout 2</option><option value="2">Layout 3</option></select></label>
   <fieldset class="poster-photo-field"><legend>Choose a genuine Laser product photo</legend>
    <div id="posterEditPhotoPicker" class="poster-photo-choices" role="radiogroup" aria-label="Verified product photograph"></div>
    <small>Only manufacturer images from this exact part number. Each image passes the original quality checks.</small>
   </fieldset>
   <div id="posterEditPriceOptions" class="poster-edit-price-options" hidden>
    <label for="posterEditPriceStyle">Price presentation<select id="posterEditPriceStyle">
     <option value="panel">Price panel</option><option value="plaque">Price plaque</option><option value="sticker">Price sticker</option>
     <option value="tag">Price tag</option><option value="banner">Price banner</option>
    </select></label>
    <label for="posterEditHeadlineSize">Headline styling<select id="posterEditHeadlineSize">
     <option value="normal">Standard</option><option value="large">Bold &amp; large</option><option value="small">Compact</option>
    </select></label>
   </div>
  </div>
 </div>
 <p class="poster-edit-disclaimer">Select a genuine manufacturer image and a verified fact. Layout errors are automatically corrected using existing approved arrangements. Only the selected poster and ZIP are updated; review the draft before publication.</p>
 <div class="poster-edit-actions"><button type="button" class="primary" id="posterEditSave">Update this poster</button><span id="posterEditStatus" role="status" aria-live="polite"></span></div>
</section>
<section class="campaign-social-ideas" id="campaignSocialIdeas" hidden aria-label="Instagram Story and social suggestions">
 <h4>Instagram Story &amp; sharing suggestions</h4>
 <p>Use the suggested story sequence alongside the individual shareable graphics. All wording needs review.</p>
 <div id="storySuggestions" class="story-suggestion-cards"></div>
 <div id="campaignSocialTip" class="campaign-social-tip"></div>
 </section>
<p class="campaign-legal">DRAFT ONLY · Check current RRP, VAT, claims, applications, customer logo permissions and company approval before any external use.</p>
</section>
<section id="unifiedCopyStudio" class="campaign-copy-studio" hidden aria-label="Single marketing copy editor">
<div class="ai-copy-heading"><div><span id="copyStudioOrigin" class="sectioncap">CAMPAIGN COPY / READY-TO-EDIT DRAFTS</span><h3>Marketing Copy Studio</h3><p>Choose the selling angle, then where you'll publish. Use one clear writing goal to make a genuinely different draft, not five versions of the same text.</p></div></div>
<div class="copy-step-label">1 · What are we highlighting?</div>
<div id="campaignCopyAngles" class="ai-copy-design-tabs" role="group" aria-label="Campaign selling angle"></div>
<div class="copy-step-label">2 · Where will it be used?</div>
<div id="campaignCopyChannels" class="ai-copy-channels" role="group" aria-label="Marketing content type">
 <button type="button" data-campaign-channel="social_caption">Social post</button>
 <button type="button" data-campaign-channel="linkedin_post">LinkedIn</button>
 <button type="button" data-campaign-channel="email_body">Email</button>
 <button type="button" data-campaign-channel="website_listing">Website</button>
 <details class="copy-extra-formats"><summary>Other formats</summary>
  <div class="copy-extra-buttons">
   <button type="button" data-campaign-channel="short_message">Short message</button>
   <button type="button" data-campaign-channel="hashtags">Hashtags</button>
  </div>
 </details>
</div>
<label id="campaignCopyLabel" class="ai-copy-label" for="campaignCopyText">Social caption</label>
<textarea id="campaignCopyText" rows="9" spellcheck="true" aria-label="Editable campaign copy text"></textarea>

<div class="rewrite-tools" aria-label="Improve suggested marketing copy">
 <div class="rewrite-tools-title"><b>3 · Choose one writing goal</b><span>Official verified facts · British English</span></div>
 <div class="copy-audience-row">
  <label for="copyAudience">Writing for</label>
  <select id="copyAudience" aria-label="Target audience for rewriting">
   <option value="trade">Trade buyers / distributors</option>
   <option value="workshop">Workshop technicians</option>
   <option value="retail">Retail customers</option>
  </select>
 </div>
 <div class="rewrite-options" id="rewriteOptions" role="group" aria-label="Distinct copywriting goals">
  <button type="button" data-rewrite-mode="shorter" title="Condense into an easy-to-scan message">Short &amp; sharp</button>
  <button type="button" data-rewrite-mode="hook" title="Lead with a different opening using supported facts">Stronger opening</button>
  <button type="button" data-rewrite-mode="evidence" title="Put a verified technical detail first">Lead with evidence</button>
  <button type="button" data-rewrite-mode="enquiry" title="Give the customer a reason to request information">Invite enquiries</button>
  <div class="rewrite-language-check">
   <span>Language or factual issue?</span>
   <button type="button" data-rewrite-mode="english">Check English &amp; facts</button>
  </div>
 </div>
 <div id="rewritePreview" class="rewrite-preview" hidden>
  <div class="rewrite-preview-heading"><b>Suggested rewrite</b><small id="rewriteMethod">Review before applying</small></div>
  <textarea id="rewritePreviewText" rows="6" readonly aria-label="Suggested rewrite preview"></textarea>
  <div class="rewrite-preview-actions">
   <button type="button" class="rewrite-apply" id="rewriteApply">Apply to text editor</button>
   <button type="button" class="rewrite-discard" id="rewriteDiscard">Keep original</button>
  </div>
 </div>
 <div class="rewrite-bottom"><button type="button" id="rewriteUndo" class="rewrite-undo" hidden>↶ Undo last rewrite</button>
 <span id="rewriteStatus" role="status" aria-live="polite">Choose a style to preview a safer, more polished version.</span></div>
</div>
<div class="ai-copy-actions"><button type="button" id="campaignCopyCurrent" class="ai-secondary">Copy this text</button>
<button type="button" id="campaignCopyAll" class="ai-secondary">Copy all campaign wording</button>
<button type="button" id="campaignCopyReset" class="ai-secondary">Reset this draft</button>
<span id="campaignCopyStatus" role="status" aria-live="polite"></span></div>
<p id="copyStudioNote" class="ai-copy-disclaimer">Your edits are kept when changing tabs. Review all wording before publishing.</p>
</section>
<section class="ai-explore" id="aiExplore" hidden aria-hidden="true"><div class="ai-explore-top"><div><span class="sectioncap">OPTIONAL / GENERATIVE AI</span><h3>Three AI promotional designs</h3><p>One click makes three photographic promotional campaigns matched to the actual tool: battery chargers with car-battery service scenes, engine tools with engine workshops, and more. Real manufacturer product photos, licensed background photography and verified prices. No prompts needed.</p></div><button type="button" class="primary" id="generateAI" disabled>✦ Generate with AI</button></div><div id="aiIdeas" class="ai-ideas" aria-live="polite"></div>
</section><section id="aiEditor" class="ai-editor" hidden aria-label="Edit selected AI promotional poster">
<div class="ai-editor-heading"><div><span class="sectioncap">DESIGN EDITOR / SELECTED POSTER</span><h3 id="aiEditorTitle">Edit AI poster</h3><p>Personalise this poster without affecting the other two. The genuine product photo and verified RRP stay locked.</p></div><button type="button" id="aiEditorClose" class="ai-close">Close editor ✕</button></div>
<div class="ai-editor-main"><div class="ai-editor-visual"><img id="aiEditorPreview" alt="Live selected AI poster artwork preview" src=""><a id="aiEditorDownload" download="Laser_AI_edited_poster.png" href="#">Download edited PNG ↓</a><button type="button" id="aiEditorShare" class="asset-share-button share-primary">↗ Share edited image to apps</button><small>Your edits update this poster in the gallery. Download to keep a copy.</small></div>
<form id="aiEditorForm" class="ai-editor-controls">
 <label for="aiEditHeadline">Promotional headline</label><input id="aiEditHeadline" type="text" minlength="1" maxlength="48" required placeholder="e.g. Ford EcoBlue Crankshaft Pulley Removal">
 <div class="ai-two-cols"><div><label for="aiEditTone">Headline tone</label><select id="aiEditTone"><option value="trade">UK trade / workshop</option><option value="technical">Technical / application</option><option value="premium">Premium / understated</option><option value="sales">Product benefits</option></select></div><div><label for="aiEditHeadlineSize">Headline size</label><select id="aiEditHeadlineSize"><option value="small">Compact</option><option value="normal" selected>Balanced</option><option value="large">Large</option></select></div></div>
 <div class="ai-headline-buttons"><button type="button" id="aiGenerateOneHeadline" class="ai-secondary">✦ New headline only</button><button type="button" id="aiSuggestHeadlines" class="ai-secondary">✦ Suggest 3 headlines</button></div><div id="aiHeadlineChoices" class="ai-headline-choices" aria-live="polite"></div>
 <label class="ai-inline-check"><input id="aiEditShowSubline" type="checkbox"> Show supporting subheading</label><label for="aiEditSubline">Supporting subheading</label><input id="aiEditSubline" type="text" maxlength="82" placeholder="Optional short supporting line">
 <label for="aiEditPalette">Colour palette</label><select id="aiEditPalette"><option value="0">Style A</option><option value="1">Style B</option><option value="2">Style C</option></select>
 <div class="ai-colour-row"><div><label for="aiEditAccent">Accent colour</label><input id="aiEditAccent" type="color" value="#FFC82E"></div><div><label for="aiEditBgColour">Background colour</label><input id="aiEditBgColour" type="color" value="#056DB9"></div></div>
 <small class="ai-hint">Background tones are adjusted for readable Laser Tools branding.</small>
 <label for="aiEditBackground">Background / context</label><select id="aiEditBackground"><option value="clean">Clean brand background</option><option value="grid">Technical grid</option><option value="rings">Circular graphics</option><option value="context">Automatic real photo for this tool</option><option value="workshop">Real vehicle workshop photo</option><option value="bench">Real toolbench photo</option><option value="engine">Real engine-service photo</option></select>
 <div class="ai-two-cols"><div><label for="aiEditIntensity">Background strength <output id="aiEditIntensityValue">50</output>%</label><input type="range" id="aiEditIntensity" min="0" max="100" value="50"></div><div><label for="aiEditShapes">Graphic shapes</label><select id="aiEditShapes"><option value="0">None</option><option value="1">Subtle</option><option value="2" selected>Balanced</option><option value="3">Bold</option></select></div></div>
 <label for="aiEditSceneFile">Optional genuine workshop background photo</label><input type="file" id="aiEditSceneFile" accept="image/png,image/jpeg,image/webp"><button type="button" id="aiSceneRemove" class="ai-text-button">Remove uploaded background</button><small id="aiSceneNote" class="ai-hint">Upload an approved photo (max 2 MB), or use the curated genuine workshop images. Background stock photography does not demonstrate the specific tool.</small>
 <label for="aiEditDisplay">Product photo treatment</label><select id="aiEditDisplay"><option value="shadow">Clean cutout + soft shadow</option><option value="cutout">Cutout only</option><option value="glow">Cutout + subtle glow</option><option value="panel">Framed official photo</option></select>
 <div class="ai-three-sliders"><div><label for="aiEditScale">Product scale <output id="aiEditScaleValue">100</output>%</label><input id="aiEditScale" type="range" min="70" max="160" step="5" value="100"></div><div><label for="aiEditX">Horizontal <output id="aiEditXValue">0</output></label><input id="aiEditX" type="range" min="-100" max="100" step="10" value="0"></div><div><label for="aiEditY">Vertical <output id="aiEditYValue">0</output></label><input id="aiEditY" type="range" min="-100" max="100" step="10" value="0"></div></div>
 <label for="aiEditPriceStyle">RRP badge style</label><select id="aiEditPriceStyle"><option value="bubble">Circular price bubble</option><option value="plaque">Premium outlined plaque</option><option value="banner">Bold price banner</option><option value="tag">Angled price tag</option><option value="sticker">Promotional starburst sticker</option><option value="corner">Folded corner ticket</option><option value="panel">Large split-colour price panel</option></select>
 <label for="aiEditPricePosition">RRP placement</label><select id="aiEditPricePosition"><option value="standard">Original position</option><option value="opposite">Opposite side / alignment</option></select>
 <div class="ai-lock"><strong>Locked for accuracy</strong><span>Official tool photo · Part number · Product title · Verified RRP and VAT · Product features</span></div>
 <p id="aiEditStatus" class="ai-edit-status" aria-live="polite">Choose settings and apply your changes.</p>
 <button type="submit" id="aiEditApply" class="primary">Apply changes to this poster</button>
 <button type="button" id="aiEditRegenerate" class="ai-regenerate">✦ Regenerate this design</button>
 <small class="ai-hint">Regenerate asks Gemini for fresh product-specific wording in your selected tone. Manual layout changes do not call Gemini. The manufacturer photo and verified RRP cannot be replaced or altered here.</small>
</form></div></section><dialog class="ai-lightbox" id="aiPosterPreview" aria-label="Full-size AI promotional poster"><div class="ai-lightbox-top"><strong id="aiPosterTitle">AI promotional poster</strong><button type="button" id="aiPosterClose" aria-label="Close poster preview">Close ✕</button></div><img id="aiPosterImage" alt="Full-size AI poster preview" src=""></dialog><div class="reviewstrip"><label class="approval"><input type="checkbox" id="reviewed" disabled><span>I've checked the product information and posters</span></label><small>Company review required before publication.</small></div>
<div class="downloadbar"><div><b>Download your marketing pack</b><small>3 PNG posters · technical PDF · marketing copy · source information</small></div><div class="legacy-export-actions"><button id="download" disabled class="primary">Download all assets (ZIP) ↓</button><button type="button" id="legacyShareZip" class="asset-share-button" disabled>↗ Share prepared ZIP</button></div></div></section></div>
<section id="how" class="how"><div class="how-intro"><div class="sectioncap">MADE FOR REPS &amp; DISTRIBUTORS</div><h2>Simple from start to finish</h2><p>A faster way to prepare product marketing drafts using genuine manufacturer information.</p></div><div class="how-grid"><div><span class="how-icon">01</span><b>Find</b><p>Retrieve a genuine Laser Tools product image and official details.</p></div><div><span class="how-icon">02</span><b>Review</b><p>Check specifications, applications and UK pricing.</p></div><div><span class="how-icon">03</span><b>Download</b><p>Save promotional, technical and sales poster drafts.</p></div></div></section>
<footer><p>Independent internal pilot. Public Laser Tools / Tool Connection information is used with source attribution. Prices, product claims, artwork and imagery require approval before external release.</p></footer>
</div></main>
<div id="shareNotice" class="share-notice" role="status" aria-live="polite" hidden><span id="shareNoticeText"></span><button type="button" id="shareNoticeClose" aria-label="Dismiss sharing message">×</button></div>
<script>
const $=id=>document.getElementById(id);let campaignData=null;let active=null;let activePhoto=null;let staffApplied=null;let staffBasis='ex';let inflight=false;let aiConcepts=[],aiOriginals=[],currentAiEditor=-1,aiEditing=false;
function esc(s){return String(s??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));}


// Native iOS/Android sharing. Image/ZIP blobs are prepared *before* the tap:
// Safari's Web Share API needs the user gesture to reach navigator.share()
// synchronously, not after waiting for a network fetch.
const preparedShareFiles=new WeakMap();
let legacyShareFile=null;
let shareNoticeTimer=null;
function canNativeShareFiles(){
 return typeof File==='function'&&typeof navigator.share==='function';
}
function showShareNotice(message){
 const notice=$('shareNotice');
 $('shareNoticeText').textContent=message;
 notice.hidden=false;
 if(shareNoticeTimer)clearTimeout(shareNoticeTimer);
 shareNoticeTimer=setTimeout(()=>{notice.hidden=true;},11000);
}
$('shareNoticeClose').addEventListener('click',()=>{$('shareNotice').hidden=true;});
function shareNativeFile(file,text){
 if(!file||!canNativeShareFiles()){
  showShareNotice('This browser cannot share files directly. Use Download PNG/ZIP, then share the saved file from Photos or Files.');
  return;
 }
 const payload=text?{files:[file],text}:{files:[file]};
 let shareable=true;
 if(typeof navigator.canShare==='function'){
  try{shareable=navigator.canShare(payload);}catch(error){shareable=false;}
 }
 if(!shareable){
  showShareNotice(file.type==='application/zip'
   ?'Your phone does not support sharing ZIP files directly. Try an individual image or download the ZIP instead.'
   :'This browser will not send this image to other apps. Open the website in Safari or Chrome and use Share to apps there.');
  return;
 }
 // CRITICAL: call share() right in this tap handler, without awaits.
 try{
  const pending=navigator.share(payload);
  Promise.resolve(pending).then(()=>showShareNotice('Share sheet completed. Check the receiving app before posting.'))
   .catch(error=>{
    if(error?.name==='AbortError')return;
    showShareNotice('The image could not be shared with that app. Download the PNG and share it from Photos instead.');
   });
 }catch(error){
  showShareNotice('Your browser could not open the share sheet. Download the file and share it from Photos or Files.');
 }
}
function fileFromPngDataUrl(dataUrl,filename){
 if(typeof dataUrl!=='string'||!dataUrl.startsWith('data:image/png;base64,')||typeof File!=='function')return null;
 const encoded=dataUrl.slice(dataUrl.indexOf(',')+1),binary=atob(encoded),bytes=new Uint8Array(binary.length);
 for(let i=0;i<binary.length;i++)bytes[i]=binary.charCodeAt(i);
 return new File([bytes],filename,{type:'image/png'});
}
function shareDataImage(dataUrl,filename){
 try{shareNativeFile(fileFromPngDataUrl(dataUrl,filename));}
 catch(error){showShareNotice('Could not prepare this image. Please use Download PNG.');}
}
function prepareShareButton(button){
 if(!button||!button.dataset.shareUrl||button.dataset.shareLoading==='1')return;
 if(!canNativeShareFiles()){
  button.disabled=false;
  button.title='Your browser may require you to download the file first';
  return;
 }
 const url=button.dataset.shareUrl,name=button.dataset.shareFilename||'LASER_Artwork.png';
 preparedShareFiles.delete(button);
 const kind=name.toLowerCase().endsWith('.zip')?'application/zip':'image/png';
 const originalLabel=button.textContent;
 button.disabled=true;button.textContent='Preparing share…';
 button.dataset.shareLoading='1';
 fetch(url,{credentials:'same-origin',cache:'no-store'}).then(response=>{
  if(!response.ok)throw Error('File no longer available');
  return response.blob();
 }).then(blob=>{
  if(button.dataset.shareUrl!==url)return;
  const file=new File([blob],name,{type:kind});
  // Cache for a direct tap. Never wait for fetch inside the share tap.
  // Some WebKit builds expose share() without canShare(); share() itself
  // will report unsupported file types, so keep download as the fallback.
  preparedShareFiles.set(button,file);
  button.disabled=false;button.textContent=originalLabel;
 }).catch(error=>{
  if(button.dataset.shareUrl!==url)return;
  button.disabled=false;button.textContent=originalLabel;
  button.title='Share preview unavailable — use the download link';
 }).finally(()=>{if(button.dataset.shareUrl===url)delete button.dataset.shareLoading;});
}
function prepareShareButtons(root){
 // On mobile, eagerly fetching a 5 MB ZIP plus every PNG for sharing can
 // exhaust Safari memory just as its artwork gallery is being displayed.
 // Preload ONLY after the user requests that individual share file.
 if(root)root.querySelectorAll('button[data-share-url]').forEach(button=>{
  button.disabled=false;
  button.title='Tap once to prepare this file; tap again to open the share sheet';
 });
}
document.addEventListener('click',event=>{
 const button=event.target.closest('button[data-share-url]');
 if(!button||button.disabled)return;
 if(button.id==='campaignShareSocial')updateRepShareGraphic();
 const file=preparedShareFiles.get(button);
 if(file){shareNativeFile(file,button.id==='campaignShareSocial'?$('repShareText').value.trim():undefined);return;}
 if(!canNativeShareFiles()){
  showShareNotice('This browser does not support sharing images directly. Open Laser Product Studio in Safari or Chrome to use the phone share sheet.');
  return;
 }
 showShareNotice('Preparing this image for sharing. Tap Share to apps again when preparation finishes — no download required.');
 // A failed preload can be retried without navigating away.
 if(button.dataset.shareLoading!=='1')prepareShareButton(button);
});
$('legacyShareZip').addEventListener('click',()=>{
 if(legacyShareFile)shareNativeFile(legacyShareFile);
});


let taxonomyExplorerRows=null;
function flattenTaxonomy(data){
 const result=[];
 (data.categories||[]).forEach(root=>{
  result.push({path:root.name,marketing:root.marketing});
  (root.departments||[]).forEach(group=>{
   const groupPath=root.name+' › '+group.name;
   result.push({path:groupPath,marketing:group.marketing});
   (group.subcategories||[]).forEach(leaf=>{
    result.push({path:groupPath+' › '+leaf.name,marketing:leaf.marketing});
   });
  });
 });
 return result;
}
function renderTaxonomyExplorer(){
 if(!taxonomyExplorerRows)return;
 const query=$('taxonomySearch').value.toLowerCase().trim();
 const matching=taxonomyExplorerRows.filter(item=>
  item.path.toLowerCase().includes(query)||(item.marketing?.label||'').toLowerCase().includes(query));
 $('taxonomyCount').textContent='Showing '+Math.min(40,matching.length)+' of '+matching.length+
  ' matching category paths. Refine the search to find a specific subcategory.';
 $('taxonomyMatches').innerHTML=matching.slice(0,40).map(item=>
  '<div class="taxonomy-result"><b>'+esc(item.path)+'</b><span>'+esc(item.marketing?.label||'Verified product marketing')+
  ' · '+esc((item.marketing?.channels||[]).join(' + '))+'</span></div>').join('')||
  '<p class="taxonomy-no-results">No category matches that search.</p>';
}
$('taxonomySearch').addEventListener('input',renderTaxonomyExplorer);
$('taxonomyExplorer').addEventListener('toggle',async()=>{
 if(!$('taxonomyExplorer').open||taxonomyExplorerRows)return;
 $('taxonomyCount').textContent='Loading official category directory…';
 try{
  const response=await fetch('/api/catalogue/taxonomy',{headers:{Accept:'application/json'}});
  const data=await readApiJson(response);
  taxonomyExplorerRows=flattenTaxonomy(data);
  $('taxonomyCoverage').textContent=(data.part_numbers_indexed||0)+
   ' official part-number URLs indexed so far; the full catalogue still needs an approved product export.';
  renderTaxonomyExplorer();
 }catch(error){$('taxonomyCount').textContent='Category directory unavailable. Refresh and try again.';}
});

function installMarketingHubLayout(){
 // Relocate existing functional controls into the approved dashboard structure.
 // IDs and event handlers remain unchanged; no duplicate editors or poster APIs.
 const assets=$('assetWorkspace'),copy=$('copyWorkspace');
 // The original content pane is hidden after relocating the dashboard.
 // Move progress into the visible workspace too, or all nine cards vanish.
 assets.appendChild($('campaignProgress'));
 assets.appendChild($('previews'));
 assets.appendChild($('campaignResults'));
 copy.appendChild($('unifiedCopyStudio'));
 const record=document.querySelector('.record-panel');
 const advanced=document.querySelector('.right');
 $('productRecordSlot').appendChild(record);
 $('advancedStudioSlot').appendChild(advanced);
 const previewDialog=$('aiPosterPreview');
 if(previewDialog)document.body.appendChild(previewDialog);
 const old=document.querySelector('.content');
 if(old)old.hidden=true;
}
installMarketingHubLayout();
function refreshWorkspaceHeading(product){
 $('assetWorkspaceStatus').textContent=product
  ?'Part '+String(product.part||'')+' · '+String(product.title||'')+' — review all artwork before publishing.'
  :'Enter a product part number above to prepare the campaign assets.';
 if(product&&product.part){
  const image=$('heroProductPhoto');
  image.hidden=false;
  image.src=activePhoto||'/api/photo/'+encodeURIComponent(product.part);
 }
}
function showCopyEmpty(){
 $('copyEmpty').hidden=!$('unifiedCopyStudio').hidden;
}
document.querySelectorAll('[data-open-studio]').forEach(control=>control.addEventListener('click',()=>{
 $('productStudio').open=true;
 $('productStudio').scrollIntoView({behavior:'smooth',block:'start'});
}));
document.querySelectorAll('[data-open-ai]').forEach(control=>control.addEventListener('click',()=>{
 $('productStudio').open=true;
 $('aiExplore').scrollIntoView({behavior:'smooth',block:'start'});
}));

function setState(message,type='neutral'){const el=$('status');el.className='status '+type;el.textContent=message;}
function selectedDistributor(){return $('distributorBrand').value;}
function clearCampaign(){campaignData=null;syncRepShareAvailability();$('campaignResults').hidden=true;$('campaignProgress').hidden=true;$('previews').hidden=false;$('previewCampaignCallout').hidden=!activePhoto;if(copyStudioData?.origin==='campaign'){copyStudioData=null;rewriteNonce++;pendingCopyRewrite=null;rewriteUndoHistory={};$('unifiedCopyStudio').hidden=true;}showCopyEmpty();$('campaignStatus').textContent='Enter a part number to begin. Generated marketing requires review before publication.';}
function updateDistributorPreview(){
 legacyShareFile=null;$('legacyShareZip').disabled=true;
 const id=selectedDistributor(),target=$('distributorPreview');
 const labels={gsf:'GSF Car Parts',euro:'Euro Car Parts',mpd:'Motor Parts Direct'};
 target.innerHTML=id==='none'?'<span>LASER TOOLS ONLY</span>':
   '<img src="/api/distributor-logo/'+encodeURIComponent(id)+'" alt="'+esc(labels[id]||'Distributor')+' logo">';
 target.setAttribute('aria-label',id==='none'?'No customer branding':(labels[id]||'Selected customer logo'));
 if(active){
   $('reviewed').checked=false;$('download').disabled=true;
   setProgress(2);showPreviews(active,activePhoto);clearAiDesigns();clearCampaign();
   setState(id==='none'?'Laser Tools-only posters selected. Review the previews.':
     (labels[id]+' branding applied to all three poster previews. Review before downloading.'),'success');
 }
}
function reset(){$('previewCampaignCallout').hidden=true;$('campaignProgress').hidden=true;legacyShareFile=null;$('legacyShareZip').disabled=true;$('generateAI').disabled=true;clearAiDesigns();clearCampaign();refreshWorkspaceHeading(null);setProgress(1);active=null;activePhoto=null;staffApplied=null;$('staffRrp').value='';$('staffRrpBasis').value='ex';$('staffReview').checked=false;$('reviewed').checked=false;$('reviewed').disabled=true;$('download').disabled=true;$('previews').innerHTML='<div class="posterempty">Retrieving genuine product details and photograph…</div>';}
function setProgress(stage){document.querySelectorAll('.step[data-step]').forEach(el=>{const n=Number(el.dataset.step);el.classList.toggle('active',n===stage);el.classList.toggle('complete',n<stage);if(n===stage)el.setAttribute('aria-current','step');else el.removeAttribute('aria-current');});}
function productCard(p,photo){const fs=(p.features||[]).filter(x=>x.length<180);const specs=Object.entries(p.specs||{}).slice(0,8).map(([k,v])=>'<div class="spec"><span>'+esc(k)+'</span><b>'+esc(v)+'</b></div>').join('');const warns=(p.warnings||[]).map(x=>'<p class="warn">'+esc(x)+'</p>').join('');const full=String(p.description||'');const desc=full.length>250?full.slice(0,244).replace(/\s+\S*$/,'')+'…':full;const staff=String(p.price_source||'').startsWith('Staff entry');return '<div class="found"><div class="sourcepill">✓ Official manufacturer record</div><h3><span class="sku-label">PART NO. '+esc(p.part)+'</span>'+esc(p.title)+'</h3><div class="recordphoto">'+(photo?'<img src="'+esc(photo)+'" alt="Official Laser Tools product image">':'<div class="nophoto">No verified photograph</div>')+'</div><div class="price"><span>'+(p.price?(staff?'Staff-reviewed draft RRP':'Manufacturer UK RRP'):'PRICE')+'</span><b>'+esc(p.price||'On request')+'</b><small>'+esc(p.price_status||(p.price?'Confirm before publishing':'No verified RRP available'))+'</small></div><div class="marketing-direction" id="product-marketing-direction"><div class="marketing-direction-title"><span class="marketing-direction-icon">✦</span><span>PRODUCT-AWARE MARKETING</span></div><div class="marketing-family"><b>'+esc(((p.marketing_direction||{}).site_category_path||[]).length
 ?(p.marketing_direction.site_category_path.join(' › '))
 :((p.marketing_direction||{}).category_label||'Category not confirmed'))+'</b><span class="marketing-mode">'+esc((p.marketing_direction||{}).visual_style||'workshop_essential')+'</span></div><div class="marketing-angle">'+esc((p.marketing_direction||{}).marketing_angle||'Verified product features and benefits')+'</div><div class="marketing-support">Automatically selects marketing priorities from the official product record. Review before publishing.</div></div><div class="record-summary"><h4>Product overview</h4><p>'+esc(desc)+'</p></div>'+(fs.length?'<div class="key-list"><h4>Key features</h4><ul>'+fs.slice(0,3).map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul></div>':'')+'<details class="record-details"><summary>View all product information</summary><div class="record-full"><h4>Full description</h4><p>'+esc(full)+'</p><h4>Features</h4><ul>'+fs.slice(0,8).map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul><h4>Specifications</h4>'+(specs||'No further verified specifications')+'</div></details><div class="sourceinfo"><div>Source checked: '+esc(p.source_checked||'Not available')+'</div><a href="'+esc(p.source||'#')+'" target="_blank" rel="noopener noreferrer">Official product page ↗</a></div>'+warns+'</div>';}
function showPreviews(p,photo){$('previewCampaignCallout').hidden=!photo;if(!photo){$('previews').innerHTML='<div class="posterempty">No verified image was found. Posters are withheld rather than inventing a tool photograph.</div>';return;}const layouts=String(p.technical_layout||'').toLowerCase();const marketing=p.marketing_direction||{};const styles=[['Hero','01','Promotional advert',marketing.marketing_angle||'Product-led campaign'],['Technical','02','Technical information',layouts?layouts+' detail layout':'Product breakdown'],['Price','03','RRP / sales poster','Price-led customer sales material']];$('previews').innerHTML=styles.map(([key,num,title,desc])=>{const url='/api/poster/'+encodeURIComponent(p.part)+'/'+key+'?design=v19&distributor_brand='+encodeURIComponent(selectedDistributor())+(staffApplied?'&staff_rrp_ex='+encodeURIComponent(staffApplied)+'&staff_rrp_reviewed=1&staff_rrp_basis='+encodeURIComponent(staffBasis):'');return '<article class="posteritem"><div class="poster-cardheading">'+num+' / '+title+'</div><div class="posterthumb"><img loading="lazy" src="'+url+'" alt="'+esc(title)+' preview" onerror="this.onerror=null;this.style.display=\'none\';this.parentElement.insertAdjacentHTML(\'beforeend\',\'<span class=loaderror>Preview unavailable. Open full size to retry.</span>\')"></div><div class="posteritemfoot"><div><b>'+title+'</b><small>'+esc(desc)+'</small></div><div class="asset-links"><a target="_blank" rel="noopener noreferrer" href="'+url+'">View full size ↗</a><a download="LASER_'+esc(p.part)+'_'+key+'.png" href="'+url+'">Download PNG</a><button type="button" class="asset-share-button share-primary" data-share-url="'+esc(url)+'" data-share-filename="LASER_'+esc(p.part)+'_'+key+'.png">↗ Share to apps</button></div></div></article>';}).join('');prepareShareButtons($('previews'));}
// Render's free-hosting wake/deploy screen is HTML, NOT our product JSON.
// Never show a raw "Unexpected token <" error. GET lookups can safely retry;
// AI POST requests are not replayed because they may invoke a model.
async function readApiJson(response){
 const type=(response.headers.get('content-type')||'').toLowerCase();
 if(!type.includes('json')){
  const error=new Error(response.status===404?
   'Product lookup service was not found. Refresh the website and try again.':
   'The website server is starting up or temporarily unavailable. Please try again.');
  error.retryable=[200,429,500,502,503,504].includes(response.status);
  throw error;
 }
 let data;
 try{data=await response.json();}
 catch(parseError){
  const error=new Error('The server sent an incomplete response. Please retry.');
  error.retryable=true;throw error;
 }
 if(!response.ok){
  const error=new Error(data&&typeof data.error==='string'?data.error:'The server could not complete the request.');
  error.retryable=[429,502,503,504].includes(response.status);
  throw error;
 }
 return data;
}
async function lookupWithWakeRetry(url){
 // Exponential-ish delay while Render finishes starting. No duplicate Gemini
 // requests; only the safe GET lookup is automatically retried.
 const pauses=[1500,3000,5000,7000];
 for(let attempt=0;attempt<=pauses.length;attempt++){
  try{
   const response=await fetch(url,{headers:{'Accept':'application/json'},cache:'no-store'});
   return await readApiJson(response);
  }catch(error){
   if(!error.retryable&&!(error instanceof TypeError))throw error;
   if(attempt===pauses.length)
    throw new Error('The website is still starting. Select Find product again shortly.');
   setState('Render is waking up. Retrying product lookup ('+(attempt+1)+'/'+pauses.length+')…','working');
   await new Promise(resolve=>setTimeout(resolve,pauses[attempt]));
  }
 }
}
async function load(part){if(inflight)return;inflight=true;reset();const b=$('searchBtn');b.disabled=true;b.textContent='Retrieving official product…';setState('Looking up official product pages and product information sheets.','working');$('record').innerHTML='<div class="placeholder"><b>Searching official source…</b></div>';
try{const override=$('officialUrl').value.trim();const data=await lookupWithWakeRetry(`/api/lookup/${encodeURIComponent(part)}${override?'?uk_url='+encodeURIComponent(override):''}`);active=data.product;activePhoto=data.photo_url;refreshWorkspaceHeading(active);$('generateAI').disabled=!data.photo_url;setProgress(2);$('record').innerHTML=productCard(active,data.photo_url);showPreviews(active,data.photo_url);$('reviewed').disabled=!data.photo_url;setState('Official product record retrieved. Review the details and tick the approval box to download the pack.','success');}
catch(e){$('record').innerHTML='<div class="placeholder"><b>Product lookup unsuccessful</b><p>'+esc(e.message)+'</p></div>';$('previews').innerHTML='<div class="posterempty">No output generated because there is no verified manufacturer record.</div>';setState(e.message,'error');}finally{b.disabled=false;b.innerHTML='Find product &amp; create posters <b>→</b>';inflight=false;}}
$('applyRrp').addEventListener('click',()=>{
    if(!active){setState('Find a product first.','error');return;}
    const raw=$('staffRrp').value.trim(),approved=$('staffReview').checked,number=Number(raw);
    if(!raw||!approved||!Number.isFinite(number)||number<=0||number>500000){
        setState('Enter a positive UK RRP and tick the staff review box.','error');return;
    }
    staffApplied=number.toFixed(2);staffBasis=$('staffRrpBasis').value;
    active.price='£'+number.toLocaleString('en-GB',{minimumFractionDigits:2,maximumFractionDigits:2})+(staffBasis==='inc'?' including VAT':' excluding VAT');
    active.price_status='Staff-entered draft — approval needed before publishing';
    active.price_source='Staff entry';
    $('record').innerHTML=productCard(active,activePhoto);
    showPreviews(active,activePhoto);
    clearAiDesigns();clearCampaign();
    $('reviewed').checked=false;$('download').disabled=true;
    setState('Draft price applied. Review all posters before exporting.','success');
});
const aiFamilyNames=['Bold Retail Promo','Clean Premium Promo','Trade Campaign Promo'];

function renderAiMarketingCopy(){
 // Reuse the very same editor as the full-campaign route.
 // Switching data sources never leaves two copy panels on the page.
 if(!aiConcepts.some(c=>c.marketing_copy)){
  if(copyStudioData?.origin==='ai'){
   copyStudioData=null;$('unifiedCopyStudio').hidden=true;
  }
  return;
 }
 const wasAi=copyStudioData?.origin==='ai';
 copyStudioData={
  origin:'ai',
  copy:aiConcepts.map((c,i)=>({...c.marketing_copy,campaign_angle:aiFamilyNames[i]}))
 };
 if(!wasAi){
  campaignCopyIndex=0;campaignCopyChannel='social_caption';
  campaignCopyEdits={};rewriteUndoHistory={};
 }
 renderCampaignCopyStudio();
 $('unifiedCopyStudio').hidden=false;
 showCopyEmpty();
}

let aiScenePhotos=[null,null,null];
const aiAccentPresets=[['#FFC82E','#FF9D3D','#C5EB58'],['#B28D52','#0D95CD','#418C9B'],['#FFAA32','#25C4EC','#D2E96B']];
const aiBackgroundPresets=[['#056DB9','#0A65AF','#175CB0'],['#FCFBF8','#FBFDFF','#F9FBFC'],['#0E263C','#061E39','#202D3A']];
const aiPaletteNames=[['Laser blue / yellow','Blue / orange','Royal blue / lime'],['Ivory / gold','White / cyan','Stone / teal'],['Navy / orange','Blue / cyan','Charcoal / lime']];

function clearAiDesigns(){
 aiConcepts=[];aiOriginals=[];currentAiEditor=-1;aiScenePhotos=[null,null,null];
 if(copyStudioData?.origin==='ai'){copyStudioData=null;rewriteNonce++;pendingCopyRewrite=null;rewriteUndoHistory={};$('unifiedCopyStudio').hidden=true;showCopyEmpty();}
 $('aiIdeas').innerHTML='';
 $('aiEditor').hidden=true;
}
function renderAiGallery(){
 $('aiIdeas').innerHTML=aiConcepts.map((c,i)=>'<article class="ai-idea"><img loading="lazy" src="'+c.preview+'" alt="'+esc(c.name)+' poster preview"><div class="ai-copy"><span class="ai-index">AI PROMO '+String(i+1).padStart(2,'0')+'</span><h4>'+esc(aiFamilyNames[i])+'</h4><p><b>'+esc(c.headline)+'</b></p><p>'+esc(c.angle)+'</p>'+(c.quality?.status?'<p class="ai-qa-note">Design check: '+esc(c.quality.status==='passed'?'Passed':c.quality.status==='review'?'Manual review advised':'Rejected')+(c.quality.auto_corrected?' · Layout automatically adjusted':'')+(c.quality.warnings?.length?' · '+esc(c.quality.warnings[0]):'')+'</p>':'')+(c.scene?.source&&c.scene.source!=='No external photograph used'?'<p class="ai-photo-credit">Background: '+esc(c.scene.description||c.scene.source)+(c.scene.page_url? ' · <a href="'+esc(c.scene.page_url)+'" target="_blank" rel="noopener noreferrer">Photo source</a>':'')+'</p>':'')+'<div class="ai-card-actions"><button type="button" class="ai-edit-trigger" data-ai-edit="'+i+'">✎ Edit this poster</button><button type="button" class="ai-zoom" data-ai-zoom="'+i+'">View full size ⤢</button><a href="'+c.preview+'" download="LASER_'+esc(active?.part||c.part)+'_AI_'+(i+1)+'.png">Download PNG ↓</a><button type="button" class="asset-share-button share-primary" data-ai-share="'+i+'">↗ Share to apps</button><button type="button" data-ai-copy="'+i+'">Captions &amp; email</button></div></div></article>').join('');
 renderAiMarketingCopy();
}
function setAiPaletteOptions(index){
 const selector=$('aiEditPalette');
 selector.innerHTML=aiPaletteNames[index].map((n,i)=>'<option value="'+i+'">'+esc(n)+'</option>').join('');
}
function refreshAiPaletteColours(){
 const i=currentAiEditor,p=Number($('aiEditPalette').value);
 if(i<0||p<0||p>2)return;
 $('aiEditAccent').value=aiAccentPresets[i][p].toLowerCase();
 $('aiEditBgColour').value=aiBackgroundPresets[i][p].toLowerCase();
}
function openAiEditor(index){
 if(!Number.isInteger(index)||index<0||index>=aiConcepts.length||!active)return;
 currentAiEditor=index;
 const c=aiConcepts[index],e=c.editor||{},variant=Number.isInteger(c.variant)?c.variant:0;
 $('aiEditorTitle').textContent=aiFamilyNames[index]+' · Part '+active.part;
 $('aiEditorPreview').src=c.preview;
 $('aiEditorDownload').href=c.preview;
 $('aiEditorDownload').download='LASER_'+active.part+'_AI_edited_'+(index+1)+'.png';
 $('aiEditHeadline').value=c.headline||'';
 $('aiEditSubline').value=e.subline||c.subline||'';
 $('aiEditTone').value=e.tone||'trade';
 $('aiEditHeadlineSize').value=e.headline_size||'normal';
 $('aiEditShowSubline').checked=!!e.show_subline;
 $('aiEditDisplay').value=e.display_mode||'shadow';
 $('aiEditPriceStyle').value=e.price_style||['bubble','plaque','banner'][index];
 $('aiEditIntensity').value=String(e.background_intensity??50);
 $('aiEditShapes').value=String(e.shape_intensity??2);
 $('aiEditScale').value=String(e.product_scale??100);
 $('aiEditX').value=String(e.product_x??0);
 $('aiEditY').value=String(e.product_y??0);
 for(const [input,label] of [['aiEditIntensity','aiEditIntensityValue'],['aiEditScale','aiEditScaleValue'],['aiEditX','aiEditXValue'],['aiEditY','aiEditYValue']])$(label).value=$(input).value;
 $('aiHeadlineChoices').innerHTML='';
 $('aiEditSceneFile').value='';
 $('aiSceneNote').textContent=aiScenePhotos[index]?'Approved workshop photo uploaded for this design.':'Upload an approved workshop photo if you want a specific scene. Otherwise an official manufacturer application photo is used where available (or an illustrative backdrop). Max 2 MB.';
 setAiPaletteOptions(index);
 $('aiEditPalette').value=String(variant);
 refreshAiPaletteColours();
 $('aiEditAccent').value=e.accent||$('aiEditAccent').value;
 $('aiEditBgColour').value=e.background_colour||$('aiEditBgColour').value;
 $('aiEditBackground').value=e.background||(index===2?'context':'clean');
 $('aiEditPricePosition').value=e.price_position||'standard';
 $('aiEditStatus').textContent='Edit this design and apply changes. No new AI request is needed.';
 $('aiEditor').hidden=false;
 $('aiEditor').scrollIntoView({behavior:'smooth',block:'start'});
}
function closeAiEditor(){
 $('aiEditor').hidden=true;currentAiEditor=-1;
}
async function saveAiEdit(regenerate=false){
 const idx=currentAiEditor,productPart=active?.part;
 if(idx<0||!productPart||aiEditing||!aiConcepts[idx])return;
 const headline=$('aiEditHeadline').value.trim();
 if(!regenerate&&!headline){$('aiEditStatus').textContent='Please enter a headline.';return;}
 const edits={headline:headline,subline:$('aiEditSubline').value.trim(),
  palette:Number($('aiEditPalette').value),background:$('aiEditBackground').value,
  price_position:$('aiEditPricePosition').value,accent:$('aiEditAccent').value,
  background_colour:$('aiEditBgColour').value,display_mode:$('aiEditDisplay').value,
  price_style:$('aiEditPriceStyle').value,headline_size:$('aiEditHeadlineSize').value,
  tone:$('aiEditTone').value,show_subline:$('aiEditShowSubline').checked,
  background_intensity:Number($('aiEditIntensity').value),
  shape_intensity:Number($('aiEditShapes').value),
  product_scale:Number($('aiEditScale').value),
  product_x:Number($('aiEditX').value),product_y:Number($('aiEditY').value),
  scene_data:aiScenePhotos[idx]||''};
 const original=aiConcepts[idx],{preview,...concept}=original;
 aiEditing=true;
 const applyButton=$('aiEditApply'),regenButton=$('aiEditRegenerate');
 applyButton.disabled=true;regenButton.disabled=true;
 $('aiEditStatus').textContent=regenerate?'Gemini is creating fresh copy for this poster only…':'Updating this poster with your settings…';
 try{
  const response=await fetch('/api/ai/edit/'+encodeURIComponent(productPart),{
   method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({index:idx,concept,edits,regenerate,
    distributor_brand:selectedDistributor(),staff_rrp_ex:staffApplied,
    staff_rrp_reviewed:!!staffApplied&&$('staffReview').checked,staff_rrp_basis:staffBasis})});
  const data=await readApiJson(response);
  if(!active||active.part!==productPart||currentAiEditor!==idx)return;
  aiConcepts[idx]=data.concept;
  if(copyStudioData?.origin==='ai'){
   Object.keys(campaignCopyEdits).filter(key=>key.startsWith(String(idx)+':')).forEach(key=>delete campaignCopyEdits[key]);
  }
  renderAiGallery();
  $('aiEditorPreview').src=data.concept.preview;
  $('aiEditorDownload').href=data.concept.preview;
  $('aiEditHeadline').value=data.concept.headline;
  $('aiEditStatus').textContent=regenerate?'New AI copy applied to this poster. The other two are unchanged.':'Changes saved to this poster in the gallery. Download the PNG to keep it.';
  setState('AI poster '+(idx+1)+' updated. Please review the artwork before sharing.','success');
 }catch(err){$('aiEditStatus').textContent=err.message;setState(err.message,'error');}
 finally{aiEditing=false;applyButton.disabled=false;regenButton.disabled=false;}
}
for(const [input,label] of [['aiEditIntensity','aiEditIntensityValue'],['aiEditScale','aiEditScaleValue'],['aiEditX','aiEditXValue'],['aiEditY','aiEditYValue']]){
 $(input).addEventListener('input',()=>{$(label).value=$(input).value;});
}
$('aiEditSceneFile').addEventListener('change',event=>{
 const file=event.target.files?.[0],idx=currentAiEditor;
 if(!file||idx<0)return;
 if(file.size>2000000||!['image/png','image/jpeg','image/webp'].includes(file.type)){
  $('aiSceneNote').textContent='Choose a PNG, JPEG or WebP image no larger than 2 MB.';
  event.target.value='';return;
 }
 const reader=new FileReader();
 reader.onload=()=>{
  if(currentAiEditor!==idx)return;
  aiScenePhotos[idx]=String(reader.result);
  $('aiEditBackground').value='context';
  $('aiSceneNote').textContent='Approved workshop photo selected. Click Apply changes to use it behind the real product.';
 };
 reader.onerror=()=>{$('aiSceneNote').textContent='Could not read that workshop photo.';};
 reader.readAsDataURL(file);
});
$('aiSceneRemove').addEventListener('click',()=>{
 if(currentAiEditor<0)return;
 aiScenePhotos[currentAiEditor]=null;
 $('aiEditSceneFile').value='';
 $('aiSceneNote').textContent='Workshop photo removed. Automatic real contextual photography is available.';
});
$('aiHeadlineChoices').addEventListener('click',event=>{
 const btn=event.target.closest('button[data-headline]');
 if(btn){$('aiEditHeadline').value=btn.dataset.headline;$('aiEditStatus').textContent='Headline selected. Click Apply changes to update your poster.';}
});
async function generateHeadlineOptions(single=false){
 const idx=currentAiEditor,part=active?.part;
 if(idx<0||!part||aiEditing)return;
 const button=$(single?'aiGenerateOneHeadline':'aiSuggestHeadlines');button.disabled=true;
 $('aiHeadlineChoices').textContent='Finding three professional headline options…';
 try{
  const res=await fetch('/api/ai/headlines/'+encodeURIComponent(part),{
   method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({index:idx,tone:$('aiEditTone').value})});
  const data=await readApiJson(res);
  if(currentAiEditor!==idx||active?.part!==part)return;
  if(single){
   $('aiEditHeadline').value=data.headlines[0]||'';
   $('aiHeadlineChoices').textContent='New trade headline ready. Apply changes to use it.';
  }else{
   $('aiHeadlineChoices').innerHTML=data.headlines.map((h,i)=>
    '<button type="button" data-headline="'+esc(h)+'">'+(i+1)+'. '+esc(h)+'</button>').join('');
  }
 }catch(error){$('aiHeadlineChoices').textContent=error.message;}
 finally{button.disabled=false;}
}
$('aiGenerateOneHeadline').addEventListener('click',()=>generateHeadlineOptions(true));
$('aiSuggestHeadlines').addEventListener('click',()=>generateHeadlineOptions(false));
$('aiEditPalette').addEventListener('change',refreshAiPaletteColours);
$('aiEditorForm').addEventListener('submit',event=>{event.preventDefault();saveAiEdit(false);});
$('aiEditRegenerate').addEventListener('click',()=>saveAiEdit(true));
$('aiEditorClose').addEventListener('click',closeAiEditor);

$('generateAI').addEventListener('click',async()=>{
 if(!active||!activePhoto)return;
 const button=$('generateAI'),productPart=active.part;
 button.disabled=true;button.textContent='Creating 3 promotional designs…';
 clearAiDesigns();
 $('aiIdeas').innerHTML='<p class="ai-loading">Generating three different price-led marketing posters automatically…</p>';
 try{
   const res=await fetch('/api/ai/concepts/'+encodeURIComponent(productPart),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({distributor_brand:selectedDistributor(),staff_rrp_ex:staffApplied,staff_rrp_reviewed:!!staffApplied&&$('staffReview').checked,staff_rrp_basis:staffBasis})});
   const data=await readApiJson(res);
   if(!active||active.part!==productPart)return;
   aiConcepts=data.concepts;
   aiOriginals=data.concepts.map(c=>({...c}));
   renderAiGallery();
   setState('Three AI promotional posters generated. Check the verified RRP and copy before sharing.','success');
 }catch(err){
   if(!active||active.part!==productPart)return;
   const message=String(err.message||'Unable to generate AI posters.');
   const temporary=/HTTP 50[0234]|temporarily unavailable|timed out|timeout|incomplete response/i.test(message);
   const heading=temporary?'Gemini is unavailable right now':'AI generation could not be completed';
   const explanation=temporary
    ?'Google temporarily rejected the AI request. Your product lookup and standard marketing tools are still available.'
    :'Check the error below. If the AI service cannot generate posters, you can still create a complete source-verified campaign.';
   $('aiIdeas').innerHTML='<div class="ai-recovery" role="alert"><strong>'+esc(heading)+
      '</strong><p>'+esc(explanation)+'</p><p class="ai-recovery-reason">'+esc(message)+
      '</p><div class="ai-recovery-actions"><button type="button" class="ai-secondary" data-ai-retry="1">Retry AI posters</button>'+
      '<button type="button" class="ai-secondary" data-ai-fallback="1">Generate full campaign instead</button></div>'+
      '<small>The alternative campaign uses verified manufacturer facts and is labelled as a template fallback if Gemini is unavailable.</small></div>';
   setState(message,'error');
 }
 finally{button.disabled=!activePhoto;button.textContent='✦ Generate with AI';}
});
$('aiIdeas').addEventListener('click',event=>{
 const retry=event.target.closest('button[data-ai-retry]');
 if(retry){$('generateAI').click();return;}
 const fallback=event.target.closest('button[data-ai-fallback]');
 if(fallback){$('campaignBtn').click();return;}
 const shareBtn=event.target.closest('button[data-ai-share]');
 if(shareBtn){
  const index=Number(shareBtn.dataset.aiShare),concept=aiConcepts[index];
  if(concept?.preview)shareDataImage(concept.preview,'LASER_'+(active?.part||concept.part)+'_AI_'+(index+1)+'.png');
  return;
 }
 const copyBtn=event.target.closest('button[data-ai-copy]');
 if(copyBtn){
  renderAiMarketingCopy();
  campaignCopyIndex=Number(copyBtn.dataset.aiCopy);campaignCopyChannel='social_caption';
  renderCampaignCopyStudio();
  $('unifiedCopyStudio').scrollIntoView({behavior:'smooth',block:'start'});
  return;
 }
 const editBtn=event.target.closest('button[data-ai-edit]');
 if(editBtn){openAiEditor(Number(editBtn.dataset.aiEdit));return;}
 const btn=event.target.closest('button[data-ai-zoom]');
 if(!btn)return;
 const card=btn.closest('.ai-idea'),poster=card?.querySelector('img');
 if(!poster)return;
 $('aiPosterImage').src=poster.src;
 $('aiPosterTitle').textContent=card.querySelector('h4')?.textContent||'AI promotional poster';
 const dialog=$('aiPosterPreview');if(!dialog.open)dialog.showModal();
});
$('aiEditorShare').addEventListener('click',()=>{
 const source=$('aiEditorPreview').src;
 if(source)shareDataImage(source,$('aiEditorDownload').download||'LASER_AI_edited_poster.png');
});
$('aiPosterClose').addEventListener('click',()=>$('aiPosterPreview').close());
$('aiPosterPreview').addEventListener('click',e=>{if(e.target.id==='aiPosterPreview')e.target.close();});

function campaignAssetUrl(id){return '/api/campaign/assets/'+encodeURIComponent(campaignData.token)+'/'+encodeURIComponent(id);}
function renderCampaignGallery(data){
 const m=data.manifest||{};
 if(!Array.isArray(m.images)||m.images.filter(item=>item.id!=='source_qr').length<9){
  throw new Error('The campaign response is incomplete. No missing artwork will be shown as finished.');
 }
 const artworkCount=m.images.filter(item=>item.id!=='source_qr').length;
 const manualPending=Boolean(m.manual_visual_review_pending);
 $('campaignAssetCount').textContent=(manualPending?'INTERNAL DRAFT — MANUAL POSTER REVIEW REQUIRED. ':'')+
   'All '+artworkCount+' campaign artwork files are available. Scroll down to view every format; tap a graphic to open it.';
 $('assetWorkspaceStatus').textContent=manualPending
   ?'Complete internal draft: '+artworkCount+' assets. All 3 posters require human visual approval before use.'
   :'Complete campaign available: '+artworkCount+' native artwork formats. Scroll to browse them all.';
 const names={poster_technical:'01 / Application & Technical',poster_price:'02 / Price Promotion',poster_smart:'03 / Product-Selected',
 social_square:'Facebook / Instagram Square',social_story:'Instagram Story (9:16)',website_banner:'Website Banner',
 email_header:'Email Header',linkedin_graphic:'LinkedIn Graphic',landscape_ad:'Landscape Advert',source_qr:'Official Product QR'};
 const angleByRole=Object.fromEntries((m.angles||[]).map(a=>[a.role,a]));
 const posterRoles={poster_technical:'technical_application',poster_price:'price_promo',poster_smart:'product_selected'};
 function creativeAssetDetails(asset){
   if(posterRoles[asset.id]){
     const a=angleByRole[posterRoles[asset.id]]||{};
     if(asset.id==='poster_technical'){
       return '01 / Technical reference · clean blue manufacturer-style fact sheet · source-verified application and specifications';
     }
     if(asset.id==='poster_price'&&m.promo_template==='workshop_showcase'){
       return m.workbench_hero==='ai_visualisation'
         ?'Workshop Showcase · AI workbench visualisation based on official product photos · verify before publishing'
         :m.workbench_fallback_reason
           ?'Studio photo layout · AI workbench unavailable: '+m.workbench_fallback_reason
           :'Workshop Showcase · official product photo on the workbench';
     }
     if(a.layout==='Framed genuine catalogue photo')return '03 / Product spotlight · Framed genuine catalogue photo';
     return '03 / Product spotlight · independently AI-directed creative composition · '+
       'selling angle: '+String(a.proof_strategy||'verified product benefit').replaceAll('_',' ')+
       ' · palette: '+String(a.creative_palette||'Laser blue').replaceAll('_',' ');
   }
   const report=(m.format_artwork_quality||{})[asset.id];
   if(!report)return '';
   if(report.render_engine==='verified-laser-wide-layout')return 'Laser-branded layout · Navy and blue';
   return 'Native design: '+String(report.creative_family||'source-verified').replaceAll('_',' ')+
     ' · Treatment: '+String(report.visual_treatment||'original').replaceAll('_',' ')+
     ' · Angle: '+String(report.parent_role||'verified').replaceAll('_',' ')+
     ' · Palette: '+String(report.creative_palette||'Laser blue').replaceAll('_',' ')+
     ' · '+(report.render_engine==='ai-original-format-canvas'
       ?'AI native composition': 'Verified fallback layout');
 }
 $('campaignAssets').innerHTML=m.images.map((asset,index)=>
  '<article class="campaign-asset" data-asset-card="'+esc(asset.id)+'"><a href="'+campaignAssetUrl(asset.id)+'" target="_blank" rel="noopener noreferrer" aria-label="Open '+esc(names[asset.id]||asset.id)+'"><img loading="'+(index<3?'eager':'lazy')+'" decoding="async" src="'+campaignAssetUrl(asset.id)+'" alt="'+esc(names[asset.id]||asset.id)+'"></a><small class="campaign-asset-load" data-load-state>Loading preview…</small><button class="campaign-asset-retry" type="button" data-retry-asset="'+esc(asset.id)+'" hidden>Retry image</button><b>'+esc(names[asset.id]||asset.id)+'</b><small>'+esc(asset.path)+'</small><small class="campaign-creative-meta">'+
  esc(creativeAssetDetails(asset))+'</small>'+
  '<div class="campaign-asset-actions"><a class="campaign-save-image" href="'+campaignAssetUrl(asset.id)+'?download=1" download="LASER_'+esc(m.part)+'_'+esc(asset.id)+'.png">Download PNG</a>'+
  '<button type="button" class="asset-share-button share-primary" data-share-url="'+campaignAssetUrl(asset.id)+'" data-share-filename="LASER_'+esc(m.part)+'_'+esc(asset.id)+'.png">↗ Share to apps</button>'+
  (['poster_technical','poster_price','poster_smart'].includes(asset.id)?'<button type="button" class="campaign-edit-button" data-edit-poster="'+esc(asset.id)+'">✎ Edit poster</button>':'')+'</div></article>').join('');
 // Reuse approved progressive assets. The browser lazy-loads any remaining
 // previews through their img URLs without issuing a second request.
 if(campaignLocalJob){
  for(const asset of m.images){
   if(campaignLocalPNGs.has(asset.id)){
    applyLocalCampaignPNG(asset.id,campaignLocalPNGs.get(asset.id));
   }
  }
 }

 $('previews').hidden=true;
 $('previewCampaignCallout').hidden=true;
 $('campaignResults').hidden=false;
 $('campaignProgress').hidden=true;
 $('campaignRecovery').hidden=true;
}
$('campaignAssets').addEventListener('load',event=>{
 if(event.target.tagName!=='IMG')return;
 const card=event.target.closest('.campaign-asset');
 const status=card&&card.querySelector('[data-load-state]');
 if(status)status.textContent='Preview loaded';
 const retry=card&&card.querySelector('[data-retry-asset]');
 if(retry)retry.hidden=true;
},true);
$('campaignAssets').addEventListener('error',event=>{
 if(event.target.tagName!=='IMG')return;
 const card=event.target.closest('.campaign-asset');
 if(!card)return;
 const state=card.querySelector('[data-load-state]');
 const retry=card.querySelector('[data-retry-asset]');
 if(state)state.textContent='Preview could not load. Temporary server links may expire after a restart. Reopen the campaign or try again.';
 if(retry)retry.hidden=false;
},true);
$('campaignAssets').addEventListener('click',event=>{
 const control=event.target.closest('[data-retry-asset]');
 if(!control)return;
 const card=control.closest('.campaign-asset');
 const img=card&&card.querySelector('img');
 if(!img)return;
 control.hidden=true;
 const state=card.querySelector('[data-load-state]');
 if(state)state.textContent='Retrying preview…';
 const url=new URL(img.src);
 url.searchParams.set('retry',Date.now());
 img.src=url.href;
});



// V52: keep a verified PNG copy in this browser tab. Once a render server
// restarts or a short-lived token expires, already-loaded artwork should not
// disappear when the user scrolls the gallery. No source/QA is bypassed.
const campaignLocalPNGs=new Map();
const campaignLocalPending=new Map();
let campaignLocalJob=null;
let campaignLocalZIP=null;
function useCampaignLocalJob(jobId){
 if(campaignLocalJob===jobId)return;
 if(typeof URL!=='undefined'&&typeof URL.revokeObjectURL==='function'){
  for(const local of campaignLocalPNGs.values()){
   try{URL.revokeObjectURL(local)}catch(e){}
  }
 }
 if(campaignLocalZIP&&typeof URL!=='undefined'&&typeof URL.revokeObjectURL==='function'){
  try{URL.revokeObjectURL(campaignLocalZIP.url)}catch(e){}
 }
 campaignLocalZIP=null;
 campaignLocalJob=jobId;
 campaignLocalPNGs.clear();
 campaignLocalPending.clear();
}
function applyLocalCampaignPNG(id,localUrl){
 const image=$('progress-img-'+id),open=$('progress-open-'+id),
       save=$('progress-save-'+id);
 if(image&&image.closest('.campaign-progress-card')){
  image.src=localUrl;image.hidden=false;
  if(open){open.href=localUrl;open.hidden=false}
  if(save){save.href=localUrl;save.hidden=false}
 }
 if(typeof document==='undefined')return;
 const card=document.querySelector('[data-asset-card="'+id+'"]');
 if(card&&campaignData&&campaignData.token){
  const img=card.querySelector('img'),link=card.querySelector('a[aria-label]'),
        download=card.querySelector('.campaign-save-image'),
        share=card.querySelector('button[data-share-url]');
  if(img)img.src=localUrl;
  if(link)link.href=localUrl;
  if(download)download.href=localUrl;
  if(share)share.dataset.shareUrl=localUrl;
  const state=card.querySelector('[data-load-state]');
  if(state)state.textContent='Preview safely loaded in this tab';
  const retry=card.querySelector('[data-retry-asset]');
  if(retry)retry.hidden=true;
 }
}
function retainVerifiedCampaignPNG(jobId,id,remoteUrl){
 // Existing tests and older browsers still use normal image URLs. Cache is
 // an enhancement: failure never causes a new AI generation or a fake image.
 if(typeof fetch!=='function'||typeof URL==='undefined'||
    typeof URL.createObjectURL!=='function'||campaignLocalJob!==jobId)return;
 if(campaignLocalPNGs.has(id)){
  applyLocalCampaignPNG(id,campaignLocalPNGs.get(id));
  return;
 }
 if(campaignLocalPending.has(id))return;
 const task=fetch(remoteUrl,{cache:'no-store',headers:{Accept:'image/png'}})
  .then(response=>{
   if(!response.ok)throw Error('Preview temporarily unavailable');
   return response.blob();
  }).then(blob=>{
   if(blob.type!=='image/png'||blob.size<12)throw Error('Invalid verified PNG');
   if(campaignLocalJob!==jobId||campaignLocalPending.get(id)!==task)return;
   const local=URL.createObjectURL(blob);
   campaignLocalPNGs.set(id,local);
   applyLocalCampaignPNG(id,local);
  }).catch(()=>{
   // The gallery's normal retry control can request the image again.
   // Do not show expired links as successfully cached.
  }).finally(()=>{
   if(campaignLocalPending.get(id)===task)campaignLocalPending.delete(id);
  });
 campaignLocalPending.set(id,task);
}
function retainCompletedCampaignZIP(jobId,token,part){
 if(typeof fetch!=='function'||typeof URL==='undefined'||
    typeof URL.createObjectURL!=='function'||campaignLocalJob!==jobId)return;
 if(campaignLocalZIP&&campaignLocalZIP.token===token)return;
 const revision=campaignData?.manifest?.poster_revision||0;
 const remote='/api/campaign/download/'+encodeURIComponent(token)+'?revision='+revision;
 // Fetch only when ALL nine assets have passed QA and server has a finished
 // ZIP. This is a temporary local browser-tab copy, not a server substitute.
 fetch(remote,{cache:'no-store',headers:{Accept:'application/zip'}})
  .then(response=>{
   if(!response.ok)throw Error('Temporary ZIP unavailable');
   return response.blob();
  }).then(async blob=>{
   if(blob.size<22||campaignLocalJob!==jobId)return;
   const head=new Uint8Array(await blob.slice(0,4).arrayBuffer());
   if(head[0]!==80||head[1]!==75||![3,5,7].includes(head[2]))
     throw Error('The server did not return a valid ZIP');
   if(campaignLocalJob!==jobId||campaignData?.token!==token||
      (campaignData.manifest?.poster_revision||0)!==revision)return;
   const local=URL.createObjectURL(blob);
   campaignLocalZIP={token,url:local};
   const link=$('campaignDownload'),share=$('campaignShareZip');
   if(link)link.href=local;
   if(share)share.dataset.shareUrl=local;
   const status=$('campaignStatus');
   if(status&&/complete|ready|generated/i.test(status.textContent)&&
      !status.textContent.includes('retained in this tab')){
     status.textContent+=' Full ZIP retained in this tab until closed.';
   }
  }).catch(()=>{
   // User can still download from the original server URL while valid.
   // No automatic ZIP download or quality bypass occurs.
  });
}

// A progressive campaign is not a lower-quality draft. Artwork appears ONLY
// after the server's normal source, layout, image, and critic gates succeed.
const PROGRESS_FORMATS=[
 ['poster_technical','01 · Technical poster'],
 ['poster_price','02 · Price poster'],
 ['poster_smart','03 · Product poster'],
 ['social_square','04 · Social square'],
 ['social_story','05 · Instagram Story'],
 ['website_banner','06 · Website banner'],
 ['email_header','07 · Email header'],
 ['linkedin_graphic','08 · LinkedIn graphic'],
 ['landscape_ad','09 · Landscape advert']
];
const PROGRESS_STAGE_LABELS={
 queued:'Campaign queued for generation…',
 verifying_product:'Retrieving official product information and real manufacturer photography…',
 planning:'AI is planning your unique campaign concepts and layouts…',
 finding_context:'Choosing suitable application/background photography…',
 rendering_posters:'Creating three quality-controlled original posters…',
 reviewing_posters:'Checking all posters for text, cutouts and creative quality…',
 rendering_formats:'Rendering each additional marketing format at its own size…',
 finalising_pack:'All nine graphics ready. Building the complete ZIP and review documents…',
 complete:'All nine graphics are ready for review.',
 failed:'The campaign could not finish. Download any graphics already shown as ready.'
};
let progressJobShown=null;
const progressDisplayed=new Set();
function renderProgressGallery(jobId,data){
 if(!/^[A-Za-z0-9_-]{24,64}$/.test(jobId))return;
 const section=$('campaignProgress');
 if(progressJobShown!==jobId){
  progressJobShown=jobId;
  useCampaignLocalJob(jobId);
  progressDisplayed.clear();
  $('campaignProgressGrid').innerHTML=PROGRESS_FORMATS.map(([id,label])=>
   '<article class="campaign-progress-card" id="progress-card-'+id+'">'+
   '<div class="campaign-progress-preview"><a id="progress-open-'+id+
    '" target="_blank" rel="noopener noreferrer" hidden>'+
   '<img id="progress-img-'+id+'" alt="'+label+' verified marketing graphic" loading="lazy" hidden></a>'+
   '<span id="progress-placeholder-'+id+'">Waiting for quality-checked artwork…</span></div>'+
   '<b>'+label+'</b><span id="progress-state-'+id+
    '" class="campaign-progress-state" role="status">Queued</span>'+
   '<a id="progress-save-'+id+
    '" class="campaign-progress-save" download="LASER_'+id+'.png" hidden>Download PNG</a>'+
   '</article>').join('');
 }
 section.hidden=false;
 $('campaignResults').hidden=true;
 $('previews').hidden=true;
 $('previewCampaignCallout').hidden=true;
 const assets=data.assets||{};
 const stage=PROGRESS_STAGE_LABELS[data.stage]||'Working on the campaign…';
 const failed=data.status==='failed';
 const failureReason=String(data.error||'Artwork did not pass the required checks.').slice(0,300);
 const ready=PROGRESS_FORMATS.filter(([id])=>assets[id]&&assets[id].status==='ready').length;
 $('campaignProgressCount').textContent=ready+' of 9 graphics ready';
 const elapsed=Math.max(0,Math.floor(Number(data.elapsed_seconds)||0));
 const elapsedLabel=Math.floor(elapsed/60)+'m '+String(elapsed%60).padStart(2,'0')+'s';
 $('campaignProgressStage').textContent=failed
   ?'Campaign stopped: '+failureReason+' · '+elapsedLabel
   :stage+' · '+elapsedLabel+
   (ready===0&&elapsed>=120?' · No artwork has passed review yet. High-quality generation is still running on the limited server.':'');
 $('campaignProgressZip').textContent=data.status==='failed'
    ?'Full ZIP unavailable: the campaign did not pass every required check. Ready PNGs remain downloadable until the job expires.'
    :'Full ZIP preparing. Finished, quality-checked PNGs can be viewed or downloaded below.';
 $('assetWorkspaceStatus').textContent=failed
   ?'Campaign stopped · '+ready+' of 9 approved · '+failureReason
   :ready+' of 9 artworks ready · '+stage;
 for(const [id] of PROGRESS_FORMATS){
  const item=assets[id]||{};
  // A finished, failed job must never leave queued or checking cards
  // masquerading as if they are still working indefinitely.
  const oldStatus=item.status||'queued';
  const status=failed&&oldStatus!=='ready'
    ?(oldStatus==='queued'?'skipped':'failed'):oldStatus;
  const message=status==='ready'&&item.manual_review_required
    ?'Draft · manual review pending'
    :({queued:'Queued',rendering:'Generating',quality_checking:'Quality checking',
       ready:'Ready · passed checks',failed:'Not approved',skipped:'Not generated'}[status]||'Queued');
  $('progress-state-'+id).textContent=message;
  $('progress-card-'+id).dataset.status=status;
  if(status!=='ready'){
   const context={queued:(data.stage==='planning'?'AI creative planning…':
     data.stage==='finding_context'?'Finding verified photography…':
     data.stage==='reviewing_posters'?'Awaiting poster review…':
     'Waiting in quality queue…'),
    rendering:'Rendering full-resolution artwork…',
    quality_checking:'Checking artwork quality…',
    failed:'Artwork not approved',skipped:'Campaign stopped before this graphic was made'};
   $('progress-placeholder-'+id).textContent=status==='failed'
     ?'Quality review stopped: '+String(item.error||failureReason).slice(0,165)
     :(context[status]||'Preparing artwork…');
  }
  if(status==='ready'&&!progressDisplayed.has(id)){
   const url='/api/campaign/job-assets/'+encodeURIComponent(jobId)+'/'+id;
   const img=$('progress-img-'+id),open=$('progress-open-'+id),save=$('progress-save-'+id);
   img.src=url;img.hidden=false;
   open.href=url;open.hidden=false;
   save.href=url+'?download=1';save.hidden=false;
   $('progress-placeholder-'+id).hidden=true;
   progressDisplayed.add(id);
   retainVerifiedCampaignPNG(jobId,id,url);
  }
  if(status==='failed'&&item.error){
   $('progress-state-'+id).title=String(item.error).slice(0,150);
  }
 }
}

// Safari may close or suspend the page while a full set of artwork is being
// generated. Store only the short-lived bearer token for this draft in the
// browser session; never store product photos, customer data or API keys.
const CAMPAIGN_RESUME_KEY='laser-campaign-resume-v47';
function getRecoverableCampaign(){
 try{
  const state=JSON.parse(sessionStorage.getItem(CAMPAIGN_RESUME_KEY)||'null');
  if(!state||!Number.isFinite(state.savedAt))return null;
  const lifetime=(state.status==='ready'?24*60:55)*60*1000;
  if(Date.now()-state.savedAt>lifetime)return null;
  if(state.status==='running'&&/^[A-Za-z0-9_-]{24,64}$/.test(state.job_id))return state;
  if(state.status==='ready'&&/^[A-Za-z0-9_-]{24,64}$/.test(state.token))return state;
 }catch(error){}
 return null;
}
function updateCampaignRecovery(){
 const state=getRecoverableCampaign();
 const panel=$('campaignRecovery');
 panel.hidden=!state;
 if(state){
  $('campaignRecoveryText').textContent=
    (state.status==='running'?'Campaign still preparing':'Finished campaign available')+
    ' · LASER '+state.part;
  $('campaignResume').textContent=state.status==='running'?'Check campaign status':'Reopen all artwork';
 }
}
function rememberMobileJob(job_id,part){
 try{sessionStorage.setItem(CAMPAIGN_RESUME_KEY,
  JSON.stringify({job_id,part,status:'running',savedAt:Date.now()}));}catch(error){}
 updateCampaignRecovery();
}
function rememberFinishedCampaign(data){
 try{sessionStorage.setItem(CAMPAIGN_RESUME_KEY,
  JSON.stringify({token:data.token,part:data.manifest.part,
                  status:'ready',savedAt:Date.now()}));}catch(error){}
 updateCampaignRecovery();
}
async function pollMobileCampaign(job_id){
 // Job polling is read-only. Retry network interruptions, never re-run
 // image generation or drop already quality-approved previews.
 let transientFailures=0;
 for(let attempt=0;attempt<250;attempt++){
  try{
   const response=await fetch('/api/campaign/jobs/'+encodeURIComponent(job_id),
                              {cache:'no-store',headers:{Accept:'application/json'}});
   const data=await readApiJson(response);
   transientFailures=0;
   renderProgressGallery(job_id,data);
   if(data.status==='ready'&&data.manifest&&data.token)return data;
   if(data.status==='failed'){
     // The server has confirmed a terminal failure: remove the stale
     // "still preparing" recovery banner instead of offering a dead job.
     const recover=getRecoverableCampaign();
     if(recover&&recover.status==='running'&&recover.job_id===job_id){
       try{sessionStorage.removeItem(CAMPAIGN_RESUME_KEY)}catch(ignore){}
       updateCampaignRecovery();
     }
     const fatal=new Error(data.error||'The server could not finish the campaign.');
     fatal.retryable=false;throw fatal;
   }
   $('campaignStatus').textContent=(data.ready_count||0)+' of 9 graphics ready. '+
      (PROGRESS_STAGE_LABELS[data.stage]||'Generating your campaign…')+
      ' · '+Math.floor((Number(data.elapsed_seconds)||0)/60)+' minutes elapsed. '+
      'Finished PNGs appear as soon as they pass quality checks.';
  }catch(error){
   const transient=error instanceof TypeError||error?.retryable===true||
      /network|connection|failed to fetch|temporarily unavailable|timed out/i.test(String(error?.message||''));
   if(!transient)throw error;
   transientFailures++;
   if(transientFailures>=12){
     throw Error('Connection interrupted repeatedly. The campaign may still be running. Use Reopen Campaign to check its status without regenerating artwork.');
   }
   $('campaignStatus').textContent='Connection interrupted while checking progress ('+
       transientFailures+'/12). Retrying automatically; the AI job continues on the server.';
  }
  // Reduce status traffic on free hosting, including during network recovery.
  await new Promise(resolve=>setTimeout(resolve,4500));
 }
 throw Error('Your campaign may still be processing. Use Reopen Campaign to check it again.');
}
async function resumeLastMobileCampaign(){
 const state=getRecoverableCampaign();
 if(!state||inflight)return;
 const button=$('campaignResume');
 button.disabled=true;
 try{
  $('campaignStatus').textContent='Recovering your finished campaign without regenerating artwork…';
  const data=state.status==='running'
   ?await pollMobileCampaign(state.job_id)
   :await readApiJson(await fetch('/api/campaign/manifest/'+encodeURIComponent(state.token),
        {cache:'no-store',headers:{Accept:'application/json'}}));
  rememberFinishedCampaign(data);
  $('part').value=data.manifest.part;
  if(!active||active.part!==data.manifest.part){
    active={part:data.manifest.part,title:data.manifest.title};
    activePhoto='/api/photo/'+encodeURIComponent(data.manifest.part);
  }
  showCampaign(data);
  $('campaignStatus').textContent='Recovered your complete campaign. Scroll through the artwork and use Download complete ZIP for every format.';
 }catch(error){
  $('campaignStatus').textContent=error.message||'Could not reopen the last campaign.';
  if(!/still processing|may still be|connection interrupted|temporarily unavailable|retry/i.test(String(error.message||''))){
   try{sessionStorage.removeItem(CAMPAIGN_RESUME_KEY);}catch(e){}
  }
 }finally{
  button.disabled=false;
  updateCampaignRecovery();
 }
}
$('campaignResume').addEventListener('click',resumeLastMobileCampaign);
updateCampaignRecovery();

function showCampaign(data){
 const editor=$('campaignPosterEditor');
 if(editor&&campaignData?.token!==data.token)editor.hidden=true;
 campaignData=data;
 renderCampaignGallery(data);
 const m=data.manifest;
 $('campaignTitle').textContent='LASER '+m.part+' · '+m.title;
 const engine=m.creative_plan&&m.creative_plan.render_engine;
 const freeform=engine==='ai-authored-freeform-layout';
 const referenceWithAI=engine==='technical-reference-with-ai-other-posters'||
     engine==='technical-and-workshop-references-with-ai-third';
 const mixed=engine==='mixed-ai-and-verified-safe-layout';
 $('campaignSummary').textContent=(m.manual_visual_review_pending
     ?'INTERNAL DRAFT ONLY — a second AI visual review was unavailable. All nine assets can be examined but posters still require human sign-off. '
     :'' )+(mixed
     ?'Original AI compositions with verified safe-layout recovery. Genuine manufacturer photos and source-checked facts retained; independent visual approval is still required for drafts. '
     :freeform
       ?'AI-designed original compositions using genuine manufacturer photos and verified facts. '
       :referenceWithAI
         ?'AI-designed artwork alongside fixed Laser reference layouts. Genuine manufacturer photos and verified facts retained. '
         :(m.generation_method==='gemini-assisted'
          ?'Gemini suggested concepts, but the safe legacy layout renderer was used. '
          :'Verified-source fallback campaign using standard layouts (Gemini unavailable). '))
     +m.files.length+' files in the ZIP. All materials still require approval.';
 const checked=Object.values(m.artwork_quality||{});
 const alerts=checked.flatMap(item=>item.warnings||[]);
 $('campaignQuality').textContent=checked.length
   ?(m.manual_visual_review_pending?'MANUAL VISUAL APPROVAL PENDING · ':'')+
    checked.filter(item=>item.passed).length+' / '+checked.length+
    ' posters passed automated layout checks · '+checked.reduce((n,item)=>n+(item.candidates_checked||0),0)+
    ' candidate designs reviewed.'+(alerts.length?' Photo review: '+[...new Set(alerts)].join('; ')+'.':'')
   :'Automated poster checks unavailable — review every image before sharing.';
 if(freeform||referenceWithAI||mixed||m.manual_visual_review_pending){
   const vision=m.creative_critic||{};
   $('campaignQuality').textContent+=' · '+(m.manual_visual_review_pending
      ?'Second external visual review unavailable. Earlier flagged issues are retained for human inspection — these posters are NOT visually approved.'
      :vision.reviewed
      ?'Independent AI review of finished posters completed.'
      :'AI visual review unavailable; deterministic QA applied.');
   const disagreements=Object.entries(vision.geometry_disagreements||{});
   if(disagreements.length){
      $('campaignQuality').textContent+=' · Manual artwork inspection recommended: '+
       disagreements.map(([role,codes])=>role.replace('poster_','')+' ('+
        codes.join(', ')+')').join('; ')+
       ' raised by the visual model but contradicted by measured render data.';
   }
 }
 const formatChecks=m.format_artwork_quality||{};
 const nativeKinds=['social_square','social_story','website_banner','email_header','linkedin_graphic','landscape_ad'];
 const originalCount=nativeKinds.filter(k=>formatChecks[k]?.render_engine==='ai-original-format-canvas').length;
 if(nativeKinds.every(k=>formatChecks[k])){
    const brandedCount=nativeKinds.filter(k=>formatChecks[k].render_engine==='verified-laser-wide-layout').length;
    $('campaignQuality').textContent+=' · '+originalCount+' AI-designed formats'+
      (brandedCount?' · '+brandedCount+' Laser-branded wide formats':'')+'.';
 }
 const strategy=m.marketing_strategy;
 $('marketingStrategyPanel').hidden=!strategy;
 if(strategy){
  $('strategyMethod').textContent=strategy.method_label||'Product-aware recommendation';
  $('strategyCategory').textContent=strategy.category_label||'Uncategorised';
  const official=Array.isArray(strategy.official_category_path)&&strategy.official_category_path.length>0;
  $('strategyCategoryLabel').textContent=official?'Official Tool Connection category':'Suggested product category';
  $('strategyCategorySource').textContent=official
    ?'Verified from the manufacturer product URL'
    :'Inferred from the product title/description — verify the official category';
  $('strategyLens').textContent=(strategy.marketing_lens||{}).label||'Product-aware verified features';
  $('strategyAudience').textContent=strategy.target_audience||'Sales review required';
  $('strategyFocus').textContent=strategy.primary_focus_label||'Review required';
  $('strategyChannels').textContent=(strategy.recommended_channels||[]).map(c=>c.label).join(' + ');
  $('strategyReason').textContent=strategy.reason||'Requires review';
  $('strategyProof').textContent=strategy.proof_point||'No verified manufacturer feature available';
 }
 $('campaignDownload').href='/api/campaign/download/'+encodeURIComponent(data.token);
 $('campaignDownload').setAttribute('download','LASER_'+m.part+'_Complete_Campaign.zip');
 delete $('campaignShareZip').dataset.shareLoading;
 preparedShareFiles.delete($('campaignShareZip'));
 $('campaignShareZip').dataset.shareUrl=$('campaignDownload').href;
 $('campaignShareZip').dataset.shareFilename='LASER_'+m.part+'_Complete_Campaign.zip';
 prepareShareButtons($('campaignResults'));
 if(campaignLocalJob)retainCompletedCampaignZIP(campaignLocalJob,data.token,m.part);
 $('campaignAngles').innerHTML=m.angles.map((angle,index)=>
  '<div class="campaign-angle'+(angle.role==='product_selected'?' strategy-recommended':'')+'"><span>0'+(index+1)+' / '+esc(angle.name.toUpperCase())+
  (angle.role==='product_selected'?' · PRODUCT-SELECTED':'')+'</span><b>'+esc(angle.headline)+'</b><small>Layout: '+esc(angle.layout||'product-specific')+
  ' · Family: '+esc(String(angle.creative_family||'verified').replaceAll('_',' '))+
  ' · Headline strategy: '+esc(angle.headline_strategy||'product')+
  ' · Proof strategy: '+esc(angle.proof_strategy||'verified')+'</small><p>'+esc(angle.selling_point)+'</p></div>').join('');
 prepareShareButtons($('campaignResults'));
 const social=m.social_suggestions||{};
 const frames=Array.isArray(social.instagram_story)?social.instagram_story:[];
 $('campaignSocialIdeas').hidden=!frames.length;
 $('storySuggestions').innerHTML=frames.map(item=>
  '<div class="story-suggestion"><b>STORY '+esc(item.slide)+' · '+esc(item.suggestion)+'</b><p>'+esc(item.text)+'</p></div>').join('');
 $('campaignSocialTip').textContent='WhatsApp suggestion: '+(social.whatsapp||'Review product details before ordering.')+
  ' · Captions and other channel text can be edited in the single Copy Editor.';
 copyStudioData={origin:'campaign',copy:m.copy};
 campaignCopyIndex=0;campaignCopyChannel='social_caption';campaignCopyEdits={};rewriteUndoHistory={};
 setupRepSharePack(m);
 renderCampaignCopyStudio();
 $('unifiedCopyStudio').hidden=false;
 showCopyEmpty();
 $('previews').hidden=true;
 $('campaignResults').hidden=false;
 $('studioWorkspace').scrollIntoView({behavior:'smooth',block:'start'});
}

let copyStudioData=null,campaignCopyIndex=0,campaignCopyChannel='social_caption',campaignCopyEdits={};
let pendingCopyRewrite=null,rewriteNonce=0,rewriteBusy=false,rewriteUndoHistory={};
const campaignChannelLabels={
 social_caption:'Social post',linkedin_post:'LinkedIn post',email_body:'Product email',
 hashtags:'Hashtags',website_listing:'Website listing',short_message:'Short message'
};
function campaignDraft(index,channel){
 const key=String(index)+':'+channel;
 if(Object.prototype.hasOwnProperty.call(campaignCopyEdits,key))return campaignCopyEdits[key];
 const copy=copyStudioData?.copy?.[index]||{};
 if(channel==='email_body')return 'Subject: '+(copy.email_subject||'')+'\n\n'+(copy.email_body||'');
 if(channel==='hashtags')return Array.isArray(copy.hashtags)?copy.hashtags.join(' '):'';
 return copy[channel]||'';
}
const repShareAssets={
 social_square:['Social square',2],poster_technical:['Technical poster',0],
 poster_price:['Price poster',1],poster_smart:['Product poster',2],email_header:['Email header',2]
};
let repShareDrafts={};
function readRepShareDraft(copy,channel){
 return channel==='email_body'
  ?'Subject: '+(copy.email_subject||'')+'\n\n'+(copy.email_body||'')
  :copy[channel]||'';
}
function updateRepShareGraphic(){
 const id=$('repShareAsset').value;
 const button=$('campaignShareSocial'),link=$('repShareDownload');
 const revision=campaignData.manifest.poster_revision||0;
 const remote=campaignAssetUrl(id)+'?revision='+revision;
 const local=campaignLocalPNGs.get(id);
 const url=local||remote;
 if(button.dataset.shareUrl!==url){
  preparedShareFiles.delete(button);
  delete button.dataset.shareLoading;
  button.disabled=false;
  button.textContent='Share graphic and message';
  button.dataset.shareUrl=url;
  button.dataset.shareFilename='LASER_'+campaignData.manifest.part+'_'+id+'.png';
 }
 link.href=local||remote+'&download=1';
 link.download=button.dataset.shareFilename;
}
function refreshRepSharePack(){
 if(!campaignData||!$('repShareAsset').value)return;
 updateRepShareGraphic();
 const asset=$('repShareAsset').value,channel=$('repShareChannel').value;
 const index=repShareAssets[asset][1];
 $('repShareText').value=repShareDrafts[asset+':'+channel]??
   (copyStudioData?.origin==='campaign'
    ?campaignDraft(index,channel)||campaignDraft(0,channel)
    :readRepShareDraft(campaignData.manifest.copy[index]||campaignData.manifest.copy[0]||{},channel));
 $('repShareStatus').textContent='';
}
function setupRepSharePack(manifest){
 repShareDrafts={};
 syncRepShareAvailability();
 const picker=$('repShareAsset');
 picker.replaceChildren();
 for(const [id,[label]] of Object.entries(repShareAssets)){
  if(manifest.images.some(asset=>asset.id===id))picker.add(new Option(label,id));
 }
 $('repShareChannel').value='short_message';
 refreshRepSharePack();
}
function syncRepShareAvailability(){
 $('repSharePack').hidden=!campaignData;
 $('repShareEmpty').hidden=Boolean(campaignData);
}
$('repShareAsset').addEventListener('change',refreshRepSharePack);
$('repShareChannel').addEventListener('change',refreshRepSharePack);
$('repShareText').addEventListener('input',()=>{
 repShareDrafts[$('repShareAsset').value+':'+$('repShareChannel').value]=$('repShareText').value;
});
$('repShareCopy').addEventListener('click',async()=>{
 const text=$('repShareText').value.trim();
 if(!text)return;
 try{await navigator.clipboard.writeText(text);$('repShareStatus').textContent='Message copied.';}
 catch{$('repShareText').focus();$('repShareText').select();$('repShareStatus').textContent='Copy the selected message.';}
});
function renderCampaignCopyStudio(){
 if(!copyStudioData)return;
 resetRewriteSuggestion();
 const copies=copyStudioData.copy||[];
 campaignCopyIndex=Math.min(Math.max(0,campaignCopyIndex),Math.max(0,copies.length-1));
 $('campaignCopyAngles').innerHTML=copies.map((copy,index)=>
  '<button type="button" data-campaign-angle="'+index+'" class="'+(index===campaignCopyIndex?'selected':'')+
  '" aria-pressed="'+String(index===campaignCopyIndex)+'">'+esc(copy.campaign_angle||'Campaign '+(index+1))+'</button>').join('');
 document.querySelectorAll('#campaignCopyChannels button').forEach(button=>{
  // Original AI poster concepts only supply the original four copy channels.
  button.hidden=copyStudioData.origin==='ai'&&['website_listing','short_message'].includes(button.dataset.campaignChannel);
  const active=button.dataset.campaignChannel===campaignCopyChannel;
  button.classList.toggle('selected',active);button.setAttribute('aria-pressed',String(active));
 });
 const name=copies[campaignCopyIndex]?.campaign_angle||'Campaign';
 $('campaignCopyLabel').textContent=name+' · '+campaignChannelLabels[campaignCopyChannel];
 $('copyStudioOrigin').textContent=copyStudioData.origin==='ai'?'AI POSTER COPY / READY-TO-EDIT DRAFTS':'CAMPAIGN COPY / READY-TO-EDIT DRAFTS';
 $('copyStudioNote').textContent=copyStudioData.origin==='ai'
  ?'Wording is taken from the selected AI posters. Your edits remain while switching tabs. Review everything before publishing.'
  :'Your edits remain while switching tabs and copying. The ZIP still includes the original drafts. Review everything before publishing.';
 $('campaignCopyText').value=campaignDraft(campaignCopyIndex,campaignCopyChannel);
 $('campaignCopyStatus').textContent='';
 const available=campaignCopyChannel!=='hashtags';
 $('rewriteOptions').hidden=!available;
 $('rewriteStatus').textContent=available
  ?'Choose a writing goal. English and product claims are checked against the source.'
  :'Hashtags use verified categories and are not rewritten.';
 $('rewriteUndo').hidden=!available||!Object.prototype.hasOwnProperty.call(rewriteUndoHistory,rewriteKey());
}
$('campaignCopyAngles').addEventListener('click',event=>{
 const button=event.target.closest('button[data-campaign-angle]');
 if(!button||!copyStudioData)return;
 campaignCopyIndex=Number(button.dataset.campaignAngle);renderCampaignCopyStudio();
});
$('copyAudience').addEventListener('change',()=>{
 resetRewriteSuggestion();
 $('rewriteStatus').textContent='Audience selected. Choose a writing goal to create a new draft.';
});
$('campaignCopyChannels').addEventListener('click',event=>{
 const button=event.target.closest('button[data-campaign-channel]');
 if(!button||!copyStudioData)return;
 campaignCopyChannel=button.dataset.campaignChannel;renderCampaignCopyStudio();
});
$('campaignCopyText').addEventListener('input',()=>{
 if(!copyStudioData)return;
 campaignCopyEdits[String(campaignCopyIndex)+':'+campaignCopyChannel]=$('campaignCopyText').value;
 resetRewriteSuggestion();
 delete rewriteUndoHistory[rewriteKey()];$('rewriteUndo').hidden=true;
 $('campaignCopyStatus').textContent=copyStudioData.origin==='campaign'?'Edited locally — ZIP still contains original wording.':'Edited draft saved in this page.';
});
async function copySelectedCampaignText(value){
 if(navigator.clipboard&&navigator.clipboard.writeText){
  await navigator.clipboard.writeText(value);return true;
 }
 const field=$('campaignCopyText'),prior=field.value;
 field.value=value;field.focus();field.select();
 const copied=document.execCommand('copy');field.value=prior;return copied;
}

function rewriteKey(){
 return String(campaignCopyIndex)+':'+campaignCopyChannel;
}
function resetRewriteSuggestion(){
 rewriteNonce++;
 pendingCopyRewrite=null;
 $('rewritePreview').hidden=true;
 if(!rewriteBusy)$('rewriteOptions').querySelectorAll('button').forEach(button=>button.disabled=false);
}
function showRewriteBusy(isBusy){
 rewriteBusy=isBusy;
 $('rewriteOptions').querySelectorAll('button').forEach(button=>button.disabled=isBusy);
}
$('rewriteOptions').addEventListener('click',async event=>{
 const button=event.target.closest('button[data-rewrite-mode]');
 if(!button||rewriteBusy||!copyStudioData||!active||campaignCopyChannel==='hashtags')return;
 const oldText=$('campaignCopyText').value;
 if(!oldText.trim()){$('rewriteStatus').textContent='Add some copy before requesting a rewrite.';return;}
 const currentData=copyStudioData,key=rewriteKey(),part=active.part;
 const mode=button.dataset.rewriteMode;
 resetRewriteSuggestion();
 const requestId=rewriteNonce;
 showRewriteBusy(true);
 $('rewriteStatus').textContent='Preparing source-checked wording…';
 const rawPrice=$('staffRrp').value.trim(),reviewedPrice=$('staffReview').checked;
 if(rawPrice&&!reviewedPrice){
  showRewriteBusy(false);
  $('rewriteStatus').textContent='Review the staff-entered price before requesting a rewrite.';
  return;
 }
 try{
  const response=await fetch('/api/copy/rewrite/'+encodeURIComponent(part),{
   method:'POST',headers:{'Content-Type':'application/json','Accept':'application/json'},
   body:JSON.stringify({mode,channel:campaignCopyChannel,angle:campaignCopyIndex,
    current_text:oldText,audience:$('copyAudience').value,
    official_url:$('officialUrl').value.trim()||null,
    staff_rrp_ex:rawPrice||staffApplied,
    staff_rrp_reviewed:!!(rawPrice||staffApplied)&&(rawPrice?reviewedPrice:$('staffReview').checked),
    staff_rrp_basis:rawPrice?$('staffRrpBasis').value:staffBasis})
  });
  const result=await readApiJson(response);
  if(requestId!==rewriteNonce||copyStudioData!==currentData||rewriteKey()!==key||active?.part!==part)return;
  pendingCopyRewrite={key,text:result.text,original:oldText,source:currentData};
  $('rewritePreviewText').value=result.text;
  $('rewriteMethod').textContent=result.method==='gemini-assisted'
    ?'AI-planned · Manufacturer verified facts'
    :result.method==='verified-source'
     ?'English & claims checked against official product record'
     :'Manufacturer-verified draft · AI unavailable';
  $('rewritePreview').hidden=false;
  $('rewriteStatus').textContent=(result.warning?result.warning+' ':'')+
   'Compare with your draft, then apply or keep the original.';
 }catch(error){
  if(requestId===rewriteNonce)$('rewriteStatus').textContent=error.message||'Unable to rewrite this draft.';
 }finally{
  showRewriteBusy(false);
 }
});
$('rewriteApply').addEventListener('click',()=>{
 const proposed=pendingCopyRewrite;
 if(!proposed||!copyStudioData||proposed.source!==copyStudioData||proposed.key!==rewriteKey())return;
 rewriteUndoHistory[proposed.key]=proposed.original;
 campaignCopyEdits[proposed.key]=proposed.text;
 $('campaignCopyText').value=proposed.text;
 resetRewriteSuggestion();
 $('rewriteUndo').hidden=false;
 $('rewriteStatus').textContent='Rewrite applied to this draft. Copy it when ready; the ZIP still contains the original text.';
 $('campaignCopyStatus').textContent='Rewrite applied locally — review before publishing.';
});
$('rewriteDiscard').addEventListener('click',()=>{
 resetRewriteSuggestion();$('rewriteStatus').textContent='Original wording kept.';
});
$('rewriteUndo').addEventListener('click',()=>{
 if(!copyStudioData||!Object.prototype.hasOwnProperty.call(rewriteUndoHistory,rewriteKey()))return;
 const previous=rewriteUndoHistory[rewriteKey()];
 delete rewriteUndoHistory[rewriteKey()];
 campaignCopyEdits[rewriteKey()]=previous;
 $('campaignCopyText').value=previous;
 resetRewriteSuggestion();$('rewriteUndo').hidden=true;
 $('rewriteStatus').textContent='Previous wording restored.';
});

$('campaignCopyCurrent').addEventListener('click',async()=>{
 if(!copyStudioData)return;
 try{
  const success=await copySelectedCampaignText(campaignDraft(campaignCopyIndex,campaignCopyChannel));
  $('campaignCopyStatus').textContent=success?'Text copied.':'Select and copy the text manually.';
 }catch(e){$('campaignCopyStatus').textContent='Clipboard unavailable. Select the text and copy it manually.';}
});
$('campaignCopyAll').addEventListener('click',async()=>{
 if(!copyStudioData)return;
 const channels=copyStudioData.origin==='ai'
  ?['social_caption','linkedin_post','email_body','hashtags']:Object.keys(campaignChannelLabels);
 const text=(copyStudioData.copy||[]).map((copy,index)=>
  (copy.campaign_angle||'Campaign '+(index+1))+'\n'+channels.map(channel=>
   campaignChannelLabels[channel]+'\n'+campaignDraft(index,channel)).join('\n\n')).join('\n\n-------------------------\n\n');
 try{
  const success=await copySelectedCampaignText(text);
  $('campaignCopyStatus').textContent=success?'All campaign wording copied.':'Select and copy the text manually.';
 }catch(e){$('campaignCopyStatus').textContent='Clipboard unavailable. Copy each section individually.';}
});
$('campaignCopyReset').addEventListener('click',()=>{
 if(!copyStudioData)return;
 delete campaignCopyEdits[String(campaignCopyIndex)+':'+campaignCopyChannel];
 delete rewriteUndoHistory[rewriteKey()];
 renderCampaignCopyStudio();$('campaignCopyStatus').textContent='Original suggested wording restored.';
});

// V49 — source-linked competitor research. Never use model-suggested tool
// illustrations or treat scraped list prices as Laser's manufacturer RRP.
// V59: The large product hero previously remained locked to /api/photo/9395
// while part 9197 (or any other part) was selected for competitor research.
// Always display the exact selected official Laser product or no image at all.
let heroPhotoDebounce=null;
function showOfficialHero(part){
 const photo=$('heroProductPhoto');
 const clean=String(part||'').trim().toUpperCase();
 photo.hidden=true;
 if(!/^[0-9A-Za-z.-]{3,16}$/.test(clean))return;
 if(photo.dataset)photo.dataset.part=clean;
 photo.src='/api/photo/'+encodeURIComponent(clean)+'?cached_only=1';
}

let competitorShownPart=null, competitorBusy=false;
let whyLaserBrowserPack=null, whyLaserPdfObjectUrl=null;
function clearWhyLaserBrowserPack(){
 whyLaserBrowserPack=null;
 if(whyLaserPdfObjectUrl){
  URL.revokeObjectURL(whyLaserPdfObjectUrl);
  whyLaserPdfObjectUrl=null;
 }
 $('whyLaserPdf').hidden=true;
}
function showWhyLaserEvidencePack(pack,part){
 if(!pack || !pack.sheet || pack.sheet.part!==part)return false;
 displayWhyLaserSheet(pack.sheet);
 const link=$('whyLaserPdf');
 if(pack.pdf_base64 && typeof pack.pdf_base64==='string'){
  try{
   if(whyLaserPdfObjectUrl) URL.revokeObjectURL(whyLaserPdfObjectUrl);
   const raw=atob(pack.pdf_base64);
   const bytes=new Uint8Array(raw.length);
   for(let index=0;index<raw.length;index++)bytes[index]=raw.charCodeAt(index);
   if(bytes.length<5 || raw.slice(0,5)!=='%PDF-'){
    throw new Error('Invalid PDF bytes');
   }
   whyLaserPdfObjectUrl=URL.createObjectURL(
     new Blob([bytes],{type:'application/pdf'}));
   link.href=whyLaserPdfObjectUrl;
   link.download='LASER_'+part+'_Why_Choose_Laser.pdf';
   link.hidden=false;
   $('whyLaserStatus').textContent=
    'Source-checked draft ready. The PDF can be downloaded even if Render restarts. Human approval required.';
   return true;
  }catch(error){
   console.warn('Local comparison PDF could not be prepared',error);
  }
 }
 link.hidden=true;
 $('whyLaserStatus').textContent='Verified comparison ready for review. PDF export unavailable for this search; refresh competitor research to retry.';
 return true;
}
const competitorPriceLabel = item => item.retailer_price_range?.label || (item.price_gbp
 ? '£'+Number(item.price_gbp).toLocaleString('en-GB',{minimumFractionDigits:2,maximumFractionDigits:2})
 : item.brand==='Snap-on'?'UK price not publicly verified':'Price not verified');
function renderCompetitorReport(result){
 clearWhyLaserBrowserPack();
 // Preserve a source-checked snapshot with the visible results, not in the
 // Render worker's volatile cache. Never ask the server for it again just
 // because the user clicked this button after the instance slept.
 const inline=result.why_laser_pack;
 whyLaserBrowserPack=inline && inline.sheet &&
     inline.sheet.part===result.laser.part ? inline : null;
 $('whyLaserBtn').disabled=false;
 $('whyLaserPanel').hidden=true;
 const container=$('competitorResults'),stats=$('competitorStats');
 const rows=Array.isArray(result.results)?result.results:[];
 $('competitorTitle').textContent='Competitors for Laser '+result.laser.part;
 $('competitorPanel').hidden=false;
 const confirmed=rows.filter(item=>item.source_type==='retailer/manufacturer page').length;
 const catalogue=rows.filter(item=>item.source_type==='manufacturer catalogue reference').length;
 const leads=rows.length-confirmed-catalogue;
 const photos=rows.filter(item=>String(item.image_url||'').startsWith('https://')).length;
 const priced=rows.filter(item=>Number(item.price_gbp)>0).length;
 $('competitorStatus').textContent=confirmed+' live-checked competitor pages'+
  (catalogue?' · '+catalogue+' dated manufacturer catalogue references':'')+
  (leads?' · '+leads+' unverified search leads':'')+
  ' · '+photos+' genuine source-linked photos'+
  ' · '+priced+' with advertised UK prices'+
  ' · checked '+new Date(result.checked_at_utc).toLocaleString('en-GB')+
  (result.cached?' · cached research':' · fresh research');
 const laser=result.laser;
 const officialLink=String(laser.source||'');
 const rrpLink=String(laser.price_source||'');
 const laserPhoto=inline?.photo_base64;
 stats.innerHTML='<div class="competitor-laser-product">'+
  (laserPhoto?'<img src="data:image/jpeg;base64,'+esc(laserPhoto)+'" alt="Official Laser product photo">':
   '<span>Official photo unavailable</span>')+
  '<div><strong>Laser '+esc(laser.part)+' · '+esc(laser.title||'')+'</strong>'+
  '<div>Manufacturer UK RRP · '+esc(laser.price||'No verified UK RRP')+'</div>'+
  (officialLink.startsWith('https://')?'<a href="'+esc(officialLink)+'" target="_blank" rel="noopener noreferrer">Official product ↗</a>':'')+
  (laser.price&&rrpLink.startsWith('https://')?' · <a href="'+esc(rrpLink)+'" target="_blank" rel="noopener noreferrer">RRP source ↗</a>':'')+
  '</div></div><small>'+esc('Research category: '+String(result.laser.tool_type||'tool')+
  (result.laser.category_source==='official-title-derived'?
   ' (derived from official title; function not yet verified)':'')+
  ' · '+String(result.ai_matching||'Technical review required'))+'</small>';
 if(rows.length){
  container.innerHTML='<div class="competitor-table-scroll"><table class="competitor-table">'+
   '<thead><tr><th>Photo</th><th>Competitor</th><th>Product listing / match</th>'+
   '<th>Manufacturer UK RRP</th><th>UK advertised price</th><th>Evidence</th></tr></thead><tbody>'+
   rows.map(item=>{
    const url=String(item.product_url||item.url||'');
    const trusted=url.startsWith('https://');
    const imageUrl=String(item.image_url||'');
    const photoTrusted=imageUrl.startsWith('https://');
    const photoPage=String(item.image_page_url||'').startsWith('https://')?item.image_page_url:url;
    const lead=item.source_type==='unverified search-index title';
    const catalogueRef=item.source_type==='manufacturer catalogue reference';
    const productLink=trusted
      ?'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer" class="competitor-product-link">'+
        (lead?'Open search lead ↗':'View competitor product ↗')+'</a>'
      :'Product page unavailable';
    const photo=photoTrusted
      ?'<a href="'+esc(photoPage)+'" target="_blank" rel="noopener noreferrer" aria-label="View '+esc(item.title)+' on source website">'+
       '<img src="'+esc(imageUrl)+'" loading="lazy" decoding="async" alt="'+esc(item.brand)+' '+esc(item.title)+' genuine listing photograph">'+
       '</a><small>'+esc(item.image_source||'Product photo from source')+'</small>'
      :'<span class="competitor-no-photo">Photo not available from source</span>';
    const vat=item.vat_basis==='inc'?'inc VAT':item.vat_basis==='ex'?'ex VAT':'VAT unconfirmed';
    const range=item.retailer_price_range;
    const rrp=item.manufacturer_list_prices||{};
    const rrpSource=String(item.manufacturer_list_source||'');
    const rrpCell='<td><strong>'+esc(rrp.including||rrp.excluding||rrp.unknown||'No verified UK RRP')+'</strong>'+
      (rrp.including&&rrp.excluding?'<small>'+esc(rrp.excluding)+'</small>':'')+
      (rrpSource.startsWith('https://')?
       '<small><a href="'+esc(rrpSource)+'" target="_blank" rel="noopener noreferrer">Manufacturer source ↗</a>'+
       (item.manufacturer_list_checked_on?' · '+esc(item.manufacturer_list_checked_on):'')+'</small>':'')+'</td>';
    const priceLinks=range ? range.sources.map(offer=>
      '<small><a href="'+esc(offer.url)+'" target="_blank" rel="noopener noreferrer">'+
       esc(offer.seller+' '+offer.price)+' ↗</a>'+
       (offer.checked_on?' · '+esc(offer.checked_on):'')+'</small>').join('') :
      (String(item.price_page_url||'').startsWith('https://')?
       '<small><a href="'+esc(item.price_page_url)+'" target="_blank" rel="noopener noreferrer">UK retailer price ↗</a></small>':'');
    return '<tr><td class="competitor-photo-cell">'+photo+'</td><td><strong>'+esc(item.brand)+'</strong><small>'+
      esc(item.part_number?'Part '+item.part_number:'Part number unconfirmed')+'</small></td>'+
     '<td><b>'+esc(item.title)+'</b><span class="competitor-match">'+
      esc(item.match_status)+'</span><small>'+esc(item.match_evidence)+'</small>'+
      (catalogueRef?'<small><b>Manufacturer facts last checked '+esc(item.source_checked_on||'date unknown')+
       ' — NOT live price or stock</b></small>':'')+
      (item.comparison_relationship?'<small>'+esc(item.comparison_relationship)+'</small>':'')+
      '<div class="competitor-product-action">'+productLink+'</div></td>'+
     rrpCell+'<td><strong>'+esc(competitorPriceLabel(item))+'</strong>'+
      (range?'':'<small>'+esc(item.price_gbp?vat:'No verified GBP quote')+'</small>'+
      '<small>'+esc(item.listing_condition==='Used'?'USED / PRE-OWNED PRICE':
        item.listing_condition==='New'?'New listing':
        item.listing_condition==='Refurbished'?'Refurbished':'Condition not verified')+'</small>'+
      '<small>'+esc(item.seller||'')+'</small>')+'</td>'+
     '<td>'+(trusted?'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">View source ↗</a>':'No verified link')+
      priceLinks+(range?'':'<small>'+esc(item.price_source||'Price unavailable from source')+'</small>')+'</td></tr>';
   }).join('')+'</tbody></table></div>';
 }else{
  container.innerHTML='<p class="competitor-empty">No matches found in the sources we could reach. Try Refresh results.</p>';
 }
 const notes=Array.isArray(result.warnings)?result.warnings:[];
 $('competitorSources').textContent=(result.providers||[]).join(' + ')+
   (notes.length?' · '+notes.join(' · '):'');
 const download=$('competitorExport');
 download.hidden=!rows.length;
 download.href=rows.length?'/api/competitors/'+encodeURIComponent(result.laser.part)+'/export.csv':'';
 download.download='LASER_'+result.laser.part+'_Competitor_Comparison.csv';
}
async function findCompetitors(force=false){
 if(competitorBusy)return;
 const part=($('competitorPart').value.trim()||$('part').value.trim()).toUpperCase();
 if(!/^[0-9A-Za-z.-]{3,16}$/.test(part)){
  $('competitorPanel').hidden=false;
  $('competitorStatus').textContent='Enter a valid Laser Tools part number first.';
  return;
 }
 $('competitorPart').value=part;
 competitorShownPart=null;
 competitorBusy=true;
 clearWhyLaserBrowserPack();
 $('whyLaserBtn').disabled=true;
 $('whyLaserPanel').hidden=true;
 const btn=$('competitorBtn'),refresh=$('competitorRefresh');
 btn.disabled=true;refresh.disabled=true;
 $('competitorPanel').hidden=false;
 $('competitorTitle').textContent='Researching Laser '+part+' competitors';
 $('competitorStatus').textContent='Verifying the Laser product, searching comparable tools and checking source-linked UK prices…';
 $('competitorStats').textContent='';
 $('competitorResults').innerHTML='<div class="competitor-searching">Searching live UK product sources. This may take a moment.</div>';
 $('competitorExport').hidden=true;
 const uk=$('competitorOfficialUrl').value.trim();
 const isCurrent=()=>$('competitorPart').value.trim().toUpperCase()===part&&
    $('competitorOfficialUrl').value.trim()===uk;
 try{
  const params=new URLSearchParams();
  if(force)params.set('refresh','1');
  if(uk)params.set('uk_url',uk);
  const endpoint='/api/competitors/'+encodeURIComponent(part)+
      (params.toString()?'?'+params.toString():'');
  const deadline=Date.now()+5*60*1000;
  let data;
  while(isCurrent()){
   const response=await fetch(endpoint,{cache:'no-store',
       headers:{Accept:'application/json'}});
   if(!isCurrent())return;
   const busy=(response.status===429||response.status===503)&&
       response.headers.get('Retry-After');
   const seconds=busy?Number(busy):0;
   if(!Number.isFinite(seconds)||seconds<=0){
    data=await readApiJson(response);
    break;
   }
   const delay=seconds*1000;
   if(Date.now()+delay>=deadline){
    throw Error('Studio is still busy. Search again when the current work has finished.');
   }
   const reason=(await response.json().catch(()=>null))?.code;
   if(!isCurrent())return;
   $('competitorStatus').textContent=reason==='competitor_artwork_busy'?
      'Waiting for artwork to finish. Your search will retry automatically.':
      'Studio is busy. Your search will retry automatically.';
   $('competitorResults').textContent='Keep this page open while Studio waits.';
   await new Promise(resolve=>setTimeout(resolve,delay));
   if(Date.now()>=deadline&&isCurrent()){
    throw Error('Studio is still busy. Search again when the current work has finished.');
   }
   if(isCurrent())$('competitorStatus').textContent='Checking whether Studio is ready to search…';
  }
  if(!isCurrent())return;
  competitorShownPart=part;
  renderCompetitorReport(data);
 }catch(err){
  if(!isCurrent())return;
  $('competitorStatus').textContent=err.message||'Competitor research failed.';
  $('competitorResults').innerHTML=
   '<p class="competitor-empty">Search could not complete. Try searching again.</p>';
  $('competitorSources').textContent='';
 }finally{
  if(!isCurrent()){
   $('competitorStatus').textContent='Search inputs changed. Select Find competitors to search again.';
   $('competitorResults').textContent='';
  }
  competitorBusy=false;btn.disabled=false;refresh.disabled=false;
 }
}
// A remote retailer may prevent third-party thumbnails from loading. Never
// replace a missing product photo with a generated or unrelated image.
$('competitorResults').addEventListener('error',event=>{
 if(event.target.tagName!=='IMG')return;
 const cell=event.target.closest('.competitor-photo-cell');
 if(!cell)return;
 cell.innerHTML='<span class="competitor-no-photo">Source photo unavailable</span>';
},true);
function displayWhyLaserSheet(sheet){
 // Reference-inspired comparison layout: blue Laser / red competitor,
 // big genuine photo zones, source-backed specification grid and gold
 // conclusion. Every competitor receives its own visual comparison page.
 const target=$('whyLaserContent'),part=String(sheet.part||'');
 const facts=(Array.isArray(sheet.strengths)?sheet.strengths:[])
  .filter(x=>x&&x.verified===true&&x.text).slice(0,5);
 const missing=Array.isArray(sheet.photo_unavailable)?sheet.photo_unavailable:[];
 if(Array.isArray(sheet.photo_unavailable)&&!sheet.competitors?.length){
  target.innerHTML='<p class="competitor-empty">No comparison with a sourced price or photo is available for this search. Product sources are listed in Competitor Finder.</p>';
  return;
 }
 const rivals=(Array.isArray(sheet.competitors)&&sheet.competitors.length)
  ?sheet.competitors:[{
    brand:'No verified competitor',part_number:'',title:'Technical evidence unavailable',
    published_differences:[],shared_published_specs:[],
    comparison_relationship:'No matched product page: no superiority claim possible',
    url:'',image_url:null
  }];
 const image=whyLaserBrowserPack&&whyLaserBrowserPack.photo_base64
    ?'data:image/jpeg;base64,'+whyLaserBrowserPack.photo_base64
    :'/api/photo/'+encodeURIComponent(part);
 const link=(url,label)=>{
  const trusted=typeof url==='string'&&url.startsWith('https://');
  return trusted?'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(label)+'</a>':
    '<span class="why-compare-no-link">Source link not verified</span>';
 };
 const laserFacts=facts.length?facts.slice(0,2).map(f=>
   '<li>'+esc(f.text)+'</li>').join(''):
   '<li>Official manufacturer features need verification.</li>';
 target.innerHTML='<div class="why-compare-stack">'+rivals.slice(0,4).map((r,index)=>{
  const changes=(Array.isArray(r.published_differences)?r.published_differences:[]).slice(0,3);
  const shared=(Array.isArray(r.shared_published_specs)?r.shared_published_specs:[]).slice(0,3);
  const comparisons=[
   ...changes.map(x=>({...x,kind:'Documented difference'})),
   ...shared.map(x=>({...x,kind:'Shared published specification'}))
  ].slice(0,4);
  const rrpRow='<tr><th>Manufacturer RRP / list price</th><td>'+
   esc(sheet.manufacturer_rrp||'Not verified')+(sheet.manufacturer_rrp&&sheet.rrp_source?' · '+link(sheet.rrp_source,'RRP source'):'')+'</td><td>'+esc(r.manufacturer_rrp||'Not verified')+(r.manufacturer_rrp&&r.rrp_source?' · '+link(r.rrp_source,'List price source'):'')+'</td></tr>';
  const retail=r.retailer_price;
  const retailRow=retail?.label?'<tr><th>Advertised UK price</th><td>Retail price unverified</td><td><strong>'+
   esc(retail.label)+'</strong>'+ (retail.sources||[]).map(s=>'<br>'+link(s.url,s.seller)+' · '+esc(s.price)+
   (s.checked_on?' · '+esc(s.checked_on):'')).join('')+
   (r.retail_price_comparison?'<br><strong>'+esc(r.retail_price_comparison)+'</strong>':'')+'</td></tr>':'<tr><th>Advertised UK price</th><td>Retail price unverified</td><td>No sourced UK price</td></tr>';
  const tableRows=rrpRow+retailRow+(comparisons.length?comparisons.map(x=>
   '<tr><th>'+esc(x.attribute)+'</th><td>'+esc(x.laser)+'</td>'+
   '<td>'+esc(x.competitor)+'</td></tr>').join(''):
   '<tr><th>Technical comparison</th><td>'+esc(facts[0]?.text||'Published specifications unavailable')+'</td>'+
   '<td>Matching specifications not verified</td></tr>');
  const rivalFacts=[r.comparison_relationship||'Comparable product category',
    ...changes.map(x=>x.attribute+': '+x.competitor),
    ...shared.map(x=>x.attribute+': '+x.competitor)];
  if(!comparisons.length){
    rivalFacts.push('No proven like-for-like technical advantage');
  }
  const rivalSrc=typeof r.photo_base64==='string'&&/^[A-Za-z0-9+/=]+$/.test(r.photo_base64)
   ?'data:image/jpeg;base64,'+r.photo_base64:r.photo_base64===null?null:r.image_url;
  const rivalPhoto=rivalSrc&&(rivalSrc.startsWith('https://')||rivalSrc.startsWith('data:image/jpeg;base64,'))
   ?'<img src="'+esc(rivalSrc)+'" alt="'+esc(r.brand+' '+r.part_number)+'" loading="lazy">'+
    '<small>Original competitor product listing photograph</small>':
    '<div class="why-compare-photo-missing">Genuine competitor photograph unavailable</div>';
  let takeaway='';
  if(changes.length){
   const first=changes[0];
   takeaway='Published '+first.attribute+' differs: Laser '+first.laser+
    '; '+r.brand+' '+first.competitor+'. A specification difference alone does not prove better performance.';
  }else if(shared.length){
   const first=shared[0];
   takeaway='Both sources list '+first.attribute+' as '+first.laser+
    '. Laser features are independently listed above; superiority is not established.';
  }else{
   takeaway=(facts.length?'Laser officially lists '+facts[0].text+'. ':'')+
     'No defensible technical superiority claim has yet been verified against this product.';
  }
  if(r.reasons_to_choose?.length)takeaway=r.reasons_to_choose.join(' ');
  const verifiedRivalLink=link(r.url,'View '+(r.brand||'competitor')+' source');
  const officialLink=link(sheet.official_source,'View official Laser source');
  return '<article class="why-compare-page">'+
   '<div class="why-compare-title"><h3>Laser Tools '+esc(part)+' vs '+
      esc(r.brand||'Competitor')+' '+esc(r.part_number||'')+'</h3>'+
    '<p>'+esc(sheet.title)+' · Published product evidence comparison</p></div>'+
   '<div class="why-compare-takeaway"><p><strong>Why choose Laser?</strong> '+esc(takeaway)+'</p></div>'+
   '<div class="why-compare-dual">'+
    '<section class="why-compare-card why-compare-laser">'+
      '<h4>Laser Tools '+esc(part)+'</h4>'+
      '<div class="why-compare-card-inner">'+
        '<figure class="why-compare-photo"><img src="'+esc(image)+'" alt="Official Laser '+esc(part)+' product" loading="lazy">'+
        '<small>Official Laser Tools product photo</small></figure>'+
        '<div class="why-compare-claims"><strong>'+esc(sheet.title)+'</strong>'+
          '<ul>'+laserFacts+'</ul></div>'+
      '</div><footer>'+officialLink+'</footer>'+
    '</section>'+
    '<section class="why-compare-card why-compare-rival">'+
      '<h4>'+esc(r.brand||'Competitor')+' '+esc(r.part_number||'')+'</h4>'+
      '<div class="why-compare-card-inner">'+
        '<figure class="why-compare-photo">'+rivalPhoto+'</figure>'+
        '<div class="why-compare-claims"><strong>'+esc(r.title||'Source-checked comparison')+'</strong>'+
          '<ul>'+rivalFacts.slice(0,1).map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul></div>'+
      '</div><footer>'+verifiedRivalLink+'</footer>'+
    '</section>'+
   '</div>'+
   '<div class="why-compare-table"><table><thead><tr><th>Comparison</th>'+
    '<th>Laser Tools '+esc(part)+'</th><th>'+esc(r.brand||'Competitor')+
    ' '+esc(r.part_number||'')+'</th></tr></thead><tbody>'+
    tableRows+'</tbody></table></div>'+
   '<footer class="why-compare-evidence">'+
    '<span>Research checked '+esc(sheet.research_checked_at_utc)+
    (r.source_checked_on?' · Manufacturer details checked '+esc(r.source_checked_on):'')+'</span>'+
    '<span>Manufacturer list prices shown where verified. Check VAT and date before quoting.</span>'+
    '<strong>INTERNAL DRAFT · NOT APPROVED FOR CUSTOMER DISTRIBUTION</strong>'+
   '</footer>'+
  '</article>';
 }).join('')+'</div>'+(missing.length?
  '<p class="competitor-empty">Research leads with unavailable photos are listed in Competitor Finder.</p>':'');
}

async function buildWhyLaserSheet(){
 const part=$('competitorPart').value.trim().toUpperCase();
 $('whyLaserPanel').hidden=false;
 $('whyLaserStatus').textContent='Preparing product-specific, source-checked sales evidence…';
 $('whyLaserContent').textContent='';
 $('whyLaserPdf').hidden=true;
 if(!part||part!==competitorShownPart){
  $('whyLaserStatus').textContent='Search competitors for the selected Laser part number first.';
  return;
 }
 const btn=$('whyLaserBtn');
 btn.disabled=true;
 try{
  // Source-checked evidence and signed-off review status came directly from
  // the original competitor response; still works after Render restarts.
  if(whyLaserBrowserPack && showWhyLaserEvidencePack(whyLaserBrowserPack,part)){
   return;
  }
  // Compatibility path for older search results that did not carry an inline
  // evidence pack. This may be missing if Render has restarted meanwhile.
  const response=await fetch('/api/competitors/'+encodeURIComponent(part)+'/why-laser',
     {cache:'no-store',headers:{Accept:'application/json'}});
  const sheet=await readApiJson(response);
  if(part!==$('part').value.trim().toUpperCase())return;
  displayWhyLaserSheet(sheet);
  $('whyLaserStatus').textContent='Source-backed draft prepared. Review every claim before using it with a customer.';
  $('whyLaserPdf').href='/api/competitors/'+encodeURIComponent(part)+'/why-laser.pdf';
  $('whyLaserPdf').download='LASER_'+part+'_Why_Choose_Laser.pdf';
  $('whyLaserPdf').hidden=false;
 }catch(error){
  $('whyLaserStatus').textContent=
   'That older search lost its evidence when Render restarted. Click Refresh prices to load a new, restart-safe sheet. '+(error.message||'');
 }finally{btn.disabled=false;}
}
// Lift the visual comparison out of the narrower search-column stacking
// context. It occupies a true full-screen comparison workspace.
if(typeof document!=='undefined' && document.body &&
   typeof document.body.appendChild==='function'){
 document.body.appendChild($('whyLaserPanel'));
}
$('whyLaserClose').addEventListener('click',()=>{
 $('whyLaserPanel').hidden=true;
});
if(typeof document!=='undefined' &&
   typeof document.addEventListener==='function'){
 document.addEventListener('keydown',event=>{
  if(event.key==='Escape' && !$('whyLaserPanel').hidden){
   $('whyLaserPanel').hidden=true;
  }
 });
}
$('whyLaserBtn').addEventListener('click',buildWhyLaserSheet);
$('competitorForm').addEventListener('submit',event=>{event.preventDefault();findCompetitors(false);});
$('competitorRefresh').addEventListener('click',()=>findCompetitors(true));
function clearCompetitorSelection(){
  $('competitorPanel').hidden=true;
  competitorShownPart=null;
  $('whyLaserBtn').disabled=true;
  $('whyLaserPanel').hidden=true;
  clearWhyLaserBrowserPack();
}
$('competitorPart').addEventListener('input',clearCompetitorSelection);
$('competitorOfficialUrl').addEventListener('input',clearCompetitorSelection);
$('part').addEventListener('input',()=>{
 const selected=$('part').value.trim().toUpperCase();
 // Never keep showing another product's image when changing part number.
 $('heroProductPhoto').hidden=true;
 if(heroPhotoDebounce!==null)clearTimeout(heroPhotoDebounce);
 if(/^[0-9A-Za-z.-]{3,16}$/.test(selected)){
  heroPhotoDebounce=setTimeout(()=>{
   if(selected===$('part').value.trim().toUpperCase()){
    showOfficialHero(selected);
   }
  },350);
 }
});

// Free Render only runs one high-resolution job at a time. Do not turn a
// temporary HTTP 429 into an apparent failed image generation: queue the
// browser's start attempts with visible status, without rerunning AI.
async function startFullQualityCampaign(part,body){
 for(let attempt=0;attempt<7;attempt++){
  let response;
  try{
   response=await fetch('/api/campaign/start/'+encodeURIComponent(part),{
     method:'POST',headers:{'Content-Type':'application/json',
                            'Accept':'application/json'},
     body:JSON.stringify(body)
   });
  }catch(error){
   if(!(error instanceof TypeError)||attempt===6)throw error;
   $('campaignStatus').textContent='The server connection is interrupted. Retrying your campaign request…';
   await new Promise(resolve=>setTimeout(resolve,7000));
   continue;
  }
  const memoryBusy=response.status===503 &&
    (response.headers.get('content-type')||'').includes('application/json') &&
    (await response.clone().json().catch(()=>null))?.code==='campaign_memory_busy';
  if(response.status===429||memoryBusy){
   if(attempt===6)return await readApiJson(response);
   const seconds=Math.min(45,Math.max(8,parseInt(
       response.headers.get('Retry-After')||'15',10)||15));
   $('campaignStatus').textContent=(memoryBusy?'Studio is waiting for Render memory to free up. ':'Another full-quality campaign is being prepared. ')+
      'Your campaign has not started yet; the website will retry automatically ('+
      (attempt+1)+'/7). No artwork quality settings are reduced.';
   await new Promise(resolve=>setTimeout(resolve,seconds*1000));
   continue;
  }
  return await readApiJson(response);
 }
 throw Error('The server is still preparing another campaign. Please retry later; no new AI generation was started.');
}

$('campaignBtn').addEventListener('click',async()=>{
 if(inflight)return;
 const part=$('part').value.trim().toUpperCase(),button=$('campaignBtn');
 if(!/^[0-9A-Za-z.-]{3,16}$/.test(part)){$('campaignStatus').textContent='Enter a valid Laser Tools part number.';return;}
 const recover=getRecoverableCampaign();
 if(recover&&recover.part===part&&recover.status==='running'){
   // Never start a duplicate expensive AI job for the same part when this
   // tab can recover the existing one. Avoid needless HTTP 429s.
   await resumeLastMobileCampaign();
   return;
 }
 const rawPrice=$('staffRrp').value.trim();
 const reviewedPrice=$('staffReview').checked,reviewedBasis=$('staffRrpBasis').value;
 if(rawPrice&&!reviewedPrice){$('campaignStatus').textContent='Check the staff RRP box before using your entered price.';return;}
 button.disabled=true;button.textContent='Building full campaign…';
 clearCampaign();
 try{
   // The admitted job verifies the product and loads its photo gallery.
   // A separate preview lookup here would decode images before admission.
   $('campaignStatus').textContent='Waiting for the server to start the campaign.';
   const body={official_url:$('officialUrl').value.trim()||null,
       distributor_brand:selectedDistributor(),
       staff_rrp_ex:rawPrice||staffApplied,
       staff_rrp_reviewed:!!(rawPrice||staffApplied)&&(rawPrice?reviewedPrice:$('staffReview').checked),
       staff_rrp_basis:rawPrice?reviewedBasis:staffBasis};
   // All browsers now use resumable jobs. Desktop users also get per-asset
   // progressive results without rerunning Gemini or reducing image QA.
   $('previews').hidden=true;
   $('previewCampaignCallout').hidden=true;
   $('assetWorkspaceStatus').textContent='Waiting for the server to start the campaign.';
   const started=await startFullQualityCampaign(part,body);
   $('assetWorkspaceStatus').textContent='Preparing 9 high-quality graphics. Each will appear once it passes QA.';
   rememberMobileJob(started.job_id,part);
   renderProgressGallery(started.job_id,{status:'queued',stage:'queued'});
   $('studioWorkspace').scrollIntoView({behavior:'smooth',block:'start'});
   const data=await pollMobileCampaign(started.job_id);
   rememberFinishedCampaign(data);
   showCampaign(data);
   $('campaignStatus').textContent='All 9 campaign graphics are ready. Nothing has downloaded automatically. Scroll to view every format or use Download complete ZIP. Links are temporary and may expire after 24 hours of inactivity or a server redeploy. Download the ZIP to keep them.';
 }catch(error){
   $('campaignStatus').textContent=error.message||'Campaign could not complete.';
   setState(error.message||'Campaign generation failed','error');
   if($('campaignProgress').hidden){
     $('assetWorkspaceStatus').textContent='Campaign generation did not start. You can try Build Campaign again.';
     $('previews').hidden=true;
     $('previewCampaignCallout').hidden=true;
   }
   updateCampaignRecovery();
 }
 finally{button.disabled=false;button.textContent='✦ Build Campaign';}
});

$('distributorBrand').addEventListener('change',updateDistributorPreview);
['staffRrp','staffRrpBasis','staffReview','officialUrl'].forEach(id=>$(id).addEventListener('change',clearCampaign));
$('previewBuildFull').addEventListener('click',()=>{
 $('campaignBtn').click();
});
$('searchForm').addEventListener('submit',e=>{e.preventDefault();$('campaignBtn').click()});$('searchBtn').addEventListener('click',()=>load($('part').value.trim().toUpperCase()));document.querySelectorAll('[data-part]').forEach(b=>b.addEventListener('click',()=>{$('part').value=b.dataset.part;load(b.dataset.part)}));$('reviewed').addEventListener('change',()=>{$('download').disabled=!$('reviewed').checked;setProgress($('reviewed').checked?3:2);});
$('download').addEventListener('click',async()=>{if(!active||!$('reviewed').checked)return;const b=$('download');b.disabled=true;b.textContent='Creating ZIP…';try{const r=await fetch(`/api/generate/${encodeURIComponent(active.part)}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({confirmed:true,distributor_brand:selectedDistributor(),staff_rrp_ex:staffApplied,staff_rrp_reviewed:!!staffApplied&&$('staffReview').checked,staff_rrp_basis:staffBasis})});if(!r.ok){const v=await r.json();throw Error(v.error||'Export failed')}const blob=await r.blob(),url=URL.createObjectURL(blob),a=document.createElement('a');const packName=`LASER_${active.part}_Marketing_Pack.zip`;legacyShareFile=new File([blob],packName,{type:'application/zip'});$('legacyShareZip').disabled=false;a.href=url;a.download=packName;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),5000);setState('Marketing pack generated and downloaded.','success')}catch(e){setState(e.message,'error')}finally{b.disabled=false;b.innerText='Download all assets (ZIP) ↓';}});
const quoteForm=$('quantityQuoteForm');
const quoteBrand=quoteForm.elements.namedItem('brand');
const quoteApproval=quoteForm.elements.namedItem('brand_approved');
for(const option of $('distributorBrand').options)quoteBrand.add(option.cloneNode(true));
quoteBrand.addEventListener('change',()=>{
 const branded=quoteBrand.value!=='none';
 $('quantityQuoteBrandApproval').hidden=!branded;
 quoteApproval.required=branded;
 quoteApproval.checked=false;
});
const shareOffer=quoteForm.elements.namedItem('share_offer');
const shareFields=$('shareOfferFields');
const quoteSubmit=quoteForm.querySelector('button[type="submit"]');
const quoteStatus=$('quantityQuoteStatus');
const customerResult=$('customerCampaignResult'), customerPdf=$('customerCampaignPdf');
const customerPage=$('customerCampaignPage');

function clearOfferResult(){
 if(customerPdf.hasAttribute('href'))URL.revokeObjectURL(customerPdf.href);
 customerPdf.removeAttribute('href');
 customerPage.removeAttribute('href');
 customerResult.hidden=true;
}
function updateOfferMode(){
 shareFields.hidden=shareFields.disabled=!shareOffer.checked;
 quoteSubmit.textContent=shareOffer.checked?'Create shareable offer':'Download offer sheet';
}
quoteForm.addEventListener('input',()=>{
 clearOfferResult();
 quoteForm.elements.namedItem('publish').checked=false;
 quoteStatus.textContent='';
 const quantity=Number(quoteForm.elements.namedItem('quantity').value);
 const unit=Number(quoteForm.elements.namedItem('unit_price').value);
 $('customerCampaignDeal').textContent=Number.isInteger(quantity)&&quantity>0&&unit>0
  ?quantity.toLocaleString('en-GB')+' × '+unit.toLocaleString('en-GB',{style:'currency',currency:'GBP'})+' per unit ex VAT':'';
});
shareOffer.addEventListener('change',updateOfferMode);
// Confirming publication is itself an input event. Keep that confirmation checked.
quoteForm.elements.namedItem('publish').addEventListener('input',event=>event.stopPropagation());
$('customerCampaignCopy').addEventListener('click',async()=>{
 try{
  await navigator.clipboard.writeText(customerPage.href);
  quoteStatus.textContent='Offer link copied.';
 }catch{
  quoteStatus.textContent='Open the mobile offer and copy its URL from the address bar.';
 }
});
quoteForm.addEventListener('submit',async event=>{
 event.preventDefault();
 if(quoteSubmit.disabled||!quoteForm.reportValidity())return;
 const sharing=shareOffer.checked;
 const body=Object.fromEntries(new FormData(quoteForm));
 const part=body.part.trim().toUpperCase();
 delete body.part;
 delete body.share_offer;
 body.brand_approved=quoteApproval.checked;
 if(sharing)body.publish=quoteForm.elements.namedItem('publish').checked;
 clearOfferResult();
 const locked=Array.from(quoteForm.querySelectorAll('input,select,textarea,button'))
  .filter(control=>!control.disabled);
 locked.forEach(control=>control.disabled=true);
 quoteStatus.textContent=sharing?'Preparing the offer and QR poster…':'Preparing the product details and quote…';
 try{
  const endpoint=sharing?'/api/customer-campaign/':'/api/quantity-quote/';
  const response=await fetch(endpoint+encodeURIComponent(part),{
   method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
  });
  if(sharing){
   const data=await readApiJson(response);
   const bytes=Uint8Array.from(atob(data.pdf),c=>c.charCodeAt(0));
   customerPdf.href=URL.createObjectURL(new Blob([bytes],{type:'application/pdf'}));
   customerPdf.download='LASER_'+part+'_Customer_Offer.pdf';
   customerPage.href=data.url;
   customerResult.hidden=false;
   quoteStatus.textContent='Offer ready. Scan the poster or open the mobile offer.';
   quoteForm.elements.namedItem('publish').checked=false;
  }else{
   if(!response.ok)await readApiJson(response);
   const url=URL.createObjectURL(await response.blob());
   const link=document.createElement('a');
   link.href=url;link.download='LASER_'+part+'_Quantity_Quote.pdf';
   document.body.appendChild(link);link.click();link.remove();
   setTimeout(()=>URL.revokeObjectURL(url),30000);
   quoteStatus.textContent='Offer sheet downloaded. Check the details before sharing it.';
  }
 }catch(error){
  quoteStatus.textContent=error.message||'The offer could not be created.';
 }finally{
  locked.forEach(control=>control.disabled=false);
 }
});
updateOfferMode();
const studioToolViews=['launchWatch','demandWatch','competitorWorkspace','salesAssistant','repShareWorkspace','quantityQuoteWorkspace'];
function showStudioView(){
 const hash=location.hash.slice(1);
 const route=hash==='customerCampaignWorkspace'?'quantityQuoteWorkspace':hash;
 const tool=studioToolViews.includes(route)?route:null;
 $('builder').classList.toggle('studio-tool-open',Boolean(tool));
 for(const id of studioToolViews)$(id).hidden=id!==tool;
 for(const link of document.querySelectorAll('.sidebar-menu a,.studio-top-links a')){
  const target=link.getAttribute('href');
  const current=target==='#'+(tool||(route||'builder'));
  link.classList.toggle('active',current);
  if(current)link.setAttribute('aria-current','location');
  else link.removeAttribute('aria-current');
 }
 if(tool==='competitorWorkspace'&&!$('competitorPart').value.trim()){
  $('competitorPart').value=$('part').value.trim();
 }
 if(tool==='repShareWorkspace'){
  syncRepShareAvailability();
  refreshRepSharePack();
 }
 if(tool||!route||route==='builder')window.scrollTo(0,0);
 else {
  document.getElementById(route)?.scrollIntoView();
 }
}
$('studioMobileWorkspace').addEventListener('click',event=>{
 if(event.target.closest('a'))$('studioMobileWorkspace').open=false;
});
window.addEventListener('hashchange',showStudioView);
showStudioView();
</script><script src="/static/launch_watch.js?v=21"></script><script src="/static/demand_watch.js?v=3"></script><script src="/static/sales_assistant.js?v=90"></script><script src="/static/campaign_poster_edit.js?v=91"></script></body></html>

'''

app=Flask(__name__)
app.config['MAX_CONTENT_LENGTH']=10*1024*1024
logging.basicConfig(level=logging.INFO)
ALLOWED={'www.lasertools.co.uk','lasertools.co.uk','lasertools.toolconnection.co.uk','www.toolconnection.co.uk','toolconnection.co.uk'}
HEADERS={'User-Agent':'Mozilla/5.0 (compatible; LaserProductStudioPilot/1.0; product-content-review)', 'Accept':'text/html,application/pdf,image/avif,image/webp,image/jpeg,image/png,*/*', 'Accept-Language':'en-GB,en;q=0.9'}
CACHE: dict[str, tuple[float,dict,bytes|None]]={}
# Browser hero, competitor research and campaign start can arrive on separate
# Gunicorn threads for the same part. Never decode multiple giant sources
# concurrently on the single 512 MiB Render worker.
LOOKUP_SERIAL_LOCK=threading.RLock()
APPLICATION_IMAGE_CACHE: dict[str,bytes]={}

class LookupErrorPublic(Exception): pass

def sku_clean(text):
    part=(text or '').strip().upper()
    if not re.fullmatch(r'[0-9A-Z.-]{3,16}',part):raise LookupErrorPublic('Please enter a valid Laser part number.')
    return part

def authorized_url(url):
    p=urlparse(url)
    return p.scheme=='https' and p.hostname in ALLOWED and p.port is None

def official_get(url,session=requests, content_types=None, timeout=12):
    if not authorized_url(url): raise LookupErrorPublic('Source URL is not on an approved Laser/Tool Connection domain.')
    r=session.get(url,headers=HEADERS,timeout=timeout,allow_redirects=True)
    if not authorized_url(r.url):raise LookupErrorPublic('Official source redirected outside the approved domains.')
    if not r.ok:raise LookupErrorPublic(f'Official source returned HTTP {r.status_code}')
    if len(r.content)>12*1024*1024:raise LookupErrorPublic('Official source exceeded size limit.')
    if content_types and not any(x in r.headers.get('Content-Type','').lower() for x in content_types):
        # some servers don't declare PDF MIME correctly, allow signature instead
        if 'pdf' in content_types and r.content[:4]==b'%PDF': pass
        else: raise LookupErrorPublic('Official site returned an unexpected file type.')
    return r

def normalize(s):return re.sub(r'\s+',' ',str(s or '')).strip()

# Official English Tool Connection product pages verified for pilot demonstrations.
# For other part numbers, a search discovery attempt locates the manufacturer page.
OFFICIAL_UK_PRODUCTS = {
    '9502':'https://lasertools.toolconnection.co.uk/product/9502/Interchangeable-VDE-Star-SlimBit-Screwdriver-6-bits',
    '4554':'https://www.toolconnection.co.uk/products/general-hand-tools/cutting-drilling/thread-repair/taps-dies/4554-metric-tap-die-set-110pc',
    '7845':'https://www.toolconnection.co.uk/products/general-hand-tools/striking-tools/pry-bars/heavy-duty/7845-pry-bar-900mm',
    '8324':'https://www.toolconnection.co.uk/products/cars-vans/steering-suspension/shock-absorbers/kits/8324-suspension-split-hub-knuckle-spreader',
    '9395':'https://www.toolconnection.co.uk/products/cars-vans/transmission/wheel-bearings/gen2-wheel-bearing-kits/9395-front-wheel-bearing-kit-for-mercedes-benz-sprinter-vw-crafter',
    '9372':'https://www.toolconnection.co.uk/products/workshop/equipment/hydraulic-press/9372-air-hydraulic-workshop-press-50-tonne',
    '9197':'https://www.toolconnection.co.uk/products/workshop/inspection-lighting/workshop-lamps/9197-under-bonnet-compact-work-lamp-10w-cob-infrared',
    '4832':'https://www.toolconnection.co.uk/products/cars-vans/brakes/brake-bleeding/brake-bleeders-manual/4832-manual-pressure-brake-bleeder-2l',
    '8899':'https://www.toolconnection.co.uk/products/cars-vans/steering-suspension/general-ball-joints/scissor/8899-ball-joint-separator-for-jlr',
    '9024':'https://www.toolconnection.co.uk/products/workshop/air-tools-accessories/air-tools/impact-wrenches/9024-air-impact-wrench-1-d-with-6-anvil',
    '9364':'https://www.toolconnection.co.uk/products/general-hand-tools/socketry/general-ratchets/mixed-sets/9364-ratchet-set-with-comfort-handle-3pc-50th-anniversary',
    '9365':'https://www.toolconnection.co.uk/products/general-hand-tools/socketry/general-ratchets/mixed-sets/9365-stainless-steel-high-quality-ratchet-set-4pc-50th-anniversary',
}


# Manufacturer RRPs independently checked against the official UK product pages
# on 13 November 2026. These are LAST-KNOWN values, not invented live quotations.
# A newer verified live RRP always takes precedence. Review prices before publishing.
VERIFIED_UK_RRP = {
    '9197': ('£48.78 excluding VAT', OFFICIAL_UK_PRODUCTS['9197']),
    '9372': ('£2,617.62 including VAT', OFFICIAL_UK_PRODUCTS['9372']),
    '9395': ('£630.79 including VAT', OFFICIAL_UK_PRODUCTS['9395']),
    '8324': ('£41.67 excluding VAT', OFFICIAL_UK_PRODUCTS['8324']),
    '4832': ('£114.70 excluding VAT', OFFICIAL_UK_PRODUCTS['4832']),
    '8899': ('£144.16 excluding VAT', OFFICIAL_UK_PRODUCTS['8899']),
    '9024': ('£510.35 excluding VAT', OFFICIAL_UK_PRODUCTS['9024']),
    '9364': ('£101.48 excluding VAT', OFFICIAL_UK_PRODUCTS['9364']),
    '9365': ('£178.00 excluding VAT', OFFICIAL_UK_PRODUCTS['9365']),
}

# Official UK reference text, used only when live extraction yields no English details.
# This is a dated product-specific fallback, not a replacement for live data.
VERIFIED_UK_FACTS = {
    '9364': {
        'features': [
            'Three comfort-handle ratchets with 1/4-inch, 3/8-inch and 1/2-inch square drives.',
            'Chrome Vanadium construction with flat-sided handles designed to reduce pressure points.',
            'Each ratchet has a 72-tooth mechanism for controlled movement.',
            'Supplied in a toolbox-ready EVA foam tray.',
            'Part of the Laser Tools 50th anniversary range, with a special 50-year warranty subject to terms.',
        ],
        'specs': {
            'Number of pieces': '3',
            'Drive': '1/4-inch, 3/8-inch, 1/2-inch',
            'No. of teeth': '72',
            'Material': 'Chrome Vanadium',
            'Length': '145mm, 200mm, 240mm',
            'Storage': 'EVA foam tray',
        },
        'source': OFFICIAL_UK_PRODUCTS['9364'],
        'verified_on': '13 Nov 2026',
    },
    '9365': {
        'features': [
            'Four stainless-steel fine-tooth ratchets in a toolbox-ready EVA foam tray.',
            'Includes 1/4-inch hex bit, 1/4-inch, 3/8-inch and 1/2-inch square-drive ratchets.',
            'The small 1/4-inch and bit ratchets have 60-tooth mechanisms; larger ratchets have 72 teeth.',
            'Stainless-steel construction helps resist rust and corrosion.',
            'Part of the Laser Tools 50th anniversary range, with a special 50-year warranty subject to terms.',
        ],
        'specs': {
            'Number of pieces': '4',
            'Material': 'Stainless steel',
            'Drive': '1/4-inch hex, 1/4-inch, 3/8-inch, 1/2-inch',
            'No. of teeth': '60, 72',
            'Storage': 'EVA foam tray',
        },
        'source': OFFICIAL_UK_PRODUCTS['9365'],
        'verified_on': '13 Nov 2026',
    },
    '4832': {
        'features': [
            '2 litre capacity tank for pressure brake bleeding.',
            'One-way syphoning method.',
            'Operating pressure 10psi; maximum pressure rating 30psi.',
            'Quick connector and pressure release valve, with 0–70psi (0–5 bar) gauge.',
            'For brake master cylinder reservoirs using the supplied 44mm Euro adaptor.',
        ],
        'specs': {
            'Capacity': '2 litres',
            'Operating pressure': '10psi',
            'Maximum pressure': '30psi',
            'Gauge range': '0–70psi / 0–5 bar',
            'Reservoir adaptor': '44mm Euro',
        },
        'source': OFFICIAL_UK_PRODUCTS['4832'],
        'verified_on': '13 Nov 2026',
    },
    '9024': {
        'features': [
            '1-inch drive air impact wrench with an extended 6-inch anvil for recessed wheel nuts.',
            'Maximum torque 2170Nm; nut-busting torque 3526Nm.',
            'Working torque 1763Nm at 5 seconds; loosening torque 3526Nm at 25 seconds.',
            'Noise level 98.5dB; air consumption 7cfm; length 520mm.',
            'Magnesium alloy and composite body, twin-hammer mechanism and side exhaust.',
            'Air inlet 3/8-inch BSPT; working air pressure 90psi.',
        ],
        'specs': {
            'Drive': '1-inch square drive',
            'Anvil': '6-inch extended',
            'Maximum torque': '2170Nm',
            'Nut-busting torque': '3526Nm',
            'Working pressure': '90psi',
            'Air consumption': '7cfm',
            'Noise level': '98.5dB',
            'Length': '520mm',
        },
        'source': OFFICIAL_UK_PRODUCTS['9024'],
        'verified_on': '13 Nov 2026',
    },
    '8899': {
        'features': [
            'Heavy-duty scissor-type ball joint separator for listed Land Rover and Jaguar applications.',
            'Suitable for Land Rover Discovery V (L462), Range Rover IV (L405) and Range Rover Sport II (L494).',
            'Inner opening 31mm; outer opening 52mm; upper jaw 215mm; lower jaw 220mm.',
            'Manufactured from heat-treated 45 carbon steel.',
            'Equivalent to JLR OEM 204-793A; follow the manufacturer instructions and grease guidance.',
        ],
        'specs': {
            'Type': 'Scissor',
            'Material': 'Heat-treated carbon steel',
            'Jaw width': '31mm',
            'Depth': '52mm',
            'Length': '220mm',
            'Equivalent OEM': 'JLR 204-793A',
            'Vehicle manufacturer': 'Land Rover, Range Rover',
        },
        'source': OFFICIAL_UK_PRODUCTS['8899'],
        'verified_on': '13 Nov 2026',
    },
}

# High-confidence French technical phrases which a simple stop-word count misses,
# e.g. "En acier au carbone 45 traité thermiquement" from the 8899 PDF.
FRENCH_STRONG = re.compile(
    r'\b(?:en\s+acier|acier\s+au\s+carbone|trait[ée]s?\s+thermiquement|'
    r'm[âa]choire|[ée]cartement|[ée]crou|[ée]carter|[ée]cart[ée]|'
    r's[ée]parateur\s+de|rotule|[ée]quivalent\s+[àa]|conform[ée]ment|'
    r'toujours\s+lubrifier|les\s+applications|utilis[ée]\s+pour|'
    r'de\s+mani[èe]re|mise\s+en\s+place|ressort|d[ée]montage|'
    r'avec\s+un|pour\s+une|sur\s+les|pour\s+le|l[’\\x27]utilisation|'
    r'les\s+v[ée]hicules|outil\s+de)\b',
    re.I
)
FRENCH_TECH_TERMS = re.compile(r'\b(?:méthode|syphonage|siphonnage|unidirectionnelle|réservoir|système|purge|purger|pressurisation|pression|dépose|repose|moyeu|lorsque|pourra|destiné|vissage|suffisante|particulier|nécessitant|remplissage|permettant|longueur|profondeur\s+interne|diam[èe]tre|[ée]paisseur|largeur|hauteur|poids)\b',re.I)

FOREIGN_MARKERS = re.compile(r"\b(?:les|des|une|pour|avec|sans|afin|lors|sur|roulement|véhicules|comprend|comprennent|utilisation|également|assurer|remarque|utiliser|atelier|montage|pression|permettre|adapté|nécessaire|pièces|dépose|repose|cette|conçu|références|nettoyer|veiller|éviter|outil|lesquels|auxquels|cette|ceci|du|le|la|et)\b", re.I)

# Foreign-language markers are not a replacement for language detection:
# the official PDFs sometimes contain Dutch, French and German content.
DUTCH_TECH=re.compile(
    r'\b(?:slagmoersleutel|buitenmantel|slagmoersleutels|wielmoeren|'
    r'losdraaimoment|luchtdruk|luchtverbruik|geluidsniveau|'
    r'magnesiumlegering|tweevoudige|schroefdraad|uitgerust|'
    r'verlengde|onderhoudswerkzaamheden|luchtgereedschap|'
    r'voertuigreparatie|werklast|gebruiksvriendelijk|'
    r'vierkante|doorsnede|gebogen|schuine|geharde|vervaardigd|'
    r'handgreep|sleutelmaat|vergrendeling|hoek|'
    r'ge[ïi]soleerd|gebogen\s+kop)\b',re.I)
DUTCH_WORDS=re.compile(
    r'\b(?:met|een|het|voor|van|deze|zijn|door|zoals|'
    r'wordt|kunnen|zonder|gebruik|gemonteerd|hierdoor|'
    r'verwijderen|tijdens|aanbrengen|snelheid|'
    r'gewicht|maximumkoppel|aandrijving|onderdeel|'
    r'werkplaats|wagen|luchtinlaat|dubbel|'
    r'bevat|werkdruk|geschikt)\b',re.I)
GERMAN_TECH=re.compile(
    r'\b(?:Drehmoment|Druckluft|Schlagschrauber|Werkzeugstahl|'
    r'geeignet\s+für|Fahrzeuge|Verwendung|Ausführung|'
    r'Kugellager|Montagewerkzeug|Auswechselbar\w*|Wechselbar\w*|'
    r'Schlüsselköpfe|Schluesselkoepfe|Maulschlüssel|'
    r'Schraubenschlüssel|Steckschlüssel|Schlüsselweite\w*|'
    r'Schlüsselgröße\w*|Drehmomentschlüssel|Aufsätze)\b',re.I)
SPANISH_TECH=re.compile(
    r'\b(?:herramienta|vehículos|rodamiento|para\s+la|'
    r'presión\s+de|aplicaciones|fabricado|incluye)\b',re.I)
FOREIGN_FUNCTION_WORDS=re.compile(
    r'\b(?:de|het|een|voor|met|van|deze|zonder|'
    r'pour|avec|une|les|des|dans|sur|'
    r'und|mit|für|der|die|das|zum|'
    r'para|con|los|las|una|del)\b',re.I)



# Additional Dutch vocabulary in actual supplier records (including 4554).
DUTCH_PRODUCTS = re.compile(
    r'\b(?:snijbekken|taphouders?|verstelbare|tappen|snijplaten|'
    r'snijgereedschap|tapsleutel|geleverd|gemonteerde|gemaakt|'
    r'gelegeerd|staal|kunststof|behuizing|opbergen|stevige|'
    r'veilig|verschillende|maten|elk|ieder|dubbele|snijder|'
    r'bewaardoos|meegeleverd|draadreparatie|schroefdraad|'
    r'werkstuk|bestaat|inclusief|bereik|om\s+te)\b', re.I
)
DUTCH_PATTERNS = re.compile(
    r'\b(?:van\s+elk|geleverd\s+in|gemaakt\s+van|'
    r'voor\s+het|om\s+te|met\s+een|in\s+een|'
    r'elk\s+en|en\s+snijbekken|'
    r'vierkante\s+doorsnede|gebogen\s+kop|'
    r'doorsnede\s+van|kop\s+van\s+\d+\s*[°º])\b', re.I
)
ENGLISH_SAFETY_WORDS = re.compile(
    r'\b(?:for|with|includes?|supplied|designed|suitable|'
    r'manufactured|allows?|provides?|features?|professional|'
    r'removal|installation|workshop|capacity|adjustable|'
    r'rechargeable|applications?|vehicles?|steel|tool|'
    r'repairs?|press|bearing|joint|set|wrench|drive)\b', re.I
)

def is_non_english(text):
    """Conservatively reject non-English marketing copy, never translate specs.

    Exact model names, isolated measurements and brief technical labels are kept
    because statistical language identification is unreliable on short strings.
    """
    phrase=normalize(text)
    if not phrase:return False
    if (FRENCH_STRONG.search(phrase) or FRENCH_TECH_TERMS.search(phrase)
        or DUTCH_TECH.search(phrase) or GERMAN_TECH.search(phrase)
        or RAW_GERMAN_TECH.search(phrase)
        or SPANISH_TECH.search(phrase)):
        return True
    if DUTCH_PATTERNS.search(phrase):return True
    dutch_hits=len(DUTCH_PRODUCTS.findall(phrase))+len(DUTCH_WORDS.findall(phrase))
    if len(DUTCH_PRODUCTS.findall(phrase))>=1 and dutch_hits>=2:return True
    if dutch_hits>=3:return True
    french_words=FOREIGN_MARKERS.findall(phrase)
    if len(french_words)>=2:return True
    if len(french_words)>=1 and re.search(r'[àâçéèêëîïôùûüÿœæ]',phrase,re.I):return True
    alphabet=re.findall(r'[A-Za-zÀ-ÿ]+',phrase)
    if len(alphabet)<5:return False
    try:
        likely=detect_langs(phrase)
        if likely and likely[0].lang in ('nl','fr','de','es','it','pt','pl'):
            threshold=.76 if len(alphabet)>=8 else .88
            # Never reject fluent English just because a statistical model
            # misclassified specialist workshop jargon or measurements.
            # Require actual foreign function words or multiple Dutch terms.
            if likely[0].prob>=threshold and (
                (FOREIGN_FUNCTION_WORDS.search(phrase)
                 and not ENGLISH_SAFETY_WORDS.search(phrase))
                or dutch_hits>=2
            ):return True
    except LangDetectException:
        pass
    return False


def is_french(text):
    """Compatibility wrapper: now rejects other languages too."""
    return is_non_english(text)


def english_only_features(features):
    output=[]
    seen=set()
    for feature in features or []:
        phrase=translate_known_numeric_labels(normalize(feature))
        key=phrase.casefold().strip(' .')
        if (not phrase or key in seen or is_non_english(phrase)
            or re.search(r'\b(?:N\.B\.|REMARQUE)\s*:',phrase,re.I)):
            continue
        seen.add(key)
        output.append(phrase)
    return output


def english_only_specs(specs):
    """Preserve English specs; translate only numeric labels with exact units."""
    english={}
    for key,value in (specs or {}).items():
        safe_key,safe_value=normalise_numeric_spec_row(key,value)
        if (safe_key and safe_value
            and not is_non_english(safe_key+" "+safe_value)):
            english[safe_key]=safe_value
    return english


def english_description(text):
    """Do not let translated PDF sentences leak into poster-purpose copy."""
    original=normalize(text)
    if not original:return ''
    parts=re.split(r'(?<=[.!?])\s+(?=[A-Za-zÀ-ÿ])',original)
    good=[]
    for part in parts:
        translated=translate_known_numeric_labels(part)
        if translated and not is_non_english(translated):
            good.append(translated)
    if not good:return ''
    return normalize(' '.join(good))[:900]


def normalise_product_language(product):
    """Last line of defence for the record and every generated artwork format."""
    result=dict(product)
    if is_non_english(result.get('title','')):
        raise LookupErrorPublic('Official English product name unavailable for this part number.')
    # Keep source audit text while filtering customer-facing facts.
    if 'source_raw_features' not in result:
        result['source_raw_features']=[str(v) for v in result.get('features',[])]
    result['features']=english_only_features(result.get('features',[]))
    result['specs']=english_only_specs(result.get('specs',{}))
    result['description']=english_description(result.get('description',''))
    if not result['description']:
        result['description']=(result['features'][0] if result['features']
                               else 'Refer to the official English manufacturer product information.')
    return result


def search_official_uk_product(part,session=requests):
    """Discover the genuine product URL; third-party search snippets are NEVER used for facts/prices."""
    # The UK site's normal search is tried first. Parsing is restricted to official product links.
    q=quote(part)
    choices=[f'https://www.toolconnection.co.uk/search?q={q}',
             f'https://www.bing.com/search?format=rss&q={quote("site:toolconnection.co.uk/products/ " + part)}']
    for url in choices:
        try:
            r=session.get(url,headers=HEADERS,timeout=5,allow_redirects=True)
            if not r.ok or len(r.content)>3_000_000:continue
            soup=BeautifulSoup(r.content,'html.parser')
            for node in soup.find_all(['a','link']):
                href=node.get('href') or ''
                if href.startswith('//'):href='https:'+href
                if 'uddg=' in href:
                    href=unquote(parse_qs(urlparse(href).query).get('uddg',[''])[0])
                resolved=urljoin(r.url,html.unescape(href))
                if (authorized_url(resolved) and 'toolconnection.co.uk' in urlparse(resolved).hostname
                    and re.search(r'/products/.*/'+re.escape(part)+r'(?:-|$)',urlparse(resolved).path,re.I)):
                    return resolved
            # Bing search RSS URLs appear as text in <link> elements in certain parsers.
            for match in re.findall(r'https?://(?:www\.)?toolconnection\.co\.uk/products/[^\s<"\']+',r.text,re.I):
                match=html.unescape(match.split('&amp;')[0])
                if re.search(r'/'+re.escape(part)+r'(?:-|$)',urlparse(match).path,re.I):return match
        except Exception:continue
    return None

def manufacturer_price_from_html(content):
    """Return only manufacturer RRP, preserving official VAT basis.

    Official UK pages typically display RRP£114.70plus VAT or
    RRP£2,617.62inc VAT £2,181.35exc VAT.
    """
    soup=BeautifulSoup(content.decode('utf-8','replace') if isinstance(content,bytes) else content,'html.parser')
    for tag in soup(['script','style','nav','noscript','footer']):tag.decompose()
    text=normalize(soup.get_text(' ',strip=True))
    match=re.search(r'\b(?:RRP|List Price)\s*[:\s]*£\s*([\d,]+(?:\.\d{1,2})?)(.{0,100})',text,re.I)
    if not match:return None
    amount='£'+match.group(1)
    # The official List Price label can show both VAT amounts in one line.
    inclusive = re.match(r"\s*ex\s*VAT\s*£\s*([\d,]+\.\d{2})\s*inc\s*VAT", match.group(2), re.I)
    if inclusive:
        return '£' + inclusive.group(1) + ' including VAT'
    suffix=normalize(match.group(2)).lower()
    if re.match(r'\s*(?:inc(?:luding|l)?\.?|with)\s*vat\b',suffix):
        return amount+' including VAT'
    if re.match(r'\s*(?:plus|exc(?:luding|l)?\.?|ex)\s*vat\b',suffix):
        return amount+' excluding VAT'
    return amount+' (VAT basis not verified)'


def select_bullets(soup):
    candidates=[]
    for ul in soup.find_all(['ul','ol']):
        vals=[normalize(x.get_text(' ',strip=True)) for x in ul.find_all('li',recursive=False)]
        vals=[x for x in vals if len(x)>26 and len(x)<520 and not re.search(r'(cookie|newsletter|terms and conditions|privacy|basket|login|shop by|contact us)',x,re.I)]
        if vals and (not ul.find_parent(['nav','footer','header'])):candidates.append(vals)
    if not candidates:return []
    candidates.sort(key=lambda x:(min(len(x),7),sum(len(v) for v in x)),reverse=True)
    return candidates[0][:8]

def parse_html(content,part,url):
    # JSON-LD Product images and lazy-loaded gallery URLs must be extracted
    # BEFORE removing scripts/navigation for textual feature parsing.
    verified_gallery=gallery_urls_from_html(
        content,url,part,authorized_url)
    soup=BeautifulSoup(content.decode('utf-8','replace') if isinstance(content,bytes) else content,'html.parser')
    for t in soup(['script','style','header','footer','nav','noscript']):t.decompose()
    text=soup.get_text('\n',strip=True)
    lines=[normalize(x) for x in text.splitlines() if normalize(x)]
    big=re.sub(r'\s+',' ',text)
    title_el=soup.find('h1')
    title=normalize(title_el.get_text(' ',strip=True)) if title_el else ''
    if not title or title.lower() in ('search','products','access denied','not found'):
        raise LookupErrorPublic('The official page did not return a recognisable product title.')
    if part not in big and part not in url:
        raise LookupErrorPublic('The product part number could not be verified on the official page.')
    # Strong identification: URL contains the exact part number as a path component or slug prefix.
    path=urlparse(url).path
    if not re.search(r'/(?:'+re.escape(part)+r')(?:\b|[-_/])',path,re.I):
        # search pages are not treated as verified products
        raise LookupErrorPublic('The result was not an exact product page for this part number.')
    rrp=manufacturer_price_from_html(content)
    product_copy = soup.select_one("#pills-EN") or title_el.find_parent("main") or soup
    features=english_only_features(select_bullets(product_copy))
    # Find product description: longest useful paragraph before spec table, not SEO navigation.
    paras=[normalize(x.get_text(' ',strip=True)) for x in product_copy.find_all('p')]
    paras=[x for x in paras if 80<len(x)<1100 and not is_non_english(x) and not re.search(r'(cookies|privacy policy|terms and conditions)',x,re.I)]
    desc=paras[0] if paras else (features[0] if features else '')
    specs={}
    for tr in soup.find_all('tr'):
        cells=tr.find_all(['th','td'])
        if len(cells)>=2:
            k,v=[normalize(x.get_text(' ',strip=True)) for x in cells[:2]]
            if 1<len(k)<65 and 1<len(v)<110: specs[k]=v
    # Site uses paired div text for properties, so check textual labelled values as fallback.
    known=['Brand','Type','Material','Length','Diameter (mm)','Number of pieces','Standards','Voltage','Wattage','Power plug','Run time','Magnetic','Battery capacity','Weight','Packaged Width (mm)','Packaged Height (mm)','Packaged Depth (mm)','Drive','Head Dia','Display']
    for i,line in enumerate(lines[:-1]):
        if line in known and line not in specs and 1<len(lines[i+1])<90:specs[line]=lines[i+1]
    image_urls=[]
    for meta in soup.find_all('meta'):
        if meta.get('property') in ('og:image','twitter:image') or meta.get('name')=='twitter:image':
            src=meta.get('content',''); u=urljoin(url,src)
            if authorized_url(u): image_urls.append(u)
    for image in soup.find_all('img'):
        src=image.get('src') or image.get('data-src') or ''
        u=urljoin(url,src)
        if authorized_url(u) and (part in src or 'XLarge' in src):image_urls.append(u)
    specs=english_only_specs(specs)
    if not features and not specs: raise LookupErrorPublic('The product page contains insufficient technical information.')
    return dict(part=part,title=title,description=desc,features=features,specs=specs,price=rrp,source=url,image_candidates=list(dict.fromkeys(
        verified_gallery+[
            u for u in image_urls
            if re.search(r'(?<![A-Za-z0-9])'+re.escape(part)+
                         r'(?![A-Za-z0-9])',urlparse(u).path,re.I)
        ])),source_type='Official Laser/Tool Connection product page')

def parse_pis_pdf(pdfbytes,part,url,*,include_photo=True):
    d=fitz.open(stream=pdfbytes,filetype='pdf')
    try:
        if d.page_count<1:raise LookupErrorPublic('The official information sheet is empty.')
        page=d[0]
        txt=page.get_text('text',sort=True)
        lines=[normalize(line) for line in txt.splitlines() if normalize(line)]
        # PDF often starts with LASER then part no, then name, possibly preceding boilerplate.
        exact=[i for i,l in enumerate(lines[:40]) if l==part]
        if not exact: raise LookupErrorPublic('The official product information sheet does not match the requested part number.')
        i=exact[0]
        title=''
        for l in lines[i+1:i+8]:
            if l.lower().startswith(('additional information','distributed by','the tool connection')):break
            if len(l)>7: title=l;break
        if not title: raise LookupErrorPublic('Product name could not be extracted from the information sheet.')
        add=next((j for j,l in enumerate(lines) if l.lower().startswith('additional information')),len(lines))
        desc=' '.join(x for x in lines[i+2:add] if len(x)>8)[:1250]
        features=[]; curr=''
        after=lines[add+1:]
        for l in after:
            if re.search(r'(distributed by|tool connection ltd|www\.toolconnection|telephone|©|\bCV47\b)',l,re.I): break
            if l.startswith(('•','-','●')):
                if curr:features.append(normalize(curr))
                curr=l.lstrip('•-● ').strip()
            elif curr and len(l)>8:curr+=' '+l
        if curr:features.append(normalize(curr))
        features=[x for x in features if 10<len(x)<650][:9]
        if not features:
            # bullet glyph may appear as separate blocks; fallback to feature-like lines
            features=[x for x in after[:20] if len(x)>25 and not re.search(r'distributed by|tool connection',x,re.I)][:7]
        specs={}
        patterns=[('Dimensions',r'(?:dimensions\s*:\s*)(\d+\s*[×xX]\s*\d+\s*[×xX]\s*\d+\s*mm)'),
                  ('Power',r'\b(\d+\s*W)\b'),('Length',r'\b(\d+\s*mm)\s*(?:long|length)\b'),
                  ('Brightness',r'\b(\d{2,5}\s*lumens?)\b'),('Battery',r'\b(\d{3,6}\s*mAh)\b'),
                  ('Voltage',r'\b(\d+(?:\.\d+)?\s*V)\b')]
        for k,pat in patterns:
            m=re.search(pat,txt,re.I)
            if m:specs[k]=normalize(m.group(1))
        if not include_photo:
            return dict(part=part,title=title,description=desc,features=features,
                        specs=specs,price=None,source=url,
                        source_type='Official Laser product information sheet',
                        image_candidates=[]),None
        # Keep compressed native photo bytes while choosing one candidate.
        # Previously every PDF image was converted into full-resolution RGB and
        # held in a list: multiple megapixel images could exceed Render's RAM.
        photos=[]
        for j in range(min(d.page_count,2)):
            pg=d[j]
            for entry in pg.get_images(full=True):
                xref=entry[0]
                try:
                    blob=d.extract_image(xref)['image']
                    if len(blob)>9*1024*1024:
                        continue
                    with Image.open(io.BytesIO(blob)) as original:
                        w,h=original.size
                    if min(w,h)>=80 and max(w,h)>=350 and 50000<=w*h<=30_000_000:
                        rects=pg.get_image_rects(xref)
                        metric=(w*h,min((r.y0 for r in rects),default=999))
                        photos.append((metric,blob))
                except (OSError,ValueError,KeyError):
                    continue
        photos.sort(key=lambda t:(-t[0][0],t[0][1]))
        chosen=None
        for _,blob in photos[:3]:
            try:
                with Image.open(io.BytesIO(blob)) as original:
                    if original.format in ('JPEG','MPO'):
                        original.draft('RGB',(2200,2200))
                    original.thumbnail((2100,2100),Image.Resampling.LANCZOS)
                    rendered=ImageOps.exif_transpose(original).convert('RGB')
                    output=io.BytesIO()
                    rendered.save(output,format='PNG')
                    chosen=output.getvalue()
                    rendered.close()
                    break
            except (OSError,ValueError):
                continue
        result=dict(part=part,title=title,description=desc,features=features,specs=specs,price=None,source=url,source_type='Official Laser product information sheet',image_candidates=[])
        return result,chosen
    finally:
        d.close()

BROWSER_PHOTO_MIMES = {"image/jpeg","image/png","image/webp","image/gif"}

def valid_image(blob):
    """Reject blank/broken crops as well as undersized manufacturer photos.

    A previous catalogue thumbnail was almost entirely a thin black horizontal
    ribbon on white, yet its canvas passed our dimensions-only validation.
    We detect that failure without rejecting long, vertical tools such as lamps.
    """
    try:
        with Image.open(io.BytesIO(blob)) as source:
            if Image.MIME.get(source.format) not in BROWSER_PHOTO_MIMES:
                return False
            w,h=source.size
            if not (min(w,h)>=80 and max(w,h)>=300 and
                    50000<=w*h<=30_000_000):
                return False
            # A 30-megapixel original can use >120 MiB merely by decoding
            # into RGB. Inspect at 350px, using JPEG draft *before* decoding.
            # This doesn't alter the genuine source bytes used by posters.
            if source.format in ('JPEG','MPO'):
                source.draft('RGB',(700,700))
            source.thumbnail((350,350),Image.Resampling.LANCZOS)
            im=ImageOps.exif_transpose(source).convert('RGB')
        w,h=im.size
        colors=[im.getpixel((x,y)) for x,y in ((0,0),(w-1,0),(0,h-1),(w-1,h-1))]
        # Photo with a near-white studio background: measure actual content.
        light=sum(1 for rgb in colors if min(rgb)>228 and max(rgb)-min(rgb)<24)
        if light>=3:
            from PIL import ImageChops
            mask=ImageChops.difference(im,Image.new('RGB',(w,h),'white')).convert('L')
            mask=mask.point(lambda v:255 if v>45 else 0)
            box=mask.getbbox()
            if not box:return False
            contentw=(box[2]-box[0])/w
            contenth=(box[3]-box[1])/h
            if contentw>.65 and contenth<.16:return False
            if contentw*contenth<.025:return False
        return True
    except Exception:return False

def preferred_manufacturer_photos(part):
    """Exact part-number studio JPEGs from approved Laser Tools domains."""
    # Start with the highest-resolution official master when available.
    return [
        f'https://www.lasertools.co.uk/items/XLarge/{part}.jpg',
        f'https://lasertools.toolconnection.co.uk/items/XLarge/{part}.jpg',
        f'https://www.lasertools.co.uk/items/large/{part}.jpg',
        f'https://lasertools.toolconnection.co.uk/items/large/{part}.jpg',
    ]

def manufacturer_gallery_urls(part,session=requests):
    """Discover exact-SKU photographs and FULL-SIZE gallery image variants.

    srcset often lists a tiny 200w image first and a 1200w master last.
    Never take only the first URL from srcset. The product identifier must
    occur in the filename and every source domain/redirect must be approved.
    """
    matches=[]
    exact=re.compile(
        re.escape(part)+r'(?:[_-][^/]*)?\.(?:jpe?g|png|webp)$',re.I)
    for page in [f'https://www.lasertools.co.uk/Product/{part}',
                 f'https://lasertools.toolconnection.co.uk/Product/{part}']:
        try:
            response=official_get(page,session,timeout=6)
            # Include exact-SKU JSON-LD Product arrays, image carousels,
            # responsive srcsets and genuine detail/alternate images.
            for discovered in gallery_urls_from_html(
                    response.content,response.url,part,authorized_url):
                matches.append((discovered,1200))
            soup=BeautifulSoup(response.content,'html.parser')
            for node in soup.find_all(['a','img','source']):
                sources=[]
                for key in ('data-original','data-zoom-image','data-full',
                            'data-large','data-src','href','src'):
                    raw=(node.get(key) or '').strip()
                    if raw:
                        sources.append((raw,0))
                for key in ('srcset','data-srcset'):
                    raw=node.get(key) or ''
                    for option in raw.split(','):
                        fields=option.strip().split()
                        if not fields:continue
                        resolution=0
                        if len(fields)>1:
                            try:
                                tag=fields[-1].lower()
                                if tag.endswith('w'):resolution=int(tag[:-1])
                                elif tag.endswith('x'):resolution=int(float(tag[:-1])*1000)
                            except ValueError:pass
                        sources.append((fields[0],resolution))
                for raw,resolution in sources:
                    url=urljoin(response.url,html.unescape(raw))
                    if not authorized_url(url):
                        continue
                    basename=urlparse(url).path.rsplit('/',1)[-1]
                    if exact.fullmatch(basename):
                        matches.append((url,resolution))
            # Check both official manufacturer galleries; the second may
            # contain a different angle rather than just the same packshot.
        except Exception:pass
    # Deterministically check full-resolution srcset options ahead of tiny
    # thumbnails. Still quality-check every official image's actual pixels.
    sorted_matches=sorted(matches,key=lambda pair:-pair[1])
    # The two approved Laser domains often mirror the identical physical
    # gallery path. Preserve different original angles and XLarge/large
    # variants, but don't waste fetches on host-mirrored copies.
    seen_paths=set()
    official=[]
    for url,_ in sorted_matches:
        key=urlparse(url).path.lower()
        if key not in seen_paths:
            seen_paths.add(key)
            official.append(url)
    return official


def pdf_render_photo(pdfbytes):
    """Render composite product photo from PIS PDF to avoid broken stencil/mask xrefs."""
    doc=fitz.open(stream=pdfbytes,filetype='pdf')
    try:
        if doc.page_count<1:return None
        page=doc[0]
        areas=[]
        for block in page.get_text('dict').get('blocks',[]):
            if block.get('type')!=1:continue
            rect=fitz.Rect(block['bbox'])
            if rect.width>=65 and rect.height>=65 and rect.y0<page.rect.height*.77:
                areas.append(rect)
        for item in page.get_images(full=True):
            try:
                for rect in page.get_image_rects(item[0]):
                    if rect.width>=65 and rect.height>=65 and rect.y0<page.rect.height*.77:
                        areas.append(rect)
            except Exception:pass
        areas.sort(key=lambda r:r.width*r.height,reverse=True)
        checked=set()
        for rect in areas[:12]:
            key=(round(rect.x0/10),round(rect.y0/10),round(rect.width/10),round(rect.height/10))
            if key in checked:continue
            checked.add(key)
            clip=fitz.Rect(max(0,rect.x0-12),max(0,rect.y0-12),
                           min(page.rect.width,rect.x1+12),min(page.rect.height,rect.y1+12))
            # Rasterise only as many real source pixels as a full-quality
            # 1200x1500 poster can use; giant PIS crops used to allocate
            # massive temporary pixmaps in the same 512 MiB worker.
            scale=min(2.3, 2050/max(1,clip.width,clip.height))
            data=page.get_pixmap(matrix=fitz.Matrix(scale,scale),clip=clip,alpha=False).tobytes('png')
            if valid_image(data):return data
        return None
    finally:doc.close()


def _serialized_lookup(func):
    from functools import wraps
    @wraps(func)
    def inner(*args,**kwargs):
        with LOOKUP_SERIAL_LOCK:
            return func(*args,**kwargs)
    return inner


@_serialized_lookup
def lookup(part,session=requests,force=False,uk_url=None,collect_gallery=False,*,text_only=False):
    part=sku_clean(part)
    if uk_url:
        uk_url=uk_url.strip()
        if not (authorized_url(uk_url) and urlparse(uk_url).hostname in ('www.toolconnection.co.uk','toolconnection.co.uk')
                and re.search(r'/products/.*/'+re.escape(part)+r'(?:-|$)',urlparse(uk_url).path,re.I)):
            raise LookupErrorPublic('Please paste the official UK Tool Connection product page URL for this exact part number.')
    now=time.time()
    if not force and not uk_url and part in CACHE:
        age_limit=3600 if CACHE[part][2] else 60
        if now-CACHE[part][0]<age_limit:
            cached_product,cached_image=CACHE[part][1],CACHE[part][2]
            # A lightweight competitor/photo preview must not trigger an
            # expensive multi-photo scan; only full campaigns request it.
            if text_only or not collect_gallery or (
                    cached_product.get('gallery_complete') and (
                        not cached_product.get('photo_gallery_count')
                        or load_gallery(part))):
                return cached_product,cached_image
    errors=[]; product=None; image_bytes=None
    # Official UK pages are best for English product wording and genuine GBP RRP.
    uk_candidates=[]
    if uk_url:uk_candidates.append(uk_url)
    indexed_url = OFFICIAL_UK_PRODUCTS.get(part) or catalogue_url_for_part(part)
    if indexed_url:
        uk_candidates.append(indexed_url)
    else:
        discovered=search_official_uk_product(part,session)
        if discovered:uk_candidates.append(discovered)
    for url in dict.fromkeys(uk_candidates):
        try:
            r=official_get(url,session)
            candidate=parse_html(r.content,part,r.url)
            # Prefer English UK descriptions; never display a foreign-language product record.
            if is_french(candidate['title']+' '+candidate['description']):
                errors.append('UK page returned translated copy');continue
            product=candidate
            break
        except Exception as e:errors.append(str(e)[:180])
    # If no UK listing was found, use Laser's official page, filtering non-English text.
    if product is None:
        for url in [f'https://www.lasertools.co.uk/product/{part}',f'https://lasertools.toolconnection.co.uk/product/{part}']:
            try:
                r=official_get(url,session)
                if 'pdf' in r.headers.get('Content-Type','').lower() or r.content.startswith(b'%PDF'):
                    candidate,image_bytes=(parse_pis_pdf(r.content,part,r.url,include_photo=False) if text_only else parse_pis_pdf(r.content,part,r.url))
                else:candidate=parse_html(r.content,part,r.url)
                # Product information sheets may mix English headings with
                # short German specification lines. Normalise those verified
                # numeric labels before checking/choosing the source, rather
                # than rejecting the entire official product record.
                candidate=normalise_product_language(candidate)
                if is_french(candidate['title']+' '+candidate['description']):
                    errors.append('Manufacturer page not in English');continue
                if not candidate.get('features') and not candidate.get('specs'):
                    errors.append('Manufacturer page has no verified English facts');continue
                product=candidate
                break
            except Exception as e:errors.append(str(e)[:180])
    # English product sheets are a safe fallback when the browser receives French text.
    # If the UK page is present, keep it as the authoritative RRP source.
    if product is None or not product.get('features'):
        for url in [f'https://www.lasertools.co.uk/pis/{part}_PIS.pdf',f'https://lasertools.co.uk/pis/{part}_PIS.pdf']:
            try:
                r=official_get(url,session,content_types=['pdf'])
                sheet,photo=(parse_pis_pdf(r.content,part,r.url,include_photo=False) if text_only else parse_pis_pdf(r.content,part,r.url))
                sheet=normalise_product_language(sheet)
                if is_french(sheet['title']+' '+sheet['description']):continue
                if not sheet.get('features') and not sheet.get('specs'):continue
                if not product:product=sheet
                else:
                    product['features']=product['features'] or sheet['features']
                    product['specs']={**sheet.get('specs',{}),**product.get('specs',{})}
                if image_bytes is None:image_bytes=photo
                break
            except Exception as e:errors.append(str(e)[:180])
    if not product and text_only and part in VERIFIED_UK_FACTS:
        reference=VERIFIED_UK_FACTS[part]
        slug=urlparse(reference['source']).path.rsplit('/',1)[-1]
        prefix=part.lower()+'-'
        if slug.lower().startswith(prefix):
            product={'part':part,'title':slug[len(prefix):].replace('-',' ').title(),
                     'source':reference['source'],'description':'','features':[],
                     'specs':{},'price':None,'source_type':'Previously verified manufacturer record'}
    if not product:
        raise LookupErrorPublic('Could not retrieve an English-language official Laser product record. No product text or prices have been fabricated.')
    product=normalise_product_language(product)
    # Restore manufacturer-confirmed UK facts if the available product sheet was
    # non-English or returned incomplete technical text.
    if part in VERIFIED_UK_FACTS:
        reference=VERIFIED_UK_FACTS[part]
        if not product['features']:
            product['features']=reference['features'][:]
            product['features_status']='Official UK facts checked '+reference['verified_on']
        if not product['specs']:
            product['specs']=dict(reference['specs'])
            product['specs_status']='Official UK facts checked '+reference['verified_on']
    # Recheck the record after verified English fallbacks.
    product=normalise_product_language(product)
    # A product sheet often has no commercial data. Check the official UK listing
    # separately, even if the primary English product record came from a PDF.
    if not product.get('price'):
        for candidate_url in dict.fromkeys(uk_candidates):
            try:
                response=official_get(candidate_url,session)
                verified=manufacturer_price_from_html(response.content)
                if verified:
                    product['price']=verified
                    product['price_source']=response.url
                    product['price_status']='Live UK manufacturer RRP'
                    break
            except Exception:
                pass
    # Exact-SKU manufacturer RRPs checked against official UK product pages.
    # These are labelled cached and MUST be reviewed before external publication.
    if not product.get('price') and part in VERIFIED_UK_RRP:
        product['price'], product['price_source']=VERIFIED_UK_RRP[part]
        product['price_status']='Official UK RRP independently checked on 13 Nov 2026; recheck before publication'
    elif product.get('price') and not product.get('price_source'):
        product['price_source']=product.get('source')
        product['price_status']='Live official UK product page'
    if text_only:
        # Exit before any photo download, gallery search, image QA or artwork.
        # Do not insert an image-less entry into the shared artwork cache.
        return apply_official_taxonomy(product),None
    # Genuine manufacturer image selection: always try more than the first
    # three catalogue thumbnails, and consider the original manufacturer PIS
    # PDF if no official JPEG/PNG passes the independent poster preflight.
    # A small image may still be displayed as a catalogue preview but is
    # NEVER silently upscaled or certified for printable marketing artwork.
    from asset_quality import manufacturer_image_rank
    from source_image_selection import (
        collect_official_photo_options,best_manufacturer_photo,
        source_photo_audit,
    )
    pdf_image=image_bytes if image_bytes and valid_image(image_bytes) else None
    image_bytes=None
    gallery=(manufacturer_gallery_urls(part,session)
             if collect_gallery else [])
    studio=[url for url in gallery if not re.search(r'in.?situ',url,re.I)]
    # Product gallery URLs are already proven by exact-SKU markup and
    # allowlisted manufacturer hosts. Some genuine carousel assets use
    # opaque hashed filenames: don't drop these just because the SKU isn't
    # repeated in the file name.
    candidates=(
        preferred_manufacturer_photos(part)[:2]+
        [u for u in product.get('image_candidates',[])
         if authorized_url(u)][:12]+
        studio
    )
    product['photo_source']=None
    def _bounded_photo_rank(blob):
        # A full source QA may decode multiple RGB/RGBA copies. The genuine
        # bytes remain in the option tuple, so free its temporary decoded
        # cutouts *between* candidates, rather than accumulating 18 images
        # worth of Pillow state while selecting the campaign's 3 angles.
        try:
            return manufacturer_image_rank(blob)
        finally:
            _release_campaign_image_caches()
    photo_options,checked_urls=collect_official_photo_options(
        candidates,
        lambda url: official_get(url,session,timeout=4),
        valid_image,_bounded_photo_rank,
        # Avoid two simultaneous 30-megapixel Pillow decodes on 512 MiB
        # Render Free. A broad photo gallery is only required for a campaign.
        max_checks=9 if collect_gallery else 4,workers=1,
        min_distinct_good=3 if collect_gallery else 1,
        distinct_signature=gallery_signature if collect_gallery else None)
    # If none of the discovered official masters is good enough, look at the
    # ACTUAL official PDF image and a genuine source PDF rendering. This
    # matters for older tools (such as 4554) where /items/large serves an
    # outdated thumbnail even though the official product sheet has a
    # usable, more detailed source photograph.
    if not any(x[3].get('passed') for x in photo_options):
        if pdf_image:
            score,report=_bounded_photo_rank(pdf_image)
            photo_options.append((
                score,pdf_image,
                'https://www.lasertools.co.uk/pis/'+part+'_PIS.pdf#pdf-photo-embedded',
                report))
        for pdf_url in (
                f'https://www.lasertools.co.uk/pis/{part}_PIS.pdf',
                f'https://lasertools.toolconnection.co.uk/pis/{part}_PIS.pdf'):
            try:
                pdf_response=official_get(pdf_url,session,content_types=['pdf'],timeout=8)
                # The PDF may contain a higher-quality original embedded image
                # than any web-thumbnail; prefer native pixels where possible.
                _,embedded=parse_pis_pdf(pdf_response.content,part,pdf_response.url)
                sources=[('embedded',embedded)]
                if embedded is None or not valid_image(embedded):
                    sources.append(('rendered',pdf_render_photo(pdf_response.content)))
                for label,data in sources:
                    if data and valid_image(data):
                        score,report=_bounded_photo_rank(data)
                        photo_options.append((
                            score,data,pdf_response.url+'#pdf-photo-'+label,report))
                if any(x[3].get('passed') for x in photo_options):
                    break
            except Exception:
                continue
    selected=best_manufacturer_photo(photo_options)
    if selected:
        image_bytes=selected[1]
        product['photo_source']=selected[2]
        report=source_photo_audit(photo_options,checked_urls,selected)
        # Preserve the established public fields for existing clients.
        report['candidates_checked']=len(photo_options)
        product['photo_quality_selection']=report
    # Only genuinely different, passing official manufacturer pixels become
    # alternate heroes. Keep their bytes on disk, not in the RAM product cache.
    selected_gallery=(distinct_gallery(photo_options,selected,max_images=4)
                      if collect_gallery else [])
    if collect_gallery and selected_gallery:
        product['photo_gallery']=store_gallery(part,selected_gallery)
    elif collect_gallery:
        discard_gallery(part)
        product['photo_gallery']=[]
    else:
        # Do not erase an active campaign's on-disk verified gallery just
        # because someone searched for competitors or opened the preview.
        product['photo_gallery']=[]
    product['photo_gallery_count']=len(product['photo_gallery'])
    product['gallery_complete']=bool(collect_gallery)
    # A separate *real* in-use photo gives the promotional advert a unique look.
    APPLICATION_IMAGE_CACHE.pop(part,None)
    product['application_photo_source']=None
    in_use=[url for url in gallery if re.search(r'in.?situ',url,re.I)]
    if not in_use and collect_gallery:
        in_use=[
            f'https://www.lasertools.co.uk/items/large/{part}_InSitu.jpg',
            f'https://www.lasertools.co.uk/items/large/{part}_Insitu_1.jpg',
            f'https://www.lasertools.co.uk/items/large/{part}_InSitu_A.jpg',
        ]
    for photo_url in in_use[:2]:
        try:
            response=official_get(photo_url,session,timeout=6)
            if valid_image(response.content):
                APPLICATION_IMAGE_CACHE[part]=response.content
                product['application_photo_source']=response.url
                break
        except Exception:pass
    # Some products offer only an application photo. It is still a real,
    # part-specific manufacturer photograph, and preferable to no poster at all.
    if image_bytes is None and part in APPLICATION_IMAGE_CACHE:
        image_bytes=APPLICATION_IMAGE_CACHE[part]
        product['photo_source']=product['application_photo_source']
    product=apply_official_taxonomy(product)
    product['photo_verified']=bool(image_bytes)
    product['source_checked']=datetime.now(timezone.utc).strftime('%d %b %Y, %H:%M UTC')
    product['lookup_status']='Live official UK/English manufacturer source'
    product['warnings']=[]
    if not image_bytes:product['warnings'].append('No verified manufacturer photo available.')
    if selected and selected[3].get('possible_source_crop'):
        product['warnings'].append('A component reaches the manufacturer photo edge. Check the complete kit before publishing.')
    if product.get('price_status','').startswith('Official UK RRP independently checked'):
        product['warnings'].append('RRP was checked on 13 Nov 2026; confirm it is still current before publishing.')
    if not product.get('price'):
        product['warnings'].append('UK RRP not verified. Paste the exact official Tool Connection URL, or have staff confirm the price before publication.')
    if not product['features']:
        product['warnings'].append('English feature bullets were not available. Use the official English description instead of translated text.')
    CACHE[part]=(now,product,image_bytes)
    # Source photo QA creates large RGBA/cutout caches. The caller holds
    # genuine JPEG/PNG bytes; decoded temporary cutouts are not needed
    # between separate requests.
    _release_campaign_image_caches()
    try_release_heap()
    # Manufacturer photos are encoded but can still be multi-megabyte PNGs;
    # retain at most three recent source records on 512 MiB Render workers.
    # Other SKUs are refetched from the official source on demand.
    while len(CACHE)>3:
        oldest=next(iter(CACHE))
        CACHE.pop(oldest,None)
        APPLICATION_IMAGE_CACHE.pop(oldest,None)
        discard_gallery(oldest)
    for older in list(APPLICATION_IMAGE_CACHE):
        if older not in CACHE:
            APPLICATION_IMAGE_CACHE.pop(older,None)
    return product,image_bytes

def with_reviewed_price(product,raw,approved=False,basis='ex'):
    """Accept a staff-reviewed UK RRP (ex- or inc-VAT) with honest provenance."""
    if raw is None or str(raw).strip()=='':return product
    if not approved:
        raise LookupErrorPublic('Tick the staff price review box before using an entered RRP.')
    if basis not in ('ex','inc'):
        raise LookupErrorPublic('Select whether the entered RRP includes or excludes VAT.')
    try:
        amount=Decimal(str(raw).strip()).quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)
    except (InvalidOperation,ValueError):
        raise LookupErrorPublic('Enter a valid UK RRP amount.')
    if not amount.is_finite() or amount<=0 or amount>Decimal('500000'):
        raise LookupErrorPublic('Enter a positive UK RRP (maximum £500,000).')
    result={**product}
    description='including VAT' if basis=='inc' else 'excluding VAT'
    result['price']=f'£{amount:,.2f} {description}'
    result['price_status']='Staff-entered draft RRP — independently approve before publication'
    result['price_source']='Staff entry, not an automatically confirmed manufacturer RRP'
    result['warnings']=[v for v in product.get('warnings',[]) if 'rrp' not in v.lower() and 'price' not in v.lower()]
    result['warnings'].append('Price was entered by staff. Company approval is required before publishing.')
    return result


def selected_distributor(value):
    """Accept only the three user-supplied demo marks."""
    code=str(value or 'none').strip().lower()
    if code not in BRAND_LABELS:
        raise ValueError('Unknown customer branding. Select a listed distributor or None.')
    return None if code=='none' else code


def safe_override(original,updates):
    out={**original}
    for key in ('title','description'):
        if isinstance(updates.get(key),str):out[key]=updates[key].strip()[:1300]
    for key in ('features',):
        if isinstance(updates.get(key),list):out[key]=[str(x).strip()[:350] for x in updates[key] if str(x).strip()][:9]
    if isinstance(updates.get('specs'),dict):out['specs']={str(k)[:55]:str(v)[:110] for k,v in list(updates['specs'].items())[:15]}
    return out

def _studio_private():
    return environ.get("RENDER") == "true" or "STUDIO_OWNER_PASSWORD_SHA256" in environ


@app.before_request
def require_studio_owner():
    """Gate all Studio routes, including direct links to files and APIs."""
    if not _studio_private() or request.endpoint in {"health", "customer_offer_page"}:
        return None
    expected = environ.get("STUDIO_OWNER_PASSWORD_SHA256", "")
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        return "Private Studio access is being configured.", 503
    credentials = request.authorization
    if credentials and credentials.type == "basic" and credentials.username == "ben":
        provided = hashlib.sha256((credentials.password or "").encode("utf-8")).hexdigest()
        if secrets.compare_digest(provided, expected):
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                origin = request.headers.get("Origin")
                if request.headers.get("Sec-Fetch-Site") == "cross-site" or (
                    origin and origin not in {f"https://{request.host}", request.host_url.rstrip("/")}
                ):
                    return "Cross-origin request blocked.", 403
            return None
    return ("Sign in to Laser Product Studio.", 401,
            {"WWW-Authenticate": 'Basic realm="Laser Product Studio", charset="UTF-8"'})


@app.get('/')
def home():
    return render_template_string(V7_HOME_PAGE, launch_snapshot=snapshot_feed())

@app.after_request
def no_cache_for_drafts(response):
    if _studio_private() or request.path=='/' or request.path.startswith('/api/poster/') or request.path.startswith('/api/photo/') or request.path.startswith('/api/distributor-logo/'):
        response.headers['Cache-Control']='no-store, max-age=0'
    return response

@app.get('/api/health')
def health():
    if _studio_private():
        return jsonify(ok=True)
    return jsonify(ok=True,service='Laser Product Studio',design='v19-product-aware-marketing-direction',lookup='official page + PDF fallback')

@app.get('/api/catalogue/taxonomy')
def catalogue_taxonomy():
    """Complete published category tree, NOT a claim to have imported every SKU."""
    response=jsonify(taxonomy_snapshot())
    response.headers['Cache-Control']='public, max-age=3600'
    return response


@app.get('/api/distributor-logo/<brand>')
def distributor_logo(brand):
    try:
        code=selected_distributor(brand)
        if code is None:return jsonify(error='No distributor logo selected'),404
        image=get_brand_image(code)
        if image is None:return jsonify(error='Distributor logo unavailable'),404
        output=io.BytesIO()
        image.save(output,format='PNG')
        output.seek(0)
        return send_file(output,mimetype='image/png',download_name=code+'_logo.png')
    except ValueError:
        return jsonify(error='Unknown distributor'),404


# Per-part short-lived competitor research results. This deliberately does
# not store arbitrary external pages or replace the approved Laser product.
COMPETITOR_REPORT_CACHE={}
COMPETITOR_REPORT_LOCK=threading.Lock()
COMPETITOR_REPORT_BUSY=threading.BoundedSemaphore(value=1)
COMPETITOR_REPORT_TTL=20*60


def _competitor_laser_photo(product, cached_photo, session=requests):
    """Load a small official packshot without invoking the campaign gallery."""
    preview = compact_photo(cached_photo)
    if preview:
        return preview, product.get("photo_source") or product.get("source")
    deadline = time.monotonic() + 5
    for url in (product.get("image_candidates") or [])[:3]:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        if not authorized_url(url):
            continue
        try:
            with session.get(url, headers=HEADERS, stream=True, allow_redirects=False,
                             timeout=min(2, remaining)) as response:
                if response.status_code != 200:
                    continue
                blob = bytearray()
                for chunk in response.iter_content(32768):
                    blob.extend(chunk)
                    if len(blob) > 1_500_000 or time.monotonic() >= deadline:
                        break
                else:
                    with Image.open(io.BytesIO(blob)) as image:
                        if image.width * image.height > 4_000_000:
                            continue
                    preview = compact_photo(blob)
                    if preview:
                        return preview, url
        except (requests.RequestException, OSError, ValueError):
            continue
    return None, None


@app.get('/api/demand-watch')
def workshop_demand_watch():
    report = demand_feed(refresh=request.args.get("refresh") == "1")
    if report is None:
        return jsonify(error="A public source scan is already running. Try again shortly."), 429
    return jsonify(report)


@app.get('/api/launch-watch')
def competitor_launch_watch():
    return jsonify(launch_feed())


LAUNCH_REVIEW_SLOT = threading.BoundedSemaphore(1)


@app.get('/api/launch-watch/laser-candidates')
def launch_watch_laser_candidates():
    row = launch_listing(request.args.get("id", "")[:100])
    if row is None:
        return jsonify(error="This listing is no longer in the feed. Refresh Launch Watch."), 404
    if not LAUNCH_REVIEW_SLOT.acquire(blocking=False):
        return jsonify(error="A catalogue check is already running. Try again shortly."), 429
    try:
        def read_product(part, source):
            try:
                return parse_html(_download_catalogue(source, requests), part, source)
            except (LookupErrorPublic, requests.RequestException, ValueError):
                return None

        return jsonify(find_laser_launch_candidates(row, read_product))
    finally:
        LAUNCH_REVIEW_SLOT.release()


@app.get('/api/competitors/<part>')
def find_competitor_products(part):
    """Source-linked UK alternatives, not a promise of interchangeability."""
    try:
        part=sku_clean(part)
        bypass=request.args.get('refresh')=='1'
        with COMPETITOR_REPORT_LOCK:
            cached=COMPETITOR_REPORT_CACHE.get(part)
            if not bypass and cached and cached['expires']>time.time():
                result=dict(cached['report'])
                result['cached']=True
                reply=jsonify(result)
                reply.headers['Cache-Control']='private, no-store'
                return reply
        if not COMPETITOR_REPORT_BUSY.acquire(blocking=False):
            response=jsonify(code='competitor_search_busy',
                             error='A competitor research request is already running. Please retry shortly.')
            response.status_code=429
            response.headers['Retry-After']='10'
            return response
        # Competitor HTML/PDF discovery and full-resolution poster rendering
        # can each use >100 MiB of transient memory. Don't allow both to run
        # on the same 512 MiB worker at once.
        if not CAMPAIGN_RENDER_SLOT.acquire(blocking=False):
            COMPETITOR_REPORT_BUSY.release()
            response=jsonify(code='competitor_artwork_busy',
                             error='Artwork rendering is in progress. Retry competitor research when it finishes.')
            response.status_code=429
            response.headers['Retry-After']='30'
            return response
        try:
            if not can_start_heavy("research"):
                response=jsonify(error='Memory is temporarily busy. Please retry competitor research shortly.')
                response.status_code=503
                response.headers['Retry-After']='25'
                return response
            # lookup() independently verifies official UK source facts and
            # manufacturer authenticity. No price or feature can be invented
            # from a scraped competitor search result.
            # Keep the official lookup text-only. The report uses a separately
            # bounded packshot fetch instead of the campaign image pipeline.
            product, cached_photo = lookup(
                part, uk_url=request.args.get('uk_url') or None, text_only=True)
            report=research_competitors(product)
            for rival in report.get("results", []):
                if len(rival.get("retailer_offers") or []) >= 2:
                    priced = retailer_price_evidence(rival, rival.get("product_url"))
                    if priced and priced["low"] != priced["high"]:
                        rival["retailer_price_range"] = priced
            # Retain only a bounded, official-source snapshot and compact
            # authentic product preview. The PDF is built from the exact same
            # time-stamped competitor report the user just reviewed.
            source_snapshot={
                "part":product.get("part"),"title":product.get("title"),
                "source":product.get("source"),"price":product.get("price"),
                "price_source":product.get("price_source"),"price_status":product.get("price_status"),"features":list(
                    (product.get("features") or [])[:25]),
                "specs":dict(list((product.get("specs") or {}).items())[:40])
                    if isinstance(product.get("specs"),dict) else {},
            }
            tiny_photo, photo_source = _competitor_laser_photo(product, cached_photo)
            laser_photo_base64 = base64.b64encode(tiny_photo).decode("ascii") if tiny_photo else None
            report["laser"].update(price_source=source_snapshot["price_source"],
                                   photo_source=photo_source)
            # Render Free suspends and restarts its worker, destroying this
            # process-local report cache. Prepare the actual source-linked
            # sales sheet and its small, genuine-photo PDF DURING the verified
            # competitor response; the browser holds its own complete copy.
            # No unverified claims, photos, prices, or user-supplied facts.
            try:
                verified_sheet=prepare_photo_comparison(build_why_choose_laser(source_snapshot,report))
                report['why_laser_pack']={
                    'sheet':verified_sheet,
                    'pdf_base64':None,
                    'photo_base64': laser_photo_base64,
                    'prepared_from':'same-source-checked-competitor-research',
                    'review_required':True,
                }
                try:
                    pdf_bytes=render_why_choose_laser_pdf(verified_sheet,tiny_photo)
                    if pdf_bytes.startswith(b'%PDF-') and len(pdf_bytes)<900_000:
                        report['why_laser_pack']['pdf_base64']=base64.b64encode(
                            pdf_bytes).decode('ascii')
                    else:
                        app.logger.warning(
                            'Why Choose Laser PDF unavailable or too large for browser evidence pack: %s bytes',
                            len(pdf_bytes))
                except Exception:
                    app.logger.exception('Why Choose Laser inline PDF preparation failed')
            except Exception:
                # Competitor search is independently useful. A missing
                # manufacturer field must not cancel it or invent a sheet.
                app.logger.exception('Why Choose Laser evidence preparation failed')
                report['why_laser_pack']={
                    'sheet':None, 'pdf_base64':None,
                    'error':'Sales evidence not prepared; refresh competitor research.',
                    'photo_base64': laser_photo_base64,
                }
            with COMPETITOR_REPORT_LOCK:
                now=time.time()
                COMPETITOR_REPORT_CACHE[part]={
                    'expires':now+(COMPETITOR_REPORT_TTL if (report.get('results') or []) else 60),
                    'report':report,
                    'official_product':source_snapshot,
                    'official_photo_preview':tiny_photo}
                while len(COMPETITOR_REPORT_CACHE)>24:
                    COMPETITOR_REPORT_CACHE.pop(next(iter(COMPETITOR_REPORT_CACHE)))
            reply=jsonify(report)
            reply.headers['Cache-Control']='private, no-store'
            return reply
        finally:
            COMPETITOR_REPORT_BUSY.release()
            CAMPAIGN_RENDER_SLOT.release()
            try_release_heap()
    except LookupErrorPublic as error:
        return jsonify(error=str(error)),404
    except ValueError as error:
        return jsonify(error=str(error)),422
    except requests.RequestException:
        app.logger.exception('Competitor lookup source retrieval failed')
        return jsonify(error='Manufacturer or competitor search service temporarily unavailable.'),503
    except Exception:
        app.logger.exception('Competitor lookup error')
        return jsonify(error='Could not complete verified competitor research. Please retry.'),503


def _cached_why_laser_evidence(part):
    """Use the actual official lookup and competitor results from one search."""
    clean=sku_clean(part)
    with COMPETITOR_REPORT_LOCK:
        entry=COMPETITOR_REPORT_CACHE.get(clean)
        if not entry or entry.get('expires',0)<=time.time():
            return None,None
        official=entry.get('official_product')
        report=entry.get('report')
        small_photo=entry.get('official_photo_preview')
    if not official or not report:
        return None,None
    prepared = (report.get("why_laser_pack") or {}).get("sheet")
    if prepared:
        return prepared, small_photo
    return prepare_photo_comparison(build_why_choose_laser(official, report)), small_photo


@app.get('/api/competitors/<part>/why-laser')
def why_choose_laser_preview(part):
    """Reviewable evidence dossier, not an unconditional superiority claim."""
    try:
        sheet,_=_cached_why_laser_evidence(part)
        if sheet is None:
            return jsonify(error='Run Find Competitors first to prepare a verified sales sheet.'),404
        result=jsonify(sheet)
        result.headers['Cache-Control']='private, no-store'
        return result
    except (ValueError,LookupErrorPublic) as exc:
        return jsonify(error=str(exc)),422
    except Exception:
        app.logger.exception('Laser evidence sheet preview failed')
        return jsonify(error='Could not prepare a source-verified sales sheet.'),503


@app.get('/api/competitors/<part>/why-laser.pdf')
def why_choose_laser_download(part):
    """Download a branded review-labelled A4 PDF using cached source evidence."""
    try:
        sheet,photo=_cached_why_laser_evidence(part)
        if sheet is None:
            return jsonify(error='Run Find Competitors before downloading the sheet.'),404
        document=render_why_choose_laser_pdf(sheet,photo)
        result=send_file(
            io.BytesIO(document),mimetype='application/pdf',as_attachment=True,
            download_name='LASER_'+sheet['part']+'_Why_Choose_Laser.pdf')
        result.headers['Cache-Control']='private, no-store'
        return result
    except (ValueError,LookupErrorPublic) as exc:
        return jsonify(error=str(exc)),422
    except Exception:
        app.logger.exception('Laser comparison sheet PDF generation failed')
        return jsonify(error='Unable to export a source-verified PDF sheet.'),503


@app.get('/api/competitors/<part>/export.csv')
def download_competitor_report(part):
    """Export exactly the previously sourced results; never regenerate claims."""
    try:
        part=sku_clean(part)
        with COMPETITOR_REPORT_LOCK:
            entry=COMPETITOR_REPORT_CACHE.get(part)
            if not entry or entry['expires']<=time.time():
                return jsonify(error='Search competitors before downloading a comparison.'),404
            result=entry['report']
        output=report_csv(result)
        response=send_file(io.BytesIO(output),
            mimetype='text/csv; charset=utf-8',as_attachment=True,
            download_name='LASER_'+part+'_Competitor_Comparison.csv')
        response.headers['Cache-Control']='private, no-store'
        return response
    except LookupErrorPublic as error:
        return jsonify(error=str(error)),400


@app.get('/api/lookup/<part>')
def product_lookup(part):
    try:
        product,image=lookup(part,uk_url=request.args.get('uk_url') or None)
        # Raw foreign supplier phrases are retained only for internal audit;
        # never expose them to the website or downloadable campaign record.
        public_record={**{key:value for key,value in product.items()
                          if key!="source_raw_features"},
                       'technical_layout':technical_layout_mode(product),
                       'marketing_direction':strategy_for(product)}
        preview_url=url_for('photo',part=product['part'],
                            uk_url=request.args.get('uk_url') or None) if image else None
        return jsonify(product=public_record,photo_url=preview_url)
    except LookupErrorPublic as e:return jsonify(error=str(e)),404
    except requests.RequestException:return jsonify(error='Official Laser website could not be reached. Please retry.'),502
    except Exception:
        app.logger.exception('Unexpected lookup error')
        return jsonify(error='Product lookup failed unexpectedly.'),500

@app.post('/api/ai/concepts/<part>')
def ai_recommendations(part):
    """Genuine model generation only; never label deterministic fallback as AI."""
    try:
        product,image=lookup(part)
        if not image:
            return jsonify(error='A verified product photograph is required for AI poster recommendations.'),422
        ai_body=request.get_json(silent=True) or {}
        distributor=selected_distributor(ai_body.get('distributor_brand','none'))
        product=with_reviewed_price(product,ai_body.get('staff_rrp_ex'),ai_body.get('staff_rrp_reviewed') is True,ai_body.get('staff_rrp_basis','ex'))
        product['marketing_direction']=strategy_for(product)
        concepts=propose_ai_concepts(product)
        official_scene=(APPLICATION_IMAGE_CACHE.get(part)
                       if product.get('application_photo_source') and
                       product.get('application_photo_source')!=product.get('photo_source')
                       else None)
        image_variation=int.from_bytes(hashlib.sha256(str(part).encode("utf-8")).digest()[:2],"big")
        for i,concept in enumerate(concepts):
            # Enforce three different *verified* marketing purposes even when
            # Gemini repeats the same feature or a mocked model omits focus.
            concept=focus_concept(product,concept,i)
            concepts[i]=concept
            art=normalise_art_direction(concept.get('art_direction'),
                                        concept.get('family'),concept.get('variant',i))
            concept['art_direction']=art
            concept['variant']=art['layout_variant']
            # Pick a genuine scene automatically by what this specific tool
            # does: battery charger -> battery with cables, brakes -> actual
            # brake service, diagnostics -> scanner, etc. Prefer verified
            # manufacturer in-situ imagery for the trade campaign.
            scene,reference=find_scene(
                product,variation=i+image_variation,official_photo=official_scene,
                prefer_official=(i==2),family=concept.get('family'))
            quality={}
            treatment=scene_treatment(reference,art)
            options={'background':'context','_scene_bytes':scene,'show_subline':True,
                     '_scene_style':treatment,'_quality_report':quality,
                     **editor_preferences(art)}
            poster=render_ai_promo(concept,image,product,distributor,editor=options)
            concept['preview']='data:image/png;base64,'+base64.b64encode(poster).decode('ascii')
            if quality:
                concept['quality']=quality
                if quality.get('auto_corrected'):
                    corrected=int(quality.get('layout_variant',concept['variant']))
                    concept['variant']=corrected
                    art['layout_variant']=corrected
                    # The editor opens exactly the auto-repaired artwork.
                    art.update(quality.get('effective_editor') or {})
            # Keep the image source visible to staff for licence and accuracy
            # review, but never embed large binary data in a JSON concept.
            concept['scene']={k:reference.get(k) for k in (
                'category','description','source','page_url','license_url',
                'scene_type','family','crop')}
            concept['editor']={'background':'context','show_subline':True,
                               'palette':art['layout_variant'],
                               **editor_preferences(art)}
            concept['marketing_copy']=compose_promotional_copy(product,concept)
        return jsonify(concepts=concepts,source=product.get('source'),review_required=True)
    except RuntimeError as e:return jsonify(error=str(e)),503
    except ValueError as e:return jsonify(error=str(e)),400
    except LookupErrorPublic as e:return jsonify(error=str(e)),404
    except Exception:
        app.logger.exception('AI concept generation failed')
        return jsonify(error='Unable to generate AI poster ideas. Please retry.'),500



# One text-only lookup/brief at a time. Never use the artwork renderer here.
SALES_BRIEF_SLOT=threading.BoundedSemaphore(1)

def _sales_product_record(part,official_url=None):
    """Use the catalogue-wide campaign lookup, with its image stage disabled."""
    product,_=lookup(part,uk_url=official_url,text_only=True)
    return product

@app.post('/api/sales-assistant/<part>')
def sales_assistant_brief(part):
    from sales_assistant import build_sales_brief,AUDIENCES as SALES_AUDIENCES
    body=request.get_json(silent=True)
    if not isinstance(body,dict) or set(body)-{'audience','official_url'}:
        return jsonify(error='Invalid sales briefing request.'),400
    audience=body.get('audience','workshop')
    if not isinstance(audience,str) or audience not in SALES_AUDIENCES:
        return jsonify(error='Choose a valid customer type.'),400
    if not SALES_BRIEF_SLOT.acquire(blocking=False):
        return jsonify(error='Another sales briefing is being prepared. Please retry.'),429
    try:
        part=sku_clean(part)
        official_url=body.get('official_url')
        if official_url is not None and (not isinstance(official_url,str) or len(official_url)>2048):
            return jsonify(error='Enter a valid official product URL.'),400
        product=_sales_product_record(part,official_url) if official_url else _sales_product_record(part)
        response=jsonify(build_sales_brief(product,audience))
        response.headers['Cache-Control']='private, no-store'
        return response
    except (LookupErrorPublic,ValueError) as exc:
        return jsonify(error=str(exc)),400
    except requests.RequestException:
        return jsonify(error='Official product source unavailable. Please retry.'),502
    except Exception:
        app.logger.exception('Sales briefing failed')
        return jsonify(error='Could not prepare the sales briefing.'),500
    finally:
        SALES_BRIEF_SLOT.release()

@app.post('/api/copy/rewrite/<part>')
def rewrite_marketing_copy(part):
    """One reviewed copy suggestion. Never accepts user/model factual claims."""
    try:
        body=request.get_json(silent=True)
        if not isinstance(body,dict):
            return jsonify(error='Invalid rewrite request.'),400
        mode=body.get('mode')
        channel=body.get('channel')
        angle=body.get('angle')
        current_text=body.get('current_text')
        # Validate before manufacturer lookup or any optional Gemini call.
        if mode not in SUPPORTED_MODES:
            return jsonify(error='Choose a valid writing goal.'),400
        if channel not in ('social_caption','linkedin_post','email_body','website_listing','short_message'):
            return jsonify(error='Select social, LinkedIn, email, web or short-promo copy.'),400
        if type(angle) is not int or angle not in (0,1,2):
            return jsonify(error='Choose a valid campaign direction.'),400
        if not isinstance(current_text,str) or not current_text.strip() or len(current_text)>5000:
            return jsonify(error='Select a draft of no more than 5,000 characters.'),400
        audience=body.get('audience','trade')
        if audience not in AUDIENCES:
            return jsonify(error='Choose a valid target audience.'),400
        product,_=lookup(part,uk_url=body.get('official_url') or None)
        product=with_reviewed_price(
            product,body.get('staff_rrp_ex'),
            body.get('staff_rrp_reviewed') is True,
            body.get('staff_rrp_basis','ex'))
        rewritten=rewrite_copy(
            product,mode=mode,channel=channel,current_text=current_text,
            angle=angle,audience=audience)
        response=jsonify(rewritten)
        response.headers['Cache-Control']='no-store, private'
        return response
    except LookupErrorPublic as exc:return jsonify(error=str(exc)),400
    except ValueError as exc:return jsonify(error=str(exc)),400
    except requests.RequestException:
        return jsonify(error='Official manufacturer source could not be reached. Please retry.'),502
    except Exception:
        app.logger.exception('Marketing copy rewrite failed')
        return jsonify(error='Unable to rewrite this copy. Please retry.'),500


@app.post('/api/ai/headlines/<part>')
def ai_headline_options(part):
    """Generate three copy-only factual headline options for one selected promo."""
    try:
        body=request.get_json(silent=True) or {}
        if not isinstance(body,dict):
            return jsonify(error='Invalid request.'),400
        idx=body.get('index')
        tone=body.get('tone','trade')
        if type(idx) is not int or idx not in (0,1,2) or tone not in ('trade','technical','premium','sales'):
            return jsonify(error='Choose a valid design and writing tone.'),400
        product,image=lookup(part)
        if not image:return jsonify(error='Official product image unavailable.'),422
        product['marketing_direction']=strategy_for(product)
        options=suggest_ai_headlines(product,AI_PROMO_FAMILIES[idx],tone=tone)
        return jsonify(headlines=options,review_required=True)
    except RuntimeError as exc:return jsonify(error=str(exc)),503
    except LookupErrorPublic as exc:return jsonify(error=str(exc)),404
    except ValueError as exc:return jsonify(error=str(exc)),400
    except Exception:
        app.logger.exception('Headline suggestions failed')
        return jsonify(error='Could not generate headline suggestions.'),500


@app.post('/api/ai/edit/<part>')
def edit_ai_promo(part):
    """Edit one generated AI poster without changing original manufacturer facts.

    The browser sends only selected concept text and presentation controls.
    Product photo, part number, title, features and RRP are re-validated from
    official source on EVERY render; clients cannot provide arbitrary images
    or change the displayed price through this editor.
    """
    try:
        body=request.get_json(silent=True)
        if not isinstance(body,dict):
            return jsonify(error='Invalid editor request.'),400
        idx=body.get('index')
        if type(idx) is not int or idx not in (0,1,2):
            return jsonify(error='Choose one of the three promotional posters.'),400
        family=AI_PROMO_FAMILIES[idx]
        supplied=body.get('concept')
        edits=body.get('edits',{})
        if not isinstance(supplied,dict) or not isinstance(edits,dict):
            return jsonify(error='Invalid poster editor data.'),400
        product,image=lookup(part)
        if not image:
            return jsonify(error='Official product photography is required.'),422
        if str(supplied.get('part',''))!=str(product.get('part','')) or supplied.get('family')!=family:
            return jsonify(error='Poster does not match this product or design.'),400
        product=with_reviewed_price(product,body.get('staff_rrp_ex'),
                                   body.get('staff_rrp_reviewed') is True,
                                   body.get('staff_rrp_basis','ex'))
        brand=selected_distributor(body.get('distributor_brand','none'))

        # Price, product title, product image and factual feature bullets are
        # never supplied by or mutable from this editor.
        known_features=[str(x).strip()[:175] for x in product.get('features',[]) if str(x).strip()]
        selected=[x for x in supplied.get('features',[]) if
                  isinstance(x,str) and x in known_features] if isinstance(supplied.get('features'),list) else []
        selected=list(dict.fromkeys(selected))[:3]
        if not selected:
            selected=known_features[:2]
        def phrase(value,limit):
            return ' '.join(str(value or '').split())[:limit]
        if body.get('regenerate') is True:
            generated=propose_ai_concepts(product,only_family=family,
                                          tone=edits.get('tone','trade'))[0]
            headline=phrase(generated.get('headline'),48)
            subline=phrase(generated.get('subline'),82)
            name=phrase(generated.get('name'),30)
            angle=phrase(generated.get('angle'),120)
            selected=[x for x in generated.get('features',[]) if x in known_features][:3] or selected
        else:
            headline=phrase(edits.get('headline'),48)
            if not headline:
                return jsonify(error='Enter a headline before applying your changes.'),400
            subline=phrase(edits.get('subline',supplied.get('subline')),82)
            name=phrase(supplied.get('name'),30)
            angle=phrase(supplied.get('angle'),120)
        raw_palette=edits.get('palette',supplied.get('variant',0))
        if type(raw_palette) is not int or not 0<=raw_palette<=2:
            return jsonify(error='Select a valid colour palette.'),400
        background=edits.get('background','clean')
        position=edits.get('price_position','standard')
        if background not in ('clean','grid','rings','context','workshop','bench','engine') or position not in ('standard','opposite'):
            return jsonify(error='Unsupported background or price position.'),400
        display_mode=edits.get('display_mode','shadow')
        price_style=edits.get('price_style',('bubble','plaque','banner')[idx])
        headline_size=edits.get('headline_size','normal')
        tone=edits.get('tone','trade')
        if display_mode not in ('panel','cutout','shadow','glow') or price_style not in ('bubble','plaque','banner','tag','sticker','corner','panel'):
            return jsonify(error='Unsupported product or price appearance.'),400
        if headline_size not in ('small','normal','large') or tone not in ('trade','technical','premium','sales'):
            return jsonify(error='Unsupported headline style or tone.'),400
        transforms={}
        for key,low,high,default in [
                ('product_scale',70,160,100),('product_x',-100,100,0),
                ('product_y',-100,100,0),('shape_intensity',0,3,2),
                ('background_intensity',0,100,50)]:
            value=edits.get(key,default)
            if type(value) is not int or not low<=value<=high:
                return jsonify(error='Invalid position, zoom or background intensity.'),400
            transforms[key]=value
        if type(edits.get('show_subline',False)) is not bool:
            return jsonify(error='Invalid subheading setting.'),400
        scene_bytes=None
        scene_data=edits.get('scene_data','')
        if scene_data:
            if not isinstance(scene_data,str) or len(scene_data)>2_900_000:
                return jsonify(error='Workshop image is too large (maximum 2 MB).'),400
            match=re.fullmatch(r'data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)',scene_data)
            if not match:
                return jsonify(error='Upload a valid PNG, JPEG or WebP workshop photo.'),400
            try:
                scene_bytes=base64.b64decode(match.group(2),validate=True)
                if len(scene_bytes)>2_000_000:
                    return jsonify(error='Workshop image is too large (maximum 2 MB).'),400
                sample=Image.open(io.BytesIO(scene_bytes))
                if sample.format not in ('JPEG','PNG','WEBP') or sample.width*sample.height>12_000_000:
                    return jsonify(error='The workshop image must be under 12 megapixels.'),400
                sample.verify()
            except (ValueError,OSError,base64.binascii.Error):
                return jsonify(error='Workshop photo could not be read.'),400
        accent=edits.get('accent','')
        bg_colour=edits.get('background_colour','')
        if not isinstance(accent,str) or not isinstance(bg_colour,str):
            return jsonify(error='Invalid colour settings.'),400
        for value in (accent,bg_colour):
            if value and not re.fullmatch(r'#[0-9a-fA-F]{6}',value):
                return jsonify(error='Choose valid colours.'),400
        options={'background':background,'price_position':position,
                 'accent':accent,'background_colour':bg_colour,
                 'display_mode':display_mode,'price_style':price_style,
                 'headline_size':headline_size,'show_subline':edits.get('show_subline',False),
                 'tone':tone,**transforms}
        scene_reference=None
        if scene_bytes is None and background in ('context','workshop','bench','engine'):
            official=(APPLICATION_IMAGE_CACHE.get(part) if
                product.get('application_photo_source') and
                product.get('application_photo_source')!=product.get('photo_source')
                else None)
            selection={"workshop":"workshop","bench":"hand_tools",
                       "engine":"engine"}.get(background)
            seed=int.from_bytes(hashlib.sha256(str(part).encode("utf-8")).digest()[:2],"big")
            scene_bytes,scene_reference=find_scene(
                product,variation=idx+seed,official_photo=official,
                prefer_official=(idx==2 and background=="context" and bool(official)),
                category_override=selection,family=family)
        if scene_reference is None:
            scene_reference=stock_scene_reference(
                classify_product(product),idx,family=family)
        source_art=normalise_art_direction(supplied.get('art_direction'),
                                           family,raw_palette)
        source_art['layout_variant']=raw_palette
        render_options={**options,'_scene_bytes':scene_bytes,
                        '_scene_style':scene_treatment(scene_reference,source_art)}
        focus_info=focus_concept(product,{'family':family},idx)
        concept={'id':idx,'part':str(product.get('part','')),
                 'title':str(product.get('title',''))[:125], 'family':family,
                 'name':name or ('Promotional Option '+str(idx+1)),
                 'headline':headline or str(product.get('title','Laser Tools'))[:48],
                 'subline':subline,'angle':angle,'features':selected,
                 'focus':focus_info['focus'],'focus_label':focus_info['focus_label'],
                 'selling_point':focus_info['selling_point'],
                 'variant':raw_palette,'art_direction':source_art,
                 'editor':{**options,'palette':raw_palette}}
        quality={}
        render_options['_quality_report']=quality
        rendered=render_ai_promo(concept,image,product,brand,editor=render_options)
        concept['preview']='data:image/png;base64,'+base64.b64encode(rendered).decode('ascii')
        if quality:
            concept['quality']=quality
            if quality.get('auto_corrected'):
                corrected=int(quality.get('layout_variant',raw_palette))
                concept['variant']=corrected
                concept['editor']['palette']=corrected
                concept['editor'].update(quality.get('effective_editor') or {})
                concept['art_direction']['layout_variant']=corrected
        if scene_reference:
            concept['scene']={k:scene_reference.get(k) for k in (
                'category','description','source','page_url','license_url',
                'scene_type','family','crop')}
        elif scene_bytes:
            concept['scene']={'category':classify_product(product),
                              'description':'Approved uploaded context photo',
                              'source':'Staff-provided photo (confirm usage rights)',
                              'page_url':'','license_url':None}
        concept['copy_direction']=normalise_copy_direction(
            supplied.get('copy_direction'))
        concept['marketing_copy']=compose_promotional_copy(product,concept)
        return jsonify(concept=concept,review_required=True)
    except RuntimeError as exc:
        return jsonify(error=str(exc)),503
    except LookupErrorPublic as exc:
        return jsonify(error=str(exc)),404
    except ValueError as exc:
        return jsonify(error=str(exc)),400
    except Exception:
        app.logger.exception('AI poster edit failed')
        return jsonify(error='Unable to update the poster. Please retry.'),500



# Temporary single-worker pack storage. Random tokens prevent unrelated visitors
# from downloading other distributor drafts; expiry bounds memory on free Render.
CAMPAIGN_PACKS = {}
CAMPAIGN_PACK_LOCK = threading.Lock()
CAMPAIGN_PACK_TTL = 24 * 60 * 60
CAMPAIGN_PACK_ROOT = Path(tempfile.gettempdir()) / "laser-studio-v81-packs"
CAMPAIGN_PACK_DISK_LIMIT = 1024 * 1024 * 1024

def _prune_campaign_disk(protected=None):
    # Expire idle drafts and enforce a disk budget, not a four-draft RAM cap.
    if not CAMPAIGN_PACK_ROOT.is_dir():
        return
    now=time.time()
    entries=[]
    for folder in CAMPAIGN_PACK_ROOT.iterdir():
        if not folder.is_dir() or not re.fullmatch(r'[A-Za-z0-9_-]{24,64}',folder.name):
            continue
        try:
            stamp=folder.stat().st_mtime
            size=sum(p.stat().st_size for p in folder.rglob('*') if p.is_file())
        except OSError:
            continue
        if folder.name!=protected and now-stamp>CAMPAIGN_PACK_TTL:
            CAMPAIGN_PACKS.pop(folder.name,None)
            shutil.rmtree(folder,ignore_errors=True)
        else:
            entries.append((stamp,size,folder))
    total=sum(size for _,size,_ in entries)
    for _,size,folder in sorted(entries):
        if total<=CAMPAIGN_PACK_DISK_LIMIT:
            break
        if folder.name==protected:
            continue
        CAMPAIGN_PACKS.pop(folder.name,None)
        shutil.rmtree(folder,ignore_errors=True)
        total-=size

def _campaign_pack_locked(token):
    # Caller holds CAMPAIGN_PACK_LOCK. Reopen even after worker restart.
    entry=CAMPAIGN_PACKS.get(token)
    now=time.time()
    if entry and entry['expires']<now:
        _evict_pack(CAMPAIGN_PACKS.pop(token))
        entry=None
    if entry is None:
        folder=CAMPAIGN_PACK_ROOT/token
        try:
            if now-folder.stat().st_mtime>CAMPAIGN_PACK_TTL:
                shutil.rmtree(folder,ignore_errors=True)
                return None
        except OSError:
            return None
        bundle=reopen_campaign(CAMPAIGN_PACK_ROOT,token)
        if bundle is None:
            return None
        entry={'bundle':bundle,'expires':now+CAMPAIGN_PACK_TTL}
        CAMPAIGN_PACKS[token]=entry
    entry['expires']=now+CAMPAIGN_PACK_TTL
    bundle=entry['bundle']
    if isinstance(bundle,StoredCampaign):
        import os
        try:
            os.utime(bundle.folder,None)
        except OSError:
            CAMPAIGN_PACKS.pop(token,None)
            return None
    return bundle
# One expensive Pillow render at a time across mobile, desktop and poster
# revision; the existing mobile-only active-job check missed desktop POSTs.
CAMPAIGN_RENDER_SLOT=threading.BoundedSemaphore(1)


def _release_campaign_image_caches():
    """Free old decoded RGBA cutouts after a completed/failed campaign."""
    from campaign_art_quality import inspected_product
    from ai_photo_effects import _cutout_png
    inspected_product.cache_clear()
    _cutout_png.cache_clear()
    try_release_heap()


def _can_start_campaign():
    """Shed refetchable photo data on pressure, then recheck the same RAM floor."""
    if can_start_heavy("campaign"):
        return True
    # The render slot is held by the caller. Never block a product lookup
    # while holding it, or evict photos while lookup is updating the cache.
    if not LOOKUP_SERIAL_LOCK.acquire(blocking=False):
        return False
    try:
        from ai_creative_engine import _photocut
        from promo_scene_library import _fetch_licensed_photo
        _photocut.cache_clear()
        _fetch_licensed_photo.cache_clear()
        CACHE.clear()
        APPLICATION_IMAGE_CACHE.clear()
        fitz.TOOLS.store_shrink(100)
        _release_campaign_image_caches()
        return can_start_heavy("campaign")
    finally:
        LOOKUP_SERIAL_LOCK.release()


def _evict_pack(entry):
    bundle=entry.get("bundle")
    if isinstance(bundle,StoredCampaign):
        bundle.delete()



def _get_campaign_pack(token):
    if not re.fullmatch(r'[A-Za-z0-9_-]{24,64}', token):
        return None
    with CAMPAIGN_PACK_LOCK:
        return _campaign_pack_locked(token)


def _assemble_campaign_bundle(part, body, progress=None):
    """Source-safe generator for both synchronous and progressive campaigns."""
    # The website now uses a fixed price layout. Accept the old documented
    # mode for API compatibility, but reject unknown modes before any lookup.
    if body.get('promo_template') not in (None, 'workshop_showcase', 'ai_original'):
        raise ValueError('Unsupported campaign template.')
    promo_template='workshop_showcase'
    if progress:
        progress("verifying_product")
    product, image = lookup(part, uk_url=body.get('official_url') or None,
                            collect_gallery=True)
    if not image:
        raise ValueError('A genuine official product photograph is required.')
    product = with_reviewed_price(
        product, body.get('staff_rrp_ex'), body.get('staff_rrp_reviewed') is True,
        body.get('staff_rrp_basis', 'ex'))
    distributor = selected_distributor(body.get('distributor_brand', 'none'))
    official_context = (
        APPLICATION_IMAGE_CACHE.get(part)
        if product.get('application_photo_source')
        and product.get('application_photo_source') != product.get('photo_source')
        else None)
    if progress is not None:
        return build_campaign(product, image, distributor,
                              application_photo=official_context,
                              gallery_images=load_gallery(part), progress=progress,
                              promo_template=promo_template,
                              spill_archive=True)
    return build_campaign(product, image, distributor,
                          application_photo=official_context,
                          gallery_images=load_gallery(part),
                          promo_template=promo_template,
                          spill_archive=True)


def _save_campaign_bundle(bundle):
    # No heavy PNG, ZIP or editor photo arrays are retained across requests.
    # A private temporary directory is deleted on token eviction/expiry.
    token=secrets.token_urlsafe(24)
    stored=store_campaign(bundle,root=CAMPAIGN_PACK_ROOT,token=token)
    with CAMPAIGN_PACK_LOCK:
        now=time.time()
        for key in list(CAMPAIGN_PACKS):
            if CAMPAIGN_PACKS[key]['expires'] < now:
                _evict_pack(CAMPAIGN_PACKS.pop(key))
        CAMPAIGN_PACKS[token]={'expires':now+CAMPAIGN_PACK_TTL,'bundle':stored}
        _prune_campaign_disk(protected=token)
    return token


@app.post('/api/campaign/<part>')
def one_click_campaign(part):
    """One click creates a full campaign, previews and a complete ZIP.

    Generate draft material only; no automatic social posts or publishing.
    The browser cannot replace verified product photos, technical claims or RRP.
    """
    try:
        part = sku_clean(part)
        body = request.get_json(silent=True) or {}
        if not isinstance(body, dict):
            return jsonify(error='Invalid campaign settings.'), 400
        if not CAMPAIGN_RENDER_SLOT.acquire(blocking=False):
            response=jsonify(error="A full-quality artwork job is already running. Please retry when it finishes.")
            response.status_code=429
            response.headers['Retry-After']='30'
            return response
        try:
            if not _can_start_campaign():
                response=jsonify(error='Memory pressure on Render. Please retry the campaign when resources are available.')
                response.status_code=503
                response.headers['Retry-After']='30'
                return response
            bundle = _assemble_campaign_bundle(part,body)
            token = _save_campaign_bundle(bundle)
            response = jsonify(token=token, manifest=bundle['manifest'])
            response.headers['Cache-Control'] = 'no-store, private'
            del bundle
            return response
        finally:
            _release_campaign_image_caches()
            CAMPAIGN_RENDER_SLOT.release()
    except LookupErrorPublic as exc:
        return jsonify(error=str(exc)), 400
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except RuntimeError as exc:
        app.logger.exception('Campaign rendering failed')
        return jsonify(error='Campaign could not be completed: ' + str(exc)), 503
    except Exception:
        app.logger.exception('One-click campaign error')
        return jsonify(error='Unable to build the marketing campaign. Please check the application logs.'), 500


# Mobile Safari can suspend long POST responses when the screen locks.
# This bounded in-memory job preserves the completed draft for an explicit
# GET poll / Resume action without requiring the browser to hold a request.
CAMPAIGN_JOBS={}
CAMPAIGN_JOBS_LOCK=threading.Lock()
CAMPAIGN_JOB_TTL=55*60
# Nine independent campaign artwork files, excluding the optional QR code.
from campaign_hub import FOLDERS as CAMPAIGN_ARTWORK
PROGRESS_ASSETS=tuple(CAMPAIGN_ARTWORK)


def _campaign_progress_update(job_id, stage, asset_id=None, payload=None, report=None):
    """Atomically publish only fully validated PNGs to the job's bearer token.

    Byte payloads never enter JSON status responses, and intermediate rejects
    are never exposed through the download endpoint.
    """
    with CAMPAIGN_JOBS_LOCK:
        job=CAMPAIGN_JOBS.get(job_id)
        if job is None or job['status'] not in ('queued','running'):
            return
        if asset_id is not None:
            if asset_id not in PROGRESS_ASSETS:
                raise ValueError("Unexpected campaign asset ID")
            if stage not in ('rendering','quality_checking','ready','failed'):
                raise ValueError("Unexpected per-asset quality state")
            state=job['assets'][asset_id]
            if stage=='ready':
                if not isinstance(payload,bytes) or not payload.startswith(b'\x89PNG\r\n\x1a\n'):
                    raise ValueError("Validated campaign artwork must be PNG bytes")
                # The builder already holds a full PNG for every ready asset.
                # Retaining a second copy in this job made cumulative 9-image
                # generation liable to OOM. Spill each checked PNG atomically
                # into a private per-job directory. Same genuine pixels, no
                # recompression, no download or quality changes.
                destination=Path(job['preview_folder'])/(asset_id+'.png')
                _atomic_file(destination,payload)
                job['preview_images'][asset_id]=destination
                # Explicitly disclose an unreviewed INTERNAL DRAFT poster,
                # never label a temporary Gemini outage as visual approval.
                state['manual_review_required']=bool(
                    (report or {}).get('manual_review_required'))
            if stage=='failed':
                reason=(report or {}).get('issues') or ["Artwork failed verification"]
                state['error']=str(reason[0])[:180]
            state['status']=stage
        else:
            if stage not in ('verifying_product','planning','finding_context',
                             'rendering_posters','reviewing_posters',
                             'rendering_formats','finalising_pack'):
                raise ValueError("Unexpected campaign progress stage")
            job['stage']=stage
        job['last_activity_at']=time.time()


def _progress_payload(job):
    return {
        'status':job['status'], 'part':job['part'],
        'stage':job.get('stage','queued'),
        'elapsed_seconds':max(0,int(time.time()-job.get('started_at',time.time()))),
        'stage_age_seconds':max(0,int(time.time()-job.get('last_activity_at',time.time()))),
        'ready_count':sum(a['status']=='ready' for a in job['assets'].values()),
        'total_assets':len(PROGRESS_ASSETS),
        'assets':{k:dict(v) for k,v in job['assets'].items()},
    }





def _run_campaign_job(job_id,part,body):
    with CAMPAIGN_JOBS_LOCK:
        if job_id not in CAMPAIGN_JOBS:return
        CAMPAIGN_JOBS[job_id]['status']='running'
    try:
        # Each approved poster or native-format PNG is released to the
        # authenticated job as soon as its existing QA has passed.
        bundle=_assemble_campaign_bundle(part,body,progress=lambda *args:
            _campaign_progress_update(job_id,*args))
        token=_save_campaign_bundle(bundle)
        with CAMPAIGN_JOBS_LOCK:
            if job_id in CAMPAIGN_JOBS:
                job=CAMPAIGN_JOBS[job_id]
                # Compatibility for tests and any older bundle providers
                # without progressive callbacks; the final pack is validated.
                for asset in bundle['manifest']['images']:
                    key=asset['id']
                    if key in job['assets'] and key in bundle['images']:
                        job['assets'][key]['status']='ready'
                job['preview_images'].clear()
                shutil.rmtree(job['preview_folder'],ignore_errors=True)
                job.update(status='ready',stage='complete',token=token,error=None,
                           expires=time.time()+CAMPAIGN_PACK_TTL)
        del bundle
    except (LookupErrorPublic,ValueError,RuntimeError) as exc:
        with CAMPAIGN_JOBS_LOCK:
            if job_id in CAMPAIGN_JOBS:
                CAMPAIGN_JOBS[job_id].update(
                    status='failed',stage='failed',error=str(exc)[:350])
    except Exception:
        app.logger.exception('Async mobile campaign rendering failed')
        with CAMPAIGN_JOBS_LOCK:
            if job_id in CAMPAIGN_JOBS:
                CAMPAIGN_JOBS[job_id].update(
                    status='failed',stage='failed',
                    error='Campaign could not be completed. Please retry or check the application logs.')
    finally:
        _release_campaign_image_caches()
        CAMPAIGN_RENDER_SLOT.release()


@app.post('/api/campaign/start/<part>')
def start_mobile_campaign(part):
    """Return immediately; a short-lived, bounded job holds the AI work."""
    try:
        part=sku_clean(part)
        body=request.get_json(silent=True) or {}
        if not isinstance(body,dict) or len(json.dumps(body))>3500:
            return jsonify(error='Invalid campaign settings.'),400
        with CAMPAIGN_JOBS_LOCK:
            now=time.time()
            for key in list(CAMPAIGN_JOBS):
                if CAMPAIGN_JOBS[key]['expires']<now:
                    stale=CAMPAIGN_JOBS.pop(key)
                    shutil.rmtree(stale.get('preview_folder',''),ignore_errors=True)
            active=sum(v['status'] in ('queued','running') for v in CAMPAIGN_JOBS.values())
            # Free Render has ~0.15 CPU and 512 MB RAM. Concurrent high-resolution
            # campaigns saturate it and prevent even the first image from arriving.
            # Run a single full-quality job instead of sacrificing artwork QA.
            if active>=1 or not CAMPAIGN_RENDER_SLOT.acquire(blocking=False):
                response=jsonify(error='Another full-quality campaign is already generating. The server can handle one at a time; please retry once it finishes.')
                response.status_code=429
                response.headers['Retry-After']='45'
                return response
            if not _can_start_campaign():
                CAMPAIGN_RENDER_SLOT.release()
                response=jsonify(code='campaign_memory_busy',
                                 error='Render has insufficient memory to start this campaign. Please try again shortly.')
                response.status_code=503
                response.headers['Retry-After']='30'
                return response
            job_id=secrets.token_urlsafe(24)
            preview_folder=tempfile.mkdtemp(prefix='laser-progress-')
            CAMPAIGN_JOBS[job_id]={
                'part':part,'status':'queued','stage':'queued','token':None,
                'assets':{k:{'status':'queued'} for k in PROGRESS_ASSETS},
                'preview_images':{},'preview_folder':preview_folder,
                'error':None,'expires':now+CAMPAIGN_JOB_TTL,
                'started_at':now,'last_activity_at':now}
        try:
            threading.Thread(target=_run_campaign_job,
                args=(job_id,part,body),daemon=True,
                name='laser-campaign-'+part).start()
        except Exception:
            with CAMPAIGN_JOBS_LOCK:
                unsuccessful=CAMPAIGN_JOBS.pop(job_id,None)
            if unsuccessful:
                shutil.rmtree(unsuccessful.get('preview_folder',''),ignore_errors=True)
            CAMPAIGN_RENDER_SLOT.release()
            raise
        response=jsonify(job_id=job_id,status='queued',part=part)
        response.status_code=202
        response.headers['Cache-Control']='private, no-store'
        return response
    except LookupErrorPublic as exc:
        return jsonify(error=str(exc)),400
    except Exception:
        app.logger.exception('Could not start mobile campaign')
        return jsonify(error='Could not start this campaign.'),500


@app.get('/api/campaign/jobs/<job_id>')
def mobile_campaign_progress(job_id):
    """Read-only progress endpoint. Never reveals other drafts or creates AI."""
    if not re.fullmatch(r'[A-Za-z0-9_-]{24,64}',job_id):
        return jsonify(error='Invalid campaign job.'),404
    with CAMPAIGN_JOBS_LOCK:
        now=time.time()
        job=CAMPAIGN_JOBS.get(job_id)
        if not job or job['expires']<now:
            return jsonify(error='Campaign job expired. Please generate it again.'),404
        snapshot=dict(job)
    status=snapshot['status']
    summary=_progress_payload(snapshot)
    if status=='ready':
        bundle=_get_campaign_pack(snapshot['token'])
        if bundle is None:
            return jsonify(error='Campaign artwork has expired. Generate it again.'),404
        response=jsonify(**summary, token=snapshot['token'],
                         manifest=bundle['manifest'])
    elif status=='failed':
        response=jsonify(**summary,error=snapshot['error'])
    else:
        response=jsonify(**summary)
    response.headers['Cache-Control']='private, no-store'
    return response


@app.get('/api/campaign/job-assets/<job_id>/<asset_id>')
def progressive_campaign_asset(job_id, asset_id):
    """Preview or individually download one approved asset before ZIP exists."""
    if (not re.fullmatch(r'[A-Za-z0-9_-]{24,64}',job_id)
            or asset_id not in PROGRESS_ASSETS):
        return jsonify(error='Unknown campaign artwork.'),404
    with CAMPAIGN_JOBS_LOCK:
        job=CAMPAIGN_JOBS.get(job_id)
        if not job or job['expires']<time.time():
            return jsonify(error='Campaign artwork has expired.'),404
        item=job['assets'][asset_id]
        if item['status']!='ready':
            return jsonify(error='This image is still generating or failed quality review.'),409
        payload=job['preview_images'].get(asset_id)
        token=job.get('token')
        part=job['part']
    if payload is None and token:
        bundle=_get_campaign_pack(token)
        if isinstance(bundle,StoredCampaign) and asset_id in bundle['images']:
            payload=bundle['images'].path_for(asset_id)
        else:
            payload=bundle['images'].get(asset_id) if bundle else None
    if payload is None:
        return jsonify(error='Artwork is no longer available.'),404
    response=send_file(
        io.BytesIO(payload) if isinstance(payload,bytes) else payload,
        mimetype='image/png',
        as_attachment=request.args.get('download')=='1',
        download_name='LASER_'+part+'_'+asset_id+'.png')
    response.headers['Cache-Control']='no-store, private'
    return response


@app.get('/api/campaign/photos/<token>/<int:photo_index>')
def campaign_verified_photo(token, photo_index):
    """Open a selected exact-SKU gallery photo directly from private disk.

    Token auth + bounded index; NO server-side Pillow decoding or new image
    thumbnails. The browser scales the original JPEG/PNG with CSS.
    """
    if not re.fullmatch(r'[A-Za-z0-9_-]{24,64}',token):
        return jsonify(error='Invalid or expired campaign link.'),404
    with CAMPAIGN_PACK_LOCK:
        bundle=_campaign_pack_locked(token)
        if bundle is None:
            return jsonify(error='Campaign no longer available on the server.'),404
        if not isinstance(bundle,StoredCampaign):
            return jsonify(error='Photo picker unavailable for this campaign.'),404
        try:
            path=bundle.gallery_path(photo_index)
            with path.open('rb') as stream:
                signature=stream.read(12)
        except (ValueError, OSError):
            return jsonify(error='No verified source image at this index.'),404
        if signature.startswith(b'\xff\xd8\xff'):
            mime='image/jpeg'
        elif signature.startswith(b'\x89PNG\r\n\x1a\n'):
            mime='image/png'
        elif signature.startswith((b'GIF87a',b'GIF89a')):
            mime='image/gif'
        elif signature.startswith(b'RIFF') and signature[8:12]==b'WEBP':
            mime='image/webp'
        else:
            return jsonify(error='Manufacturer source image is invalid.'),422
    response=send_file(path,mimetype=mime,conditional=True)
    response.headers['Cache-Control']='private, max-age=300'
    response.headers['X-Content-Type-Options']='nosniff'
    return response


@app.post('/api/campaign/edit/<token>/<asset_id>')
def edit_campaign_asset(token, asset_id):
    """Revise exactly one source-verified poster; preserve all other assets."""
    if not re.fullmatch(r'[A-Za-z0-9_-]{24,64}', token):
        return jsonify(error='Invalid or expired campaign link.'), 404
    body=request.get_json(silent=True)
    if not isinstance(body,dict):
        return jsonify(error='Invalid poster edits.'),400
    try:
        from poster_live_edit import edit_campaign_poster
        with CAMPAIGN_PACK_LOCK:
            bundle=_campaign_pack_locked(token)
            if bundle is None:
                return jsonify(error='Campaign no longer available on the server. It may have been removed during a hosting restart.'),404
            if not CAMPAIGN_RENDER_SLOT.acquire(blocking=False):
                response=jsonify(error='Another full-quality artwork job is running. Retry your edit when it finishes.')
                response.status_code=429
                response.headers['Retry-After']='30'
                return response
            try:
                if not _can_start_campaign():
                    response=jsonify(error='Server memory is busy. Retry this single-poster edit shortly.')
                    response.status_code=503
                    response.headers['Retry-After']='30'
                    return response
                result=edit_campaign_poster(bundle,asset_id,body)
            finally:
                _release_campaign_image_caches()
                CAMPAIGN_RENDER_SLOT.release()
        response=jsonify(result)
        response.headers['Cache-Control']='no-store, private'
        return response
    except ValueError as exc:
        return jsonify(error=str(exc)),400
    except RuntimeError as exc:
        return jsonify(error='Poster failed quality review: '+str(exc)),422
    except Exception:
        app.logger.exception('Single campaign poster edit failed')
        return jsonify(error='Could not update this poster. Original campaign is unchanged.'),500


@app.get('/api/campaign/manifest/<token>')
def resume_campaign_manifest(token):
    """Recover already completed mobile campaign after Safari tab suspension.

    This only reads an existing short-lived in-memory draft, never repeats
    the Gemini request or creates new artwork. Possession of the same
    unguessable campaign token already grants its existing PNG/ZIP downloads.
    """
    if not re.fullmatch(r'[A-Za-z0-9_-]{24,64}', token):
        return jsonify(error='Invalid or expired campaign link.'), 404
    bundle = _get_campaign_pack(token)
    if bundle is None:
        return jsonify(error='This campaign has expired. Generate a new one.'), 404
    response = jsonify(token=token, manifest=bundle['manifest'])
    response.headers['Cache-Control']='private, no-store, max-age=0'
    return response


@app.get('/api/campaign/download/<token>')
def download_campaign(token):
    bundle = _get_campaign_pack(token)
    if bundle is None:
        return jsonify(error='Campaign link expired. Generate the campaign again.'), 404
    part = re.sub(r'[^A-Za-z0-9_-]', '', str(bundle['manifest'].get('part') or 'Product'))
    source = bundle.archive_path if isinstance(bundle,StoredCampaign) else io.BytesIO(bundle['archive'])
    response = send_file(source, mimetype='application/zip',
                         as_attachment=True,
                         download_name='LASER_' + part + '_Complete_Campaign.zip')
    response.headers['Cache-Control'] = 'no-store, private'
    return response


@app.get('/api/campaign/assets/<token>/<asset_id>')
def preview_campaign_asset(token, asset_id):
    bundle = _get_campaign_pack(token)
    if bundle is None:
        return jsonify(error='Campaign preview expired. Generate it again.'), 404
    asset = (bundle['images'].path_for(asset_id)
             if isinstance(bundle,StoredCampaign) and asset_id in bundle['images']
             else bundle['images'].get(asset_id))
    if asset is None:
        return jsonify(error='Campaign asset not found.'), 404
    download_requested = request.args.get('download') == '1'
    response = send_file(
        io.BytesIO(asset) if isinstance(asset,bytes) else asset,
        mimetype='image/png',
        as_attachment=download_requested,
        download_name='LASER_' + re.sub(r'[^A-Za-z0-9_-]', '',
            str(bundle['manifest'].get('part') or 'Product')) + '_' + asset_id + '.png'
    )
    response.headers['Cache-Control'] = 'no-store, private'
    return response

@app.get('/api/photo/<part>')
def photo(part):
    try:
        part=sku_clean(part)
        cached=CACHE.get(part)
        if cached and cached[2] and time.time()-cached[0]<3600:
            image=cached[2]
        elif request.args.get('cached_only') == '1':
            return '', 204
        else:
            _,image=lookup(part,uk_url=request.args.get('uk_url') or None)
        if not image:
            return jsonify(error='No verified image found'),404
        # Inspect the header without decoding or re-encoding the packshot.
        # The browser can display the original and honour its EXIF orientation.
        stream=io.BytesIO(image)
        with Image.open(stream) as source:
            mime=Image.MIME.get(source.format)
        if mime not in BROWSER_PHOTO_MIMES:
            return jsonify(error='Product image format unavailable'),422
        stream.seek(0)
        response=send_file(stream,mimetype=mime,download_name='LASER_'+part)
        response.headers['X-Content-Type-Options']='nosniff'
        return response
    except LookupErrorPublic:
        return jsonify(error='Photo unavailable'),404
    except requests.RequestException:
        return jsonify(error='Manufacturer photo temporarily unavailable'),502
    except (OSError,ValueError):
        return jsonify(error='Product image could not be read'),422

def _quantity_quote_photo(part, cached_photo):
    # Read at most two standard exact-SKU photos, with no gallery or AI work.
    if cached_photo:
        candidates = [cached_photo]
    else:
        candidates = (
            f"https://{host}/items/large/{part}.jpg"
            for host in ("www.lasertools.co.uk", "lasertools.toolconnection.co.uk")
        )
    for candidate in candidates:
        try:
            if isinstance(candidate, str):
                with requests.get(candidate, timeout=(2, 3), stream=True,
                                  allow_redirects=False) as response:
                    if response.status_code != 200:
                        continue
                    data = bytearray()
                    for chunk in response.iter_content(32768):
                        data.extend(chunk)
                        if len(data) > 750_000:
                            break
                    if len(data) > 750_000:
                        continue
            else:
                data = candidate
            if len(data) > 2_000_000:
                continue
            with Image.open(io.BytesIO(data)) as source:
                if source.width * source.height > 4_000_000:
                    continue
            result = compact_photo(data)
            if result:
                return result
        except (requests.RequestException, OSError, ValueError):
            continue
    return None


@app.post('/api/quantity-quote/<part>')
def download_quantity_quote(part):
    if request.content_length and request.content_length > 4096:
        return jsonify(error="Quote details are too long."), 413
    form = request.get_json(silent=True)
    if not isinstance(form, dict):
        return jsonify(error="Enter the quote details first."), 400
    try:
        part = sku_clean(part)
        terms = quote_terms(form)
    except (LookupErrorPublic, ValueError) as error:
        return jsonify(error=str(error)), 400

    if not CAMPAIGN_RENDER_SLOT.acquire(blocking=False):
        return jsonify(error="Studio is busy with artwork or research. Try the quote again shortly."), 429
    try:
        if not can_start_heavy("research"):
            return jsonify(error="Studio is low on memory. Try the quote again shortly."), 503
        product, cached_photo = lookup(part, text_only=True)
        photo = _quantity_quote_photo(part, cached_photo)
        pdf = quote_pdf(part, product, terms, photo)
    except LookupErrorPublic as error:
        return jsonify(error=str(error)), 404
    except requests.RequestException:
        return jsonify(error="The official product source is temporarily unavailable."), 502
    finally:
        CAMPAIGN_RENDER_SLOT.release()
    response = send_file(pdf, mimetype="application/pdf", as_attachment=True,
                         download_name=f"LASER_{part}_Quantity_Quote.pdf")
    response.headers["Cache-Control"] = "private, no-store"
    return response


CUSTOMER_OFFER_PAGE = """
<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow"><meta name="referrer" content="no-referrer">
<title>Laser Tools | {{ offer.part }} trade offer</title>
<style>
 *{box-sizing:border-box}
 body{margin:0;background:#edf2f6;font:16px/1.5 system-ui;color:#0a2541}
 main{width:min(100% - 32px,960px);margin:24px auto;background:white;border:1px solid #d8e2eb}
 header{padding:18px clamp(18px,4vw,36px);display:flex;align-items:center;gap:20px;border-top:5px solid #0060a0;border-bottom:1px solid #d8e2eb}
 header img{display:block;width:142px;height:auto}
 header .partner{width:auto;max-width:100px;max-height:38px;margin-left:auto;object-fit:contain}
 article{padding:clamp(18px,4vw,36px);overflow-wrap:anywhere}
 .eyebrow{margin:0;color:#0060a0;font-size:.8rem;font-weight:800;letter-spacing:.09em;text-transform:uppercase}
 h1{font-size:clamp(1.7rem,4vw,2.65rem);line-height:1.12;margin:.36em 0}
 .reference{margin:0;color:#465c70;font-size:.9rem}
 .offer-grid{display:grid;gap:18px;margin:24px 0 16px}
 .offer-grid.with-photo{grid-template-columns:minmax(0,1.2fr) minmax(0,1fr)}
 .product-photo{display:grid;place-items:center;min-width:0;margin:0;padding:16px;border:1px solid #d8e2eb;border-radius:10px}
 .photo{display:block;width:100%;height:clamp(180px,33vw,320px);object-fit:contain}
 .price{background:#0a2541;color:white;border-radius:10px;padding:22px;min-width:0}
 .price h2{margin:0;font-size:.8rem;letter-spacing:.08em;text-transform:uppercase}
 .unit-price{display:inline-block;background:#ffc72c;color:#0a2541;padding:3px 12px;border-radius:6px;margin:10px 0 4px;font-size:clamp(1.75rem,5vw,2.65rem);font-weight:800;line-height:1.25}
 .price p{margin:4px 0;font-size:.9rem}
 .quantity-picker{display:flex;flex-wrap:wrap;align-items:end;gap:8px;margin-top:15px}
 .quantity-picker label{display:grid;gap:4px;font-size:.85rem;font-weight:650}
 .quantity-picker input,.quantity-picker button{font:inherit;font-size:.9rem;min-height:44px;padding:6px 10px;border:1px solid #b9c8d4;border-radius:6px;background:white;color:#0a2541}
 .quantity-picker input{width:8rem}
 .quantity-picker button{cursor:pointer;font-weight:700}
 .totals{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:0 0 24px}
 .totals div{background:#edf4fa;padding:12px;border-radius:6px}
 .totals .grand-total{background:#0060a0;color:white}
 .totals dt{font-size:.8rem}
 .totals dd{margin:3px 0 0;font-weight:800;font-size:clamp(.95rem,2vw,1.2rem)}
 .actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:20px}
 .actions a{background:#0060a0;color:white;padding:10px 14px;border-radius:6px;font-weight:700;text-decoration:none}
 .source{color:#0060a0} li{margin:.4em 0}
 @media(max-width:620px){main{width:100%;margin:0}.offer-grid.with-photo{grid-template-columns:1fr}.photo{height:210px}}
 @media(max-width:380px){.totals{grid-template-columns:1fr}.totals div{display:flex;justify-content:space-between;align-items:baseline;gap:8px}}
</style></head><body><main>
<header><img src="data:image/png;base64,{{ laser_logo }}" alt="Laser Tools">
 {% if offer.logo %}<img class="partner" src="{{ offer.logo }}" alt="{{ offer.brand }}">{% endif %}
</header>
<article>
 <p class="eyebrow">Special offer · Prepared for {{ offer.customer }}</p>
 <h1>{{ offer.title }}</h1>
 <p class="reference">Laser part {{ offer.part }} · Offer {{ reference }}</p>
 <div class="offer-grid{% if offer.photo %} with-photo{% endif %}">
  {% if offer.photo %}<figure class="product-photo"><img class="photo" src="data:image/jpeg;base64,{{ offer.photo }}" alt="{{ offer.title }}"></figure>{% endif %}
  <section class="price" aria-labelledby="offer-price-title">
   <h2 id="offer-price-title">Trade unit price</h2><strong class="unit-price">{{ offer.unit }}</strong>
   <p>Per unit ex VAT</p><p><b>Order quantity</b> {{ offer.quantity }}</p>
   {% if offer.minimum_quantity %}
   <form class="quantity-picker" method="get">
    <label>Quantity (minimum {{ offer.minimum_quantity }})<input type="number" name="quantity" inputmode="numeric" min="{{ offer.minimum_quantity }}" max="999999" step="1" value="{{ quantity }}" required></label>
    <button type="submit">Update total</button>
   </form>
   {% endif %}
  </section>
 </div>
 <dl class="totals">
  <div><dt>Subtotal ex VAT</dt><dd>{{ offer.subtotal }}</dd></div>
  <div><dt>VAT</dt><dd>{{ offer.vat }}</dd></div>
  <div class="grand-total"><dt>Total inc VAT</dt><dd>{{ offer.total }}</dd></div>
 </dl>
 {% if offer.features %}<ul>{% for detail in offer.features %}<li>{{ detail }}</li>{% endfor %}</ul>{% endif %}
 {% if offer.notes %}<p class="notes">{{ offer.notes }}</p>{% endif %}
 {% if offer.source %}<p><a class="source" href="{{ offer.source }}" rel="noreferrer">Official product details and fitment</a></p>{% endif %}
 {% if offer.rep_name %}<p>Contact {{ offer.rep_name }} about this offer.</p>{% endif %}
 <div class="actions"><a href="{{ enquiry }}">Enquire by email</a>
 {% if whatsapp %}<a href="{{ whatsapp }}" rel="noreferrer">Enquire on WhatsApp</a>{% endif %}
 {% if offer.video %}<a href="{{ offer.video }}" rel="noreferrer">Watch product demo</a>{% endif %}</div>
</article></main></body></html>
"""


@app.get('/offer/<token>')
def customer_offer_page(token):
    offer = read_offer(token)
    if offer is None:
        return "This offer is unavailable or has expired.", 404, {"Cache-Control":"no-store"}
    from urllib.parse import urlencode, quote
    reference = "LPS-" + hashlib.sha256(token.encode()).hexdigest()[:12].upper()
    quantity = offer.get("minimum_quantity")
    picked = request.args.get("quantity")
    if quantity is not None and picked is not None:
        if not re.fullmatch(r"[1-9][0-9]{0,5}", picked) or int(picked) < quantity:
            return f"Enter a whole quantity between {quantity:,} and 999,999.", 400, {
                "Cache-Control": "no-store", "Referrer-Policy": "no-referrer"
            }
        quantity = int(picked)
        totals = quote_totals(quantity, Decimal(offer["unit_price"]), Decimal(offer["vat_rate"]))
        offer = {**offer, "quantity": f"{quantity:,} " + ("unit" if quantity == 1 else "units"),
                 **{key: f"£{value:,.2f}" for key, value in totals.items()}}

    subject = f"Laser trade offer enquiry — part {offer['part']} ({reference})"
    price = f" at {offer['unit']} per unit ex VAT" if offer.get("unit") else ""
    rep_name = offer.get("rep_name")
    greeting = f"Hi {rep_name}," if rep_name else "Hi,"
    body = (
        f"{greeting}\r\n\r\n"
        f"I'm interested in the Laser Tools offer for part {offer['part']} "
        f"({offer['title']}) for {offer['quantity']}{price}. "
        f"Offer reference: {reference}. "
        "Could you confirm availability and delivery times, and let me know how to place an order?\r\n\r\n"
        "Thanks,\r\n"
    )
    enquiry = "mailto:" + quote(offer["email"], safe="@") + "?" + urlencode(
        {"subject": subject, "body": body}, quote_via=quote
    )
    number = offer.get("whatsapp")
    whatsapp = "https://wa.me/" + number + "?text=" + quote(body, safe="") if number else None
    page = render_template_string(CUSTOMER_OFFER_PAGE, offer=offer, enquiry=enquiry, whatsapp=whatsapp,
                                  quantity=quantity, reference=reference, laser_logo=LASER_LOGO_PNG)
    return page, 200, {"Cache-Control":"no-store", "Referrer-Policy":"no-referrer"}


@app.post('/api/customer-campaign/<part>')
def create_customer_campaign(part):
    if request.content_length and request.content_length > 4096:
        return jsonify(error="Offer details are too long."), 413
    form = request.get_json(silent=True)
    if not isinstance(form, dict) or form.get("publish") is not True:
        return jsonify(error="Approve sharing the offer before creating a link."), 400
    try:
        part = sku_clean(part)
        terms = quote_terms(form)
        email = str(form.get("email", "")).strip()
        if len(email)>120 or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", email):
            raise ValueError("Enter a valid enquiry email address.")
        rep_name = " ".join(str(form.get("rep_name") or "").split())
        if len(rep_name) > 80:
            raise ValueError("Enter a rep name of 80 characters or fewer.")
        whatsapp = str(form.get("whatsapp") or "").strip()
        if whatsapp:
            whatsapp = re.sub(r"[ ().-]", "", whatsapp)
            if not re.fullmatch(r"\+[1-9][0-9]{6,14}", whatsapp):
                raise ValueError("Enter the WhatsApp number with its country code, for example +44 7700 900123.")
            whatsapp = whatsapp[1:]
        video = demo_video(str(form.get("video", "")).strip())
    except (LookupErrorPublic, ValueError) as error:
        return jsonify(error=str(error)), 400
    if not CAMPAIGN_RENDER_SLOT.acquire(blocking=False):
        return jsonify(error="Studio is busy. Try again shortly."), 429
    try:
        if not can_start_heavy("research"):
            return jsonify(error="Studio is low on memory. Try again shortly."), 503
        product, cached_photo = lookup(part, text_only=True)
        photo = _quantity_quote_photo(part, cached_photo)
        canonical = environ.get("RENDER_EXTERNAL_URL") or request.host_url
        def offer_url(token):
            return canonical.rstrip("/") + url_for("customer_offer_page",token=token)

        logo = get_brand_image(terms["brand"])
        logo_data = None
        if logo is not None:
            buffer = io.BytesIO()
            logo.save(buffer,format="PNG")
            logo_data = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
        source = str(product.get("source") or "")
        snapshot = {
            "part":part, "title":str(product["title"])[:200], "customer":terms["customer"],
            "quantity":f'{terms["quantity"]:,} ' + ("unit" if terms["quantity"]==1 else "units"),
            **{key:f"£{terms[key]:,.2f}" for key in ("unit","subtotal","vat","total")},
            "brand":BRAND_LABELS[terms["brand"]], "logo":logo_data,
            "photo":base64.b64encode(photo).decode("ascii") if photo else None,
            "features":[str(item)[:160] for item in (product.get("features") or [])[:4]],
            "source":source if source and authorized_url(source) else None,
            "notes":terms["notes"], "video":video, "email":email,
            "rep_name":rep_name, "whatsapp":whatsapp,
            "minimum_quantity":terms["quantity"], "unit_price":str(terms["unit"]),
            "vat_rate":str(terms["vat_rate"]),
        }
        token,pdf = publish_offer(snapshot,lambda key:quote_pdf(part,product,terms,photo,
                                                               offer_url=offer_url(key)).getvalue())
        return jsonify(url=offer_url(token),pdf=base64.b64encode(pdf).decode("ascii"))
    except LookupErrorPublic as error:
        return jsonify(error=str(error)), 404
    except requests.RequestException:
        return jsonify(error="The official product source is temporarily unavailable."), 502
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except OSError:
        app.logger.exception("Could not save customer offer")
        return jsonify(error="The shareable offer could not be saved. Try again shortly."), 503
    finally:
        CAMPAIGN_RENDER_SLOT.release()


@app.post('/api/generate/<part>')
def generate(part):
    try:
        product,img=lookup(part)
        body=request.get_json(silent=True) or {}
        if not body.get('confirmed'):
            return jsonify(error='Please confirm you reviewed the official product facts before generating external marketing drafts.'),400
        product=normalise_product_language(safe_override(product,body.get('edits') or {}))
        product=with_reviewed_price(product,body.get('staff_rrp_ex'),body.get('staff_rrp_reviewed') is True,body.get('staff_rrp_basis','ex'))
        distributor=selected_distributor(body.get('distributor_brand','none'))
        product['distributor_brand']=BRAND_LABELS[distributor] if distributor else None
        if distributor:product['brand_use_notice']='Customer logo for draft use only. Obtain brand owner approval before external publication.'
        product['marketing_direction']=strategy_for(product)
        product['technical_layout']=technical_layout_mode(product)
        if not img:return jsonify(error='No verified official product photograph available; marketing posters will not be generated with a fabricated photo.'),422
        assets=create_posters(product,img,APPLICATION_IMAGE_CACHE.get(part),distributor)
        tech=create_fact_sheet_pdf(product,img,APPLICATION_IMAGE_CACHE.get(part),distributor)
        txt=create_marketing_copy(product)
        with io.BytesIO() as zbuf:
            with zipfile.ZipFile(zbuf,'w',zipfile.ZIP_DEFLATED) as z:
                for name,png in assets.items():z.writestr(f'LASER_{part}_{name}.png',png)
                z.writestr(f'LASER_{part}_Technical_Sheet.pdf',tech)
                z.writestr(f'LASER_{part}_Marketing_Copy.txt',txt)
                z.writestr(f'LASER_{part}_Source_Record.json',json.dumps(product,indent=2))
            zbuf.seek(0)
            return send_file(io.BytesIO(zbuf.getvalue()),mimetype='application/zip',download_name=f'LASER_{part}_Marketing_Pack.zip',as_attachment=True)
    except ValueError as e:return jsonify(error=str(e)),400
    except LookupErrorPublic as e:return jsonify(error=str(e)),404
    except Exception:
        app.logger.exception('generation error')
        return jsonify(error='Unable to generate the marketing pack.'),500

@app.get('/api/poster/<part>/<style>')
def preview(part,style):
    if style not in ('Hero','Technical','Price'):return jsonify(error='Poster format not found'),404
    try:
        p,img=lookup(part)
        p=with_reviewed_price(p,request.args.get('staff_rrp_ex'),request.args.get('staff_rrp_reviewed')=='1',request.args.get('staff_rrp_basis','ex'))
        distributor=selected_distributor(request.args.get('distributor_brand','none'))
        if not img:return jsonify(error='Verified product image missing'),422
        renderer={'Hero':render_hero,'Technical':render_technical,'Price':render_price}[style]
        artwork=renderer(p,img,APPLICATION_IMAGE_CACHE.get(part),distributor) if style in ('Hero','Technical') else renderer(p,img,distributor)
        return send_file(io.BytesIO(artwork),mimetype='image/png',download_name=f'LASER_{part}_{style}.png')
    except ValueError as e:return jsonify(error=str(e)),400
    except LookupErrorPublic as e:return jsonify(error=str(e)),404

if __name__=='__main__':
    app.run(debug=True,host='127.0.0.1',port=5000)
