#!/usr/bin/env python3
"""
Strictly Thriftee — Static SEO Page & Sitemap Generator
Generates crawlable static HTML pages for:
  - Every product in data/inventory.json -> item/<clean-slug>/index.html
  - All 4 categories                     -> category/<cat>/index.html
  - Branded 404 recovery page            -> 404.html
  - Complete XML sitemap                 -> sitemap.xml
"""

import datetime
import html
import json
import os
import re
import shutil

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INVENTORY_FILE = os.path.join(REPO_DIR, "data", "inventory.json")
ITEM_OUT_DIR = os.path.join(REPO_DIR, "item")
CATEGORY_OUT_DIR = os.path.join(REPO_DIR, "category")
SITEMAP_FILE = os.path.join(REPO_DIR, "sitemap.xml")
NOT_FOUND_FILE = os.path.join(REPO_DIR, "404.html")
BASE_URL = "https://strictlythriftee.com"

CATEGORIES = {
    "preloved-clothing": {
        "name": "Preloved Clothing",
        "eyebrow": "01 · Curated Everyday Thrift",
        "headline": "Preloved Clothing & Vintage Staples",
        "description": "Shop curated preloved clothing, vintage denim, streetwear, and everyday thrifted apparel hand-picked by Strictly Thriftee. Synced with Depop with Buyer Protection.",
        "keywords": "preloved clothing, second hand clothes online, curated thrift store, vintage jeans, thrifted streetwear, affordable vintage clothing",
    },
    "designer-finds": {
        "name": "Designer Finds",
        "eyebrow": "02 · Standout Labels",
        "headline": "Second-Hand Designer Finds & Luxury Thrift",
        "description": "Lightly used designer clothing, outerwear, and premium labels including Coach, Michael Kors, Brooks Brothers, Columbia, Polo Ralph Lauren, and Supreme. Never retail, always a sale!",
        "keywords": "designer thrift online, second hand designer clothes, preloved designer jackets, vintage Brooks Brothers, Michael Kors thrift, Polo Ralph Lauren vintage, Supreme thrift",
    },
    "mens-like-new": {
        "name": "Men’s Like-New Clothing",
        "eyebrow": "03 · Fresh Condition",
        "headline": "Men’s Like-New Thrifted Clothing",
        "description": "Men's thrifted clothes in like-new and brand-new condition—jeans, hoodies, polos, tees, and outerwear verified for quality and shipped fast.",
        "keywords": "mens thrifted clothes, like new mens clothing, vintage menswear online, mens Levi's jeans thrift, mens Polo Ralph Lauren preloved, mens streetwear thrift",
    },
    "bags-accessories": {
        "name": "Bags & Accessories",
        "eyebrow": "04 · Details & Carry",
        "headline": "Thrifted Bags, Leather Backpacks & Accessories",
        "description": "Shop preloved designer backpacks, Y2K shoulder bags, leather hobo bags, and natural crystal & jade pendant necklaces curated by Strictly Thriftee.",
        "keywords": "thrifted bags online, used Coach leather backpack, vintage shoulder bag, Y2K handbag thrift, crystal pendant necklace, amethyst necklace, preloved accessories",
    },
}


def clean_item_slug(raw_slug: str, item_id: str) -> str:
    """Strip seller username prefix from Depop slug for clean keyword-rich URLs."""
    parts = raw_slug.strip("/").split("-")
    if len(parts) > 2:
        core = "-".join(parts[1:])
    else:
        core = raw_slug
    core = re.sub(r"[^a-z0-9-]+", "-", core.lower()).strip("-")
    if not core.endswith(item_id.lower()):
        core = f"{core}-{item_id.lower()}"
    return core


def esc(val) -> str:
    return html.escape(str(val or ""), quote=True)


def fmt_price(price) -> str:
    if isinstance(price, (int, float)):
        return f"${price:.0f}" if price % 1 == 0 else f"${price:.2f}"
    return "See Depop"


def upgrade_p0(url: str) -> str:
    if not url:
        return f"{BASE_URL}/assets/og-preview.jpg"
    return re.sub(r"/P\d+\.jpg", "/P0.jpg", url)


