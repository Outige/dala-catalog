# Dala — Modern Static Catalogue Website

## 1. Assignment

Build a modern, responsive product catalogue for Dala using the existing `dala-scraper` repository and its structured scraped content. The website must look and behave like a contemporary ecommerce storefront for product discovery, but must not sell anything. Deliver a working implementation, not merely a mockup or proposal.

This brief is authoritative for the new presentation layer. Read the repository's parent `AGENTS.md` and existing `project-context.md` before making changes. Inspect the actual data and implementation rather than assuming that every historical record or field is complete.

### Success criteria

- Visually engaging, image-led homepage and restrained, highly usable catalogue pages.
- All existing product records remain discoverable, with original product photographs and copy preserved.
- Modern and original builds coexist independently.
- Entire site works as generated static HTML, CSS and vanilla JavaScript, including direct `file://` browsing.
- No transactional or stockist functionality.
- Routine content and styling changes are documented and straightforward.

## 2. Scope and non-goals

### Include

- Homepage, all-products listing, simplified category/subcategory listings, new-products collection, product details, search results, catalogue link, and basic company/contact information using existing verified content where appropriate.
- Shared responsive header, navigation, search, footer and reusable product cards.
- Existing product descriptions, product codes, sizes, gallery images, specifications, instructions and related products where present.

### Exclude

- Prices, price placeholders, currency fields, discounts, shopping cart, checkout, payment, accounts, wishlists, stock levels, availability, stockist directory, product enquiry or other product-level calls to action.
- Blogs, social responsibility, DIY project pages and general downloads section. Preserve genuine product usage instructions; do not confuse them with DIY projects. The catalogue document is an explicit exception to the downloads exclusion. Omit other downloadable-file links by default in this first version.
- Any attempt to reproduce the original website layout in the modern build.
- Backend services, CMS, database, analytics, external search services, administration UI, newsletter submission and non-functional forms.
- Rescraping or downloading images as a prerequisite to the redesign.

## 3. Architecture and isolation (mandatory)

Retain the original scraper, existing data contracts and faithful reconstruction. Add a completely separate Python entry point named exactly `build-fancy.py`.

```text
 dala-scraper/
 ├── data/                       # Existing shared source JSON; read only for modern build
 ├── scraper/                    # Existing scraper, unchanged
 ├── build.py                    # Existing faithful build, unchanged
 ├── templates/                  # Existing templates, unchanged
 ├── static/                     # Existing assets, unchanged
 ├── dist/                       # Original output, untouched by modern build
 ├── build-fancy.py              # New independent builder
 ├── templates-fancy/            # Modern Jinja2 templates and components
 ├── static-fancy/
 │   ├── css/theme.css           # Design tokens
 │   ├── css/site.css            # Layout and components
 │   ├── js/site.js              # Shared interactions
 │   └── images/                 # Local UI assets and intentional placeholders
 ├── config-fancy/
 │   ├── homepage-fancy.json
 │   ├── category-mapping.json
 │   ├── new-products.json
 │   └── site-fancy.json
 ├── dist-fancy/                 # Generated modern output
 ├── reports/fancy-build.json    # Separate modern build diagnostics
 ├── validate-fancy.py           # Recommended independent validation entry point
 └── README-FANCY.md             # Required maintenance guide
```

The directory structure is the recommended implementation convention; keep configuration filenames and build/output separation as specified. New Python code may use standard-library imports and the existing Jinja2 dependency; do not introduce new dependencies. Use paths relative to the script location, not the working directory. Do not change original build semantics, templates, CSS, JS, JSON or generated output. Never write generated modern HTML back into source templates. Rebuilding fancy may replace only `dist-fancy/`; guard destructive operations against unexpected paths and validate inputs before deleting a previous output. Use a temporary output directory if practical. Do not access restricted files, including `private/`, nested private folders, `data/confidential/`, `.env`, `*.key`, `*.pem`, or spreadsheet/CSV pricing data. Never use BTS EXCL, DIST EXCL or currency columns.

Use Jinja2 at build time, semantic HTML and vanilla CSS/JS at runtime. No React, Vue, Next.js, npm bundler, API, application server, service worker dependency or external runtime library. A basic static HTTP server is optional for preview only. Do not rely on fetch/XHR of local JSON, ES modules requiring HTTP, absolute root-relative navigation, or history routing that requires a server. Embed appropriately escaped data or emit ordinary local JS data files loaded by classic script tags. Escape `<` and other script-sensitive characters when serializing JSON into HTML; never interpolate untrusted content into `innerHTML`. Use relative paths including `index.html` where required for direct filesystem navigation. Use query parameters for browse state and search, not server endpoints. Remote product assets remain remote, so internet access may still be required to display them; static does not mean offline.

