"""Generate the independent static website from extracted JSON."""
from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader, select_autoescape
from product_images import IMAGE_MODES, copy_cached_images, main_url

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
DIST = ROOT / "dist"


def load(name, default):
    path = DATA / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def output_path(url):
    path = urlsplit(url).path.strip("/")
    return DIST / path / "index.html" if path else DIST / "index.html"


def relative_target(value, page_path):
    parsed = urlsplit(value)
    target = parsed.path.lstrip("/")
    destination = DIST / target
    if parsed.path.endswith("/") or not destination.suffix:
        destination = destination / "index.html"
    relative = Path(os.path.relpath(destination, page_path.parent)).as_posix()
    return relative + ("?" + parsed.query if parsed.query else "") + ("#" + parsed.fragment if parsed.fragment else "")


def file_ready_html(html, page_path, copied_images=None):
    soup = BeautifulSoup(html, "html.parser")
    copied_images = copied_images or {}
    for tag in soup.find_all(True):
        if tag.name == "img":
            remote = tag.get("src")
            if remote in copied_images:
                tag["src"] = "/" + copied_images[remote]
                tag["data-remote-src"] = remote
        for attr in ("href", "src", "action"):
            value = tag.get(attr)
            if value and value.startswith("/") and not value.startswith("//"):
                tag[attr] = relative_target(value, page_path)
    return str(soup)


def main():
    parser = argparse.ArgumentParser(description="Build the original Dala static site")
    parser.add_argument("--image-mode", choices=IMAGE_MODES, default="primary-local",
                        help="primary-local (default), remote-only, or all-local")
    args = parser.parse_args()
    home = load("homepage", {})
    index = load("product_index", {})
    categories = load("categories", [])
    products = load("products", [])
    assets = load("assets", [])
    projects = load("projects", [])
    pages = load("pages", [])
    nav = load("navigation", [])
    records = [x for x in [home, index] if x] + categories + products + projects + pages
    if not records:
        raise SystemExit("No extracted data found. Run python scrape.py first.")
    available = {r["url"] for r in records}
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]))
    if DIST.exists():
        shutil.rmtree(DIST)
    copied_images, missing_images = copy_cached_images(products, DIST, args.image_mode, assets)
    main_images = {p["id"]: main_url(p) for p in products}
    def product_image(product_id, fallback):
        main = main_images.get(product_id)
        return main if main in copied_images else fallback
    env.globals.update(nav=nav, available=available, product_image=product_image,
                       logo=(home.get("logo") or {}).get("remote_url", "https://www.dala.co.za/images/logo.png"))
    (DIST / "css").mkdir(parents=True)
    (DIST / "js").mkdir(parents=True)
    shutil.copy2(ROOT / "static" / "css" / "site.css", DIST / "css" / "site.css")
    shutil.copy2(ROOT / "static" / "js" / "site.js", DIST / "js" / "site.js")
    template_for = {"home": "home.html", "product_index": "product_index.html", "category": "category.html", "project_category": "category.html", "product": "detail.html", "project": "project.html", "page": "page.html"}
    for record in records:
        path = output_path(record["url"])
        path.parent.mkdir(parents=True, exist_ok=True)
        html = env.get_template(template_for[record["type"]]).render(item=record, home=home)
        path.write_text(file_ready_html(html, path, copied_images), encoding="utf-8")
    search_path = DIST / "search" / "index.html"
    search_path.parent.mkdir(parents=True, exist_ok=True)
    search = [{"name": p["name"], "url": p["url"],
               "image": {"remote_url": product_image(p["id"], p["gallery"][0]["remote_url"]),
                         "fallback_url": p["gallery"][0]["remote_url"]}
               if p.get("gallery") else None,
               "description": p.get("description", "")[:240]} for p in products]
    for product in search:
        product["url"] = relative_target(product["url"], search_path)
        if product["image"] and product["image"]["remote_url"] in copied_images:
            product["image"]["remote_url"] = relative_target("/" + copied_images[product["image"]["remote_url"]], search_path)
    search_html = env.get_template("search.html").render(item={"title": "Search Results", "url": "/search/"}, home=home)
    search_html = file_ready_html(search_html, search_path, copied_images)
    inline_data = json.dumps(search, ensure_ascii=False).replace("<", "\\u003c")
    search_html = search_html.replace("</body>", f"<script>window.DALA_SEARCH_INDEX = {inline_data};</script></body>")
    search_path.write_text(search_html, encoding="utf-8")
    report = {"pages_generated": len(records) + 1, "products": len(products), "categories": len(categories), "projects": len(projects), "missing_homepage": not bool(home), "missing_product_index": not bool(index),
              "image_mode": args.image_mode, "local_images_copied": len(copied_images), "missing_local_images": missing_images,
              "local_product_images_copied": sum(main_url(p) in copied_images for p in products)}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "build.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: len(value) if isinstance(value, list) else value for key, value in report.items()}, indent=2))


if __name__ == "__main__":
    main()
