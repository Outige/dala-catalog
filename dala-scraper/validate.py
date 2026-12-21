"""Audit extracted JSON and the generated static site."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, unquote

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DIST = ROOT / "dist"


def load(name, default):
    path = DATA / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def main():
    home = load("homepage", {})
    index = load("product_index", {})
    categories = load("categories", [])
    products = load("products", [])
    projects = load("projects", [])
    pages = load("pages", [])
    records = [x for x in [home, index] if x] + categories + products + projects + pages
    routes = {x["url"] for x in records} | {"/search/"}
    id_counts = Counter(x["id"] for x in products)
    known_category_ids = {x["id"] for x in categories}
    known_category_ids.add(index.get("id"))
    missing_pages, broken_links, live_links, local_images, missing_images = [], [], [], [], []
    for record in records:
        for target in record.get("discovered_links", []):
            path = urlsplit(target).path.rstrip("/") + "/" if urlsplit(target).path != "/" else "/"
            if path not in routes:
                missing_pages.append({"source": record["source_url"], "target": target})
    bad_relationships = []
    for category in categories:
        parent = category.get("parent_id")
        if parent and parent not in known_category_ids:
            bad_relationships.append({"category": category["url"], "parent_id": parent})
        for child in category.get("children", []):
            if child["id"] not in known_category_ids:
                bad_relationships.append({"category": category["url"], "child_id": child["id"]})
    for product in products + projects:
        if not product.get("gallery"):
            missing_images.append(product["url"])
    unexpected_structures = [x["url"] for x in pages if x["url"].startswith("/0-")]
    unexpected_structures.extend(x["url"] for x in categories if not x.get("heading"))
    unexpected_structures.extend(x["url"] for x in products if not x.get("tabs") and not x.get("gallery"))
    for html_path in DIST.rglob("*.html") if DIST.exists() else []:
        soup = BeautifulSoup(html_path.read_text(encoding="utf-8"), "html.parser")
        page = "/" + str(html_path.relative_to(DIST).parent).replace("\\", "/").strip("./") + "/"
        for anchor in soup.select("a[href]"):
            href = anchor["href"]
            parsed = urlsplit(href)
            if parsed.hostname in {"dala.co.za", "www.dala.co.za"} and parsed.path and not parsed.path.startswith(("/files/", "/images/")):
                live_links.append({"page": page, "target": href})
            if href.startswith("/") and not href.startswith("//"):
                broken_links.append({"page": page, "target": href, "reason": "root-absolute link is not file compatible"})
            elif not parsed.scheme and not href.startswith(("#", "//")):
                target = (html_path.parent / unquote(parsed.path)).resolve()
                found = target.is_file() and target.is_relative_to(DIST.resolve())
                if not found:
                    broken_links.append({"page": page, "target": href})
        for tag in soup.select("link[href], script[src], form[action]"):
            value = tag.get("href") or tag.get("src") or tag.get("action")
            if value and value.startswith("/") and not value.startswith("//"):
                broken_links.append({"page": page, "target": value, "reason": "root-absolute asset or action"})
        for image in soup.select("img[src]"):
            if image["src"].startswith("/"):
                local_images.append({"page": page, "src": image["src"]})
    report = {
        "pages_generated": len(list(DIST.rglob("*.html"))) if DIST.exists() else 0,
        "products": len(products), "categories": len(categories), "projects": len(projects),
        "missing_pages": missing_pages, "duplicate_products": [key for key, count in id_counts.items() if count > 1],
        "missing_product_urls": sorted({x["target"] for x in missing_pages if urlsplit(x["target"]).path.startswith("/0-")}),
        "missing_descriptions": [x["url"] for x in products if not x.get("description")],
        "missing_image_references": missing_images, "broken_internal_links": broken_links,
        "invalid_category_relationships": bad_relationships, "unresolved_urls": [x for x in missing_pages],
        "unexpected_page_structures": unexpected_structures,
        "accidental_live_internal_links": live_links, "accidental_local_images": local_images,
        "extraction_failures": load("../reports/scrape", {}).get("extraction_warnings", []),
    }
    path = ROOT / "reports" / "validation.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = {key: len(value) if isinstance(value, list) else value for key, value in report.items()}
    print(json.dumps(summary, indent=2))
    if broken_links or live_links or local_images or not home or not index:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
