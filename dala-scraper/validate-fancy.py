"""Validate the generated Dala catalogue."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from posixpath import relpath
from urllib.parse import unquote, urlsplit

from catalogue_data import include_listing_products

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist-fancy"
REPORT = ROOT / "reports" / "fancy-validation.json"


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs = []
        self.card_ids = []
        self.category_links = []
        self.sidebar_links = []
        self.sidebar_current_links = []
        self.in_category_links = False
        self.listing_data = []
        self.in_listing = False
        self.title = False
        self.has_title = False
        self.has_main = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "div" and "inline-links" in attrs.get("class", "").split():
            self.in_category_links = True
        if self.in_category_links and tag == "a" and attrs.get("href"):
            self.category_links.append(attrs["href"])
        if tag == "a" and "category-tree__link" in attrs.get("class", "").split() and attrs.get("href"):
            self.sidebar_links.append(attrs["href"])
            if attrs.get("aria-current") == "page":
                self.sidebar_current_links.append(attrs["href"])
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
        if tag == "div":
            self.in_category_links = False
        if tag == "script":
            self.in_listing = False
        if tag == "title":
            self.title = False

    def handle_data(self, data):
        if self.in_listing:
            self.listing_data.append(data)
        if self.title and data.strip():
            self.has_title = True


def validate_source_taxonomy(index_script, products, source_categories, product_index, page_parsers, hard):
    try:
        lines = index_script.read_text(encoding="utf-8").splitlines()
        rows = json.loads(lines[0].removeprefix("window.DALA_SEARCH_INDEX=").removesuffix(";"))
        taxonomy = json.loads(lines[1].removeprefix("window.DALA_CATEGORIES=").removesuffix(";"))
    except (IndexError, ValueError):
        hard.append("Invalid search index or source category tree.")
        return 0

    source = {c["id"]: c for c in source_categories if c["type"] == "category"}
    parents = {}
    keys = {}
    names = {}

    def check_children(actual, expected, parent_id=None, prefix=""):
        actual_links = [(item["source_id"], item["name"]) for item in actual]
        expected_links = [(item["id"], item["name"]) for item in expected]
        if actual_links != expected_links:
            hard.append(f"Category links differ from source at {prefix or 'product index'}.")
            return
        for item in actual:
            source_id = item["source_id"]
            key = f"{prefix}/{item['id']}" if prefix else item["id"]
            if source_id in keys or source_id not in source:
                hard.append(f"Unknown or duplicate source category: {source_id}")
                continue
            keys[source_id] = key
            names[key] = item["name"]
            parents[source_id] = parent_id
            check_children(item["children"], source[source_id]["children"], source_id, key)

    try:
        check_children(taxonomy, product_index["categories"])
    except (KeyError, TypeError, ValueError) as exc:
        hard.append(f"Invalid category tree structure: {exc}")
        return len(keys)
    if set(keys) != set(source):
        hard.append("Generated category tree omits source categories.")
        return len(keys)

    product_by_id = {product["id"]: product for product in products}
    indexed = {row["id"]: row for row in rows}
    if set(indexed) != set(product_by_id) or len(rows) != len(indexed):
        hard.append("Search index does not contain every source product exactly once.")
    source_memberships = defaultdict(set)
    for source_id, record in source.items():
        for card in record["cards"]:
            source_memberships[card["id"]].add(source_id)
    expected_listings = defaultdict(set)
    for pid, product in product_by_id.items():
        directly_linked = set(product.get("category_ids", [])) | source_memberships[pid]
        membership = set()
        for source_id in directly_linked:
            while source_id in keys:
                membership.add(keys[source_id])
                source_id = parents[source_id]
        for key in membership:
            expected_listings[key].add(pid)
        row = indexed.get(pid)
        expected_top = {key for key in membership if "/" not in key}
        expected_sub = membership - expected_top
        if row is None or set(row["categories"]) != expected_top or set(row["subcategories"]) != expected_sub:
            hard.append(f"Category tags differ from source for product {pid}.")
        elif set(row["category_names"]) != {names[key] for key in membership}:
            hard.append(f"Category names differ from source for product {pid}.")
        parser = page_parsers.get(f"products/{pid}/index.html")
        if parser:
            expected_links = {relpath(f"category/{key}/index.html", f"products/{pid}") for key in membership}
            if set(parser.category_links) != expected_links or len(parser.category_links) != len(expected_links):
                hard.append(f"Visible category tags differ from source for product {pid}.")

    expected_routes = {f"category/{key}/index.html" for key in keys.values()}
    actual_routes = {route for route in page_parsers if route.startswith("category/")}
    if expected_routes != actual_routes:
        hard.append("Generated category routes differ from the source category tree.")
    sidebar_routes = expected_routes | {"all-products/index.html"}
    for route, parser in page_parsers.items():
        if route in sidebar_routes:
            expected_sidebar = {relpath(target, Path(route).parent.as_posix()) for target in sidebar_routes}
            if set(parser.sidebar_links) != expected_sidebar or len(parser.sidebar_links) != len(expected_sidebar):
                hard.append(f"Category sidebar differs from source route tree: {route}")
            if parser.sidebar_current_links != ["index.html"]:
                hard.append(f"Category sidebar has an incorrect active route: {route}")
        elif parser.sidebar_links:
            hard.append(f"Category sidebar appears outside catalogue listings: {route}")
    for key in keys.values():
        route = f"category/{key}/index.html"
        parser = page_parsers.get(route)
        if not parser:
            continue
        try:
            listing = json.loads("".join(parser.listing_data))
        except ValueError:
            hard.append(f"Invalid category listing data: {route}")
            continue
        if len(listing) != len(set(listing)) or set(listing) != expected_listings[key]:
            hard.append(f"Product listing differs from source category membership: {route}")
        if parser.card_ids != listing[:48]:
            hard.append(f"Initial product cards differ from category listing: {route}")
    return len(keys)


def main():
    hard = []
    warnings = []
    if not DIST.is_dir() or DIST.is_symlink():
        hard.append("dist-fancy/ does not exist as a normal directory. Run python build-fancy.py.")
    products = json.loads((ROOT / "data" / "products.json").read_text(encoding="utf-8"))
    source_categories = json.loads((ROOT / "data" / "categories.json").read_text(encoding="utf-8"))
    product_index = json.loads((ROOT / "data" / "product_index.json").read_text(encoding="utf-8"))
    products = include_listing_products(products, source_categories)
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
    source_categories_checked = 0
    if not index_script.is_file():
        hard.append("Local search index is missing.")
    else:
        text = index_script.read_text(encoding="utf-8")
        if "window.DALA_SEARCH_INDEX=" not in text or "window.DALA_CATEGORIES=" not in text:
            hard.append("Local search index is incomplete.")
        else:
            source_categories_checked = validate_source_taxonomy(index_script, products, source_categories, product_index, page_parsers, hard)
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
            "listing_only_product_ids": built.get("listing_only_product_ids", []),
        }
        warnings.extend(built.get("warnings", []))
    else:
        warnings.append("Fancy build report is missing.")
    report = {
        "status": "failed" if hard else "passed",
        "pages_checked": len(pages),
        "product_details_checked": len(expected_routes - set(missing_products)),
        "all_products_count": len(all_ids),
        "source_categories_checked": source_categories_checked,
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