Commands:

```bash
python build.py
python build-fancy.py
python validate-fancy.py
python -m http.server 8000 --directory dist-fancy
```

## 4. Existing content contracts

Inspect these source files (documented in `project-context.md`):

| Source | Use |
|---|---|
| `products.json` | Canonical product records: `id`, `name`, `code`, `product_codes`, `sizes`, `summary`, `gallery`, `breadcrumbs`, `category_ids`, `tabs`, `description`, `files`, `related_product_ids`, `url`, `source_url` |
| `categories.json` | Existing taxonomy, parent and children relationships, listing cards; exclude project categories |
| `product_index.json` | Original top-level categories and category imagery, useful for mapping |
| `homepage.json` | Original logo, existing banners and cards if relevant; not a layout specification |
| `pages.json` | Verified company/contact content and catalogue references if present |
| `assets.json` | Existing remote image references and alt text |
| `url_map.json` | Source route resolution where useful |

Historical build report cited 799 products, 424 categories and 116 projects; these are not freshly verified counts. Derive actual counts from the current dataset. Do not hardcode them or assume all records have images/descriptions. Preserve product IDs, names, wording, codes, image URLs, gallery order and valid relationships. Do not rewrite copy, fabricate variants or enhance photographs. Render rich content only after checking that it is safe and does not embed excluded navigation, scripts, forms, pricing or irrelevant download controls. Preserve meaningful formatting and table values. Report missing fields rather than inventing facts.

Use a modern route map based on stable product IDs or existing stable slugs, resolving collisions deterministically. Rebuild all internal links to target generated fancy pages. No dependence on original `dist/`. Avoid linking to excluded DIY or general download pages. External image and catalogue URLs are allowed. Log unresolved content links and omit or render as plain text where necessary rather than sending users to irrelevant fallback pages.

## 5. Visual design

### Direction

Use the supplied product-grid visual reference as the primary reference for category and all-product browsing (ignore prices). Use https://flyingtiger.com/ as inspiration for the contrast between colourful homepage merchandising and understated catalogue browsing, not as a source of assets or a layout to clone. The original Dala website is a content source only.

The interface is predominantly monochromatic. Colour comes from the authentic Dala logo, original products, campaign photography and category images. Avoid heavy red/yellow UI branding, gradients, ornamental shapes, elaborate shadows, glass effects, excessive rounding, generic decorative icons or a corporate-looking interface. Do not artificially unify inconsistent product packaging by changing photographs.

### Initial design tokens (recommended defaults, adjustable)

- Page background `#F1F1F1`; image containers `#FFFFFF`; primary text `#171717`; secondary text `#595959`; borders `#D9D9D9`.
- Use Inter if locally available, otherwise a modern system sans-serif stack (`system-ui`, Arial, sans-serif). Do not require an external font CDN.
- Base font 15–16px; product titles 14–15px; section headings 24–32px; page titles 30–40px. Use responsive sizing rather than oversized headings.
- Spacing scale 4, 8, 12, 16, 24, 32, 48, 64px. Subtle corner radii 4–8px. No decorative card shadows. Focus indicators must remain visible.
- Broad content area with approximately 24–40px desktop gutters, 16px mobile gutters; avoid excessively narrow catalogue containers. Homepage hero may extend full width.
- Short hover transitions (approximately 150–200ms); respect reduced-motion preference. No automatic moving carousels or distracting animations.

## 6. Header, navigation and footer

Every page shares a minimal neutral header with the original Dala logo linking home, prominent search input, and navigation: New, Categories, All Products, Catalogue, Contact Us. An optional About Dala link belongs in the footer rather than crowding primary navigation.

Categories opens a simple mega menu with top-level headings and subcategory links. On mobile use a clear expandable menu; search remains easy to reach. Support keyboard navigation, Escape to dismiss, visible focus and touch interaction. Do not depend solely on hover. Mark active navigation appropriately. Use actual links for navigation and buttons for toggles.

Footer: catalogue link, product navigation, existing verified company/contact details and optional About Dala link. No fabricated social links, newsletter forms, DIY/blog/download sections or stockist information. Catalogue link must resolve to the actual catalogue URL from source/configuration. If it cannot be identified, surface a build warning and a clearly labeled non-clickable placeholder rather than linking to a guessed document.

## 7. Homepage (approved section order)