SHARED_CSS = """
    :root {
      color-scheme: dark;
      --cream: #fff0c7;
      --orange: #ff6908;
      --muted: #b9b8ad;
      --card-bg: #07140c;
      --border: #254133;
      --green-dark: #00351c;
      --green-live: #2fe67b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: #000;
      color: var(--cream);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      min-height: 100svh;
      display: flex;
      flex-direction: column;
      -webkit-font-smoothing: antialiased;
    }
    a { color: inherit; }
    .topbar {
      border-bottom: 1px solid var(--border);
      background: #040b07;
      padding: 12px 20px;
    }
    .topbar-inner {
      max-width: 960px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }
    .brand-link {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      text-decoration: none;
      font-weight: 800;
      letter-spacing: 0.04em;
      font-size: 14px;
      color: var(--cream);
    }
    .brand-link span.accent { color: var(--orange); }
    .nav-links {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .nav-pill {
      padding: 6px 12px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: var(--card-bg);
      color: var(--cream);
      font-size: 12px;
      font-weight: 600;
      text-decoration: none;
      transition: border-color .15s, background .15s, color .15s;
    }
    .nav-pill:hover, .nav-pill.active {
      border-color: var(--orange);
      background: var(--orange);
      color: #000;
    }
    main {
      width: min(100% - 32px, 960px);
      margin: 0 auto;
      padding: 24px 0 48px;
      flex: 1;
    }
    .breadcrumbs {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      font-size: 12.5px;
      color: var(--muted);
      margin-bottom: 20px;
    }
    .breadcrumbs a {
      color: var(--muted);
      text-decoration: none;
    }
    .breadcrumbs a:hover { color: var(--orange); }
    .eyebrow {
      color: var(--orange);
      font-size: 11.5px;
      letter-spacing: .16em;
      text-transform: uppercase;
      font-weight: 700;
      margin-bottom: 6px;
    }
    .item-layout {
      display: grid;
      grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
      gap: 28px;
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 22px;
    }
    .gallery-main {
      width: 100%;
      aspect-ratio: 1 / 1;
      background: #0d1510;
      border-radius: 10px;
      overflow: hidden;
      border: 1px solid var(--border);
      position: relative;
    }
    .gallery-main img {
      width: 100%;
      height: 100%;
      object-fit: contain;
      display: block;
    }
    .sold-ribbon {
      position: absolute;
      top: 14px;
      left: 14px;
      background: rgba(0, 0, 0, 0.84);
      border: 1px solid var(--orange);
      color: var(--orange);
      font-size: 12px;
      font-weight: 800;
      letter-spacing: .12em;
      text-transform: uppercase;
      padding: 5px 12px;
      border-radius: 999px;
    }
    .thumbs-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 10px;
    }
    .thumb-btn {
      width: 62px;
      height: 62px;
      padding: 0;
      border-radius: 8px;
      overflow: hidden;
      border: 2px solid var(--border);
      background: #0d1510;
      cursor: pointer;
      transition: border-color .15s;
    }
    .thumb-btn.active, .thumb-btn:hover { border-color: var(--orange); }
    .thumb-btn img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }
    .item-details h1 {
      font-size: clamp(22px, 3vw, 30px);
      line-height: 1.2;
      margin: 4px 0 14px;
      letter-spacing: -0.02em;
    }
    .price-row {
      display: flex;
      align-items: baseline;
      gap: 12px;
      margin-bottom: 18px;
      flex-wrap: wrap;
    }
    .price-current {
      font-size: 28px;
      font-weight: 800;
      color: var(--cream);
    }
    .price-orig {
      font-size: 16px;
      color: var(--muted);
      text-decoration: line-through;
    }
    .deal-pill {
      background: var(--orange);
      color: #000;
      font-size: 11.5px;
      font-weight: 800;
      padding: 4px 10px;
      border-radius: 999px;
      letter-spacing: .04em;
      text-transform: uppercase;
    }
    .specs-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 18px;
    }
    .spec-box {
      background: #000;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
    }
    .spec-box span {
      display: block;
      font-size: 10.5px;
      text-transform: uppercase;
      letter-spacing: .1em;
      color: var(--muted);
      margin-bottom: 3px;
    }
    .spec-box strong {
      font-size: 13.5px;
      color: var(--cream);
    }
    .item-desc {
      color: var(--muted);
      font-size: 14px;
      line-height: 1.6;
      margin: 0 0 22px;
    }
    .cta-stack {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .btn-primary {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 13px 20px;
      border-radius: 999px;
      background: var(--orange);
      border: 1px solid var(--orange);
      color: #000;
      font-weight: 800;
      font-size: 15px;
      text-decoration: none;
      transition: background .15s, border-color .15s, transform .15s;
    }
    .btn-primary:hover {
      background: var(--cream);
      border-color: var(--cream);
      transform: translateY(-1px);
    }
    .btn-secondary {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 11px 18px;
      border-radius: 999px;
      background: #000;
      border: 1px solid var(--border);
      color: var(--cream);
      font-weight: 700;
      font-size: 13.5px;
      text-decoration: none;
      transition: border-color .15s, color .15s;
    }
    .btn-secondary:hover {
      border-color: var(--orange);
      color: var(--orange);
    }
    .trust-note {
      margin-top: 14px;
      font-size: 12px;
      color: var(--muted);
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }
    .section-heading {
      margin: 38px 0 16px;
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 12px;
      border-top: 1px solid var(--border);
      padding-top: 24px;
    }
    .section-heading h2 {
      margin: 0;
      font-size: 20px;
      letter-spacing: -.02em;
    }
    .section-heading a {
      font-size: 13px;
      color: var(--orange);
      text-decoration: none;
      font-weight: 700;
    }
    .product-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 16px;
    }
    .card {
      display: flex;
      flex-direction: column;
      text-decoration: none;
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      transition: border-color .18s, transform .18s;
    }
    .card:hover {
      border-color: var(--orange);
      transform: translateY(-2px);
    }
    .card-img {
      width: 100%;
      aspect-ratio: 1 / 1;
      background: #0d1510;
      overflow: hidden;
      position: relative;
    }
    .card-img img {
      width: 100%;
      height: 100%;
      object-fit: contain;
      display: block;
    }
    .card-body {
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 6px;
      flex: 1;
    }
    .card-meta {
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      color: var(--muted);
      gap: 8px;
    }
    .card-title {
      font-size: 14px;
      font-weight: 700;
      line-height: 1.3;
      color: var(--cream);
      margin: 0;
    }
    .card-footer {
      margin-top: auto;
      padding-top: 8px;
      display: flex;
      justify-content: space-between;
      align-items: baseline;
    }
    .card-price {
      font-size: 16px;
      font-weight: 800;
      color: var(--cream);
    }
    .card-orig {
      font-size: 12px;
      color: var(--muted);
      text-decoration: line-through;
      margin-left: 6px;
    }
    .card-cta {
      font-size: 12px;
      font-weight: 700;
      color: var(--orange);
    }
    .hero-cat {
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 24px;
      margin-bottom: 24px;
    }
    .hero-cat h1 {
      margin: 4px 0 10px;
      font-size: clamp(24px, 3.5vw, 34px);
      letter-spacing: -0.02em;
    }
    .hero-cat p {
      margin: 0;
      color: var(--muted);
      max-width: 680px;
      line-height: 1.55;
      font-size: 14.5px;
    }
    footer {
      border-top: 1px solid var(--border);
      padding: 20px;
      text-align: center;
      font-size: 12px;
      color: var(--muted);
    }
    footer a { color: var(--orange); text-decoration: none; }
    @media (max-width: 760px) {
      .item-layout { grid-template-columns: 1fr; padding: 14px; gap: 18px; }
      .product-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
    }
"""


