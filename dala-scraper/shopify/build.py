"""Package the editable Dala theme and prepare native Shopify bulk records."""
import argparse
from html import escape
import json
from pathlib import Path
import re
import shutil
from zipfile import ZipFile, ZIP_DEFLATED

from migrate import HERE, SOURCE, dump, local_path, safe_file, scan

THEME = HERE / "theme"
CATALOGUE = "https://indd.adobe.com/view/4cfe9dd9-c1e6-4bd5-8273-4237b3a3384f"
ALL = "/collections/all"
NAMESPACE = "dala"


def write_theme(relative, value):
    file = THEME / relative
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def section(kind, **settings):
    return {"type": f"dala-{kind}", "settings": settings}


def template(name, entries):
    write_theme(f"templates/{name}.json", {"sections": entries, "order": list(entries)})


def shop_image(path):
    return f"shopify://shop_images/dala-sync-{Path(path).name}" if path else None


def category_label(name):
    if name.isupper():
        name = name.title().replace(" And ", " and ")
        name = re.sub(r"\b(?:Eva|Diy|Sa|Abc|Eco|Xl)\b", lambda match: match.group().upper(), name)
    return re.sub(r"(?<=\d)(?:PCS|Pcs)\b", "pcs", name)


def with_blocks(entry, blocks):
    return {**entry, "blocks": blocks, "block_order": list(blocks)}


