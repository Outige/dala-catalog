# dala-scraper project context

Last updated: 2026-12-21. This describes the checked-in implementation and available local artifacts; the live website was not checked. Paths below are relative to `dala-scraper/`.

## Purpose and architecture

Build the modern static Dala product catalogue from content scraped from `https://www.dala.co.za`. The pipeline separates source HTML, structured content, and presentation:

```text
Public HTML -> scrape.py / scraper/core.py -> cache/ + data/*.json
data/*.json + config-fancy/ + templates-fancy/ + static-fancy/ -> build-fancy.py -> dist-fancy/
data/*.json + dist-fancy/ -> validate-fancy.py -> reports/fancy-validation.json
```

The output has no application server, database, CMS, analytics, or working submission backend. Images may be packaged from the local cache or reference remote URLs. Internal HTML navigation and product search support both direct `file://` browsing and HTTP serving.

## Rules for future AI work

- Follow the parent `AGENTS.md`. Never access `private/`, any nested `private/`, `data/confidential/`, `.env`, `*.key`, or `*.pem`.
- Never read spreadsheet/CSV pricing, including `BTS EXCL`, `DIST EXCL`, or currency columns.
- New Python work must use standard-library imports; network-dependent pip installation is blocked. The existing application already imports third-party packages: requests, Beautiful Soup, Jinja2, and urllib3. Do not mistake that existing dependency set for permission to add dependencies.
- Edit source templates/styles/scripts, not generated HTML. A build regenerates `dist-fancy/`.
- Keep scraped content independent of presentation. Preserve original content and spelling where possible.

## Project layout

| Path | Responsibility |
| --- | --- |
| `scrape.py` | CLI argument parsing; invokes `Crawler.run()` and prints the scrape summary. Executes at import time. |
| `scraper/core.py` | URL filtering, HTTP/cache handling, crawling, HTML extraction, relationship repair, JSON/report generation. |
| `scraper/__init__.py` | Package marker. |
| `build-fancy.py` | Loads JSON and configuration, recreates the source category hierarchy, renders Jinja2 templates, generates search data and replaces `dist-fancy/`. |
| `validate-fancy.py` | Audits generated pages, local links and product coverage. |
| `templates-fancy/` | Shared layout, homepage, listings, product details, informational pages and product cards. |
| `config-fancy/` | Category artwork and top-level slugs, homepage sections, curated new products and site settings. |
| `static-fancy/css/` | Design tokens, responsive layouts and component styles. |
| `static-fancy/js/site.js` | Mobile navigation, product galleries, search, filtering and sorting. |
| `static-fancy/images/` | Catalogue artwork and local image assets. |
| `product_images.py` | Persistent source image cache and image packaging modes. |
| `data/` | Generated structured JSON consumed by the builder. |
| `cache/html/`, `cache/manifest.json` | Expected raw HTML cache and resumable crawl state; `cache/` was absent at review. |
| `reports/` | Generated reports plus `visual-comparison.md` and screenshot pairs. |
| `dist-fancy/` | Generated publishable website used by the GitHub Pages workflow. |
| `.venv/`, `requirements.txt` | Local environment and declared existing dependencies. |
| `README.md` | Usage and historical crawl notes. |

## Crawl behavior

`ROOT` is derived from the source file location, so pipeline input/output paths do not depend on the working directory. Run the scripts from this directory for the commands below.

Seeds: `/`, `/Products`, `/DIY-Projects`, `/About-Dala`, `/Social-Responsibility`, `/Downloads`, `/Contact-Us`. Discovery follows anchors recursively and probes `/sitemap.xml` and `/sitemap_index.xml` when starting without a pending queue. Sitemap indexes are not recursively traversed as separate XML documents.

`canonical()` accepts only Dala's bare and `www` hosts and normalizes to HTTPS with `www`. It removes trailing slashes, maps `/index.asp` and `/welcome-to-dala` to `/`, and rejects query strings, nested paths, unsupported characters, asset/server-script extensions, and configured excluded prefixes. Fragments are discarded. Routes are case-sensitive in practice. `local_url()` adds a trailing slash; IDs are the first 16 hexadecimal characters of SHA-256 of the canonical source URL.

The crawler uses a requests session and a descriptive archival user agent. Only HTML responses are cached, using `<id>.html`. Defaults: 0.25-second pacing, 25-second timeout, 3 total attempts; retry backoff is capped at 8 seconds. Sitemap requests bypass the normal cached fetch/pacing logic. TLS verification is enabled unless `--insecure` is supplied.

Manifest shape: `pages` maps successful URLs to cache filename/status; `failed` maps URLs to error strings; `queue` stores pending URLs. State is saved every 20 processed URLs and at normal completion. Successful and failed URLs are both considered seen on later runs. A normal rerun does not revisit successful pages or automatically retry failed ones. `--refresh URL` forces one accepted URL to be fetched again and follows newly discovered links. `--limit` counts attempted new visits, including failures. Every normal run ends by extracting all successful manifest entries, even if the crawl stopped at the limit.

`--reprocess-cache` skips crawling and regenerates JSON from manifest-listed HTML. It does not discover cache files independently. With no manifest, reprocessing can write empty datasets, so confirm the cache exists first.

## Extraction and data contracts