def render_topbar(active_cat: str = "") -> str:
    links = [
        ('<a class="nav-pill" href="/">All Drops</a>'),
    ]
    for cat_slug, meta in CATEGORIES.items():
        cls = "nav-pill active" if cat_slug == active_cat else "nav-pill"
        links.append(f'<a class="{cls}" href="/category/{cat_slug}/">{esc(meta["name"])}</a>')
    return f"""  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand-link" href="/">STRICTLY <span class="accent">THRIFTEE</span></a>
      <nav class="nav-links" aria-label="Categories">
        {" ".join(links)}
      </nav>
    </div>
  </header>"""


def render_card(item: dict, clean_slug: str) -> str:
    price_str = fmt_price(item.get("price"))
    orig = item.get("originalPrice")
    orig_html = f'<span class="card-orig">{fmt_price(orig)}</span>' if isinstance(orig, (int, float)) and isinstance(item.get("price"), (int, float)) and orig > item["price"] else ""
    img = upgrade_p0(item.get("image", ""))
    return f"""      <a class="card" href="/item/{esc(clean_slug)}/">
        <div class="card-img">
          <img src="{esc(img)}" alt="{esc(item.get('title'))}" loading="lazy">
        </div>
        <div class="card-body">
          <div class="card-meta">
            <span>{esc(item.get('brand', 'Strictly Thriftee'))}</span>
            <span>{esc(item.get('size', 'Regular'))}</span>
          </div>
          <h3 class="card-title">{esc(item.get('title'))}</h3>
          <div class="card-footer">
            <div><span class="card-price">{esc(price_str)}</span>{orig_html}</div>
            <span class="card-cta">View &rarr;</span>
          </div>
        </div>
      </a>"""


