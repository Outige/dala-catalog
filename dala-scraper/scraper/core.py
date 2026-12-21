"""Crawl public Dala pages and extract presentation-independent records."""
from __future__ import annotations

import hashlib
import json
import re
import time
from collections import deque
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit, unquote
from xml.etree import ElementTree

import requests
import urllib3
from bs4 import BeautifulSoup, Tag
from product_images import download_images

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://www.dala.co.za"
SEEDS = ["/", "/Products", "/DIY-Projects", "/About-Dala", "/Social-Responsibility", "/Downloads", "/Contact-Us"]
SKIP_PATH = re.compile(r"\.(?:asp|aspx|ashx|php|pdf|zip|jpe?g|png|gif|webp|svg|css|js|ico|woff2?|ttf|mp4|xml)$", re.I)
SKIP_PREFIX = ("/files/", "/images/", "/css/", "/js/", "/fonts/", "/private/", "/data/confidential/")
IMAGE_RE = re.compile(r"url\(['\"]?([^)'\"]+)", re.I)
CSS_URL_RE = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.I)


def canonical(url: str, parent: str = BASE + "/") -> str | None:
    if not url or url.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
        return None
    parsed = urlsplit(urljoin(parent, url))
    if parsed.hostname not in {"dala.co.za", "www.dala.co.za"}:
        return None
    path = unquote(parsed.path or "/").rstrip("/") or "/"
    if path.lower() in {"/index.asp", "/welcome-to-dala"}:
        path = "/"
    if not re.fullmatch(r"/[A-Za-z0-9._~%+&-]*|/", path):
        return None
    if path.lower().startswith(SKIP_PREFIX) or SKIP_PATH.search(path):
        return None
    if parsed.query:
        return None
    return BASE + path


def local_url(url: str) -> str:
    path = urlsplit(url).path.rstrip("/")
    return path + "/" if path else "/"