`extract_page()` classifies in this order: homepage; `/Products`; `#ProdGallery` detail; alternate `/0-...` DIY detail using `#terms h3`; category/listing; general page. Source DOM IDs and selectors are central contracts: upstream markup changes can silently change classification or omit fields.

Every record has `id`, `source_url`, local `url`, `title`, `navigation`, `footer_links`, `discovered_links`, and `type`.

| JSON file | Shape / significant fields |
| --- | --- |
| `homepage.json` | Object: `logo`, `social`, `slides`, `banners`, ordered `sections` with cards. |
| `product_index.json` | Object: top-level `categories` with IDs, names, URLs, images. |
| `categories.json` | Array of `category` and `project_category`: `name`, `heading`, `parent_id`, `parent_url`, `children`, ordered `cards`. |
| `products.json` | Array: `name`, `code`, `product_codes`, `sizes`, `summary`, `gallery`, `breadcrumbs`, `category_ids`, `tabs`, `description`, `files`, `related_product_ids`. |
| `projects.json` | Array of DIY detail records; alternate project extraction has fewer fields than product-style extraction. |
| `pages.json` | Array: sanitized `content_html`, plain `text`, `files`. |
| `navigation.json` | Array of `{label, url}`, taken from homepage or first extracted record. |
| `assets.json` | Deduplicated image references: `{remote_url, local_path: null, alt_text}`; not downloaded image files. |
| `url_map.json` | Object mapping source URLs to local routes. |

Cards contain `id`, `name`, `url`, `source_url`, `image`, `subtitle`. Tabs contain `label`, `html`, `text`. Product `description` is the first tab's plain text, not the meta description; `summary` comes from the description meta tag. Size/quantity tabs supply paragraph/list sizes and codes from table columns whose header is exactly `code` after lowercasing.

`extract_all()` catches per-page extraction exceptions and reports them while continuing. It repairs Dala-host legacy links with numeric `id` query parameters to matching detail routes; unresolved Dala-host links in these fragments fall back to `/Products/`. It propagates DIY category types through parent relationships and reclassifies listed DIY items as projects. Related products are matched by exact case-insensitive names in related-tab paragraphs/list items.

Rich-text extraction removes scripts/styles, event-handler attributes and selected spreadsheet metadata; converts forms to disabled static markup; normalizes remote assets and local page links. It is a targeted transformation for the known source HTML, not a general-purpose untrusted-HTML sanitizer. The catalogue builder sanitizes extracted fragments again before rendering them.

## Build and browser behavior

`build-fancy.py` reads the scraped JSON and `config-fancy/`, builds the complete source category hierarchy and assigns products from source listings and breadcrumbs and renders a static site using `templates-fancy/` and `static-fancy/`. It writes `reports/fancy-build.json` with coverage and mapping diagnostics. The output directory is `dist-fancy/`.

Products have stable routes at `products/<id>/index.html`. Top-level category paths use configured slugs. Descendant paths follow the source hierarchy and source URL slugs. All Products, New, search, contact and about have generated pages. Relative paths support direct filesystem browsing and HTTP hosting.

The browser loads product search data from `data/search-index.js`. The shared script handles search, filters, sorting, incremental loading and gallery selection. The design is configured by `static-fancy/css/theme.css` and `static-fancy/css/site.css`. See [README-FANCY.md](README-FANCY.md) for maintenance and image packaging details.

## Commands and verification

Use an existing environment with the declared dependencies. The README's pip setup instructions do not override the parent restrictions.

```bash
python scrape.py --reprocess-cache        # Requires existing manifest and HTML cache
python scrape.py --limit 100              # Network crawl; saves remaining queue
python scrape.py --refresh https://www.dala.co.za/Products
python build-fancy.py                    # Regenerates dist-fancy/
python validate-fancy.py                 # Writes reports/fancy-validation.json
python -m http.server 8000 --directory dist-fancy
```

Add `--insecure` only if needed for an observed certificate failure. The README records a historical invalid certificate; its present state is unverified. Other crawl flags: `--delay`, `--timeout`, `--retries`.

Validation checks local references, page structure, required routes, product detail coverage, All Products membership and exact source category coverage and product tags. A nonzero exit indicates hard validation failures. Inspect `reports/fancy-validation.json` for warnings and historical source data issues as well.

## Available evidence and limitations

- The historical crawl reported 1,367 discovered URLs, 19 product URLs returning HTTP 500, and an Art Sand Sheets product without a description. These claims have not been rechecked against the live site.
- Cache availability varies across checkouts. Builds use the checked-in JSON and can package available cached images without downloading them.
- Remote images and catalogue availability depend on the source servers and browser TLS handling.
- The old reconstruction screenshots are retained as historical comparison material.

## Where to make changes

- Crawl scope, retries, caching, or extraction: `scraper/core.py`; CLI options also need `scrape.py` updates.
- New record fields: extraction first, then JSON consumers/templates/search/validation as applicable. Reprocess only when a valid cache is available.
- Layout/content rendering: relevant template in `templates-fancy/` and CSS in `static-fancy/css/`; rebuild afterward.
- Browser interaction/search matching: `static-fancy/js/site.js`; search-index contents are assembled in `build-fancy.py`.
- Route/file compatibility: `canonical()` / `local_url()` in core and generated routes in `build-fancy.py`; validate direct-file navigation after changes.
- Verification changes: `validate-fancy.py`; remember report findings and process failure conditions are separate.