def package_theme():
    data = scan()
    config = HERE.parent / "config-fancy"
    site = json.loads((config / "site-fancy.json").read_text(encoding="utf-8"))
    home = json.loads((config / "homepage-fancy.json").read_text(encoding="utf-8"))["sections"]
    category_config = json.loads((config / "category-mapping.json").read_text(encoding="utf-8"))["categories"]
    category_images = {entry["id"]: entry["image"] for entry in category_config}
    categories = data["collections"][:-2]
    roots = [category for category in categories if category["parent"] is None]

    def category_tiles(index=False):
        return {f"cat{i}": {"type": "category", "settings": {
            "collection": cat["handle"], "image": shop_image(category_images[cat["key"]]),
            "label": category_label(cat["title"]) if index else cat["title"],
        }} for i, cat in enumerate(roots)}

    def destination(key):
        if key == "all-products":
            return ALL
        if key == "categories":
            return "/collections"
        if key == "new":
            return "/collections/dala-new"
        return "/collections/dala-" + key.replace("/", "-") if key else None

    entries = {}
    for item in home:
        if not item.get("enabled", True):
            continue
        kind = item["type"]
        if kind in ("hero", "banner"):
            settings = dict(desktop=shop_image(item.get("image")), mobile=shop_image(item.get("mobile_image")),
                            heading=item.get("title"), link=destination(item.get("link")), button=item.get("link_label"))
            if kind == "hero":
                settings["eyebrow"] = item.get("eyebrow")
            entries[kind] = section("hero" if kind == "hero" else "promo", **{k: v for k, v in settings.items() if v is not None})
        elif kind == "categories":
            entries[kind] = with_blocks(section("categories", heading=item["title"], all_url=ALL), category_tiles())
        elif kind == "new_products":
            blocks = {f"p{i}": {"type": "product", "settings": {"product": pid}}
                      for i, pid in enumerate(item["product_ids"])}
            entries[kind] = with_blocks(section("new-products", heading=item["title"]), blocks)
        elif kind == "featured":
            blocks = {f"range{i}": {"type": "range", "settings": {
                "image": shop_image(entry["image"]), "title": entry["title"], "link": destination(entry["destination"]),
            }} for i, entry in enumerate(item["ranges"])}
            entries[kind] = with_blocks(section("featured", heading=item["title"]), blocks)
        elif kind == "catalogue":
            entries["digital"] = section("catalogue-link", heading=item["title"], copy=item["description"],
                                         button="View catalogue", cover=shop_image(item["image"]), link=site["catalogue_url"])
    template("index", entries)
    category_index = with_blocks(section("categories", heading="Categories", copy="Explore Dala products by type."), category_tiles(True))
    template("list-collections", {"categories": category_index})
    template("product", {"main": section("product", all_url=ALL)})
    template("collection", {"main": section("listing", menu="dala-catalogue")})
    template("collection.new", {"main": section("listing", menu="dala-catalogue",
                                               empty="New products will appear here when selected.")})
    template("search", {"main": section("listing", menu="dala-catalogue", index_collection="all")})
    contact = site["contact"]
    template("page", {"main": section("page", email=contact["email"],
                                     business_hours="\n".join(contact["business_hours"]),
                                     physical_address="\n".join(contact["physical_address"]),
                                     postal_address="\n".join(contact["postal_address"]))})
    for name in ("cart", "password", "404"):
        template(name, {"main": section(name)})
    header = section("header", menu="dala-catalogue", logo=shop_image(site["logo_image"]))
    write_theme("sections/header-group.json", dict(type="header", name="Header",
                                                  sections={"header": header}, order=["header"]))
    footer = section("footer", logo=shop_image(site["footer_logo_image"]), copyright="© 2027 Dala, All rights reserved.",
                     credit="EvenSoft", credit_url="https://evensoft.co.za/")
    footer["blocks"] = {
        "explore": {"type": "column", "settings": {"heading": "Explore", "menu": "dala-footer-explore"}},
        "information": {"type": "column", "settings": {"heading": "Information", "menu": "dala-footer-info"}},
        "contact": {"type": "column", "settings": {
            "heading": "Contact", "email": site["contact"]["email"],
        }},
    }
    footer["block_order"] = list(footer["blocks"])
    write_theme("sections/footer-group.json", dict(type="footer", name="Footer",
                                                  sections={"footer": footer}, order=["footer"]))
    write_theme("config/settings_schema.json", [
        {"name": "theme_info", "theme_name": "Dala 3.0 Catalogue", "theme_author": "Dala", "theme_version": "1.0.0",
         "theme_support_email": "kevin@dala.co.za",
         "theme_documentation_url": "https://help.shopify.com/en/manual/online-store/themes/customizing-themes"},
        {"name": "Catalogue Mode", "settings": [
            {"type": "checkbox", "id": "catalogue_mode", "label": "Enable Catalogue Mode", "default": True,
             "info": "Hides prices and purchasing controls. Keep inventory at zero while showcasing products."},
        ]},
        {"name": "Branding", "settings": [{"type": "image_picker", "id": "favicon", "label": "Favicon"}]},
    ])
    write_theme("config/settings_data.json", {"current": {"catalogue_mode": True, "favicon": shop_image(site["favicon_image"])}, "presets": {}})
    taxonomy = [[cat["key"], category_label(cat["title"]), cat["parent"]] for cat in categories]
    (THEME / "assets/dala-taxonomy.js").write_text(
        "const dalaTaxonomy = " + json.dumps(taxonomy, ensure_ascii=False, separators=(",", ":"))
        + ".map(([key,title,parent]) => ({key,title,parent,handle:'dala-'+key.replaceAll('/','-')}));\n"
        + "const dalaCategoryByKey = new Map(dalaTaxonomy.map(item => [item.key, item]));\n"
        + "const dalaCategoryByHandle = new Map(dalaTaxonomy.map(item => [item.handle, item]));\n"
        + "function dalaCategoryURL(key) { return '/collections/' + dalaCategoryByKey.get(key).handle; }\n",
        encoding="utf-8",
    )
    write_theme("locales/en.default.json", {})
    for stylesheet in ("theme.css", "site.css"):
        shutil.copyfile(SOURCE / "css" / stylesheet, THEME / "assets" / f"dala-{stylesheet}")
    with (THEME / "assets/dala-site.css").open("a", encoding="utf-8") as file:
        file.write("""
.section-wrap .category-tiles--index { margin-top: 0; }
.load-more-wrap { display: flex; justify-content: center; margin-top: 42px; }
.suggestion[aria-selected=true] { background: var(--page); }
.browse-meta form { display: flex; align-items: center; gap: 8px; }
.search-sort { display: none; align-items: center; gap: 8px; }
[data-search-ready=true] .search-sort { display: flex; }
[data-search-ready=true] .browse-meta [data-native-search] { display: none; }
.load-more-wrap:has([hidden]) { display: none; }
""")
    output = HERE / "dala-theme.zip"
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for folder in ("assets", "config", "layout", "locales", "sections", "snippets", "templates"):
            for file in sorted((THEME / folder).iterdir()):
                if file.suffix in {".json", ".liquid", ".js", ".css"} and not file.is_symlink():
                    archive.write(file, file.relative_to(THEME).as_posix())
    print(output.name, output.stat().st_size)


def rewrite_html(fragment, route, routes, media):
    def reference(match):
        attr, quote, value = match.groups()
        source = local_path(route, value)
        if source in routes:
            return f'{attr}={quote}{routes[source]}{quote}'
        if source and attr == "src":
            base = Path(source).name
            if base in media and media[base].get("url"):
                return f'{attr}={quote}{escape(media[base]["url"], quote=True)}{quote}'
            if base in media:
                ext = Path(base).suffix.lower()
                folder = "files"
                # Native media URLs for embedded source images are collected after processing.
                raise ValueError(f"No Shopify CDN URL for {base} ({folder}, {ext})")
        return match.group(0)
    fragment = re.sub(r'\sdata-(?:remote-src|gallery-remote)="[^"]*"', "", fragment)
    return re.sub(r'\b(href|src)=(["\'])(.*?)\2', reference, fragment)


