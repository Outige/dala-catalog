# Dala product catalogue

This project crawls public pages from [dala.co.za](https://www.dala.co.za/), extracts structured JSON and builds the modern static product catalogue using Jinja2 templates. The scraper caches images listed in `data/assets.json`; the catalogue builder chooses which cached images to package. The generated site has no server application, database, CMS dependency or analytics.

## Setup and run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python build-fancy.py
python validate-fancy.py
python -m http.server 8000 --directory dist-fancy
```

Open `dist-fancy/index.html` directly in a browser, or open <http://localhost:8000/> when using the optional server. Internal links point to generated `index.html` files, and search data is loaded from a local JavaScript file so both `file://` and HTTP browsing work. On Windows, use the equivalent virtual environment activation command. The checked-in JSON is sufficient for a build. Use the scrape commands below when refreshing source content. See [README-FANCY.md](README-FANCY.md) for catalogue configuration and styling. GitHub Pages publishes the checked-in `dist-fancy/` directory.

While the source certificate is invalid, a browser may also need a certificate exception to display uncached remote images.

## Independent stages

- `python scrape.py --reprocess-cache` regenerates JSON from cached HTML without network access.
- `python scrape.py --insecure --refresh https://www.dala.co.za/Products` refreshes one page and follows newly discovered links.
- `python scrape.py --insecure --limit 100` pauses after 100 newly visited URLs. Run again to resume the saved queue.
- `python scrape.py --insecure --delay 0.5 --timeout 30 --retries 4` changes request pacing and retry behavior.
- `python build-fancy.py` rebuilds `dist-fancy/` from the checked-in JSON and catalogue sources.
- `python scrape.py --cache-images --insecure` downloads missing images from the current `data/assets.json` without crawling. Omit `--insecure` when the source certificate works.
- `python validate-fancy.py` writes `reports/fancy-validation.json` and exits nonzero for hard validation failures.

`cache/html/` holds raw responses keyed by a stable URL hash; `cache/manifest.json` tracks processed, failed and pending URLs. `data/` holds structured content independent of templates. `reports/` holds scrape, build and validation reports. `dist-fancy/` contains the catalogue served by the command above and is regenerated each build.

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

The scraper stores all discovered image assets in persistent `cache/product-images/` (the directory name is historical), keyed by the full source URL hash. It skips nonempty cached files and writes an image-only run report to `reports/image-cache.json`. `--reprocess-cache` remains network-free and does not download images. Builds never request image URLs. The catalogue builder supports:

| Command option | Result |
| --- | --- |
| No option, or `--image-mode primary-local` | Package cached main product images; use remote links for additional images. |
| `--image-mode remote-only` | Package no scraped images; use remote links throughout. |
| `--image-mode all-local` | Package every cached image referenced by `data/assets.json`, including product galleries and other site images. |

For example, `python3 build-fancy.py --image-mode all-local` rebuilds `dist-fancy/` with all available cached images. A missing cache entry always remains a remote URL and appears in `missing_local_images` in the build report. Packaged `<img>` elements retain their source URL in `data-remote-src`; browser JavaScript retries that URL if the local file fails.

## Known limitations

The live sitemap endpoint returns HTML instead of a usable XML sitemap, so discovery uses recursive public links. The catalogue offers browser-local product search and informational contact details. View counters, analytics and server sessions are omitted. Product descriptions may contain remote images. No Playwright dependency was needed because the inspected pages arrived with their content in the HTML response.

The completed crawl found 1,367 public page URLs. Nineteen linked product URLs consistently returned HTTP 500, including over both `www` and bare domains, so they could not be extracted. The catalogue retains products whose source category cards are available even when their detail pages return errors. One available product, Art Sand Sheets, has no description on the source page. See `reports/scrape.json` and `reports/fancy-validation.json` for the full lists.
