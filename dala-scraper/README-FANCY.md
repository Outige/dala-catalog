# Modern Dala catalogue

The modern catalogue is generated from the existing scraped JSON. It has its own builder, templates, configuration, assets, output and reports. The original reconstruction still uses `build.py`, `templates/`, `static/` and `dist/`.

## Build and preview

From `dala-scraper/`:

```bash
python3 build-fancy.py
python3 validate-fancy.py
python3 -m http.server 8000 --directory dist-fancy
```

Open `dist-fancy/index.html` directly for `file://` browsing, or `http://localhost:8000/` for a server preview. The original site is built separately with `python3 build.py` and appears in `dist/`. The modern build only replaces `dist-fancy/`. Its report is `reports/fancy-build.json`; validation writes `reports/fancy-validation.json`.

Scraped images are cached persistently in `cache/product-images/`. Cache missing images with `python3 scrape.py --cache-images --insecure` (omit `--insecure` when the certificate works), then rebuild. Builds never download images. `build-fancy.py` accepts `--image-mode primary-local` (the default: package main product images only), `--image-mode remote-only` (all scraped images stay remote), and `--image-mode all-local` (package all cached product-gallery and other source images). Missing cache entries stay remote and are reported. Packaged images keep their remote URL as a browser fallback. No production deployment is part of this build.

## Edit images and homepage sections

Put local replacements in `static-fancy/images/`. Image paths in configuration start with `images/`, for example `images/summer-hero.jpg`. Allowed formats are SVG, PNG, JPG, JPEG and WebP. Paths cannot leave that image directory. HTTPS image URLs are also accepted. The current hero, banner and category tiles use original SVG artwork. Run `python3 generate-category-art.py` after editing the category artwork generator.

PNG or JPEG works without template changes. Export at these dimensions or larger in the same aspect ratio:

| Placement | Desktop image | Mobile image | Composition |
| --- | --- | --- | --- |
| Hero | 1600 × 680 (about 2.35:1) | 800 × 1000 (4:5) | Keep the left side dark or quiet for the title; on mobile reserve the lower third for text. |
| Secondary banner | 1400 × 460 (about 3:1) | 800 × 720 (10:9) | Keep the left side quiet on desktop and the lower part quiet on mobile. |
| Category tile | 800 × 640 (5:4, displayed near 400 × 320) | Same file | Keep the subject within the central 80%; the tile may be cropped slightly. |

Use JPEG for photographs and PNG for flat artwork or transparency. Compress before committing: a practical target is under 500–800 KB for a large banner and under 200 KB per category tile. Keep the same dimensions for every tile. The desktop and mobile hero are separate files because one wide image crops poorly on a phone.

Edit `config-fancy/homepage-fancy.json`. To replace the hero:

```json
{"type": "hero", "image": "images/hero-studio.svg", "mobile_image": "images/hero-studio-mobile.svg", "title": "Explore Dala products", "link": "all-products"}
```

becomes:

```json
{"type": "hero", "image": "images/summer-hero.jpg", "mobile_image": "images/summer-hero-mobile.jpg", "title": "Explore Dala products", "link": "paint"}
```

The section array is ordered: `hero`, `categories`, `new_products`, `banner`, `featured`, `catalogue`. Keep each section once in that order. Add `"enabled": false` to hide a section, or change it to `true` to show it again. For example, `{"type": "banner", "enabled": false, "image": "images/collection-banner.svg"}` hides the second banner. Optional text, images and links can be cleared to simplify a section. The supported `link` values are `all-products`, `categories`, `new`, or a category slug such as `paint`. For a new campaign image, edit `banner.image` and optionally `banner.mobile_image` the same way. Change each category's `image` in `config-fancy/category-mapping.json` to swap a tile. Rebuild after every config or asset change.

## Curate products

Product IDs are the 16 character lowercase hexadecimal `id` values in `data/products.json`; names are nearby in each product object. Search that file for a known product name, then copy its `id`. Do not use IDs from `data/projects.json`. For example, Pearlescent Acrylic Paint has ID `f4ec7dd2380a9ab7` in the current dataset.

New is explicitly curated in `config-fancy/new-products.json`:

```json
{"product_ids": []}
```

After verifying that a product really is new, add its ID in the desired order:

```json
{"product_ids": ["f4ec7dd2380a9ab7"]}
```

That example demonstrates the format only; the current configuration deliberately keeps New empty because recency has not been verified. The homepage shows the first 12 curated IDs. The full New page shows every curated ID.

For featured products, edit the `featured.product_ids` array in `config-fancy/homepage-fancy.json`. When it is empty, the section displays the configured `category_ids` as range links. To feature a specific product, change `"product_ids": []` to `"product_ids": ["f4ec7dd2380a9ab7"]` after making the editorial selection. Product titles, codes and photos always come from the source JSON.