def metafield(key, kind, value):
    return {"namespace": NAMESPACE, "key": key, "type": kind, "value": value}


def valid_gtin(value):
    if len(value) not in (8, 12, 13, 14) or not value.isascii() or not value.isdigit():
        return False
    total = sum(int(digit) * (3 if position % 2 else 1)
                for position, digit in enumerate(reversed(value)))
    return total % 10 == 0


def build_products(source, state, output):
    products = source["products"]
    collection_ids = state["collections"]
    location = state["location"]
    media = state["media"]
    records = []
    invalid_barcodes = []
    for product in products:
        pid = product["id"]
        categories = product["collections"]
        variants = product["variants"]
        codes = list(variants)
        option = "Product code" if len(codes) > 1 else "Title"
        options = codes if len(codes) > 1 else ["Default Title"]
        variant_records = []
        for i, name in enumerate(options):
            sku = codes[i] if codes else None
            variant = {"position": i + 1, "price": "0.00", "inventoryPolicy": "DENY",
                       "inventoryItem": {"tracked": True}, "optionValues": [{"optionName": option, "name": name}]}
            if location:
                variant["inventoryQuantities"] = [{"locationId": location, "name": "available", "quantity": 0}]
            if sku:
                variant["inventoryItem"]["sku"] = sku
                barcode = variants[sku]
                if barcode and valid_gtin(barcode):
                    kind = "EAN" if len(barcode) in (8, 13) else ("UPC" if len(barcode) == 12 else "GTIN")
                    variant["barcodes"] = [{"type": kind, "value": barcode}]
                elif barcode:
                    invalid_barcodes.append({"product": pid, "sku": sku, "barcode": barcode})
            variant_records.append(variant)
        gallery = list(dict.fromkeys(img["file"] for img in product["gallery"]))
        description = rewrite_html(product["description"], product["route"], source["routes"], media)
        details = [
            {"title": d["title"], "body": rewrite_html(d["body"], product["route"], source["routes"], media)}
            for d in product["details"]
        ]
        metadata = [metafield("source_id", "single_line_text_field", pid)]
        if product["summary"]:
            metadata.append(metafield("summary", "multi_line_text_field", product["summary"]))
        if product["displayed_codes"]:
            metadata.append(metafield("codes", "list.single_line_text_field", dump(product["displayed_codes"])))
        if product["sizes"]:
            metadata.append(metafield("sizes", "list.single_line_text_field", dump(product["sizes"])))
        if details:
            metadata.append(metafield("details", "json", dump(details)))
        record = {"input": {
            "title": product["title"], "handle": pid, "descriptionHtml": description,
            "status": "ACTIVE", "collections": [collection_ids[c] for c in categories],
            "tags": [c["title"] for c in source["collections"][:-2] if c["key"] in categories],
            "metafields": metadata, "files": [{"id": media[name]["id"]} for name in gallery],
            "productOptions": [{"name": option, "position": 1, "values": [{"name": o} for o in options]}],
            "variants": variant_records,
        }}
        records.append(record)
    output.write_text("".join(dump(r) + "\n" for r in records), encoding="utf-8")
    (HERE / "barcode-audit.json").write_text(json.dumps(invalid_barcodes, indent=2) + "\n", encoding="utf-8")
    print(dump({"products": len(records), "variants": sum(len(r["input"]["variants"]) for r in records),
                "products_with_multiple_skus": sum(len(r["input"]["variants"]) > 1 for r in records),
                "media_references": sum(len(r["input"]["files"]) for r in records)}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("theme", "products", "pages", "embedded", "relationships"))
    parser.add_argument("--output", default=".products.jsonl")
    args = parser.parse_args()
    if args.action == "theme":
        package_theme()
        return
    data = scan()
    if args.action == "relationships":
        print(dump({p["id"]: p["related"] for p in data["products"] if p["related"]}))
    elif args.action == "embedded":
        paths = set()
        for p in data["products"]:
            for body in [p["description"], *(d["body"] for d in p["details"])]:
                for src in re.findall(r'\bsrc="([^"]+)"', body):
                    path = local_path(p["route"], src)
                    if path:
                        paths.add(Path(path).name)
        print(dump(sorted(paths)))
    elif args.action == "products":
        state = json.loads((HERE / ".shopify-state.json").read_text(encoding="utf-8"))
        build_products(data, state, safe_file(HERE, args.output))
    else:
        for page in data["pages"]:
            page["body"] = rewrite_html(page["body"], page["route"], data["routes"], {})
        print(dump(data["pages"]))


if __name__ == "__main__":
    main()
