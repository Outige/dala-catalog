# Manual Shopify settings

This record supplements the machine-readable export. Shopify's Admin connection exposes many settings, but some protected or app-specific settings must be reviewed in the original shop. Missing values should remain unknown until they are inspected in Shopify.

## Confirmed configuration

| Setting | Recorded value |
| --- | --- |
| Store | `dala3.0` (`dala3-0-azfrqzqn.myshopify.com`) |
| Theme | Dala 3.0 Catalogue, live |
| Plan | Development |
| Catalogue Mode | Enabled in `config/settings_data.json` |
| Currency | ZAR |
| Country and market | South Africa |
| Shop timezone | `America/New_York` (EST, as returned by Shopify) |
| Primary language | English, `en` |
| Units | Metric, kilograms |
| Contact email | `tieg@dala.co.za` |
| Taxes | Prices include taxes, shipping taxes disabled |
| Customer accounts | New customer accounts, optional at checkout, login links visible |
| Online store location | Shop location, active and fulfills online orders |
| Shipping | General profile, Domestic South Africa. Standard R100, free Standard when order total is at least R770, Express R150. |
| Delivery date display | Disabled |
| Discounts | Zero recorded |
| Selling plan groups | None recorded |
| Legal policies | Privacy policy content exported in `policies.json` |

These values describe the current store. Configuration such as the development plan and original timezone is preserved as returned, regardless of what would be chosen for a new store.

## Settings requiring review

| Area | Export status and admin location |
| --- | --- |
| Theme and storefront preferences | Published theme files and editor settings are exported. Storefront password status, password, preferences and other online store settings that the API did not expose need manual review. [Online store preferences](https://admin.shopify.com/store/dala3-0-azfrqzqn/online_store/preferences) |
| Plan and billing | Plan name is exported. Billing details, subscription changes, payment instruments and invoices are managed separately. [Plan settings](https://admin.shopify.com/store/dala3-0-azfrqzqn/settings/plan) |
| Payments | Available digital wallet information is exported. Provider configuration, payment credentials, payout and bank details are outside the accessible snapshot. Payment customizations require `read_payment_customizations`. [Payments settings](https://admin.shopify.com/store/dala3-0-azfrqzqn/settings/payments) |
| Checkout and accounts | Account settings were returned. Checkout and accounts configurations returned `null`, so their editor layout, checkout branding and other options could not be confirmed. [Store settings](https://admin.shopify.com/store/dala3-0-azfrqzqn/settings/general) |
| Shipping and delivery | Available zones, rates, locations and delivery promise settings are exported. Delivery customizations require `read_delivery_customizations`; carrier accounts and app-specific fulfillment details may require separate setup. [Shipping settings](https://admin.shopify.com/store/dala3-0-azfrqzqn/settings/shipping) |
| Taxes and duties | Global tax flags are exported. Tax registrations, tax IDs, overrides, nexus and duty configurations are not captured. [Taxes and duties settings](https://admin.shopify.com/store/dala3-0-azfrqzqn/settings/taxes) |
| Privacy and consent | Consent policy rows and current privacy policy body are exported. The cookie banner and privacy settings query needs `read_privacy_settings`. [Legal policy settings](https://admin.shopify.com/store/dala3-0-azfrqzqn/settings/legal) |
| Domains | The primary Shopify domain and SSL state are exported. Additional connected domains and DNS records require review. [Domains settings](https://admin.shopify.com/store/dala3-0-azfrqzqn/settings/domains) |
| Apps and automations | Installed apps and granted scope names are recorded. Flow workflows, app-private configuration, app-managed webhooks, API credentials and other app-owned settings should be checked in each app before restoring. [Installed apps](https://admin.shopify.com/store/dala3-0-azfrqzqn/settings/apps) |
| Staff and notifications | Staff accounts, permissions, email authentication, notification templates, channel subscriptions and customer/order records are not part of this theme configuration export. [Account settings](https://admin.shopify.com/store/dala3-0-azfrqzqn/settings/account) |
| Media files | IDs, metadata and URLs are retained. Image and other media binaries must be available in the original store or supplied separately when migrating. [Shopify Files](https://admin.shopify.com/store/dala3-0-azfrqzqn/content/files) |

Keep passwords, tokens, private keys and financial credentials in their appropriate secure systems. They are not included in this directory.
