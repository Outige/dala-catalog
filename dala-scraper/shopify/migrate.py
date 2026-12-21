"""Build the Dala migration from dist-fancy and transfer Shopify staged files."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from html import escape, unescape
from html.parser import HTMLParser
import json
import mimetypes
from pathlib import Path
import posixpath
import re
import sys
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "dist-fancy"
MIME = {".jsonl": "text/jsonl", ".svg": "image/svg+xml", ".zip": "application/zip"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".avif", ".bmp", ".ico"}
BLOCKED = {"private", ".env"}


def safe_file(root, relative):
    relative = Path(relative)
    if relative.is_absolute() or ".." in relative.parts or BLOCKED.intersection(relative.parts):
        raise ValueError(f"Out of scope: {relative}")
    if relative.suffix.lower() in {".pem", ".key", ".csv", ".xls", ".xlsx", ".xlsm"}:
        raise ValueError(f"Out of scope: {relative}")
    if any(relative.parts[i:i + 2] == ("data", "confidential") for i in range(len(relative.parts))):
        raise ValueError(f"Out of scope: {relative}")
    path = root / relative
    if path.resolve() != path:
        raise ValueError(f"Unexpected symbolic link: {relative}")
    return path


def source_text(relative):
    return safe_file(SOURCE, relative).read_text(encoding="utf-8")


def find(pattern, text, default=""):
    match = re.search(pattern, text, re.S)
    return match.group(1) if match else default


def plain(text):
    return unescape(re.sub(r"<[^>]+>", "", text)).strip()


def local_path(route, url):
    parsed = urlsplit(url)
    if parsed.scheme or parsed.netloc or not parsed.path:
        return None
    return posixpath.normpath(posixpath.join(posixpath.dirname(route), unquote(parsed.path)))


def collection_handle(route):
    if route == "all":
        return "all"
    return "dala-" + route.replace("/", "-")


class Tags(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def scan():
    index, categories = [
        json.loads(find(r"window\." + key + r"=(.*?);\s*$", line))
        for key, line in zip(
            ("DALA_SEARCH_INDEX", "DALA_CATEGORIES"),
            source_text("data/search-index.js").splitlines(),
        )
    ]
    ids = [row["id"] for row in index]
    details_dir = safe_file(SOURCE, "products")
    actual = {p.name for p in details_dir.iterdir() if re.fullmatch(r"[a-f0-9]{16}", p.name)}
    if len(set(ids)) != len(ids) or set(ids) != actual:
        raise ValueError("The source index and product detail routes do not match.")
    products = []
    files = {}
    missing = []
    link_issues = []
    all_routes = {"index.html": "/", "all-products/index.html": "/collections/all",
                  "new/index.html": "/collections/dala-new", "categories/index.html": "/collections",
                  "about/index.html": "/pages/about", "contact/index.html": "/pages/dala-contact",
                  "search/index.html": "/search"}
    collections = []
    for item in categories:
        top = item["id"]
        for key, name, parent in [(top, item["name"], None)] + [
            (top + "/" + child["id"], child["name"], top) for child in item["children"]
        ]:
            route = f"category/{key}/index.html"
            all_routes[route] = "/collections/" + collection_handle(key)
            content = source_text(route)
            count = int(find(r'id="matching-count">(\d+)', content))
            members = [r["id"] for r in index if key in r["categories" if parent is None else "subcategories"]]
            member_set = set(members)
            listing = json.loads(find(r'<script id="listing-ids" type="application/json">(.*?)</script>', content))
            members = [pid for pid in listing if pid in member_set]
            if len(members) != count or set(members) != member_set:
                raise ValueError(f"{key}: expected {count}, extracted {len(members)}")
            description = find(r'<div class="page-intro">.*?<p>(.*?)</p>', content)
            collections.append(dict(key=key, parent=parent, title=name, handle=collection_handle(key),
                                    members=members, description=description))
    for row in index:
        all_routes[row["route"]] = "/products/" + row["id"]
    for key, route in [("all", "all-products/index.html"), ("new", "new/index.html")]:
        content = source_text(route)
        title = plain(find(r"<h1>(.*?)</h1>", content))
        description = find(r'<div class="page-intro">.*?<p>(.*?)</p>', content)
        count = int(find(r'id="matching-count">(\d+)', content))
        members = json.loads(find(r'<script id="listing-ids" type="application/json">(.*?)</script>', content))
        if count != len(members) or len(members) != len(set(members)) or not set(members).issubset(ids):
            raise ValueError(f"{key}: expected {count}, extracted {len(members)}")
        collections.append(dict(key=key, parent=None, title=title, handle=collection_handle(key),
                                members=members, description=description))

    def add_image(route, value, remote=None):
        path = local_path(route, value)
        if not path or not safe_file(SOURCE, path).is_file():
            missing.append({"route": route, "source": remote or value})
            return None
        file = safe_file(SOURCE, path)
        basename = file.name
        if basename in files and files[basename]["path"] != path:
            raise ValueError(f"Duplicate file basename: {path}")
        files[basename] = {"name": basename, "path": path, "bytes": file.stat().st_size,
                           "mime": MIME.get(file.suffix, mimetypes.guess_type(file.name)[0])}
        return basename

    for row in index:
        route = row["route"]
        main = find(r"<main id=\"main\">(.*?)</main>", source_text(route))
        title = plain(find(r"<h1>(.*?)</h1>", main))
        if title != row["name"]:
            raise ValueError(f"Product title mismatch: {route}")
        gallery_markup = find(r'<div class="product-gallery">(.*?)<div class="product-info">', main)
        tags = Tags(gallery_markup).tags
        thumbs = [(a["data-gallery-src"], a.get("data-gallery-alt", ""), a.get("data-gallery-remote"))
                  for t, a in tags if t == "button" and "data-gallery-src" in a]
        if not thumbs:
            thumbs = [(a["src"], a.get("alt", ""), a.get("data-remote-src"))
                      for t, a in tags if t == "img" and a.get("id") == "gallery-main"]
        gallery = []
        for src, alt, remote in thumbs:
            image = add_image(route, src, remote)
            if image:
                gallery.append({"file": image, "alt": alt})
        if not thumbs:
            missing.append({"route": route, "source": None})
        details = [
            {"title": plain(label), "body": body}
            for label, body in re.findall(r"<details[^>]*><summary>(.*?)</summary><div class=\"rich-content\">(.*?)</div></details>", main, re.S)
        ]
        desc = find(r'<h2>Description</h2><div class="rich-content">(.*?)</div></div>', main)
        summary = plain(find(r'<p class="product-summary">(.*?)</p>', main))
        specs = find(r'<h2>Specifications</h2>(.*?)</div></div>', main)
        sizes = [plain(s) for s in re.findall(r"<li>(.*?)</li>", find(r"<h2>Available sizes and variants</h2><ul>(.*?)</ul>", main), re.S)]
        related = re.findall(r'data-product-id="([^"]+)"', main)
        variants = {}
        for detail in details:
            for table in re.findall(r"<table\b.*?</table>", detail["body"], re.S):
                rows = [[plain(cell) for cell in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", line, re.S)]
                        for line in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.S)]
                if not rows:
                    continue
                headers = [s.lower() for s in rows[0]]
                for col, head in enumerate(headers):
                    if not re.search(r"\b(code|sku)\b", head):
                        continue
                    for cells in rows[1:]:
                        if col >= len(cells):
                            continue
                        sku = cells[col]
                        if not re.fullmatch(r"(?=.*\d)[a-zA-Z0-9][a-zA-Z0-9_./-]{1,60}", sku):
                            continue
                        barcode = next((c for i, c in enumerate(cells) if i < len(headers)
                                        and "barcode" in headers[i] and re.fullmatch(r"\d{8,14}", c)), None)
                        variants.setdefault(sku, barcode)
        for sku in row["codes"]:
            variants.setdefault(sku, None)
        for tag, attrs in Tags(main).tags:
            if tag == "img" and attrs.get("src") and attrs.get("class") is None:
                src = attrs["src"]
                if local_path(route, src):
                    add_image(route, src, attrs.get("data-remote-src"))
            href = attrs.get("href", "")
            link = local_path(route, href)
            if link and link not in all_routes:
                link_issues.append({"route": route, "link": href})
        products.append(dict(id=row["id"], title=title, route=route, description=desc, summary=summary,
                             sizes=sizes, details=details, specs=specs, related=related,
                             variants=variants, displayed_codes=row["codes"], gallery=gallery,
                             collections=[*row["categories"], *row["subcategories"], "all"]))

    for dirname in ("images", "assets/images/site", "assets/images/products"):
        directory = safe_file(SOURCE, dirname)
        if not directory.exists():
            continue
        for file in sorted(directory.iterdir()):
            if file.suffix.lower() in IMAGE_EXTENSIONS:
                add_image("index.html", file.relative_to(SOURCE).as_posix())
    for collection in collections:
        if collection["key"] == "new":
            for p in products:
                if p["id"] in collection["members"]:
                    p["collections"].append("new")
    pages = []
    for handle in ("about", "contact"):
        route = f"{handle}/index.html"
        source = source_text(route)
        inner = find(r"<main id=\"main\">(.*?)</main>", source)
        title = plain(find(r"<h1>(.*?)</h1>", inner))
        body = re.sub(r"^.*?<h1>.*?</h1>\s*", "", inner, count=1, flags=re.S)
        body = re.sub(r"</div>\s*$", "", body).strip()
        pages.append({"title": title, "route": route, "body": body, "handle": all_routes[route].rsplit("/", 1)[-1]})
    return dict(products=products, collections=collections, files=list(files.values()),
                missing=sorted({(m["route"], m["source"] or "") for m in missing}), pages=pages,
                routes=all_routes, link_issues=link_issues)


def dump(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"))


def upload(job):
    target, root, path, mime = job["target"], job["root"], job["path"], job["mime"]
    url = urlsplit(target["url"])
    if url.scheme != "https" or not (url.hostname and (
        url.hostname.endswith(".storage.googleapis.com") or url.hostname.endswith(".shopify.com")
    )):
        raise ValueError("Unexpected Shopify staging host")
    file = safe_file(SOURCE if root == "source" else HERE, path)
    boundary = "dala-" + uuid4().hex
    parts = []
    for parameter in target["parameters"]:
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="{parameter["name"]}"\r\n\r\n'
                      f'{parameter["value"]}\r\n').encode())
    parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{file.name}"\r\n'
                  f'Content-Type: {mime}\r\n\r\n').encode())
    parts.extend([file.read_bytes(), f"\r\n--{boundary}--\r\n".encode()])
    request = Request(target["url"], b"".join(parts), {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    }, method="POST")
    try:
        with urlopen(request, timeout=45) as response:
            return {"name": file.name, "status": response.status}
    except OSError as exc:
        return {"name": file.name, "error": str(exc)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("audit", "manifest", "files", "collections", "upload", "prepare"))
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--job")
    args = parser.parse_args()
    if args.action == "upload":
        job = safe_file(HERE, args.job) if args.job else None
        if job:
            try:
                jobs = json.loads(job.read_text(encoding="utf-8"))
            finally:
                job.unlink()
        else:
            jobs = json.load(sys.stdin)
        with ThreadPoolExecutor(max_workers=16) as pool:
            print(dump(list(pool.map(upload, jobs))))
        return
    if args.action == "files":
        with (HERE / ".inventory.json").open(encoding="utf-8") as file:
            items = json.load(file)
        end = args.offset + args.limit if args.limit is not None else None
        print(dump(items[args.offset:end]))
        return
    data = scan()
    if args.action == "prepare":
        (HERE / ".inventory.json").write_text(dump(data["files"]), encoding="utf-8")
        return
    if args.action == "audit":
        report = {
            "products": len(data["products"]), "categories": len(data["collections"]) - 2,
            "categories_top_level": sum(c["parent"] is None for c in data["collections"]) - 2,
            "new_products": len(data["collections"][-1]["members"]), "local_images": len(data["files"]),
            "images_by_format": dict(Counter(Path(f["name"]).suffix for f in data["files"])),
            "referenced_images_missing": data["missing"],
            "products_without_local_gallery": [p["id"] for p in data["products"] if not p["gallery"]],
            "products_without_description": [p["id"] for p in data["products"] if not p["description"]],
            "products_without_codes": sum(not p["variants"] for p in data["products"]),
            "product_detail_links_to_review": data["link_issues"],
        }
        (HERE / "source-audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        for key, value in report.items():
            print(key, len(value) if isinstance(value, list) else value)
    else:
        key = {"files": "files", "collections": "collections"}.get(args.action)
        print(dump(data[key] if key else data))


if __name__ == "__main__":
    main()