def build_item_page(item: dict, clean_slug: str, shop: dict, related: list) -> str:
    title = item.get("title", "Curated Vintage Find")
    brand = item.get("brand") or "Strictly Thriftee"
    cat = item.get("category") or "preloved-clothing"
    cat_meta = CATEGORIES.get(cat, CATEGORIES["preloved-clothing"])
    cat_label = item.get("categoryLabel") or cat_meta["name"]
    price = item.get("price")
    orig = item.get("originalPrice")
    has_price = isinstance(price, (int, float)) and price > 0
    price_str = fmt_price(price)
    has_deal = has_price and isinstance(orig, (int, float)) and orig > price
    save_pct = round((1 - price / orig) * 100) if has_deal else 0
    sold = bool(item.get("sold"))
    size = item.get("size") or "Regular"
    condition = item.get("condition") or "Pre-owned"
    depop_url = item.get("url") or "https://www.depop.com/strictly_thriftee/"
    images = [upgrade_p0(u) for u in (item.get("images") or [item.get("image")]) if u]
    if not images:
        images = [f"{BASE_URL}/assets/og-preview.jpg"]
    main_img = images[0]
    canonical = f"{BASE_URL}/item/{clean_slug}/"

    page_title = f"{title} | {brand} | Strictly Thriftee"
    meta_desc = (
        f"Shop {title} ({brand}, Size {size}, {condition}) for {price_str} at Strictly Thriftee. "
        f"{'Sold on Depop — browse similar curated vintage & designer finds.' if sold else 'In stock now on Depop with Buyer Protection & fast shipping.'}"
    )

    product_ld_tag = ""
    if has_price:
        product_ld = {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": title[:100],
            "image": images,
            "description": item.get("description") or meta_desc,
            "sku": item.get("id", clean_slug),
            "brand": {"@type": "Brand", "name": brand},
            "aggregateRating": {
                "@type": "AggregateRating",
                "ratingValue": str(shop.get("rating", 5)),
                "reviewCount": str(shop.get("reviewCount", 18)),
                "bestRating": "5",
                "worstRating": "1",
            },
            "review": {
                "@type": "Review",
                "reviewRating": {"@type": "Rating", "ratingValue": "5", "bestRating": "5"},
                "author": {"@type": "Person", "name": "Verified Depop Buyer"},
                "reviewBody": "Fast shipping, pristine vintage condition, and authentic curated style.",
            },
            "offers": {
                "@type": "Offer",
                "url": canonical,
                "priceCurrency": "USD",
                "price": f"{price:.2f}",
                "itemCondition": "https://schema.org/NewCondition" if "brand new" in condition.lower() else "https://schema.org/UsedCondition",
                "availability": "https://schema.org/SoldOut" if sold else "https://schema.org/InStock",
                "seller": {"@type": "Organization", "name": "Strictly Thriftee"},
                "shippingDetails": {
                    "@type": "OfferShippingDetails",
                    "shippingRate": {"@type": "MonetaryAmount", "value": "0.00", "currency": "USD"},
                    "shippingDestination": {"@type": "DefinedRegion", "addressCountry": "US"},
                    "deliveryTime": {
                        "@type": "ShippingDeliveryTime",
                        "handlingTime": {"@type": "QuantitativeValue", "minValue": 0, "maxValue": 2, "unitCode": "DAY"},
                        "transitTime": {"@type": "QuantitativeValue", "minValue": 2, "maxValue": 5, "unitCode": "DAY"},
                    },
                },
                "hasMerchantReturnPolicy": {
                    "@type": "MerchantReturnPolicy",
                    "applicableCountry": "US",
                    "returnPolicyCountry": "US",
                    "returnPolicyCategory": "https://schema.org/MerchantReturnNotPermitted",
                    "merchantReturnLink": f"{BASE_URL}/",
                },
            },
        }
        product_ld_tag = f'  <script type="application/ld+json">{json.dumps(product_ld, ensure_ascii=False)}</script>\n'

    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": cat_label, "item": f"{BASE_URL}/category/{cat}/"},
            {"@type": "ListItem", "position": 3, "name": title, "item": canonical},
        ],
    }

    thumbs_html = ""
    if len(images) > 1:
        btns = "\n".join(
            f'          <button type="button" class="thumb-btn{" active" if i == 0 else ""}" data-src="{esc(src)}" aria-label="Photo {i + 1}"><img src="{esc(src)}" alt="{esc(title)} photo {i + 1}" loading="lazy"></button>'
            for i, src in enumerate(images)
        )
        thumbs_html = f'        <div class="thumbs-row" id="thumbs-row">\n{btns}\n        </div>'

    related_html = ""
    if related:
        cards = "\n".join(render_card(r_item, r_slug) for r_item, r_slug in related)
        related_html = f"""    <section aria-labelledby="related-heading">
      <div class="section-heading">
        <h2 id="related-heading">More in {esc(cat_label)}</h2>
        <a href="/category/{esc(cat)}/">Browse all {esc(cat_label)} &rarr;</a>
      </div>
      <div class="product-grid">
{cards}
      </div>
    </section>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="#000000">
  <title>{esc(page_title)}</title>
  <meta name="description" content="{esc(meta_desc)}">
  <link rel="canonical" href="{esc(canonical)}">
  <link rel="icon" type="image/x-icon" href="/favicon.ico?v=3">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png?v=3">

  <meta property="og:type" content="product">
  <meta property="og:site_name" content="Strictly Thriftee">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:title" content="{esc(page_title)}">
  <meta property="og:description" content="{esc(meta_desc)}">
  <meta property="og:image" content="{esc(main_img)}">

  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(page_title)}">
  <meta name="twitter:description" content="{esc(meta_desc)}">
  <meta name="twitter:image" content="{esc(main_img)}">

{product_ld_tag}  <script type="application/ld+json">{json.dumps(breadcrumb_ld, ensure_ascii=False)}</script>
  <script defer src="https://cloud.umami.is/script.js" data-website-id="13e0a62a-9f0d-4e01-b69c-5e9ecb0a55e6"></script>
  <style>{SHARED_CSS}</style>
</head>
<body>
{render_topbar(cat)}
  <main>
    <nav class="breadcrumbs" aria-label="Breadcrumb">
      <a href="/">Home</a> <span>/</span>
      <a href="/category/{esc(cat)}/">{esc(cat_label)}</a> <span>/</span>
      <span>{esc(title)}</span>
    </nav>

    <article class="item-layout">
      <div>
        <div class="gallery-main">
          <img id="main-photo" src="{esc(main_img)}" alt="{esc(title)}">
          {'<div class="sold-ribbon">Sold</div>' if sold else ''}
        </div>
{thumbs_html}
      </div>

      <div class="item-details">
        <div class="eyebrow">{esc(cat_label)}</div>
        <h1>{esc(title)}</h1>
        <div class="price-row">
          <span class="price-current">{esc(price_str)}</span>
          {f'<span class="price-orig">{esc(fmt_price(orig))}</span>' if has_deal else ''}
          {f'<span class="deal-pill">Save {save_pct}%</span>' if has_deal and not sold else ''}
        </div>

        <div class="specs-grid">
          <div class="spec-box"><span>Brand</span><strong>{esc(brand)}</strong></div>
          <div class="spec-box"><span>Size</span><strong>{esc(size)}</strong></div>
          <div class="spec-box"><span>Condition</span><strong>{'SOLD ON DEPOP' if sold else esc(condition)}</strong></div>
          <div class="spec-box"><span>Protection</span><strong>Depop Buyer Protection</strong></div>
        </div>

        <p class="item-desc">{esc(item.get('description') or meta_desc)}</p>

        <div class="cta-stack">
          <a class="btn-primary" href="{esc(depop_url)}" target="_blank" rel="noopener noreferrer" data-umami-event="item-page-depop-click">
            {'View Sold Listing on Depop &rarr;' if sold else 'Buy Now on Depop &rarr;'}
          </a>
          <a class="btn-secondary" href="/category/{esc(cat)}/">
            &larr; Back to {esc(cat_label)}
          </a>
        </div>

        <div class="trust-note">
          <span>★★★★★ {esc(shop.get('rating', 5))}.0 ({esc(shop.get('reviewCount', 18))} Reviews)</span>
          <span>·</span>
          <span>Fast Shipping</span>
          <span>·</span>
          <span>Verified @strictly_thriftee</span>
        </div>
      </div>
    </article>

{related_html}
  </main>

  <footer>
    <strong>STRICTLY THRIFTEE</strong> &nbsp;·&nbsp; Never retail, always a sale! &nbsp;·&nbsp;
    <a href="/">Browse All Live Drops</a> &nbsp;·&nbsp;
    <a href="https://www.depop.com/strictly_thriftee/" target="_blank" rel="noopener noreferrer">@strictly_thriftee on Depop</a>
  </footer>

  <script>
    const mainPhoto = document.getElementById('main-photo');
    document.querySelectorAll('.thumb-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        document.querySelectorAll('.thumb-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        if (mainPhoto) mainPhoto.src = btn.dataset.src;
      }});
    }});
  </script>
</body>
</html>
"""


