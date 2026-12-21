# Dala Shopify catalogue

The unpublished **Dala 3.0 Catalogue** theme uses Shopify's products, Files,
collections, menus, pages and product metafields. The generated `../dist-fancy`
site is the migration source. Its product IDs are the Shopify product handles.

## Maintain the preview

- Under **Online Store > Themes**, open the catalogue theme's editor. The
  **Dala hero** and **Dala banner** sections each have a Desktop image and a
  Mobile image setting. One selected image serves both layouts. No hero or
  banner artwork is selected initially.
- Edit the categories and their order in the **Dala catalogue** menu. The
  theme uses its nested category links for the header and collection filters.
  Assign a new product to All Products, its parent category and the applicable
  subcategories. Add it to New Products only when it is part of that range.
  Add matching category and subcategory title tags for category scoped search.
- The manually ordered **All Products** collection uses the handle `all`.
  Shopify serves it at `/collections/all` and redirects the earlier
  `/collections/dala-all` address to it. Keep this handle and the
  collection's Manual sort setting to retain Featured order.
- Edit product descriptions and media on the product itself. The Dala
  product metafields hold the summary, displayed codes, sizes, product
  information panels and related products. The information panels preserve
  the source HTML tables using ordered JSON objects with `title` and `body` fields.
- Use the Shopify page records for About Dala and Contact Us. Header and
  footer navigation has its own native menus. The Digital catalogue link
  points to the document service used by the source site.

## Catalogue Mode

**Theme settings > Catalogue Mode** hides pricing, purchase controls and sold
out labels. The imported variants are also priced at R0 with inventory
tracking enabled, zero available inventory and overselling disabled. Inventory
is the server side purchase block. Keep it at zero while displaying the
catalogue. When preparing to sell, configure actual prices and inventory,
enable checkout on an eligible Shopify plan, and switch off Catalogue Mode.
The theme setting controls presentation. It does not change stock or checkout
settings by itself.

## Local maintenance

Run `python3 migrate.py audit` in this directory to regenerate the source audit.
Run `python3 build.py theme` to package the theme files here as a Shopify ZIP.
Catalogue search uses a paginated live Shopify collection view and the source
site's scoring rules. Shopify's native search provides the initial result
set and the fallback when the browser cannot load the collection view.

See the source audit for missing local files, the barcode audit for values
Shopify rejected, and the Shopify verification report for the checks run
against the private storefront and Admin API.