def identifier(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def absolute_asset(value: str | None, source: str) -> str | None:
    if not value or value.startswith(("data:", "javascript:")):
        return None
    url = urljoin(source, value.strip())
    if urlsplit(url).scheme not in ("http", "https"):
        return None
    return url


def image_from(node: Tag | None, source: str) -> dict | None:
    if not node:
        return None
    raw = node.get("data-src") or node.get("data-original") or node.get("src")
    style = node.get("style", "")
    bg = IMAGE_RE.search(style)
    if bg:
        raw = bg.group(1)
    srcset = node.get("srcset") or node.get("data-srcset")
    if srcset and (not raw or "holder.png" in raw):
        raw = srcset.split(",")[-1].strip().split()[0]
    url = absolute_asset(raw, source)
    if not url or url.endswith("/holder.png"):
        return None
    return {"remote_url": url, "local_path": None, "alt_text": node.get("alt", "").strip()}


def links(soup: BeautifulSoup, source: str) -> list[str]:
    found = []
    for a in soup.select("a[href]"):
        url = canonical(a["href"], source)
        if url and url not in found:
            found.append(url)
    return found


def read_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


class Crawler:
    def __init__(self, delay=0.25, timeout=25, retries=3, insecure=False, limit=0):
        self.delay, self.timeout, self.retries = delay, timeout, retries
        self.insecure, self.limit = insecure, limit
        if insecure:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "DalaStaticReconstruction/1.0 (+local archival; public GET only)"})
        self.cache = ROOT / "cache" / "html"
        self.manifest_path = ROOT / "cache" / "manifest.json"
        self.manifest = read_json(self.manifest_path, {"pages": {}, "failed": {}, "queue": []})
        self.last_request = 0.0

    def cache_path(self, url):
        return self.cache / (identifier(url) + ".html")

    def fetch(self, url, force=False):
        path = self.cache_path(url)
        if path.exists() and not force:
            return path.read_text(encoding="utf-8", errors="replace")
        for attempt in range(self.retries):
            wait = self.delay - (time.monotonic() - self.last_request)
            if wait > 0:
                time.sleep(wait)
            try:
                response = self.session.get(url, timeout=self.timeout, verify=not self.insecure)
                self.last_request = time.monotonic()
                response.raise_for_status()
                if "html" not in response.headers.get("content-type", "").lower():
                    raise ValueError("response is not HTML")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(response.text, encoding="utf-8")
                self.manifest["pages"][url] = {"cache": path.name, "status": response.status_code}
                self.manifest["failed"].pop(url, None)
                return response.text
            except (requests.RequestException, ValueError) as error:
                self.manifest["failed"][url] = str(error)
                if attempt + 1 < self.retries:
                    time.sleep(min(2 ** attempt, 8))
        return None

    def sitemap_urls(self):
        result = []
        for suffix in ("/sitemap.xml", "/sitemap_index.xml"):
            try:
                response = self.session.get(BASE + suffix, timeout=self.timeout, verify=not self.insecure)
                if "xml" not in response.headers.get("content-type", "").lower() and not response.text.lstrip().startswith("<?xml"):
                    continue
                tree = ElementTree.fromstring(response.content)
                for node in tree.iter():
                    if node.tag.endswith("loc") and node.text:
                        url = canonical(node.text)
                        if url:
                            result.append(url)
            except (requests.RequestException, ElementTree.ParseError):
                pass
        return result

    def run(self, reprocess=False, refresh=None):
        if reprocess:
            return extract_all(self.manifest)
        queue = deque(self.manifest.get("queue") or [])
        if refresh:
            url = canonical(refresh)
            if url:
                queue.appendleft(url)
        if not queue:
            queue.extend(canonical(s) for s in SEEDS)
            queue.extend(self.sitemap_urls())
        seen = set(self.manifest["pages"]) | set(self.manifest["failed"])
        if refresh:
            seen.discard(canonical(refresh))
        processed = 0
        while queue:
            url = queue.popleft()
            if not url or url in seen:
                continue
            html = self.fetch(url, force=(url == canonical(refresh)))
            seen.add(url)
            if html:
                for found in links(BeautifulSoup(html, "html.parser"), url):
                    if found not in seen and found not in queue:
                        queue.append(found)
            processed += 1
            if processed % 20 == 0:
                self.manifest["queue"] = list(queue)
                write_json(self.manifest_path, self.manifest)
                print(f"Crawled {processed} this run; {len(queue)} queued; {len(self.manifest['pages'])} cached", flush=True)
            if self.limit and processed >= self.limit:
                break
        self.manifest["queue"] = list(queue)
        write_json(self.manifest_path, self.manifest)
        result = extract_all(self.manifest)
        assets = read_json(ROOT / "data" / "assets.json", [])
        result["image_cache"] = download_images(assets, self.session, timeout=self.timeout, retries=self.retries, delay=self.delay, insecure=self.insecure)
        write_json(ROOT / "reports" / "scrape.json", result)
        return result


def html_fragment(node: Tag | None, source: str) -> str:
    if not node:
        return ""
    fragment = BeautifulSoup("".join(str(child) for child in node.contents), "html.parser")
    for bad in fragment.select("script, style, iframe[src^='javascript:']"):
        bad.decompose()
    for form in fragment.select("form"):
        form.name = "div"
        form.attrs = {"class": "static-form"}
        for field in form.select("input, textarea, select, button"):
            field["disabled"] = "disabled"
            if field.name == "button":
                field["type"] = "button"
    for tag in fragment.find_all(True):
        for attr in list(tag.attrs):
            if attr.startswith("on") or attr in ("data-sheets-value", "data-sheets-userformat"):
                del tag[attr]
        if tag.name == "img" and (not tag.get("src") or "holder.png" in tag.get("src", "")):
            lazy = tag.get("data-src") or tag.get("data-original")
            if lazy:
                tag["src"] = lazy
        for attr in ("src", "poster"):
            if tag.get(attr):
                tag[attr] = absolute_asset(tag[attr], source) or ""
        if tag.get("style"):
            tag["style"] = CSS_URL_RE.sub(lambda match: "url('" + (absolute_asset(match.group(2), source) or "") + "')", tag["style"])
        if tag.get("srcset"):
            tag["srcset"] = ", ".join((absolute_asset(part.strip().split()[0], source) or "") + (" " + " ".join(part.strip().split()[1:]) if len(part.strip().split()) > 1 else "") for part in tag["srcset"].split(","))
        if tag.get("href"):
            target = canonical(tag["href"], source)
            if target:
                tag["href"] = local_url(target)
            elif tag["href"].startswith(("mailto:", "tel:")):
                pass
            elif tag["href"].startswith(("javascript:", "#")):
                tag["href"] = "#"
            else:
                tag["href"] = absolute_asset(tag["href"], source) or "#"
    return str(fragment)


