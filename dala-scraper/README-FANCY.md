# Modern Dala catalogue

The modern catalogue is generated from the existing scraped JSON. It is the static website produced by this project, with its builder, templates, configuration, assets, output and reports.

## Build and preview

From `dala-scraper/`:

```bash
python3 build-fancy.py
python3 validate-fancy.py
python3 -m http.server 8000 --directory dist-fancy
```

Open `dist-fancy/index.html` directly for `file://` browsing, or `http://localhost:8000/` for a server preview. The build replaces `dist-fancy/`, which GitHub Pages publishes. Its report is `reports/fancy-build.json`; validation writes `reports/fancy-validation.json`.

Scraped images are cached persistently in `cache/product-images/`. Cache missing images with `python3 scrape.py --cache-images --insecure` (omit `--insecure` when the certificate works), then rebuild. Builds never download images. `build-fancy.py` accepts `--image-mode primary-local` (the default: package main product images only), `--image-mode remote-only` (all scraped images stay remote), and `--image-mode all-local` (package all cached product-gallery and other source images). Missing cache entries stay remote and are reported. Packaged images keep their remote URL as a browser fallback. No production deployment is part of this build.

## Edit images and homepage sections

Put local replacements in `static-fancy/images/`. Image paths in configuration start with `images/`, for example `images/summer-hero.jpg`. Allowed formats are SVG, PNG, JPG, JPEG and WebP. Paths cannot leave that image directory. HTTPS image URLs are also accepted. The category tiles use locally downloaded Shopify collection images. The hero and secondary banner use wide artwork downloaded from Shopify Files. Category images remain independently configurable.

PNG or JPEG works without template changes. Export at these dimensions or larger in the same aspect ratio:

| Placement | Desktop image | Mobile image | Composition |
| --- | --- | --- | --- |
| Hero | 1600 × 680 (about 2.35:1) | 800 × 1000 (4:5) | Keep the left side dark or quiet for the title; on mobile reserve the lower third for text. |
| Secondary banner | 1400 × 460 (about 3:1) | 800 × 720 (10:9) | Keep the left side quiet on desktop and the lower part quiet on mobile. |
| Category tile | 800 × 640 (5:4, displayed near 400 × 320) | Same file | Keep the subject within the central 80%; the tile may be cropped slightly. |

Use JPEG for photographs and PNG for flat artwork or transparency. Compress before committing: a practical target is under 500–800 KB for a large banner and under 200 KB per category tile. Keep the same dimensions for every tile. The desktop and mobile hero are separate files because one wide image crops poorly on a phone.

Edit `config-fancy/homepage-fancy.json`. To replace the hero:

```json
{"type": "hero", "image": "images/hero-shopify.jpg", "mobile_image": null, "title": "Explore Dala products", "link": "all-products"}
```

becomes:

```json
{"type": "hero", "image": "images/summer-hero.jpg", "mobile_image": "images/summer-hero-mobile.jpg", "title": "Explore Dala products", "link": "paint"}
```

The section array is ordered: `hero`, `categories`, `banner`, `new_products`, `featured`, `catalogue`. Keep each section once in that order. Add `"enabled": false` to hide a section, or change it to `true` to show it again. For example, `{"type": "banner", "enabled": false, "image": "images/banner-shopify.jpg"}` hides the second banner. Optional text, images and links can be cleared to simplify a section. The supported `link` values are `all-products`, `categories`, `new`, or a category slug such as `paint`. For a new campaign image, edit `banner.image` and optionally `banner.mobile_image` the same way. Change each category's `image` in `config-fancy/category-mapping.json` to swap a tile. Rebuild after every config or asset change.

## Curate products

Product IDs are the 16 character lowercase hexadecimal `id` values in `data/products.json`; names are nearby in each product object. Search that file for a known product name, then copy its `id`. IDs for items available only on source category listing cards are recorded in `reports/fancy-build.json` under `listing_only_product_ids`. Do not use IDs from `data/projects.json`. For example, Pearlescent Acrylic Paint has ID `f4ec7dd2380a9ab7` in the current dataset.

New is explicitly curated in `config-fancy/new-products.json`:

```json
{"product_ids": []}
```

After verifying that a product really is new, add its ID in the desired order:

```json
{"product_ids": ["f4ec7dd2380a9ab7"]}
```

The full New page shows every curated ID from `config-fancy/new-products.json`. The homepage carousel has its own ordered `new_products.product_ids` selection in `config-fancy/homepage-fancy.json`. It shows all valid configured IDs, skips invalid or duplicate IDs with a build warning, and hides when the selection is empty. Product titles, photos and links come from the same catalogue data as the listing pages.