1. Shared header and search.
2. Large full-width campaign hero: landscape image placeholder with controlled aspect ratio, optional short heading and link to a relevant catalogue/category page. Keep layout readable on mobile. No generated marketing claims.
3. Explore categories: colourful image tiles linking to each simplified top-level category, plus New and All Products. Use intentional, clearly labeled image placeholders initially; allow replacement with real imagery. Include all actual top-level categories, not just examples.
4. New products: horizontal row using standard product cards; allow horizontal scrolling and accessible controls if overflowing. Link to the full New collection.
5. Secondary promotional banner: replaceable image placeholder, optional title/link.
6. Featured product ranges: configurable groups of products or category links using consistent cards and section headings.
7. Digital catalogue banner: clear link to the catalogue document; no other downloads section.
8. Minimal footer.

Homepage content is independent of templates and editable through `homepage-fancy.json`. Provide a visually coherent first build with placeholders for hero and category imagery. Do not use unrelated stock imagery or silently invent new-product status. If new/featured IDs are not curated, use a labeled placeholder or empty-state design and document how to populate them. If using example featured products, select valid source IDs and label the selection as provisional in configuration/documentation. Do not infer that products are new from extraction order.

## 8. Simplified taxonomy

Introduce a modern taxonomy in `category-mapping.json` without modifying the source taxonomy. Inspect actual records, then map into a small number of intuitive product families, ideally two navigation levels. Initial illustrative families: Paint, Dough & Clay, Drawing, Craft, Adhesives, Kits, and other genuine families required by the data. These names are provisional, not a fixed exhaustive list. New is a curated collection, not a mutually exclusive product type. All Products includes every valid product once.

Use stable slugs and source category IDs as the mapping basis; allow explicit product overrides. Map nested source categories intelligently, accounting for overlapping memberships and repaired source relationships. Products may belong to multiple useful categories; deduplicate within each listing. Do not map project categories. Include an explicit fallback category for genuinely unmapped records so nothing disappears. Report mappings, unmapped products, invalid IDs, empty categories and duplicate assignments. Do not expose hundreds of original categories as the modern primary navigation. Choose sensible category ordering and record the rationale in the README or build report.

## 9. Product listing and browsing

Use one shared listing layout across All Products, category, subcategory, New and search results. Maintain an ecommerce visual style without commerce controls.

### Layout

- Breadcrumbs where meaningful; clear page heading, product count, horizontal category/subcategory filter controls, sorting and grid.
- No persistent sidebar. Category and subcategory controls appear above the grid; mobile controls scroll horizontally without causing page-level horizontal overflow. Clearly indicate selection and offer reset/all options.
- Desktop: 6–7 columns depending on width; tablet: 3–4; mobile: 2. Suggested breakpoints: 2 below 600px, 3 from 600px, 4 from 768px, 6 from 1100px, 7 from 1440px, adjusted for legibility.
- Initial 48 products; Load more appends the next 48 without page reload. Hide the button when exhausted. No infinite scroll.
- Sorting: default stable source/curated order, A–Z, Z–A. Do not offer price, popularity or stock sorting. Filter and sort instantly in JavaScript, reset visible count on changes, show matching count and useful zero-results message.

### Product card

Use consistent white image containers on light-grey page background, with subtle rounded corners, near-square or portrait image areas (choose a single ratio matching the supplied reference). Keep products fully visible using `object-fit: contain`, adequate inner spacing, and original aspect ratio. Do not crop packaging, stretch, recolour, remove backgrounds, use blend modes that alter product pixels, or add artificial shadows to photos. White backgrounds inside source images are acceptable. Product name below image, left aligned; no price, badges, description, cart button, enquiry button or stock info. The entire card is a real link to its detail page. Subtle image zoom on hover only if it does not clip important content. Missing images use a neutral placeholder with appropriate text; do not substitute unrelated imagery.

### Browse state

Preserve category, subcategory, sort, search, number loaded and scroll position when returning from a detail page. Use URL query parameters for shareable filters and sort; use browser history state and optionally session storage for scroll and load count. Storage can be restricted under `file://`; handle exceptions and provide a history/URL-based fallback. Restore grid state before restoring scroll. Browser Back/Forward must work without a server. Provide static category links and useful first-render content even before JS starts.

## 10. Product details

Purely informational. Breadcrumb trail, two-column desktop layout with large original gallery on left and content on right; stack naturally on mobile. Use thumbnails for multiple gallery images, keyboard-accessible selection and meaningful alt text. Single-image products need no redundant thumbnails. Preserve gallery order; do not fabricate product images.

