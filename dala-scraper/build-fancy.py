"""Build the independent, file-compatible Dala catalogue."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import tempfile
from collections import defaultdict
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from jinja2 import Environment, FileSystemLoader, select_autoescape
from product_images import IMAGE_MODES, copy_cached_images, main_url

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


def validate_config(mapping, new, home, site, products, source_categories):
    product_ids = {p["id"] for p in products}
    source_ids = {c["id"] for c in source_categories if c.get("type") == "category"}
    categories = mapping.get("categories")
    if not isinstance(categories, list) or not categories:
        raise ValueError("category-mapping.json needs a nonempty categories array")
    fallback = mapping.get("fallback")
    if not isinstance(fallback, dict):
        raise ValueError("category-mapping.json needs fallback")
    require_slug(fallback.get("id"), "fallback.id")
    asset(fallback.get("image"), "fallback.image")
    routes = set()
    for category in [*categories, fallback]:
        cid = require_slug(category.get("id"), "category.id")
        if cid in routes:
            raise ValueError(f"Duplicate category slug {cid}")
        routes.add(cid)
        if not isinstance(category.get("name"), str) or not category["name"].strip():
            raise ValueError(f"Category {cid} needs a name")
        asset(category.get("image"), f"category {cid} image")
        children = category.get("children", [])
        if not isinstance(children, list):
            raise ValueError(f"category {cid} children must be an array")
        child_ids = set()
        for child in children:
            subid = require_slug(child.get("id"), f"category {cid} child ID")
            if subid in child_ids:
                raise ValueError(f"Duplicate subcategory {cid}/{subid}")
            child_ids.add(subid)
            if not isinstance(child.get("name"), str) or not child["name"].strip():
                raise ValueError(f"Subcategory {cid}/{subid} needs a name")
        for item in [category, *children]:
            ids = item.get("source_category_ids", [])
            if not isinstance(ids, list) or not all(isinstance(x, str) and SOURCE_ID.fullmatch(x) for x in ids):
                raise ValueError(f"Invalid source_category_ids in {cid}")
            invalid = set(ids) - source_ids
            if invalid:
                raise ValueError(f"Unknown or project category IDs in {cid}: {sorted(invalid)}")
    overrides = mapping.get("product_overrides", {})
    if not isinstance(overrides, dict):
        raise ValueError("product_overrides must be an object")
    for pid, assignments in overrides.items():
        if pid not in product_ids or not isinstance(assignments, list):
            raise ValueError(f"Invalid product override for {pid}")
        for assignment in assignments:
            parts = assignment.split("/") if isinstance(assignment, str) else []
            category = next((c for c in [*categories, fallback] if c["id"] == parts[0]), None) if parts else None
            if not category or len(parts) > 2 or (len(parts) == 2 and parts[1] not in {c["id"] for c in category.get("children", [])}):
                raise ValueError(f"Invalid override assignment {assignment!r}")
    new_ids = new.get("product_ids")
    if not isinstance(new_ids, list) or len(set(new_ids)) != len(new_ids) or set(new_ids) - product_ids:
        raise ValueError("new-products.json must contain unique, known product_ids")
    sections = home.get("sections")
    if not isinstance(sections, list) or [s.get("type") for s in sections] != list(allowed_order := ("hero", "categories", "new_products", "banner", "featured", "catalogue")):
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
            if not isinstance(section.get("product_ids"), list) or set(section["product_ids"]) - product_ids:
                raise ValueError("featured product_ids must be known IDs")
            if not isinstance(section.get("category_ids"), list) or set(section["category_ids"]) - routes:
                raise ValueError("featured category_ids must be known slugs")
    external_url(site.get("catalogue_url"), "catalogue_url")
    external_url(site.get("logo_url"), "logo_url")
    asset(site.get("logo_image"), "logo_image")
    asset(site.get("favicon_image"), "favicon_image")
    asset(site.get("footer_logo_image"), "footer_logo_image")
    nav = site.get("navigation")
    if not isinstance(nav, list) or not nav or any(x.get("route") not in {"new", "categories", "all-products", "catalogue", "contact"} for x in nav):
        raise ValueError("site-fancy.json navigation contains invalid routes")


def build_taxonomy(products, source_categories, mapping):
    source = {c["id"]: c for c in source_categories if c.get("type") == "category"}
    categories = [dict(x) for x in mapping["categories"]] + [dict(mapping["fallback"], children=[], source_category_ids=[])]
    fallback_id = mapping["fallback"]["id"]
    all_keys = {c["id"]: c for c in categories}
    for category in categories:
        category["route"] = f"category/{category['id']}/index.html"
        category["product_ids"] = []
        category["children"] = [dict(child) for child in category.get("children", [])]
        for child in category["children"]:
            child["route"] = f"category/{category['id']}/{child['id']}/index.html"
            child["product_ids"] = []

    def ancestors(category_id):
        found, seen = set(), set()
        while category_id in source and category_id not in seen:
            seen.add(category_id)
            found.add(category_id)
            category_id = source[category_id].get("parent_id")
        return found

    assignments = {}
    unmapped = []
    duplicate_assignments = []
    invalid_source_memberships = []
    for product in products:
        original = product.get("category_ids") or []
        invalid_source_memberships.extend({"product_id": product["id"], "category_id": x} for x in original if x not in source)
        memberships = set().union(*(ancestors(x) for x in original))
        chosen = set()
        for category in categories[:-1]:
            category_match = bool(memberships.intersection(category.get("source_category_ids", [])))
            child_matches = [child for child in category["children"] if memberships.intersection(child.get("source_category_ids", []))]
            if category_match or child_matches:
                chosen.add(category["id"])
                category["product_ids"].append(product["id"])
                for child in child_matches:
                    child["product_ids"].append(product["id"])
        for assignment in mapping.get("product_overrides", {}).get(product["id"], []):
            parts = assignment.split("/")
            category = all_keys[parts[0]]
            if category["id"] not in chosen:
                category["product_ids"].append(product["id"])
                chosen.add(category["id"])
            if len(parts) == 2:
                child = next(x for x in category["children"] if x["id"] == parts[1])
                child["product_ids"].append(product["id"])
        if not chosen:
            chosen.add(fallback_id)
            all_keys[fallback_id]["product_ids"].append(product["id"])
            unmapped.append(product["id"])
        if len(chosen) > 1:
            duplicate_assignments.append({"product_id": product["id"], "categories": sorted(chosen)})
        assignments[product["id"]] = sorted(chosen)
    for category in categories:
        category["product_ids"] = list(dict.fromkeys(category["product_ids"]))
        for child in category["children"]:
            child["product_ids"] = list(dict.fromkeys(child["product_ids"]))
    return categories, assignments, {
        "unmapped_product_ids": unmapped,
        "duplicate_category_assignments": duplicate_assignments,
        "invalid_source_memberships": invalid_source_memberships,
        "empty_categories": [c["id"] for c in categories if not c["product_ids"]],
        "empty_subcategories": [f"{c['id']}/{x['id']}" for c in categories for x in c["children"] if not x["product_ids"]],
    }


def main():
    parser = argparse.ArgumentParser(description="Build the modern Dala static catalogue")
    parser.add_argument("--image-mode", choices=IMAGE_MODES, default="primary-local",
                        help="primary-local (default), remote-only, or all-local")
    args = parser.parse_args()
    products = read_json(DATA / "products.json", list)
    assets = read_json(DATA / "assets.json", list)
    source_categories = read_json(DATA / "categories.json", list)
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
    categories, assignments, taxonomy_report = build_taxonomy(products, source_categories, mapping)
    by_id = {p["id"]: p for p in products}
    category_by_id = {c["id"]: c for c in categories}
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
    if not catalogue_url:
        warnings.append("Catalogue URL not found in source JSON or configured; catalogue links are non-clickable.")
    if not contact_source:
        warnings.append("No verified contact source page exists; review site-fancy.json contact details.")
    if not about_source:
        warnings.append("No verified About source page exists.")
    if not new["product_ids"]:
        warnings.append("New products collection is empty until IDs are curated.")
    if not any(s.get("product_ids") for s in home["sections"] if s["type"] == "featured"):
        warnings.append("Featured products are not curated; featured category links are used.")
    if taxonomy_report["unmapped_product_ids"]:
        warnings.append(f"{len(taxonomy_report['unmapped_product_ids'])} products use the fallback category.")

    env = Environment(loader=FileSystemLoader(ROOT / "templates-fancy"), autoescape=select_autoescape(["html"]))
    temp = Path(tempfile.mkdtemp(prefix=".dist-fancy-", dir=ROOT))
    generated_routes = set()

    def href(current, target):
        return route_href(current, target)

    def logical_route(key):
        if key in routes:
            return routes[key]
        if key in category_by_id:
            return category_by_id[key]["route"]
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
            routes=routes, categories=categories, site=site,
            catalogue_url=catalogue_url, **context)
        page.write_text(html, encoding="utf-8")

    def card(product_id):
        product = by_id[product_id]
        remote = image_url(product)
        return {"id": product_id, "name": product.get("name") or product.get("title") or product_id,
                "image": copied_images.get(remote, remote), "remote_image": remote, "route": PRODUCT_ROUTE(product_id)}

    def listing(route, title, product_ids, active_category=None, active_child=None, kind="listing", description="", js_ids=None):
        page_categories = [c for c in categories if c["product_ids"]]
        current = category_by_id.get(active_category)
        chips = current["children"] if current else []
        subset = list(dict.fromkeys(product_ids))
        payload_ids = list(dict.fromkeys(js_ids if js_ids is not None else product_ids))
        render(route, "listing.html", title=title, description=description, kind=kind,
               cards=[card(pid) for pid in subset[:48]], listing_ids=subset,
               listing_json=json.dumps(payload_ids, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"),
               active_category=active_category, active_child=active_child,
               page_categories=page_categories, chips=chips,
               page_description=f"{title} | Dala product catalogue")

    try:
        copied_images, missing_local_images = copy_cached_images(products, temp, args.image_mode, assets)
        shutil.copytree(STATIC / "css", temp / "css")
        shutil.copytree(STATIC / "js", temp / "js")
        shutil.copytree(STATIC / "images", temp / "images")
        (temp / "data").mkdir()
        subcategory_assignments = defaultdict(list)
        for category in categories:
            for child in category["children"]:
                for pid in child["product_ids"]:
                    subcategory_assignments[pid].append(f"{category['id']}/{child['id']}")
        search_index = [
            {"id": p["id"], "name": p.get("name") or p.get("title") or p["id"],
             "codes": list(dict.fromkeys(([p["code"]] if p.get("code") else []) + (p.get("product_codes") or []))),
             "categories": assignments[p["id"]],
             "subcategories": subcategory_assignments[p["id"]],
             "category_names": [category_by_id[x]["name"] for x in assignments[p["id"]]],
             "description": search_description(p),
             "image": copied_images.get(image_url(p), image_url(p)),
             "remote_image": image_url(p), "route": PRODUCT_ROUTE(p["id"])}
            for p in products
        ]
        taxonomy_data = [{"id": c["id"], "name": c["name"],
                          "children": [{"id": x["id"], "name": x["name"]} for x in c["children"] if x["product_ids"]]}
                         for c in categories if c["product_ids"]]
        (temp / "data" / "search-index.js").write_text(
            "window.DALA_SEARCH_INDEX=" + json.dumps(search_index, ensure_ascii=True, separators=(",", ":")) + ";\n"
            + "window.DALA_CATEGORIES=" + json.dumps(taxonomy_data, ensure_ascii=True, separators=(",", ":")) + ";\n", encoding="utf-8")

        render(routes["home"], "home.html", title="Dala | Product catalogue",
               page_description="Explore Dala products and categories.",
               home=home, new_cards=[card(x) for x in new["product_ids"][:12]],
               featured_cards={s["title"]: [card(x) for x in s.get("product_ids", [])] for s in home["sections"] if s["type"] == "featured"},
               category_by_id=category_by_id, logical_route=logical_route)
        render(routes["categories"], "categories.html", title="Categories | Dala",
               page_description="Explore Dala product categories.")
        listing(routes["all-products"], "All Products", [p["id"] for p in products], kind="all")
        listing(routes["new"], "New Products", new["product_ids"], kind="new",
                description="Products selected for this collection appear here.")
        listing(routes["search"], "Search Results", [], kind="search")
        for category in categories:
            if not category["product_ids"]:
                continue
            listing(category["route"], category["name"], category["product_ids"],
                    active_category=category["id"], description=f"Explore {category['name']}.")
            for child in category["children"]:
                if child["product_ids"]:
                    listing(child["route"], child["name"], child["product_ids"],
                            active_category=category["id"], active_child=child["id"],
                            description=f"{category['name']} / {child['name']}", js_ids=category["product_ids"])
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
                   product_categories=[category_by_id[x] for x in assignments[pid]],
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
        "modern_categories": len(categories), "modern_subcategories": sum(len(c["children"]) for c in categories),
        "pages_generated": len(generated_routes), "routes": sorted(generated_routes),
        "all_products_count": len(products), "new_products_count": len(new["product_ids"]),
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
