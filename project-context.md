# dala-scraper project context

Last reviewed: 2026-12-04. This describes the checked-in implementation and available local artifacts; the live website was not checked. Paths below are relative to `dala-scraper/`.

## Purpose and architecture

Reconstruct the public Dala website (`https://www.dala.co.za`) as a static website. The pipeline separates source HTML, structured content, and presentation:

```text
Public HTML -> scrape.py / scraper/core.py -> cache/ + data/*.json
data/*.json + templates/ + static/ -> build.py -> dist/
data/*.json + dist/ -> validate.py -> reports/validation.json
```

The output has no application server, database, CMS, analytics, or working submission backend. Images and downloadable documents remain remote; this is not a fully offline archive. Internal HTML navigation and product search support both direct `file://` browsing and HTTP serving.

## Rules for future AI work

- Follow the parent `AGENTS.md`. Never access `private/`, any nested `private/`, `data/confidential/`, `.env`, `*.key`, or `*.pem`.
- Never read spreadsheet/CSV pricing, including `BTS EXCL`, `DIST EXCL`, or currency columns.
- New Python work must use standard-library imports; network-dependent pip installation is blocked. The existing application already imports third-party packages: requests, Beautiful Soup, Jinja2, and urllib3. Do not mistake that existing dependency set for permission to add dependencies.
- Edit source templates/styles/scripts, not generated HTML. A build deletes and recreates `dist/`.
- Keep scraped content independent of presentation. Preserve original content and spelling where possible.

## Project layout

| Path | Responsibility |
| --- | --- |
| `scrape.py` | CLI argument parsing; invokes `Crawler.run()` and prints the scrape summary. Executes at import time. |
| `scraper/core.py` | URL filtering, HTTP/cache handling, crawling, HTML extraction, relationship repair, JSON/report generation. |
| `scraper/__init__.py` | Package marker. |
| `build.py` | Loads JSON, renders Jinja2 templates, rewrites local URLs, embeds search data, replaces `dist/`. |
| `validate.py` | Audits content relationships and generated links; writes validation report. |
| `templates/base.html` | Shared header/navigation/search strip/footer and CSS/JS references. |
| `templates/home.html` | Hero images, banners, featured product sections. |
| `templates/product_index.html` | Top-level category image links. |
| `templates/category.html` | Both product and DIY categories: parent link, child filters, listing cards, search. |
| `templates/detail.html` | Product gallery, breadcrumbs, code, summary, enquiry link, tabs, files. |
| `templates/project.html` | DIY gallery and first instructions tab. |
| `templates/page.html` | Informational HTML, with homepage hero images. |
| `templates/search.html` | Search results container populated by JavaScript. |
| `templates/components/card.html` | Shared listing card. |
| `static/css/site.css` | All site styling, including successive overrides and mobile layout adjustments. |
| `static/js/site.js` | Navigation toggle, product tabs, browser-local search. |
| `data/` | Generated structured JSON consumed by the builder. |
| `cache/html/`, `cache/manifest.json` | Expected raw HTML cache and resumable crawl state; `cache/` was absent at review. |
| `reports/` | Generated reports plus `visual-comparison.md` and screenshot pairs. |
| `dist/` | Generated publishable website. |
| `dist2/`, `dist.zip` | Additional output artifacts present locally; no active pipeline code reads or updates these. Their provenance was not verified. |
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

Rich-text extraction removes scripts/styles, event-handler attributes and selected spreadsheet metadata; converts forms to disabled static markup; normalizes remote assets and local page links. It is a targeted transformation for the known source HTML, not a general-purpose untrusted-HTML sanitizer. Templates render extracted fragments with `|safe`.

## Build and browser behavior

`build.py` requires at least one content record, then recreates `dist/`, copies CSS/JS, renders every record and an additional search page, and writes `reports/build.json`. Missing JSON files default to empty values; the builder does not require a complete crawl.

Source route `/Something/` becomes `dist/Something/index.html`; `/` becomes `dist/index.html`. After rendering, root-relative `href`, `src`, and `action` attributes become relative filesystem-compatible paths, preserving query/fragment components. Many navigation/category/card links are displayed only when their target exists in the extracted record set. This suppresses unavailable items in listings but does not repair every possible rich-text link.

Search embeds `window.DALA_SEARCH_INDEX` directly in `search/index.html`, avoiding fetch calls under `file://`. It contains products only, in extraction order, with name, relative URL, first gallery image and first 240 description characters. Search is a case-insensitive substring match over name plus that description excerpt. There is no ranking, tokenization, code search, pagination, or DIY search. Empty queries show no results/message.

JavaScript also toggles mobile navigation and active product tabs. Hero templates hide every slide after the first; there is no slideshow rotation logic. Gallery links open remote images in a new tab. Enquiry links go to the local contact page. Newsletter fields are disabled; extracted contact forms are static and disabled. Project detail renders the first tab only.

Styling recreates the black background, red controls/headings, image cards and white content panels. CSS has many later overrides, including mobile overflow/layout behavior; inspect the full cascade before changing an earlier rule. Historical screenshot comparisons cover desktop 1440×900 and mobile 390×844.

## Commands and verification

Use an existing environment with the declared dependencies. The README's pip setup instructions do not override the parent restrictions.

```bash
python scrape.py --reprocess-cache        # Requires existing manifest and HTML cache
python scrape.py --limit 100              # Network crawl; saves remaining queue
python scrape.py --refresh https://www.dala.co.za/Products
python build.py                          # Deletes/recreates dist/
python validate.py                       # Writes reports/validation.json
python -m http.server 8000 --directory dist
```

Add `--insecure` only if needed for an observed certificate failure. The README records a historical invalid certificate; its present state is unverified. Other crawl flags: `--delay`, `--timeout`, `--retries`.

Validation reports missing discovered routes, duplicate product IDs, missing descriptions/images, invalid category relationships, unexpected structures, extraction warnings, broken local anchors, live Dala page anchors, and root-relative image references. Exit status is nonzero only for broken local links, live internal links, root-relative image references, or missing homepage/product index. Other report findings do not fail the command. Validation does not fetch remote assets, establish visual parity, or prove all findings are absent just because exit status is zero. There is no dedicated test suite among the inspected project source files.

## Available evidence and limitations

- Existing `reports/build.json` records 1,349 generated pages, 799 products, 424 categories, 116 projects, and both homepage/product index present. These are saved build results, not a fresh verification.
- README historically reports 1,367 discovered URLs, 19 product URLs returning HTTP 500, and an Art Sand Sheets product without a description. These claims were not rechecked against the live site.
- `reports/scrape.json`, `reports/validation.json`, and `cache/` were absent at review. The README references reports that are not currently available here. Do not infer a clean validation or resumable crawl from the README alone.
- Remote images depend on the source server and browser TLS handling. No source assets are downloaded by the crawler.
- No crawl, rebuild, or validation was run for this documentation update; generated output and existing datasets were left untouched.

## Where to make changes

- Crawl scope, retries, caching, or extraction: `scraper/core.py`; CLI options also need `scrape.py` updates.
- New record fields: extraction first, then JSON consumers/templates/search/validation as applicable. Reprocess only when a valid cache is available.
- Layout/content rendering: relevant template plus `static/css/site.css`; rebuild afterward.
- Browser interaction/search matching: `static/js/site.js`; search-index contents are assembled in `build.py`.
- Route/file compatibility: `canonical()` / `local_url()` in core and `relative_target()` / `file_ready_html()` in build; validate direct-file navigation after changes.
- Verification changes: `validate.py`; remember report findings and process failure conditions are separate.