Right column: exact product name, existing product codes, summary/description and available sizes or variants if present. Sizes are informational, not purchasable option selectors. Preserve meaningful associations between codes and sizes; do not invent combinations. Include existing specifications and directions for use below or in simple accessible accordions/tabs. Avoid duplicating summary and description when identical. Retain original tables and lists, make wide tables scroll within their container. Show related products where actual valid relationships exist; if none, omit the section rather than inventing claims. Use the same product card component. No product CTA, stockist list, enquiry button, add-to-cart, purchase UI or pricing.

## 11. Client-side search

Prominent search field in shared header, present across pages. Build a product-only search index at generation time containing product ID, name, product codes, simplified category names, full available description text, thumbnail and destination route. Do not include prices or excluded content. Load the index once per page as a local static JS asset or equivalent file-compatible representation. Keep listing payloads compact and avoid duplicating full descriptions unnecessarily.

- Case-insensitive, partial-word and multi-token matching across names, SKUs, categories and description keywords. Normalize whitespace and optionally accents; preserve exact source code display.
- Rank exact SKU/name first, then name/code prefixes, name/code substring, category matches, then description matches. Stable tie-breaking. Exact codes must be discoverable regardless of case. Use modest debouncing for suggestions if needed.
- Instant dropdown suggestions with thumbnails and names, approximately 6–8 suggestions, plus a link to all results. Enter opens dedicated search results with query preserved; Escape dismisses; keyboard arrows and focus work predictably. Avoid distracting suggestions on empty queries.
- Search results use the standard product grid, count, sort, filters and Load more. Empty queries and no results have distinct useful states; allow editing/resetting the query.
- All operations run locally; no external service, network query, backend or tracking. Render text safely. Ensure search works when served over HTTP and opened as local files, even from nested product pages.

## 12. Editable configuration and maintenance

The following are recommended schemas, not existing files. Implement and document the actual schema consistently. Configuration is read at build time; no admin panel. Use relative local image paths or verified remote URLs. Validate ID references and reject dangerous paths or invalid types. Warn about missing optional content, and fail clearly for malformed mandatory configuration.

`config-fancy/homepage-fancy.json` — editable ordered sections, image paths, headings, links, and featured IDs. Example:

```json
{
  "sections": [
    {"type": "hero", "image": "images/hero-placeholder.svg", "title": "", "link": "all-products"},
    {"type": "categories"},
    {"type": "new_products"},
    {"type": "banner", "image": "images/banner-placeholder.svg", "title": ""},
    {"type": "featured", "title": "Featured ranges", "product_ids": []},
    {"type": "catalogue"}
  ]
}
```

Header and footer are shared layout rather than editable merchandising sections. Section links should use documented logical route keys resolved at build time.

`config-fancy/category-mapping.json` — ordered categories, optional category images, nested subcategories, source category ID mappings and explicit product overrides. Example shape:

```json
{
  "categories": [
    {"id": "paint", "name": "Paint", "image": "images/category-paint.svg", "source_category_ids": [], "children": []}
  ],
  "product_overrides": {}
}
```

`config-fancy/new-products.json` — ordered manually selected product IDs, e.g. `{"product_ids": []}`. Do not present arbitrary products as new.

`config-fancy/site-fancy.json` — catalogue URL, logo reference, verified contact details, navigation labels/order and other site-wide settings. Example `{"catalogue_url": null}` indicates pending configuration, not a functional link.

`static-fancy/css/theme.css` — central CSS custom properties for palette, typography, spacing, maximum content width, image aspect ratio, radii and related visual tokens. Keep component-specific layouts in `site.css`.

### Required README-FANCY.md

Write a practical guide for someone modifying the website without an AI. For each task give exact file paths, field names, before/after examples, valid ID/path formats, and any necessary rebuild commands. Cover:

1. Building and previewing original vs modern sites, outputs and differences.
2. Replacing hero, secondary banner and category images, including where to put files and suggested aspect ratios.
3. Reordering, enabling/disabling or editing homepage sections.
4. Featuring products and marking products as new; how to find real product IDs in `products.json`.
5. Adding, renaming, reordering and remapping categories/subcategories and resolving unmapped products.
6. Changing colours, typography, spacing, product grid and card image proportions.
7. Updating catalogue link, navigation and verified contact details.
8. Incorporating newly scraped products using the existing scraper workflow, rebuilding and checking mappings; warn that `--reprocess-cache` requires valid cache and manifest and can otherwise empty data.
9. Understanding validation output, diagnosing missing images/broken links, and testing direct-file navigation.
10. What is deliberately unsupported (commerce, backend, offline image archive, automatic new-product detection).

