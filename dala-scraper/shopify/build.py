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


def package_theme():
    data = scan()
    cats = {f"cat{i}": {"type": "category", "settings": {
        "collection": cat["handle"],
        "source_art": "clay.jpg" if cat["key"] == "clay-dough" else f"category-{cat['key']}.svg",
    }} for i, cat in enumerate(c for c in data["collections"][:-2] if not c["parent"])}
    home_tiles = section("categories", all_url=ALL)
    home_tiles.update(blocks=cats, block_order=list(cats))
    category_index = section("categories", heading="Categories", copy="Explore Dala products by type.")
    category_index.update(blocks=cats, block_order=list(cats))
    template("index", {
        "hero": section("hero", link=ALL),
        "categories": home_tiles,
        "banner": section("promo", link=ALL),
        "featured": section("featured", collections=["dala-paint", "dala-craft", "dala-drawing"]),
        "digital": section("catalogue-link", link=CATALOGUE),
    })
    template("list-collections", {"categories": category_index})
    template("product", {"main": section("product", all_url=ALL)})
    template("collection", {"main": section("listing", menu="dala-catalogue")})
    template("collection.new", {"main": section("listing", menu="dala-catalogue",
                                               empty="New products will appear here when selected.")})
    template("search", {"main": section("listing", menu="dala-catalogue", index_collection="all")})
    for name in ("page", "cart", "password", "404"):
        template(name, {"main": section(name)})
    header = section("header", menu="dala-catalogue")
    write_theme("sections/header-group.json", dict(type="header", name="Header",
                                                  sections={"header": header}, order=["header"]))
    footer = section("footer")
    footer["blocks"] = {
        "explore": {"type": "column", "settings": {"heading": "Explore", "menu": "dala-footer-explore"}},
        "information": {"type": "column", "settings": {"heading": "Information", "menu": "dala-footer-info"}},
        "contact": {"type": "column", "settings": {
            "heading": "Contact", "email": "kevin@dala.co.za", "phone": "+ 27 (0)21 557 8003",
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
    ])
    write_theme("config/settings_data.json", {"current": {"catalogue_mode": True}, "presets": {}})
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