def build_category_page(cat_slug: str, cat_items: list, shop: dict) -> str:
    meta = CATEGORIES[cat_slug]
    canonical = f"{BASE_URL}/category/{cat_slug}/"
    page_title = f"{meta['headline']} | Strictly Thriftee"

    list_ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": meta["headline"],
        "description": meta["description"],
        "url": canonical,
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": len(cat_items),
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": idx + 1,
                    "url": f"{BASE_URL}/item/{c_slug}/",
                    "name": it.get("title"),
                }
                for idx, (it, c_slug) in enumerate(cat_items[:50])
            ],
        },
    }

    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": meta["name"], "item": canonical},
        ],
    }

    cards_html = "\n".join(render_card(it, c_slug) for it, c_slug in cat_items)
    og_img = upgrade_p0(cat_items[0][0].get("image", "")) if cat_items else f"{BASE_URL}/assets/og-preview.jpg"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="#000000">
  <title>{esc(page_title)}</title>
  <meta name="description" content="{esc(meta['description'])}">
  <meta name="keywords" content="{esc(meta['keywords'])}">
  <link rel="canonical" href="{esc(canonical)}">
  <link rel="icon" type="image/x-icon" href="/favicon.ico?v=3">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png?v=3">

  <meta property="og:type" content="website">
  <meta property="og:site_name" content="Strictly Thriftee">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:title" content="{esc(page_title)}">
  <meta property="og:description" content="{esc(meta['description'])}">
  <meta property="og:image" content="{esc(og_img)}">

  <script type="application/ld+json">{json.dumps(list_ld, ensure_ascii=False)}</script>
  <script type="application/ld+json">{json.dumps(breadcrumb_ld, ensure_ascii=False)}</script>
  <script defer src="https://cloud.umami.is/script.js" data-website-id="13e0a62a-9f0d-4e01-b69c-5e9ecb0a55e6"></script>
  <style>{SHARED_CSS}</style>