## 13. Quality requirements

### Responsive and accessible

Use semantic landmarks, logical heading hierarchy, descriptive page titles, skip link, sufficient contrast, visible keyboard focus, accessible names for icon buttons and form inputs, and meaningful image alt text. Ensure interactive controls are usable by keyboard and touch. Search/filter result counts should be announced appropriately without excessive announcements. Avoid hover-only interactions. Respect reduced motion. Aim for WCAG 2.2 AA principles without claiming audited compliance. Test at 390px, 768px, 1024px and 1440px, and a narrow 320px viewport. No unintended page-level horizontal scroll.

### Performance and static SEO

Reserve image dimensions or aspect ratios to prevent layout shifts; lazy-load non-critical product images, prioritize hero and primary detail image. Do not request all hundreds of product images on initial listing view. Avoid external fonts and heavy libraries. Generate meaningful titles and descriptions from available source content, not invented marketing copy. Use genuine links and static detail pages; avoid relying entirely on JS to create discoverable content. Do not emit Product/Offer price or availability metadata. Do not declare a production canonical URL until the deployment URL is configured. If generating sitemap/robots metadata, keep it conditional on production configuration and do not interfere with direct-file browsing.

## 14. Implementation sequence

1. Inspect repository instructions, data structure, source image reference if provided, original build and validation behavior. Record baseline counts and limitations. Do not perform unnecessary network crawl.
2. Create isolated fancy configuration, taxonomy mapping and route generation. Validate all data contracts and product coverage.
3. Build shared templates, design tokens, header, navigation and product card. Implement homepage placeholders and sections.
4. Build listings, product detail pages, contact/company pages and catalogue link. Ensure real relative links and safe content rendering.
5. Implement client-side search, filters, sort, Load more, responsive navigation, gallery and state restoration.
6. Generate separate modern output, run validation and browser tests where tooling permits. Correct defects; do not claim tests that were not run.
7. Deliver maintenance README, build report and short implementation summary identifying unresolved content/configuration issues.

## 15. Acceptance checklist

- [ ] `python build.py` retains original functionality; modern changes do not alter its code, source data, templates, assets or output.
- [ ] `python build-fancy.py` independently generates `dist-fancy/` and can be rerun safely.
- [ ] All valid source product IDs have a modern detail page and appear in All Products exactly once; no DIY project records are included.
- [ ] Simplified categories have valid mappings, no silently dropped products and a report of unmapped records.
- [ ] Homepage sections appear in approved order, with replaceable placeholders and configurable curated content.
- [ ] All listing pages share the approved neutral grid and have no pricing or purchase UI.
- [ ] Product images, names, codes, descriptions and existing product information are preserved; absent information is not fabricated.
- [ ] No stockist or product CTA functionality, blogs, DIY, social responsibility or general downloads page.
- [ ] Verified catalogue link is functional when available; missing URL is explicitly reported.
- [ ] Header search supports exact SKU/name, partial name, category and description matches; suggestions and results are usable.
- [ ] Filters, sorting, count, 48-item incremental loading, zero states and browser return state behave as specified.
- [ ] Relative links, nested paths, images, scripts and CSS work under both HTTP and `file://`, subject to remote image availability.
- [ ] Mobile menu, search, filters and gallery work with touch and keyboard; grids meet responsive requirements.
- [ ] No unexpected external runtime dependency, analytics, network search, database or backend.
- [ ] No broken generated internal links, duplicate routes, or links to excluded pages. Remote asset availability is reported separately if checked.
- [ ] `README-FANCY.md` contains concrete maintenance examples matching delivered files.
- [ ] Validation report distinguishes hard failures, warnings, historical data issues and untested behavior; return a nonzero status for critical failures.

## 16. Decisions delegated to the implementer

Exact taxonomy names/mapping, CSS breakpoints, image aspect ratio, font availability, route format, search scoring details, and precise configuration schemas may be refined to suit actual data and reference imagery while preserving all confirmed behavior. Initial hero/category assets, featured selections, verified catalogue URL and curated new-product IDs may be unavailable; use transparent placeholders or empty states and document outstanding inputs. Do not ask the user to supply these before implementing the first version. Do not invent them as facts. About/contact content may be included only to the extent available from verified source material. Product-specific downloadable attachments are omitted in v1 as a conservative interpretation of the downloads exclusion. No production deployment or offline image migration is requested.

This brief was prepared from the user's approved design discussion and supplied project-context documentation. The actual repository has not been inspected or built as part of writing this brief. The implementing agent must verify source counts, field shapes, links and visual reference before claiming completion.