## Edit categories

`config-fancy/category-mapping.json` defines the ordered modern families. Each category has `id` (URL slug), `name`, `image`, `source_category_ids` and `children`. Children have their own `id`, `name` and source IDs. Product source memberships include ancestors, so a mapped parent includes descendants. The current 11 families follow the source's genuine top level; 30 curated subcategories make the second level manageable. The `other` fallback keeps unmapped records visible.

Example rename:

```json
{"id": "paint", "name": "Paint & Mediums", "image": "images/category-paint.svg", "source_category_ids": ["2272055d114df9e8"]}
```

Change only `name` to `"Paints & Mediums"` to keep links stable. To replace its tile art, change `image` to `"images/paint-tile.jpg"` after putting the file under `static-fancy/images/`. Reorder category objects to change navigation and homepage order. Slugs use lowercase letters, digits and hyphens; changing a slug changes the generated URL.

To map a new source branch, find its `id` in `data/categories.json` and add it to the correct `source_category_ids` list. Only source records with `"type": "category"` are valid; DIY project categories are rejected. To create a subcategory, add a child object with a unique slug and source category IDs. To assign one product explicitly, add an override such as:

```json
"product_overrides": {"f4ec7dd2380a9ab7": ["paint/acrylic"]}
```

Overrides add memberships. `paint` alone adds the parent; `paint/acrylic` adds the parent and child. Inspect `unmapped_product_ids`, `empty_categories`, `empty_subcategories`, `duplicate_category_assignments` and `invalid_source_memberships` in `reports/fancy-build.json` after rebuilding. Multiple genuine category assignments are allowed; products appear only once inside each listing. All Products always includes every product exactly once.

## Edit site settings and styles

`config-fancy/site-fancy.json` holds `logo_url`, `catalogue_url`, ordered `navigation`, and verified `contact` values. Change a label or move an item in `navigation` to alter the header. Route keys are `new`, `categories`, `all-products`, `catalogue` and `contact`. The footer has its own minimal links in `templates-fancy/base.html`.

The catalogue URL is set to the verified Adobe catalogue supplied by the site owner. To change it, replace `catalogue_url` with another verified HTTPS URL. The header, homepage and footer use it. The email, telephone, hours and addresses in `contact` were transcribed from `data/pages.json`'s Contact Us record; update them only when verified.

Change palette, typography, spacing, maximum width, gutter, card image aspect ratio and radii in `static-fancy/css/theme.css`. For example, change `--page: #f1f1f1;` to `--page: #ececec;`. Change grid breakpoints and component layouts in `static-fancy/css/site.css`; the `.product-grid` rules set 2 columns on phones, 3 at 600px, 4 at 768px, 6 at 1100px and 7 at 1440px. Change `--card-ratio: 1 / 1` to `4 / 5` for taller white image containers; images themselves retain `object-fit: contain`.

## Incorporate newly scraped products

Use the existing scraper workflow only when a fresh crawl is needed, then rebuild both sites as required:

```bash
python3 scrape.py --insecure
python3 build-fancy.py
python3 validate-fancy.py
```

Use `--insecure` only if the source certificate actually requires it. `python3 scrape.py --reprocess-cache` requires a valid `cache/manifest.json` and cached HTML; without them it can empty the generated JSON. Check the cache before using that option. After any scrape, inspect the mapping report for unmapped products and invalid source IDs, review New/featured curation, and check newly generated detail pages. The modern builder never changes `data/`, the scraper or the original output.

## Validate and troubleshoot

`python3 validate-fancy.py` checks generated local links, required pages, detail coverage and All Products membership. A nonzero exit signals a hard failure. `reports/fancy-validation.json` separates `hard_failures`, `warnings`, `historical_data_issues` and `untested`. Missing images or descriptions are source data issues; missing catalogue and New selections are editorial inputs. `reports/fancy-build.json` also lists `omitted_internal_content_links`: source rich-text links deliberately rendered as plain text because they do not have approved modern destinations.

For a missing image, inspect the product's `gallery[].remote_url` in `data/products.json`. A missing source reference differs from a remote server or TLS failure, which local validation cannot verify. For a broken link, inspect `broken_local_references` and the generated page path in the report. Test `dist-fancy/index.html`, a category, a product and search results directly under `file://`, then test the same pages through the optional server. Search and browsing use local classic scripts; no fetch or backend is required.

The modern site deliberately has no prices, purchases, stock levels, accounts, enquiries, backend, general downloads area, DIY pages, offline image archive, or automatic New detection.