</head>
<body>
{render_topbar(cat_slug)}
  <main>
    <nav class="breadcrumbs" aria-label="Breadcrumb">
      <a href="/">Home</a> <span>/</span>
      <span>{esc(meta['name'])}</span>
    </nav>

    <section class="hero-cat">
      <div class="eyebrow">{esc(meta['eyebrow'])} &middot; {len(cat_items)} IN STOCK</div>
      <h1>{esc(meta['headline'])}</h1>
      <p>{esc(meta['description'])}</p>
    </section>

    <section aria-label="{esc(meta['name'])} listings">
      <div class="product-grid">
{cards_html}
      </div>
    </section>
  </main>

  <footer>
    <strong>STRICTLY THRIFTEE</strong> &nbsp;·&nbsp; Never retail, always a sale! &nbsp;·&nbsp;
    <a href="/">Browse All {esc(shop.get('activeCount', 116))} Live Drops</a> &nbsp;·&nbsp;
    <a href="https://www.depop.com/strictly_thriftee/" target="_blank" rel="noopener noreferrer">@strictly_thriftee on Depop</a>
  </footer>
</body>
</html>
"""


def build_404_page(active_count: int) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="#000000">
  <title>Page Not Found | Strictly Thriftee</title>
  <meta name="robots" content="noindex, follow">
  <link rel="icon" type="image/x-icon" href="/favicon.ico?v=3">
  <style>{SHARED_CSS}
    .not-found-box {{
      background: var(--card-bg);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 40px 24px;
      text-align: center;
      max-width: 640px;
      margin: 40px auto;
    }}
    .not-found-box h1 {{
      font-size: clamp(26px, 4vw, 36px);
      margin: 8px 0 12px;
    }}
    .not-found-box p {{
      color: var(--muted);
      line-height: 1.6;
      margin: 0 0 24px;
    }}
    .not-found-actions {{
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 10px;
    }}
  </style>
</head>
<body>
{render_topbar()}
  <main>
    <div class="not-found-box">
      <div class="eyebrow">404 &middot; This Find Moved On</div>
      <h1>Looks like that page sold or moved!</h1>
      <p>Our inventory updates constantly with one-of-one thrifted gems. Browse all {active_count} live drops currently in stock or jump into a category below.</p>
      <div class="not-found-actions">
        <a class="btn-primary" href="/">Shop All {active_count} Live Drops &rarr;</a>
        <a class="btn-secondary" href="/category/designer-finds/">Designer Finds</a>
        <a class="btn-secondary" href="/category/bags-accessories/">Bags &amp; Accessories</a>
      </div>
    </div>
  </main>
  <footer>
    <strong>STRICTLY THRIFTEE</strong> &nbsp;·&nbsp; Never retail, always a sale!
  </footer>
</body>
</html>
"""