def card_records(container: Tag, source: str) -> list[dict]:
    cards = []
    for heading in container.select("h6"):
        anchor = heading.find("a", href=True)
        if not anchor:
            continue
        url = canonical(anchor["href"], source)
        if not url or not urlsplit(url).path.startswith("/0-"):
            continue
        outer = heading.parent
        image = image_from(outer.find("img"), source)
        subtitle = ""
        for sibling in heading.find_next_siblings("div"):
            val = sibling.get_text(" ", strip=True)
            if val and val != "View":
                subtitle = val
                break
        cards.append({"id": identifier(url), "name": anchor.get_text(" ", strip=True), "url": local_url(url), "source_url": url, "image": image, "subtitle": subtitle})
    return cards


def extract_page(url: str, html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    path = urlsplit(url).path
    title = soup.title.get_text(" ", strip=True).removesuffix(" - Dala") if soup.title else path.strip("/") or "Welcome to Dala"
    nav = [{"label": a.get_text(" ", strip=True), "url": local_url(canonical(a["href"], url))} for a in soup.select("#main-menu .navbar-nav a[href]") if canonical(a["href"], url)]
    footer = [{"label": a.get_text(" ", strip=True), "url": local_url(canonical(a["href"], url))} for a in soup.select("#footer a[href]") if canonical(a["href"], url)]
    common = {"id": identifier(url), "source_url": url, "url": local_url(url), "title": title, "navigation": nav, "footer_links": footer, "discovered_links": links(soup, url)}
    if path == "/":
        slides = [image_from(img, url) for img in soup.select(".bxslider img")]
        banners = [{"image": image_from(img, url), "link": img.parent.get("href") if img.parent.name == "a" else None} for img in soup.select("#terms img.img-responsive")]
        logo = image_from(soup.select_one("#headerlogo"), url)
        social = []
        for a in soup.select("#footer a[href]"):
            img = a.find("img")
            if img:
                social.append({"url": a["href"], "image": image_from(img, url)})
        sections = []
        for section in soup.select("section"):
            heading = section.find("h4")
            if heading and "Products" in heading.get_text():
                sections.append({"title": heading.get_text(" ", strip=True), "cards": card_records(section, url)})
        return {**common, "type": "home", "logo": logo, "social": social, "slides": [x for x in slides if x], "banners": [x for x in banners if x["image"]], "sections": sections}
    if path == "/Products":
        categories = []
        for a in soup.select("#bigcatIMG[href]"):
            target = canonical(a["href"], url)
            if target:
                categories.append({"id": identifier(target), "name": a.get("title") or a.get_text(" ", strip=True), "url": local_url(target), "source_url": target, "image": image_from(a.find("img"), url)})
        return {**common, "type": "product_index", "categories": categories}
    if soup.select_one("#ProdGallery"):
        name = (soup.select_one("h5") or soup.title).get_text(" ", strip=True)
        gallery = []
        for img in soup.select("#ProdGallery img"):
            record = image_from(img, url)
            if record and record["remote_url"] not in [x["remote_url"] for x in gallery]:
                gallery.append(record)
        crumbs = []
        for a in soup.select("#prodtreebox a[href]"):
            target = canonical(a["href"], url)
            if target:
                crumbs.append({"name": a.get_text(" ", strip=True), "url": local_url(target), "id": identifier(target)})
        crumbs.reverse()
        labels = [x.get_text(" ", strip=True) for x in soup.select("ul.tabs .tab-link")]
        tabs = []
        for index, node in enumerate(soup.select(".tab-content")):
            inner = node.find("div") or node
            tabs.append({"label": labels[index] if index < len(labels) else f"Details {index + 1}", "html": html_fragment(inner, url), "text": inner.get_text(" ", strip=True)})
        project = any("DIY" in x["name"].upper() or x["url"] == "/DIY-Projects/" for x in crumbs)
        files = []
        for a in soup.select("#terms a[href]"):
            href = absolute_asset(a.get("href"), url)
            if href and re.search(r"\.(?:pdf|zip|docx?|xlsx?)$", urlsplit(href).path, re.I):
                files.append({"label": a.get_text(" ", strip=True), "url": href})
        subtitle = soup.select_one("#prodtreebox + h5 + h5")
        code = subtitle.get_text(" ", strip=True) if subtitle else ""
        meta = soup.select_one('meta[name="description"]')
        summary = meta.get("content", "").strip() if meta else ""
        sizes = []
        product_codes = []
        for tab in tabs:
            if "size" in tab["label"].lower() or "quantit" in tab["label"].lower():
                tab_soup = BeautifulSoup(tab["html"], "html.parser")
                sizes.extend(x.get_text(" ", strip=True) for x in tab_soup.select("p, li") if x.get_text(" ", strip=True))
                for table in tab_soup.select("table"):
                    rows = table.select("tr")
                    if not rows:
                        continue
                    headers = [cell.get_text(" ", strip=True).lower() for cell in rows[0].find_all(["th", "td"])]
                    for column, header in enumerate(headers):
                        if header == "code":
                            product_codes.extend(row.find_all(["th", "td"])[column].get_text(" ", strip=True) for row in rows[1:] if len(row.find_all(["th", "td"])) > column)
        return {**common, "type": "project" if project else "product", "name": name, "code": code or None, "product_codes": list(dict.fromkeys(product_codes)), "sizes": sizes, "summary": summary, "gallery": gallery, "breadcrumbs": crumbs, "category_ids": [x["id"] for x in crumbs if x["url"] != "/Products/"], "tabs": tabs, "description": tabs[0]["text"] if tabs else "", "files": files}
    if path.startswith("/0-") and soup.select_one("#terms h3"):
        main = soup.select_one("#terms .container")
        heading = main.find("h3")
        lead = heading.find_next("div")
        gallery = []
        for img in main.select("img"):
            record = image_from(img, url)
            if record and record["remote_url"] not in [x["remote_url"] for x in gallery]:
                gallery.append(record)
        return {**common, "type": "project", "name": heading.get_text(" ", strip=True), "code": None, "gallery": gallery, "breadcrumbs": [{"name": "DIY Projects", "url": "/DIY-Projects/", "id": identifier(BASE + "/DIY-Projects")}], "category_ids": [], "tabs": [{"label": "Instructions", "html": html_fragment(lead, url), "text": lead.get_text(" ", strip=True)}] if lead else [], "description": lead.get_text(" ", strip=True) if lead else "", "files": []}
    category_menu = soup.select("#cat_menu_items_buts[href]")
    listing = soup.select_one("#cat_select_items")
    if category_menu or listing:
        heading = soup.select_one("#terms h4") or soup.find("h4")
        label = heading.get_text(" ", strip=True) if heading else title
        children = []
        for a in category_menu:
            target = canonical(a["href"], url)
            if target:
                children.append({"id": identifier(target), "name": a.get_text(" ", strip=True), "url": local_url(target), "source_url": target})
        cards = card_records(listing or soup, url)
        parent = soup.select_one("#cat_menu_items a.btn-secondary[href]") or soup.select_one("#cat_menu a.btn-secondary[href]")
        parent_url = canonical(parent["href"], url) if parent else None
        kind = "project_category" if path == "/DIY-Projects" or "DIY Projects" in label else "category"
        return {**common, "type": kind, "name": label.split(" > ")[-1], "heading": label, "parent_id": identifier(parent_url) if parent_url else None, "parent_url": local_url(parent_url) if parent_url else None, "children": children, "cards": cards}
    main = soup.select_one("#terms .container") or soup.select_one("main") or soup.select_one("#terms")
    files = []
    if main:
        for a in main.select("a[href]"):
            href = absolute_asset(a["href"], url)
            if href and re.search(r"\.(?:pdf|zip|docx?)$", urlsplit(href).path, re.I):
                files.append({"label": a.get_text(" ", strip=True), "url": href})
    return {**common, "type": "page", "content_html": html_fragment(main, url), "text": main.get_text(" ", strip=True) if main else "", "files": files}


def extract_all(manifest):
    records, warnings = [], []
    for url in manifest["pages"]:
        path = ROOT / "cache" / "html" / manifest["pages"][url]["cache"]
        try:
            records.append(extract_page(url, path.read_text(encoding="utf-8", errors="replace")))
        except Exception as error:
            warnings.append({"url": url, "error": str(error)})
    by_url = {x["url"]: x for x in records}
    legacy_items = {}
    for record in records:
        if record["type"] in ("product", "project"):
            match = re.search(r"-(\d+)/$", record["url"])
            if match:
                legacy_items[match.group(1)] = record["url"]
    def repair_links(fragment):
        soup = BeautifulSoup(fragment, "html.parser")
        changed = False
        for anchor in soup.select("a[href]"):
            parsed = urlsplit(anchor["href"])
            if parsed.hostname in {"dala.co.za", "www.dala.co.za"}:
                item_id = re.search(r"(?:^|&)id=(\d+)(?:&|$)", parsed.query)
                anchor["href"] = legacy_items.get(item_id.group(1), "/Products/") if item_id else "/Products/"
                changed = True
        return str(soup) if changed else fragment
    for record in records:
        if record["type"] in ("product", "project"):
            for tab in record.get("tabs", []):
                tab["html"] = repair_links(tab["html"])
        elif record["type"] == "page":
            record["content_html"] = repair_links(record["content_html"])
    project_paths = {"/DIY-Projects/"}
    changed = True
    while changed:
        changed = False
        for record in records:
            if record["type"] in ("category", "project_category") and record.get("parent_url") in project_paths and record["url"] not in project_paths:
                record["type"] = "project_category"
                project_paths.add(record["url"])
                changed = True
            if record["type"] == "project_category":
                project_paths.add(record["url"])
    project_items = {card["url"] for record in records if record["type"] == "project_category" for card in record["cards"]}
    for record in records:
        if record["type"] == "product" and record["url"] in project_items:
            record["type"] = "project"
    homepage = next((x for x in records if x["type"] == "home"), {})
    product_index = next((x for x in records if x["type"] == "product_index"), {})
    categories = [x for x in records if x["type"] in ("category", "project_category")]
    products = [x for x in records if x["type"] == "product"]
    projects = [x for x in records if x["type"] == "project"]
    pages = [x for x in records if x["type"] == "page"]
    names = {x["name"].casefold(): x["id"] for x in products}
    for product in products:
        related = []
        for tab in product.get("tabs", []):
            if "related" in tab["label"].lower():
                soup = BeautifulSoup(tab["html"], "html.parser")
                for node in soup.select("p, li"):
                    target = names.get(node.get_text(" ", strip=True).casefold())
                    if target and target != product["id"] and target not in related:
                        related.append(target)
        product["related_product_ids"] = related
    assets = {}
    def collect(value):
        if isinstance(value, dict):
            if "remote_url" in value and value["remote_url"]:
                assets[value["remote_url"]] = value
            for child in value.values():
                collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)
    collect(records)
    for record in records:
        fragments = [record.get("content_html", "")] + [tab["html"] for tab in record.get("tabs", [])]
        for fragment in fragments:
            for img in BeautifulSoup(fragment, "html.parser").select("img[src]"):
                asset = image_from(img, record["source_url"])
                if asset:
                    assets[asset["remote_url"]] = asset
    data = ROOT / "data"
    for name, value in (("homepage", homepage), ("product_index", product_index), ("navigation", homepage.get("navigation") or (records[0]["navigation"] if records else [])), ("categories", categories), ("products", products), ("projects", projects), ("pages", pages), ("assets", list(assets.values())), ("url_map", {x["source_url"]: x["url"] for x in records})):
        write_json(data / (name + ".json"), value)
    limitations = ["The live site sitemap is HTML rather than XML; discovery uses links.", "Live search and form submissions require a backend; the static site uses browser-local product search."]
    if manifest["failed"]:
        limitations.append(f"{len(manifest['failed'])} linked pages could not be fetched from the source site.")
    report = {"urls_discovered": len(manifest["pages"]) + len(manifest["failed"]) + len(manifest.get("queue", [])), "pages_scraped": len(records), "products": len(products), "categories": len(categories), "projects": len(projects), "general_pages": len(pages), "failed_requests": manifest["failed"], "extraction_warnings": warnings, "queued": len(manifest.get("queue", [])), "known_limitations": limitations}
    write_json(ROOT / "reports" / "scrape.json", report)
    return report
