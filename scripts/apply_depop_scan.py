#!/usr/bin/env python3
"""
Reusable Depop scan merger for Strictly Thriftee scheduled automation.
Usage:
    python3 scripts/apply_depop_scan.py /path/to/scan.json
"""

import datetime
import json
import os
import re
import sys

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INVENTORY_FILE = os.path.join(REPO_DIR, "data", "inventory.json")
INDEX_FILE = os.path.join(REPO_DIR, "index.html")

sys.path.insert(0, os.path.join(REPO_DIR, "scripts"))
import cloud_sync


def parse_price(p):
    if p is None:
        return None
    if isinstance(p, (int, float)):
        return float(p)
    s = str(p).replace("$", "").replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def upgrade_p0(url):
    if not url:
        return url
    return re.sub(r"/P\d+\.jpg", "/P0.jpg", url)


def smart_categorize(title, brand, condition, price, depop_heading=""):
    text = f"{title} {brand} {depop_heading}".lower()
    if any(k in text for k in [
        "bag", "backpack", "hobo", "tote", "duffel", "purse", "shoulder bag",
        "necklace", "pendant", "amethyst", "quartz", "jewelry", "jade", "watch", "wallet"
    ]):
        return "bags-accessories", "Bags & Accessories"
    designer_brands = [
        "nanushka", "hart schaffner marx", "polo ralph lauren", "ralph lauren",
        "gucci", "prada", "coach", "michael kors", "supreme", "brooks brothers",
        "comme des garcons", "diesel", "allsaints", "cole haan", "madewell",
        "columbia", "carhartt", "terry lewis"
    ]
    if (price and price >= 45.0) or any(b in text for b in designer_brands):
        return "designer-finds", "Designer Finds"
    cond_low = (condition or "").lower()
    if ("like new" in cond_low or "brand new" in cond_low) and ("men's" in text or "men " in text):
        return "mens-like-new", "Men’s Like-New"
    return "preloved-clothing", "Preloved Clothing"