def main():
    with open(INVENTORY_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    shop = data.get("shop", {})
    items = data.get("items", [])

    # Clean output directories so deleted items don't leave orphan pages
    if os.path.exists(ITEM_OUT_DIR):
        shutil.rmtree(ITEM_OUT_DIR)
    if os.path.exists(CATEGORY_OUT_DIR):
        shutil.rmtree(CATEGORY_OUT_DIR)
    os.makedirs(ITEM_OUT_DIR, exist_ok=True)
    os.makedirs(CATEGORY_OUT_DIR, exist_ok=True)

    # Compute unique clean slugs
    slug_map = {}
    used_slugs = set()
    for it in items:
        raw_slug = it.get("slug") or it.get("id", "item")
        item_id = it.get("id") or raw_slug[-4:]
        c_slug = clean_item_slug(raw_slug, item_id)
        if c_slug in used_slugs:
            c_slug = f"{c_slug}-{len(used_slugs)}"
        used_slugs.add(c_slug)
        slug_map[raw_slug] = c_slug

    active_by_cat = {k: [] for k in CATEGORIES}
    for it in items:
        if not it.get("sold"):
            cat = it.get("category") if it.get("category") in CATEGORIES else "preloved-clothing"
            active_by_cat[cat].append((it, slug_map[it.get("slug") or it.get("id", "item")]))

    # 1. Generate individual item pages (all items so sold links never 404)
    active_item_urls = []
    for it in items:
        raw_slug = it.get("slug") or it.get("id", "item")
        c_slug = slug_map[raw_slug]
        cat = it.get("category") if it.get("category") in CATEGORIES else "preloved-clothing"
        related = [(r_it, r_slug) for r_it, r_slug in active_by_cat[cat] if r_slug != c_slug][:6]

        out_dir = os.path.join(ITEM_OUT_DIR, c_slug)
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(build_item_page(it, c_slug, shop, related))

        if not it.get("sold"):
            active_item_urls.append(f"{BASE_URL}/item/{c_slug}/")

    # 2. Generate category landing pages
    category_urls = []
    for cat_slug in CATEGORIES:
        out_dir = os.path.join(CATEGORY_OUT_DIR, cat_slug)
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(build_category_page(cat_slug, active_by_cat[cat_slug], shop))
        category_urls.append(f"{BASE_URL}/category/{cat_slug}/")

    # 3. Generate clean redirect stubs for legacy root-level category URLs (fixes Search Console 404s)
    legacy_redirects = {
        "designer-finds": "/category/designer-finds/",
        "mens-like-new-clothing": "/category/mens-like-new/",
        "preloved-clothing": "/category/preloved-clothing/",
        "bags-accessories": "/category/bags-accessories/",
    }
    for legacy_path, target_path in legacy_redirects.items():
        legacy_dir = os.path.join(REPO_DIR, legacy_path)
        os.makedirs(legacy_dir, exist_ok=True)
        target_abs = f"{BASE_URL}{target_path}"
        redirect_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Redirecting to {esc(target_abs)}</title>
  <link rel="canonical" href="{esc(target_abs)}">
  <meta http-equiv="refresh" content="0; url={esc(target_path)}">
  <script>window.location.replace({json.dumps(target_path)});</script>
</head>
<body style="background:#000;color:#fff0c7;font-family:sans-serif;text-align:center;padding:48px;">
  <p>Redirecting to <a href="{esc(target_path)}" style="color:#ff6908;">{esc(target_abs)}</a>&hellip;</p>
</body>
</html>
"""
        with open(os.path.join(legacy_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(redirect_html)

    # 4. Generate custom 404.html
    active_count = sum(1 for i in items if not i.get("sold"))
    with open(NOT_FOUND_FILE, "w", encoding="utf-8") as f:
        f.write(build_404_page(active_count))

    # 4. Generate complete sitemap.xml
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    url_entries = [
        f"""  <url>
    <loc>{BASE_URL}/</loc>
    <lastmod>{today}</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>"""
    ]
    for cu in category_urls:
        url_entries.append(
            f"""  <url>
    <loc>{cu}</loc>
    <lastmod>{today}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.9</priority>
  </url>"""
        )
    for iu in active_item_urls:
        url_entries.append(
            f"""  <url>
    <loc>{iu}</loc>
    <lastmod>{today}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.8</priority>
  </url>"""
        )

    sitemap_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(url_entries)
        + "\n</urlset>\n"
    )
    with open(SITEMAP_FILE, "w", encoding="utf-8") as f:
        f.write(sitemap_xml)

    print(
        f"[SEO Generator] Built {len(items)} item pages ({len(active_item_urls)} active in sitemap), "
        f"{len(category_urls)} category pages, 404.html, and sitemap.xml ({len(url_entries)} total URLs)."
    )


if __name__ == "__main__":
    main()
