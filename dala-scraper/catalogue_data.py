"""Complete product records with verified source category listing cards."""
from __future__ import annotations


def include_listing_products(products, categories):
    """Retain products whose category card exists but detail page was unavailable."""
    known = {product["id"] for product in products}
    listing_only = {}
    for category in categories:
        if category.get("type") != "category":
            continue
        for card in category["cards"]:
            pid = card["id"]
            if pid in known:
                continue
            if pid not in listing_only:
                listing_only[pid] = {
                    "id": pid, "type": "product", "name": card["name"], "url": card["url"],
                    "source_url": card["source_url"], "category_ids": [],
                    "gallery": [], "code": None, "product_codes": [], "sizes": [],
                    "summary": "", "description": "", "tabs": [], "related_product_ids": [],
                    "source_status": "listing_only",
                }
            product = listing_only[pid]
            if category["id"] not in product["category_ids"]:
                product["category_ids"].append(category["id"])
            image = card.get("image")
            if image and image.get("remote_url") and image not in product["gallery"]:
                product["gallery"].append(image)
    return [*products, *listing_only.values()]
