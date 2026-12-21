"""Validate generated modern pages without touching the original site."""
from __future__ import annotations

import json
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist-fancy"
REPORT = ROOT / "reports" / "fancy-validation.json"


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs = []
        self.card_ids = []
        self.listing_data = []
        self.in_listing = False
        self.title = False
        self.has_title = False
        self.has_main = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in {"a", "link"} and attrs.get("href"):
            self.refs.append((tag, attrs["href"]))
        if tag in {"script", "img"} and attrs.get("src"):
            self.refs.append((tag, attrs["src"]))
        if tag == "a" and "product-card" in attrs.get("class", "").split() and attrs.get("data-product-id"):
            self.card_ids.append(attrs["data-product-id"])
        if tag == "script" and attrs.get("id") == "listing-ids":
            self.in_listing = True
        if tag == "title":
            self.title = True
        if tag == "main":
            self.has_main = True

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_listing = False
        if tag == "title":
            self.title = False

    def handle_data(self, data):
        if self.in_listing:
            self.listing_data.append(data)
        if self.title and data.strip():
            self.has_title = True


def main():
    hard = []
    warnings = []
    if not DIST.is_dir() or DIST.is_symlink():
        hard.append("dist-fancy/ does not exist as a normal directory. Run python build-fancy.py.")
    products = json.loads((ROOT / "data" / "products.json").read_text(encoding="utf-8"))
    product_ids = [p["id"] for p in products]
    if len(product_ids) != len(set(product_ids)):
        hard.append("Source product IDs are duplicated.")
    pages = sorted(DIST.rglob("*.html")) if DIST.is_dir() else []
    root = DIST.resolve()
    broken = []
    live_pages = []
    page_parsers = {}
    for path in pages:
        if path.is_symlink():
            hard.append(f"Generated page is a symlink: {path.relative_to(DIST)}")
            continue
        parser = PageParser()
        parser.feed(path.read_text(encoding="utf-8"))
        parser.close()
        route = path.relative_to(DIST).as_posix()
        page_parsers[route] = parser
        if not parser.has_title or not parser.has_main:
            hard.append(f"Missing title or main landmark: {route}")
        for tag, ref in parser.refs:
            parsed = urlsplit(ref)
            if parsed.scheme in {"mailto", "tel"} or ref.startswith("#"):
                continue
            if parsed.scheme in {"http", "https"}:
                if tag == "a" and parsed.hostname in {"dala.co.za", "www.dala.co.za"} and not parsed.path.startswith(("/files/", "/images/")):
                    live_pages.append({"page": route, "target": ref})
                continue
            if parsed.scheme or ref.startswith("//") or parsed.path.startswith("/"):
                broken.append({"page": route, "target": ref, "reason": "not a relative file link"})
                continue
            target = (path.parent / unquote(parsed.path)).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                broken.append({"page": route, "target": ref, "reason": "missing local target"})
    if broken:
        hard.append(f"{len(broken)} local links or assets are broken.")
    if live_pages:
        hard.append(f"{len(live_pages)} links lead to old Dala page routes.")
    expected_routes = {f"products/{pid}/index.html" for pid in product_ids}
    missing_products = sorted(expected_routes - set(page_parsers))
    if missing_products:
        hard.append(f"{len(missing_products)} product detail pages are missing.")
    all_page = page_parsers.get("all-products/index.html")
    all_ids = []
    if not all_page:
        hard.append("All Products page is missing.")
    else:
        try:
            all_ids = json.loads("".join(all_page.listing_data))
        except ValueError:
            hard.append("All Products listing data is invalid JSON.")
        if all_ids:
            if set(all_ids) != set(product_ids) or len(all_ids) != len(product_ids):
                hard.append("All Products listing does not contain every source product exactly once.")
            if len(all_page.card_ids) != min(48, len(product_ids)):
                hard.append("All Products first render does not have 48 static cards.")
    required = {"index.html", "categories/index.html", "new/index.html", "search/index.html",
                "about/index.html", "contact/index.html"}
    absent = required - set(page_parsers)
    if absent:
        hard.append(f"Missing key pages: {', '.join(sorted(absent))}")
    index_script = DIST / "data" / "search-index.js"
    if not index_script.is_file():
        hard.append("Local search index is missing.")
    else:
        text = index_script.read_text(encoding="utf-8")
        if "window.DALA_SEARCH_INDEX=" not in text or "window.DALA_CATEGORIES=" not in text:
            hard.append("Local search index is incomplete.")
    build_report = ROOT / "reports" / "fancy-build.json"
    data_issues = {}
    if build_report.is_file():
        built = json.loads(build_report.read_text(encoding="utf-8"))
        data_issues = {
            "missing_local_images": built.get("missing_local_images", []),
            "missing_image_product_ids": built.get("missing_image_product_ids", []),
            "missing_description_product_ids": built.get("missing_description_product_ids", []),
            "unmapped_product_ids": built.get("unmapped_product_ids", []),
            "empty_categories": built.get("empty_categories", []),
            "empty_subcategories": built.get("empty_subcategories", []),
            "invalid_source_memberships": built.get("invalid_source_memberships", []),
        }
        warnings.extend(built.get("warnings", []))
    else:
        warnings.append("Fancy build report is missing.")
    report = {
        "status": "failed" if hard else "passed",
        "pages_checked": len(pages),
        "product_details_checked": len(expected_routes - set(missing_products)),
        "all_products_count": len(all_ids),
        "hard_failures": hard,
        "broken_local_references": broken,
        "live_source_page_links": live_pages,
        "warnings": warnings,
        "historical_data_issues": data_issues,
        "untested": ["Remote image/document response and TLS", "Visual viewport and keyboard behavior without a browser"],
    }
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: len(v) if isinstance(v, list) else v for k, v in report.items() if k not in {"broken_local_references", "live_source_page_links", "historical_data_issues"}}, indent=2))
    if hard:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