def main():
    if len(sys.argv) < 2:
        sys.stderr.write("Usage: python3 scripts/apply_depop_scan.py <scan.json>\n")
        sys.exit(1)

    with open(sys.argv[1], "r", encoding="utf-8") as f:
        scan = json.load(f)

    with open(INVENTORY_FILE, "r", encoding="utf-8") as f:
        inv = json.load(f)

    existing_by_slug = {it["slug"]: it for it in inv.get("items", []) if it.get("slug")}
    details_by_slug = {d["slug"]: d for d in scan.get("new_item_details", []) if d.get("slug")}

    active_slugs_set = set()
    final_items = []
    added_count = 0

    for raw in scan.get("active_listings", []):
        slug = raw["slug"]
        if slug in active_slugs_set:
            continue
        active_slugs_set.add(slug)
        detail = details_by_slug.get(slug)
        existing = existing_by_slug.get(slug)
        if not existing:
            added_count += 1

        price = parse_price(raw.get("price"))
        orig_price = parse_price(raw.get("originalPrice"))
        if detail:
            if parse_price(detail.get("price")) is not None:
                price = parse_price(detail.get("price"))
            if parse_price(detail.get("originalPrice")) is not None:
                orig_price = parse_price(detail.get("originalPrice"))

        if existing and not detail:
            item = dict(existing)
            item["sold"] = False
            if price is not None:
                item["price"] = price
            item["originalPrice"] = orig_price
            if raw.get("image"):
                p0_img = upgrade_p0(raw["image"])
                if not item.get("image"):
                    item["image"] = p0_img
                if not item.get("images"):
                    item["images"] = [p0_img]
            item["image"] = upgrade_p0(item.get("image", ""))
            item["thumbnail"] = upgrade_p0(item.get("thumbnail", item["image"]))
            item["images"] = [upgrade_p0(u) for u in item.get("images", [item["image"]])]
            final_items.append(item)
        else:
            base = dict(existing) if existing else {}
            title = (detail.get("title") if detail else None) or base.get("title") or cloud_sync.clean_title_from_slug(slug)
            brand = (detail.get("brand") if detail else None) or base.get("brand") or cloud_sync.extract_brand_from_title(title)
            if brand == "Other":
                inferred = cloud_sync.extract_brand_from_title(title)
                if inferred != "Other":
                    brand = inferred
            size = (detail.get("size") if detail and detail.get("size") else None) or base.get("size") or "Regular"
            condition = (detail.get("condition") if detail and detail.get("condition") else None) or base.get("condition") or "Pre-owned"
            depop_heading = (detail.get("depopHeading") if detail else "") or ""

            imgs = []
            if detail and detail.get("images"):
                imgs = [upgrade_p0(u) for u in detail["images"]]
            elif base.get("images") and len(base["images"]) > 1:
                imgs = [upgrade_p0(u) for u in base["images"]]
            elif raw.get("image"):
                imgs = [upgrade_p0(raw["image"])]

            cat, cat_label = smart_categorize(title, brand, condition, price or 0.0, depop_heading)
            if existing and existing.get("category"):
                cat = existing["category"]
                cat_label = existing["categoryLabel"]

            item_id = slug.split("-")[-1] if "-" in slug else slug[:6]
            item = {
                "id": item_id,
                "slug": slug,
                "title": title,
                "brand": brand,
                "price": price,
                "originalPrice": orig_price,
                "currency": "USD",
                "size": size,
                "condition": condition,
                "category": cat,
                "categoryLabel": cat_label,
                "sold": False,
                "url": raw.get("url") or f"https://www.depop.com/products/{slug}/",
                "image": imgs[0] if imgs else upgrade_p0(raw.get("image", "")),
                "images": imgs,
                "thumbnail": imgs[0] if imgs else upgrade_p0(raw.get("image", "")),
                "description": f"{title}. Sourced by Strictly Thriftee. Available on Depop with Buyer Protection."
            }
            final_items.append(item)

    seen_sold = set()
    newly_sold = 0
    for slug in scan.get("sold_slugs", []):
        if slug in active_slugs_set or slug in seen_sold:
            continue
        seen_sold.add(slug)
        existing = existing_by_slug.get(slug)
        detail = details_by_slug.get(slug)
        if existing:
            if not existing.get("sold"):
                newly_sold += 1
            item = dict(existing)
            item["sold"] = True
            if detail:
                if detail.get("title"):
                    item["title"] = detail["title"]
                if detail.get("brand"):
                    item["brand"] = detail["brand"]
                if parse_price(detail.get("price")) is not None:
                    item["price"] = parse_price(detail["price"])
                if parse_price(detail.get("originalPrice")) is not None:
                    item["originalPrice"] = parse_price(detail["originalPrice"])
                if detail.get("images"):
                    imgs = [upgrade_p0(u) for u in detail["images"]]
                    item["images"] = imgs
                    item["image"] = imgs[0]
                    item["thumbnail"] = imgs[0]
            item["image"] = upgrade_p0(item.get("image", ""))
            item["thumbnail"] = upgrade_p0(item.get("thumbnail", item["image"]))
            item["images"] = [upgrade_p0(u) for u in item.get("images", [item["image"]])]
            final_items.append(item)

    # Preserve any older sold items not in top sold_slugs if scan only captured partial sold list
    for it in inv.get("items", []):
        s = it.get("slug")
        if s and s not in active_slugs_set and s not in seen_sold and it.get("sold"):
            final_items.append(it)

    active_count = sum(1 for i in final_items if not i["sold"])
    sold_count = sum(1 for i in final_items if i["sold"])
    total_count = len(final_items)

    cat_counts = {
        "preloved-clothing": sum(1 for i in final_items if not i["sold"] and i["category"] == "preloved-clothing"),
        "designer-finds": sum(1 for i in final_items if not i["sold"] and i["category"] == "designer-finds"),
        "mens-like-new": sum(1 for i in final_items if not i["sold"] and i["category"] == "mens-like-new"),
        "bags-accessories": sum(1 for i in final_items if not i["sold"] and i["category"] == "bags-accessories"),
    }

    shop_scan = scan.get("shop", {})
    if shop_scan.get("rating") is not None:
        inv["shop"]["rating"] = shop_scan["rating"]
    if shop_scan.get("reviewCount") is not None:
        inv["shop"]["reviewCount"] = shop_scan["reviewCount"]
    if shop_scan.get("followers") is not None:
        inv["shop"]["followers"] = shop_scan["followers"]
    if shop_scan.get("following") is not None:
        inv["shop"]["following"] = shop_scan["following"]
    inv["shop"]["soldCount"] = shop_scan.get("soldCount") or sold_count
    inv["shop"]["activeCount"] = active_count
    inv["shop"]["totalCount"] = total_count
    inv["shop"]["status"] = "Active today · Fast Shipping"
    inv["shop"]["lastSyncedAt"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    inv["items"] = final_items

    with open(INVENTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(inv, f, indent=2)
        f.write("\n")

    with open(INDEX_FILE, "r", encoding="utf-8") as f:
        html = f.read()

    html = re.sub(r'(<span id="count-all">)\d+(</span>)', rf'\g<1>{active_count}\g<2>', html)
    html = re.sub(r'(<span id="count-sold">)\d+(</span>)', rf'\g<1>{sold_count}\g<2>', html)
    html = re.sub(r'(<span id="count-preloved-clothing">)\d+(</span>)', rf'\g<1>{cat_counts["preloved-clothing"]}\g<2>', html)
    html = re.sub(r'(<span id="count-designer-finds">)\d+(</span>)', rf'\g<1>{cat_counts["designer-finds"]}\g<2>', html)
    html = re.sub(r'(<span id="count-mens-like-new">)\d+(</span>)', rf'\g<1>{cat_counts["mens-like-new"]}\g<2>', html)
    html = re.sub(r'(<span id="count-bags-accessories">)\d+(</span>)', rf'\g<1>{cat_counts["bags-accessories"]}\g<2>', html)
    html = re.sub(r'(<span id="sold-stat">)\d+ Sold(</span>)', rf'\g<1>{inv["shop"]["soldCount"]} Sold\g<2>', html)
    html = re.sub(r'(<span id="active-stat">)\d+ Active Listings(</span>)', rf'\g<1>{active_count} Active Listings\g<2>', html)
    if shop_scan.get("reviewCount"):
        rating_str = f'{float(inv["shop"].get("rating", 5)):.1f}'
        html = re.sub(
            r'(<span id="reviews-stat"><span class="stars">★★★★★</span> )[0-9.]+ \(\d+ Reviews\)(</span>)',
            rf'\g<1>{rating_str} ({shop_scan["reviewCount"]} Reviews)\g<2>',
            html
        )

    with open(INDEX_FILE, "w", encoding="utf-8") as f:
        f.write(html)

    cloud_sync.update_seo_metadata(inv)
    print(f"[Depop Sync] Done: {active_count} active (+{added_count} new), {sold_count} sold (+{newly_sold} newly sold).")


if __name__ == "__main__":
    main()
