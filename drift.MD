# Local prototype / Shopify drift

## Sync completed 2026-12-23

The Dala 3.0 Catalogue theme was published with the current local prototype's branding, favicon, contact form, homepage artwork and sections, new-products carousel, featured ranges, digital catalogue cover, category navigation, and responsive listings.

The catalogue now has 813 products and the 394 source category collections (11 families and 383 subcategories). Fourteen listing-only products and 377 category collections were added. Existing matching collection memberships and Featured order were synchronized. The older collection URLs remain available, while the storefront navigation uses the source taxonomy.

The contact form intentionally retains the prototype behaviour: browser validation followed by email guidance. The Shopify theme sources and theme packaging logic are also updated in `dala-scraper/shopify/`.

Verification: Shopify confirmed the theme as live, all 394 source category collections as published with matching product counts and titles, the 813-product All Products collection in source order, and the 14 new products with ready images. Desktop and mobile catalogue previews, homepage, contact page and search results rendered successfully. Shopify's native search remains available if the enhanced catalogue index cannot load.

## Historical drift reviewed 2026-12-21

The following table records the earlier comparison against the live Dala 3.0 Catalogue Shopify theme. The local prototype is built from `dala-scraper/` into `dala-scraper/dist-fancy/`.

| Area | Local prototype | Live Shopify |
| --- | --- | --- |
| Contact Us | Responsive contact form with name, email, subject and message. Required fields are validated in the browser. For now, submission is prevented and the form offers the email address for actual enquiries. | The catalogue contact page at `/pages/dala-contact` displays static contact details in the generic page template. |
| Contact details | Displays `tieg@dala.co.za` on the contact page and in the footer. Telephone numbers have been removed. | Displays the previous contact email and telephone numbers on the catalogue contact page and in the footer. |
| Browser favicon | Uses the Dala logo as the tab icon on every catalogue page. | The live theme has no explicit favicon setting or link. |
| Header branding | Uses the supplied white Dala logo on a dark header with contrasting navigation. | The live theme uses its existing logo on a light header. |
| Footer branding | Displays the supplied white Dala logo on the dark footer. | The footer displays the brand name as text. |
| Website credit | Footer includes [Powered by EvenSoft](https://evensoft.co.za/). | The footer has no EvenSoft credit. |
| Category hierarchy | All 11 Dala product families and 383 source subcategories, including deeper branches. Products are assigned from Dala category listings and product breadcrumbs. Catalogue listings use a persistent category sidebar on desktop and a category drawer on mobile, with expandable source branches and an exact active-category highlight. | The previously reviewed Shopify catalogue uses the older simplified grouping with 30 subcategory links. |
| Homepage artwork | The hero and secondary banner use locally downloaded artwork from Shopify Files. The same artwork is used on mobile with a responsive crop. | The live theme has hero and banner image pickers, with no images assigned in its homepage template at the time of review. |

The local contact form layout and behavior are in `templates-fancy/contact.html`, `static-fancy/css/site.css` and `static-fancy/js/site.js` under `dala-scraper/`. Shared branding and contact settings are in `templates-fancy/base.html` and `config-fancy/site-fancy.json`. Homepage artwork is configured in `config-fancy/homepage-fancy.json`. Use this file to track local changes for a future Shopify sync.