For featured ranges, edit `featured.ranges` in `config-fancy/homepage-fancy.json`. Each entry contains a `title`, an `image` path relative to `static-fancy/`, and a `destination` category key such as `paint/crafters-paints/poster-paint`. Rebuild to apply the selection.

## Source categories

The catalogue follows `data/product_index.json` and the recursive `children` links in `data/categories.json`. Every product category appears under the source label and parent, including empty categories. DIY project categories are excluded. Product tags come from category listing cards and product-detail breadcrumbs, with membership propagated to their source ancestors. The build includes products with unavailable detail pages using their actual source listing cards and marks their detail pages accordingly.

`config-fancy/category-mapping.json` controls the top-level URL slugs and tile artwork only. For example:

```json
{"id": "paint", "image": "images/category-paint.jpg", "source_category_ids": ["2272055d114df9e8"]}
```

To replace tile art, update the `image` path. The source controls category labels, order, children and product memberships; refresh the scraped data to update those. Subcategory routes use slugs derived from the source URLs and retain the full hierarchy.

All Products and category listings render a shared navigation tree from the source taxonomy. The desktop sidebar stays visible while browsing the product grid. On screens up to 1024px, use the Categories button to open the drawer. Category labels navigate to their existing routes; chevrons independently expand branches. The current path is revealed automatically, and branch expansion is retained within the browser session when storage is available.

Review `reports/category-source-audit.json` for the December 2026 source comparison, and `reports/fancy-build.json` for coverage, listing-only products, unmapped products and empty categories. `validate-fancy.py` verifies every source category, listing membership and product tag.

## Edit site settings and styles

`config-fancy/site-fancy.json` holds `logo_image`, `footer_logo_image`, `favicon_image`, the remote `logo_url` fallback, `catalogue_url`, ordered `navigation`, and `contact` values. Change a label or move an item in `navigation` to alter the header. Route keys are `new`, `categories`, `all-products`, `catalogue` and `contact`. The footer has its own minimal links in `templates-fancy/base.html`.

The catalogue URL is set to the verified Adobe catalogue supplied by the site owner. To change it, replace `catalogue_url` with another verified HTTPS URL. The header, homepage and footer use it. The contact email is configured directly in `contact.email`. Hours and addresses come from the scraped Contact Us record. The prototype contact form validates locally and has no submission backend.

Change palette, typography, spacing, maximum width, gutter, card image aspect ratio and radii in `static-fancy/css/theme.css`. For example, change `--page: #f1f1f1;` to `--page: #ececec;`. Change grid breakpoints and component layouts in `static-fancy/css/site.css`; the `.product-grid` rules set 2 columns on phones, 3 at 600px, 4 at 768px, 6 at 1100px and 7 at 1440px. Change `--card-ratio: 1 / 1` to `4 / 5` for taller white image containers; images themselves retain `object-fit: contain`.

## Incorporate newly scraped products

Use the existing scraper workflow only when a fresh crawl is needed, then rebuild the catalogue:

```bash
python3 scrape.py --insecure
python3 build-fancy.py
python3 validate-fancy.py
```

Use `--insecure` only if the source certificate actually requires it. `python3 scrape.py --reprocess-cache` requires a valid `cache/manifest.json` and cached HTML; without them it can empty the generated JSON. Check the cache before using that option. After any scrape, inspect the build report for source coverage and invalid source IDs, review New/featured curation, and check newly generated detail pages. The builder reads `data/` as source input.

## Validate and troubleshoot

`python3 validate-fancy.py` checks generated local links, required pages, detail coverage and All Products membership. A nonzero exit signals a hard failure. `reports/fancy-validation.json` separates `hard_failures`, `warnings`, `historical_data_issues` and `untested`. Missing images or descriptions are source data issues; missing catalogue and New selections are editorial inputs. `reports/fancy-build.json` also lists `omitted_internal_content_links`: source rich-text links deliberately rendered as plain text because they do not have approved modern destinations.

For a missing image, inspect the product's `gallery[].remote_url` in `data/products.json`. A missing source reference differs from a remote server or TLS failure, which local validation cannot verify. For a broken link, inspect `broken_local_references` and the generated page path in the report. Test `dist-fancy/index.html`, a category, a product and search results directly under `file://`, then test the same pages through the optional server. Search and browsing use local classic scripts; no fetch or backend is required.

The modern site deliberately has no prices, purchases, stock levels, accounts, enquiries, backend, general downloads area, DIY pages, offline image archive, or automatic New detection.
