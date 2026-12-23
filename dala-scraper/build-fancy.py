"""Build the independent, file-compatible Dala catalogue."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from collections import defaultdict
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from jinja2 import Environment, FileSystemLoader, select_autoescape
from product_images import IMAGE_MODES, copy_cached_images, main_url
from catalogue_data import include_listing_products

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CONFIG = ROOT / "config-fancy"
STATIC = ROOT / "static-fancy"
DIST = ROOT / "dist-fancy"
REPORT = ROOT / "reports" / "fancy-build.json"
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SOURCE_ID = re.compile(r"^[0-9a-f]{16}$")
PRODUCT_ROUTE = lambda product_id: f"products/{product_id}/index.html"


def read_json(path: Path, expected):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot read {path.relative_to(ROOT)}: {exc}") from exc
    if not isinstance(value, expected):
        raise ValueError(f"{path.relative_to(ROOT)} must contain {expected.__name__}")
    return value


def standard_label(name):
    if name.isupper():
        name = name.title().replace(" And ", " and ")
        name = re.sub(r"\b(?:Eva|Diy|Sa|Abc|Eco|Xl)\b", lambda match: match.group().upper(), name)
    return re.sub(r"(?<=\d)(?:PCS|Pcs)\b", "pcs", name)


def build_category_menu(groups, categories, category_nodes):
    primary_keys = sorted(category["key"] for category in categories)
    if sorted(group["key"] for group in groups) != primary_keys:
        raise ValueError("Category menu must include every primary category exactly once")

    menu = []
    for group in groups:
        key = group["key"]
        shortcuts = group["shortcuts"]
        shortcut_keys = [shortcut["key"] for shortcut in shortcuts]
        if not 2 <= len(shortcuts) <= 4 or len(set(shortcut_keys)) != len(shortcuts):
            raise ValueError(f"Category menu group {key} needs two to four distinct shortcuts")
        for shortcut_key in shortcut_keys:
            if shortcut_key not in category_nodes or not shortcut_key.startswith(key + "/"):
                raise ValueError(f"Invalid category menu shortcut {shortcut_key} in {key}")
        menu.append({
            "label": group["label"], "route": category_nodes[key]["route"],
            "shortcuts": [
                {"label": shortcut["label"], "route": category_nodes[shortcut["key"]]["route"]}
                for shortcut in shortcuts
            ],
        })
    return menu


def require_slug(value, context):
    if not isinstance(value, str) or not SLUG.fullmatch(value):
        raise ValueError(f"{context} must be a lowercase hyphenated slug")
    return value


def asset(value, context):
    if not value:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{context} must be an image path or HTTPS URL")
    if value.startswith("https://"):
        return value
    path = Path(value)
    if (path.is_absolute() or ".." in path.parts or len(path.parts) < 2
            or path.parts[0] != "images" or path.suffix.lower() not in {".svg", ".png", ".jpg", ".jpeg", ".webp"}):
        raise ValueError(f"{context} must be an image in static-fancy/images/")
    if not (STATIC / path).is_file():
        raise ValueError(f"{context} refers to missing {STATIC / path}")
    return value


def external_url(value, context):
    if value is None:
        return None
    if not isinstance(value, str) or urlsplit(value).scheme != "https" or not urlsplit(value).netloc:
        raise ValueError(f"{context} must be an HTTPS URL or null")
    return value


class SafeFragment(HTMLParser):
    """Keep useful product formatting; discard links, controls and unsafe markup."""

    ALLOWED = {"p", "br", "strong", "b", "em", "i", "u", "ul", "ol", "li",
               "h2", "h3", "h4", "blockquote", "table", "thead", "tbody",
               "tr", "th", "td", "sup", "sub", "img"}
    BLOCKED = {"script", "style", "form", "iframe", "object", "embed", "svg",
               "button", "input", "select", "textarea"}
    VOID = {"br", "img"}

    def __init__(self, image_resolver=None):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.blocked = 0
        self.stripped_links = 0
        self.link_targets = []
        self.image_resolver = image_resolver

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCKED:
            self.blocked += 1
            return
        if self.blocked:
            return
        if tag == "a":
            self.stripped_links += 1
            self.link_targets.append(dict(attrs).get("href") or "")
        if tag not in self.ALLOWED:
            return
        if tag == "img":
            a = dict(attrs)
            source = a.get("src", "")
            if source.startswith("/files/") or source.startswith("/images/"):
                source = "https://www.dala.co.za" + source
            parsed = urlsplit(source)
            if parsed.scheme != "https" or parsed.hostname not in {"www.dala.co.za", "dala.co.za"}:
                return
            display = self.image_resolver(source) if self.image_resolver else source
            backup = f' data-remote-src="{escape(source, quote=True)}"' if display != source else ""
            self.out.append(f'<img src="{escape(display, quote=True)}"{backup} alt="{escape(a.get("alt", ""), quote=True)}" loading="lazy">')
            return
        self.out.append(f"<{tag}>")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in self.BLOCKED:
            self.blocked = max(0, self.blocked - 1)
        elif not self.blocked and tag in self.ALLOWED and tag not in self.VOID:
            self.out.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.blocked:
            self.out.append(escape(data))

    def handle_entityref(self, name):
        self.handle_data(f"&{name};")

    def handle_charref(self, name):
        self.handle_data(f"&#{name};")


def clean_html(fragment, diagnostics, source="", image_resolver=None):
    parser = SafeFragment(image_resolver)
    parser.feed(fragment or "")
    parser.close()
    diagnostics["stripped_content_links"] += parser.stripped_links
    for target in parser.link_targets:
        parsed = urlsplit(target)
        if target.startswith("/") or parsed.hostname in {"dala.co.za", "www.dala.co.za"}:
            diagnostics["omitted_internal_content_links"].append({"source": source, "target": target})
    html = "".join(parser.out)
    # The source description sometimes contains a DIY project callout. Its
    # link is deliberately excluded from the modern product catalogue.
    return re.sub(r"<p>(?:(?!</p>).)*DIY Project Link(?:(?!</p>).)*</p>", "", html, flags=re.I | re.S)


def route_href(from_route, to_route):
    if to_route is None:
        return None
    if to_route.startswith("https://"):
        return to_route
    return Path(os.path.relpath(to_route, Path(from_route).parent)).as_posix()


def image_href(from_route, value):
    if not value:
        return None
    return value if value.startswith("https://") else route_href(from_route, value)


def image_url(record):
    gallery = record.get("gallery") or []
    if not gallery or not isinstance(gallery[0], dict):
        return None
    return gallery[0].get("remote_url")


def search_description(product):
    tabs = [t for t in product.get("tabs", []) if t.get("label", "").lower() != "related products"]
    parts = [t.get("text", "") for t in tabs if t.get("text")]
    if product.get("description") and not any(t.get("label", "").lower() == "description" for t in tabs):
        parts.insert(0, product["description"])
    return " ".join(parts)


def resolve_home_product_ids(selection, by_id, warnings):
    messages = []
    if not isinstance(selection, list):
        messages.append("Homepage new_products.product_ids must be an array; skipping carousel selection.")
        selection = []
    selected = []
    for product_id in selection:
        if not isinstance(product_id, str) or product_id not in by_id:
            messages.append(f"Homepage new products: skipping unknown or invalid product ID {product_id!r}.")
        elif product_id in selected:
            messages.append(f"Homepage new products: skipping duplicate product ID {product_id!r}.")
        else:
            selected.append(product_id)
    warnings.extend(messages)
    for message in messages:
        print(f"Warning: {message}", file=sys.stderr)
    return selected


def validate_config(mapping, new, home, site, products, source_categories):
    product_ids = {p["id"] for p in products}
    source_ids = {c["id"] for c in source_categories if c.get("type") == "category"}
    categories = mapping.get("categories")
    if not isinstance(categories, list) or not categories:
        raise ValueError("category-mapping.json needs a nonempty categories array")
    routes = set()
    mapped_source_ids = set()
    for category in categories:
        cid = require_slug(category.get("id"), "category.id")
        if cid in routes:
            raise ValueError(f"Duplicate category slug {cid}")
        routes.add(cid)
        asset(category.get("image"), f"category {cid} image")
        ids = category.get("source_category_ids")
        if not isinstance(ids, list) or len(ids) != 1 or ids[0] not in source_ids:
            raise ValueError(f"Category {cid} must reference one source category")
        if ids[0] in mapped_source_ids:
            raise ValueError(f"Duplicate source category ID {ids[0]}")
        mapped_source_ids.add(ids[0])
    new_ids = new.get("product_ids")
    if not isinstance(new_ids, list) or len(set(new_ids)) != len(new_ids) or set(new_ids) - product_ids:
        raise ValueError("new-products.json must contain unique, known product_ids")
    sections = home.get("sections")
    allowed_order = ["hero", "categories", "banner", "new_products", "featured", "catalogue"]
    if not isinstance(sections, list) or [s.get("type") for s in sections] != allowed_order:
        raise ValueError(f"homepage-fancy.json sections must appear once in this order: {', '.join(allowed_order)}")
    for section in sections:
        if "enabled" in section and not isinstance(section["enabled"], bool):
            raise ValueError(f"{section['type']}.enabled must be true or false")
        if section.get("image"):
            asset(section["image"], f"{section['type']} image")
        if section.get("mobile_image"):
            asset(section["mobile_image"], f"{section['type']} mobile image")
        if section.get("link") and section["link"] not in {"all-products", "categories", "new", *routes}:
            raise ValueError(f"Unknown homepage link {section['link']}")
        if section["type"] == "featured":
            ranges = section.get("ranges")
            if not isinstance(ranges, list):
                raise ValueError("featured.ranges must be an array")
            for item in ranges:
                if not isinstance(item, dict) or any(not isinstance(item.get(key), str) or not item[key].strip() for key in ("title", "image", "destination")):
                    raise ValueError("Each featured range needs a title, image and category destination")
                asset(item["image"], f"Featured range {item['title']} image")
    external_url(site.get("catalogue_url"), "catalogue_url")
    external_url(site.get("logo_url"), "logo_url")
    asset(site.get("logo_image"), "logo_image")
    asset(site.get("favicon_image"), "favicon_image")
    asset(site.get("footer_logo_image"), "footer_logo_image")
    nav = site.get("navigation")
    if not isinstance(nav, list) or not nav or any(x.get("route") not in {"new", "categories", "all-products", "catalogue", "contact"} for x in nav):
        raise ValueError("site-fancy.json navigation contains invalid routes")


def build_taxonomy(products, source_categories, product_index, mapping):
    source = {c["id"]: c for c in source_categories if c.get("type") == "category"}
    presentation = {c["source_category_ids"][0]: c for c in mapping["categories"]}
    nodes = {}
    by_source = {}

    def make_category(link, parent=None):
        source_id = link["id"]
        if source_id in by_source:
            raise ValueError(f"Repeated category in source hierarchy: {source_id}")
        if source_id not in source:
            raise ValueError(f"Source category page is missing: {link['source_url']}")
        settings = presentation.get(source_id, {}) if parent is None else {}
        slug = settings.get("id") or re.sub(r"[^a-z0-9]+", "-", urlsplit(link["source_url"]).path.lower()).strip("-")
        slug = slug or source_id
        prefix = f"{parent['key']}/" if parent else ""
        key = prefix + slug
        if key in nodes:
            slug += "-" + source_id
            key = prefix + slug
        record = source[source_id]
        category = {
            "id": slug, "key": key, "source_id": source_id, "source_url": link["source_url"],
            "name": link["name"], "route": f"category/{key}/index.html",
            "parent_key": parent["key"] if parent else None,
            "image": settings.get("image") or (link.get("image") or {}).get("remote_url"),
            "children": [], "product_ids": [],
        }
        nodes[key] = category
        by_source[source_id] = category
        category["children"] = [make_category(child, category) for child in record["children"]]
        return category

    categories = [make_category(link) for link in product_index["categories"]]
    if set(source) != set(by_source):
        raise ValueError(f"Source categories outside the product index hierarchy: {sorted(set(source) - set(by_source))}")
    product_ids = {p["id"] for p in products}
    card_memberships = defaultdict(set)
    missing_listing_products = []
    for source_id, record in source.items():
        for card in record["cards"]:
            if card["id"] in product_ids:
                card_memberships[card["id"]].add(source_id)
            else:
                missing_listing_products.append({
                    "category_id": source_id, "product_id": card["id"],
                    "name": card["name"], "source_url": card["source_url"],
                })

    assignments = {}
    unmapped = []
    duplicate_assignments = []
    invalid_source_memberships = []
    for product in products:
        pid = product["id"]
        original = set(product.get("category_ids") or [])
        invalid_source_memberships.extend(
            {"product_id": pid, "category_id": source_id}
            for source_id in sorted(original - set(by_source))
        )
        memberships = original.union(card_memberships[pid])
        chosen = set()
        for source_id in memberships:
            category = by_source.get(source_id)
            while category:
                chosen.add(category["key"])
                category = nodes.get(category["parent_key"])
        ordered = [key for key in nodes if key in chosen]
        for key in ordered:
            nodes[key]["product_ids"].append(pid)
        if not ordered:
            unmapped.append(pid)
        top_keys = [key for key in ordered if nodes[key]["parent_key"] is None]
        if len(top_keys) > 1:
            duplicate_assignments.append({"product_id": pid, "categories": top_keys})
        assignments[pid] = ordered

    # Respect the source listing order for directly listed products, then add
    # products discovered in descendant categories and source breadcrumbs.
    for category in nodes.values():
        direct = [card["id"] for card in source[category["source_id"]]["cards"] if card["id"] in product_ids]
        category["product_ids"] = list(dict.fromkeys(direct + category["product_ids"]))

    return categories, nodes, assignments, {
        "unmapped_product_ids": unmapped,
        "duplicate_category_assignments": duplicate_assignments,
        "invalid_source_memberships": invalid_source_memberships,
        "missing_listing_products": missing_listing_products,
        "empty_categories": [c["key"] for c in categories if not c["product_ids"]],
        "empty_subcategories": [c["key"] for c in nodes.values() if c["parent_key"] and not c["product_ids"]],
    }


def main():
    parser = argparse.ArgumentParser(description="Build the modern Dala static catalogue")
    parser.add_argument("--image-mode", choices=IMAGE_MODES, default="primary-local",
                        help="primary-local (default), remote-only, or all-local")
    args = parser.parse_args()
    products = read_json(DATA / "products.json", list)
    assets = read_json(DATA / "assets.json", list)
    source_categories = read_json(DATA / "categories.json", list)
    products = include_listing_products(products, source_categories)
    product_index = read_json(DATA / "product_index.json", dict)
    source_pages = read_json(DATA / "pages.json", list)
    home_source = read_json(DATA / "homepage.json", dict)
    mapping = read_json(CONFIG / "category-mapping.json", dict)
    new = read_json(CONFIG / "new-products.json", dict)
    home = read_json(CONFIG / "homepage-fancy.json", dict)
    site = read_json(CONFIG / "site-fancy.json", dict)
    if not products:
        raise ValueError("products.json is empty")
    ids = [p.get("id") for p in products]
    if any(not isinstance(x, str) or not SOURCE_ID.fullmatch(x) for x in ids) or len(ids) != len(set(ids)):
        raise ValueError("products.json contains invalid or duplicate product IDs")
    validate_config(mapping, new, home, site, products, source_categories)
    categories, category_nodes, assignments, taxonomy_report = build_taxonomy(products, source_categories, product_index, mapping)
    category_menu = build_category_menu(site["category_menu"], categories, category_nodes)
    by_id = {p["id"]: p for p in products}
    featured = next(section for section in home["sections"] if section["type"] == "featured")
    for item in featured["ranges"]:
        if item["destination"] not in category_nodes:
            raise ValueError(f"Unknown category destination for featured range {item['title']}: {item['destination']}")
    diagnostics = {"stripped_content_links": 0, "omitted_internal_content_links": []}
    routes = {
        "home": "index.html", "categories": "categories/index.html",
        "all-products": "all-products/index.html", "new": "new/index.html",
        "search": "search/index.html", "contact": "contact/index.html",
        "about": "about/index.html",
    }
    catalogue_url = site.get("catalogue_url")
    site["logo_url"] = site.get("logo_url") or (home_source.get("logo") or {}).get("remote_url")
    contact_source = next((x for x in source_pages if x.get("url") == "/Contact-Us/"), None)
    about_source = next((x for x in source_pages if x.get("url") == "/About-Dala/"), None)
    warnings = []
    new_section = next(section for section in home["sections"] if section["type"] == "new_products")
    home_new_ids = resolve_home_product_ids(new_section.get("product_ids", new["product_ids"]), by_id, warnings)
    if not catalogue_url:
        warnings.append("Catalogue URL not found in source JSON or configured; catalogue links are non-clickable.")
    if not contact_source:
        warnings.append("No verified contact source page exists; review site-fancy.json contact details.")
    if not about_source:
        warnings.append("No verified About source page exists.")
    if not new["product_ids"]:
        warnings.append("New Products listing page is empty until IDs are curated.")
    if taxonomy_report["unmapped_product_ids"]:
        warnings.append(f"{len(taxonomy_report['unmapped_product_ids'])} products have no source category membership and remain in All Products.")

    listing_only_products = [p for p in products if p.get("source_status") == "listing_only"]
    if listing_only_products:
        warnings.append(f"{len(listing_only_products)} products use source listing cards because detail records are unavailable.")
    if taxonomy_report["missing_listing_products"]:
        warnings.append(f"{len(taxonomy_report['missing_listing_products'])} source listing links have no scraped product detail.")

    env = Environment(loader=FileSystemLoader(ROOT / "templates-fancy"), autoescape=select_autoescape(["html"]))
    env.filters["standard_label"] = standard_label
    temp = Path(tempfile.mkdtemp(prefix=".dist-fancy-", dir=ROOT))
    generated_routes = set()

    def href(current, target):
        return route_href(current, target)

    def logical_route(key):
        if key in routes:
            return routes[key]
        if key in category_nodes:
            return category_nodes[key]["route"]
        raise ValueError(f"Unknown route key {key}")

    def render(route, template, **context):
        if route in generated_routes:
            raise ValueError(f"Duplicate output route {route}")
        generated_routes.add(route)
        page = temp / route
        page.parent.mkdir(parents=True, exist_ok=True)
        root_prefix = route_href(route, "index.html").removesuffix("index.html")
        html = env.get_template(template).render(
            route=route, root_prefix=root_prefix, href=lambda target: href(route, target),
            image_href=lambda value: image_href(route, copied_images.get(value, value)),
            routes=routes, categories=categories, category_menu=category_menu, site=site,
            catalogue_url=catalogue_url, **context)
        page.write_text(html, encoding="utf-8")

    def card(product_id):
        product = by_id[product_id]
        remote = image_url(product)
        return {"id": product_id, "name": product.get("name") or product.get("title") or product_id,
                "image": copied_images.get(remote, remote), "remote_image": remote, "route": PRODUCT_ROUTE(product_id)}

    def listing(route, title, product_ids, category=None, kind="listing", description=""):
        ancestors = []
        parent = category_nodes.get(category["parent_key"]) if category else None
        while parent:
            ancestors.insert(0, parent)
            parent = category_nodes.get(parent["parent_key"])
        active_category = category["key"].split("/")[0] if category else None
        active_child = category["key"].partition("/")[2] if category else None
        subset = list(dict.fromkeys(product_ids))
        render(route, "listing.html", title=title, description=description, kind=kind,
               cards=[card(pid) for pid in subset[:48]], listing_ids=subset,
               listing_json=json.dumps(subset, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"),
               active_category=active_category, active_child=active_child,
               page_categories=categories, current_category=category, category_ancestors=ancestors,
               page_description=f"{title} | Dala product catalogue")

    try:
        copied_images, missing_local_images = copy_cached_images(products, temp, args.image_mode, assets)
        shutil.copytree(STATIC / "css", temp / "css")
        shutil.copytree(STATIC / "js", temp / "js")
        shutil.copytree(STATIC / "images", temp / "images")
        (temp / "data").mkdir()
        search_index = [
            {"id": p["id"], "name": p.get("name") or p.get("title") or p["id"],
             "codes": list(dict.fromkeys(([p["code"]] if p.get("code") else []) + (p.get("product_codes") or []))),
             "categories": [key for key in assignments[p["id"]] if "/" not in key],
             "subcategories": [key for key in assignments[p["id"]] if "/" in key],
             "category_names": [category_nodes[key]["name"] for key in assignments[p["id"]]],
             "description": search_description(p),
             "image": copied_images.get(image_url(p), image_url(p)),
             "remote_image": image_url(p), "route": PRODUCT_ROUTE(p["id"])}
            for p in products
        ]

        def taxonomy_item(category):
            return {"id": category["id"], "name": category["name"], "source_id": category["source_id"],
                    "children": [taxonomy_item(child) for child in category["children"]]}

        taxonomy_data = [taxonomy_item(category) for category in categories]
        (temp / "data" / "search-index.js").write_text(
            "window.DALA_SEARCH_INDEX=" + json.dumps(search_index, ensure_ascii=True, separators=(",", ":")) + ";\n"
            + "window.DALA_CATEGORIES=" + json.dumps(taxonomy_data, ensure_ascii=True, separators=(",", ":")) + ";\n", encoding="utf-8")

        render(routes["home"], "home.html", title="Dala | Product catalogue",
               page_description="Explore Dala products and categories.",
               home=home, new_cards=[card(x) for x in home_new_ids], logical_route=logical_route)
        render(routes["categories"], "categories.html", title="Categories | Dala",
               page_description="Explore Dala product categories.")
        listing(routes["all-products"], "All Products", [p["id"] for p in products], kind="all")
        listing(routes["new"], "New Products", new["product_ids"], kind="new",
                description="Products selected for this collection appear here.")
        listing(routes["search"], "Search Results", [], kind="search")
        for category in category_nodes.values():
            listing(category["route"], category["name"], category["product_ids"],
                    category=category, description=f"Explore {category['name']}.")
        for product in products:
            pid = product["id"]
            tabs = []
            description_html = ""
            for tab in product.get("tabs") or []:
                label = tab.get("label") or ""
                if label.lower() == "related products":
                    continue
                clean = clean_html(tab.get("html"), diagnostics, pid,
                                  lambda url: image_href(PRODUCT_ROUTE(pid), copied_images.get(url, url)))
                if clean.strip():
                    if label.lower() == "description" and not description_html:
                        description_html = clean
                    else:
                        tabs.append({"label": label, "html": clean})
            related = [card(x) for x in dict.fromkeys(product.get("related_product_ids") or [])
                       if x in by_id and x != pid][:12]
            gallery = [{"url": image_href(PRODUCT_ROUTE(pid), copied_images.get(x.get("remote_url"), x.get("remote_url"))),
                        "remote_url": x.get("remote_url"), "alt": x.get("alt_text") or product.get("name", "")}
                       for index, x in enumerate(product.get("gallery") or []) if isinstance(x, dict) and x.get("remote_url")]
            render(PRODUCT_ROUTE(pid), "product.html", product=product, title=f"{product.get('name') or pid} | Dala",
                   page_description=(product.get("summary") or product.get("description") or product.get("name") or "")[:160],
                   gallery=gallery, tabs=tabs, related=related, description_html=description_html,
                   product_categories=[category_nodes[x] for x in assignments[pid]],
                   show_summary=bool(product.get("summary") and product["summary"].strip() != (product.get("description") or "").strip()),
                   related_invalid=[x for x in product.get("related_product_ids") or [] if x not in by_id])
        render(routes["contact"], "contact.html", title="Contact Us | Dala",
               page_description="Dala contact details.", contact=site.get("contact", {}))
        render(routes["about"], "about.html", title="About Dala | Dala",
               page_description="About Dala.", about_html=clean_html((about_source or {}).get("content_html"), diagnostics, "about",
                   lambda url: image_href(routes["about"], copied_images.get(url, url))))

        if DIST.exists():
            if DIST.is_symlink() or DIST.resolve() != ROOT.joinpath("dist-fancy").resolve() or not DIST.is_dir():
                raise ValueError("Refusing to replace unexpected dist-fancy target")
            shutil.rmtree(DIST)
        temp.rename(DIST)
    except Exception:
        if temp.exists() and temp.parent == ROOT and temp.name.startswith(".dist-fancy-"):
            shutil.rmtree(temp)
        raise

    report = {
        "status": "built", "products": len(products), "source_categories": len(source_categories),
        "modern_categories": len(categories), "modern_subcategories": len(category_nodes) - len(categories),
        "pages_generated": len(generated_routes), "routes": sorted(generated_routes),
        "all_products_count": len(products), "new_products_count": len(new["product_ids"]),
        "homepage_new_products_count": len(home_new_ids),
        "listing_only_product_ids": [p["id"] for p in listing_only_products],
        "image_mode": args.image_mode, "local_images_copied": len(copied_images), "missing_local_images": missing_local_images,
        "local_product_images_copied": sum(main_url(p) in copied_images for p in products),
        "missing_image_product_ids": [p["id"] for p in products if not image_url(p)],
        "missing_description_product_ids": [p["id"] for p in products if not p.get("description")],
        "invalid_related_product_ids": [{"product_id": p["id"], "related_id": x} for p in products for x in p.get("related_product_ids") or [] if x not in by_id],
        "stripped_content_links": diagnostics["stripped_content_links"],
        "omitted_internal_content_links": diagnostics["omitted_internal_content_links"],
        **taxonomy_report, "warnings": warnings,
        "untested": ["Remote image and catalogue availability", "Browser visual behavior until browser testing is run"],
    }
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: len(v) if isinstance(v, list) else v for k, v in report.items() if k != "routes"}, indent=2))


if __name__ == "__main__":
    main()
