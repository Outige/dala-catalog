# Dala Shopify configuration snapshot

Exported from the connected `dala3-0-azfrqzqn.myshopify.com` store on 2026-12-23 UTC. The exported theme is **Dala 3.0 Catalogue**, the `MAIN` (published) theme, ID `181927706817`.

This directory records the live store configuration and the theme code that works with it. It is independent of the generated local prototype and theme build directory. The export used read-only Shopify Admin queries.

## Contents

| Path | Information |
| --- | --- |
| `assets/`, `config/`, `layout/`, `locales/`, `sections/`, `snippets/`, `templates/` | All 41 live theme text files, including the exact configured image and product references, editor sections, theme settings, styles, JavaScript and Liquid templates. |
| `theme-manifest.json` | Source store and theme ID, role, Shopify file sizes and MD5 checksums. |
| `store-config/navigation.json` | All six menus, nested items, link types and linked resource IDs. |
| `store-config/collections.json` | All 421 Shopify collections, titles, descriptions, SEO, image references, metafields, publications, manual source information and product membership in Shopify Featured order. Includes source categories and older collections. |
| `store-config/catalogue/products.jsonl` | 813 product records, indexed by handle, with descriptions, options, tags, SEO, status, publications, media references and metafield values. |
| `store-config/catalogue/variants.jsonl` | 3,103 variants, including product references, option values, SKU, barcodes, price, inventory policy, tracked inventory, location quantities, channel publications and delivery profiles. |
| `store-config/metafield-definitions.json` | Seven definitions across product and collection owners, with access, types, validation and capabilities. Other owner types were checked. |
| `store-config/metaobjects.json`, `shop-metafields.json` | Metaobject definitions and their current entries, and shop metafield values. |
| `store-config/pages.json`, `blogs.json`, `redirects.json` | Storefront content, page visibility and templates, blog information, URL redirects. |
| `store-config/files.jsonl` | Metadata for 3,228 Shopify Files, with IDs, URLs and available dimensions and alt text. |
| `store-config/store-settings.json`, `markets.json`, `locations.json`, `publications.json` | General store, domain, language, currency, market, location and sales channel configuration. |
| `store-config/shipping.json`, `checkout-settings.json`, `privacy-settings.json`, `policies.json` | Shipping zones and rates, checkout/account settings available through Admin API, consent policies and shop policy content. |
| `store-config/apps.json`, `commerce-settings.json` | Installed app inventory and accessible selling-plan and discount information. |
| `store-config/manual-settings.md` | Settings that need manual review or a connection with additional permissions. |
| `verification.json` | Export counts, theme checksum verification and cross-reference checks. |

The JSONL files contain one complete JSON object per line, ordered by stable product handle or Shopify file ID. Shopify identifiers are retained so relationships can be restored or remapped. Nested API connection wrappers were removed after checking pagination. The collection product arrays retain the actual collection order.

## Using this snapshot

1. The theme directories can be used as a Shopify theme source tree. Keep the top-level export documentation and `store-config/` outside a theme upload ZIP.
2. Recreate definitions and media references before restoring dependent products, variants and related-product metafields. The original media files still live in Shopify Files. This snapshot contains their metadata and URLs only.
3. Restore collection membership and manual product order using the ordered product records in `collections.json`. Restore publication assignments and menus using the original handles and remapped IDs.
4. Restore pages and URL redirects, then configure the theme image pickers and product/collection settings. The Dala source taxonomy is embedded in `assets/dala-taxonomy.js` and needs to remain consistent with the collection handles.
5. Review [manual settings](store-config/manual-settings.md) before making a restored shop live. The snapshot is a reference and a machine-readable data export. It is not an automatic Shopify import package.

If restoring into a different store, Shopify GIDs identify the original store's objects. Resolve records by handles and remap references to the new IDs. `shopify://shop_images/` settings require matching filenames in that store's Files. Do not use IDs from this snapshot as new-store IDs.

## Verification

All recorded counts were checked against the current store. Product and variant references and counts match. Collection membership counts match and all 421 collections were confirmed to use manual membership. Every image filename selected by the theme resolves to a Files metadata record, and all linked menu resources resolve within the export. All 3,103 variants currently have R0 prices, tracked inventory, zero available quantity, the DENY inventory policy and the General shipping profile, consistent with Catalogue Mode.

Forty theme files match the live Shopify MD5 checksums byte for byte. `config/settings_data.json` was exported as the actual parsed JSON values returned by Shopify. The API and a read-only theme shell lookup agree on those values, though neither body matches Shopify's reported file checksum because the settings serialization differs. Some other Shopify theme JSON files retain the platform-generated comment header.

No photo, video, font or other binary file contents were downloaded. Customer, order and payment transaction records are outside this theme and configuration snapshot.
