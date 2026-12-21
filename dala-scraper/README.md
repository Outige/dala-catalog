# Dala static website reconstruction

This project crawls public pages from [dala.co.za](https://www.dala.co.za/), extracts structured JSON and builds a static local copy using Jinja2 templates. The scraper caches every image listed in `data/assets.json`; builders choose which cached images to package. The generated site has no server application, database, CMS dependency or analytics.

## Setup and run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scrape.py --insecure
python build.py
python validate.py
python -m http.server 8000 --directory dist
```

Open `dist/index.html` directly in a browser, or open <http://localhost:8000/> when using the optional server. Internal links point to generated `index.html` files, and search data is embedded in its page so both `file://` and HTTP browsing work. On Windows, use the equivalent virtual environment activation command. The live Dala TLS certificate was invalid when this was built, so `--insecure` is needed until it is repaired. Leave that flag off when the certificate works normally.

While the source certificate is invalid, a browser may also need a certificate exception to display uncached remote images.

## Independent stages

- `python scrape.py --reprocess-cache` regenerates JSON from cached HTML without network access.
- `python scrape.py --insecure --refresh https://www.dala.co.za/Products` refreshes one page and follows newly discovered links.
- `python scrape.py --insecure --limit 100` pauses after 100 newly visited URLs. Run again to resume the saved queue.
- `python scrape.py --insecure --delay 0.5 --timeout 30 --retries 4` changes request pacing and retry behavior.
- `python build.py` rebuilds `dist/` from JSON alone.
- `python scrape.py --cache-images --insecure` downloads missing images from the current `data/assets.json` without crawling. Omit `--insecure` when the source certificate works.
- `python validate.py` writes `reports/validation.json` and exits nonzero for broken local links, live internal links or local images.

`cache/html/` holds raw responses keyed by a stable URL hash; `cache/manifest.json` tracks processed, failed and pending URLs. `data/` holds structured content independent of templates. `reports/` holds scrape, build and validation reports. `dist/` contains only the site served by the command above and is regenerated each build.

## Data model

- `homepage.json`: slider, banners and ordered featured sections.
- `product_index.json`: top-level product categories with remote category images.
- `categories.json`: category title, parent, child filters and ordered listing cards.
- `products.json`, `projects.json`: item identity, source and local URL, gallery, breadcrumbs, tabs, descriptions and documents.
- `pages.json`: general informational page content.
- `navigation.json`: shared primary navigation.
- `assets.json`: remote image URL, optional future `local_path`, and alt text.
- `url_map.json`: original source URL to local route.

Original spelling and content are retained where extracted. Rich text from product tabs and informational pages is stored as sanitized HTML fragments; scripts and form submissions are removed.

The scraper stores all discovered image assets in persistent `cache/product-images/` (the directory name is historical), keyed by the full source URL hash. It skips nonempty cached files and writes an image-only run report to `reports/image-cache.json`. `--reprocess-cache` remains network-free and does not download images. Builds never request image URLs. Both builders support:

| Command option | Result |
| --- | --- |
| No option, or `--image-mode primary-local` | Package cached main product images; use remote links for additional images. |
| `--image-mode remote-only` | Package no scraped images; use remote links throughout. |
| `--image-mode all-local` | Package every cached image referenced by `data/assets.json`, including product galleries and other site images. |

For example, `python3 build.py --image-mode all-local` rebuilds `dist/`. Each build directory contains its own image copies. A missing cache entry always remains a remote URL and appears in `missing_local_images` in the build report. Packaged `<img>` elements retain their source URL in `data-remote-src`; browser JavaScript retries that URL if the local file fails.

## Known limitations

The live sitemap endpoint returns HTML instead of a usable XML sitemap, so discovery uses recursive public links. Live search posts to the site's server; this copy offers browser-local product search. Newsletter and contact submissions are disabled, while the contact form remains visible. View counters, analytics and server sessions are omitted. Product descriptions may contain links to external videos or documents that remain remote. Some very small text and layout quirks from the original remain. No Playwright dependency was needed because the inspected pages arrived with their content in the HTML response.

The completed crawl found 1,367 public page URLs. Nineteen linked product URLs consistently returned HTTP 500, including over both `www` and bare domains, so they could not be extracted. The local listing excludes links to those unavailable pages. One available product, Art Sand Sheets, has no description on the source page. See `reports/scrape.json` and `reports/validation.json` for the full lists.
