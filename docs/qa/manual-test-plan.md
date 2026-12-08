# Manual QA test plan — Askar
**Execution status:** Formal manual QA is pending. Use a disposable Compose project with isolated PostgreSQL and media volumes, dedicated customers A/B and appropriately permissioned staff. Start from the [README](../../README.md), record the tested commit, browser/API client, time, role and fixture identifiers, and use the [report template](test-report-template.md). Run `python manage.py`, `pytest` and `ruff` directly inside the backend container. Preserve shared data and redact credentials and personal information.

[GitHub Actions run 47924151868](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868) is the automated baseline. It recorded 91 passing tests and 98% statement coverage, plus all six passing jobs. Manual observations require separate evidence.

| Case | Setup / Steps | Expected | Story |
|---|---|---|---|
| QA-01 | Guest browse/filter, open detail, select size/color | Active items only, correct price/availability | US-01 |
| QA-02 | Register valid user, attempt duplicate/weak password and staff field | Valid user created nonstaff; invalid input rejected | US-02 |
| QA-03 | Login correct/incorrect; call /auth/me/ without token | Valid login works; invalid/anonymous denied | US-02 |
| QA-04 | Add variant, update same line, remove; try qty 0, -1, 1.5, 100 | Single line, valid total, invalid 400, stock unchanged | US-03 |
| QA-05 | Checkout empty cart / blank recipient fields | 409 empty / 400 invalid; no order | US-04 |
| QA-06 | Available variant qty 2, stock >=2, complete offline checkout in the storefront | 201; PENDING; server-calculated AZN total; stock -2; empty cart; order detail opens with no gateway controls | US-04 |
| QA-07 | Cart two variants, one unavailable; checkout | 409; no order or decrement; cart unchanged | US-04 |
| QA-08 | Two users each cart same last unit; send simultaneous requests | One success, one conflict; stock 0; one order | US-04 |
| QA-09 | Same cart double-submit checkout from API client | One order from original contents; no duplicate decrement | US-04 |
| QA-10 | B request A's order GET and cancel | 404; A order/stock unchanged | US-05/06 |
| QA-11 | Staff edit product price after purchase | Existing order price and total unchanged | US-05 |
| QA-12 | Cancel own pending order twice, including near simultaneous | CANCELLED, restore once; repeat no-op | US-06 |
| QA-13 | Staff confirm; customer attempts cancel; staff cancels | Customer conflict; staff restores once | US-06 |
| QA-14 | Confirm, ship and deliver an offline order in sequence. On separate fixtures attempt a skipped status and cancellation after shipping/delivery | Valid transitions succeed; invalid operations are rejected and stock stays unchanged | US-09 |
| QA-15 | Staff create category/product/variant, upload image, duplicate size/color | Valid catalog, stock initialized 0; duplicate rejected | US-07 |
| QA-16 | Deactivate product/variant/category after cart add | Hidden from catalog, checkout conflict, cart retained | US-07 |
| QA-17 | Staff adjust +5 then -2, then delta below zero | Stock +3, invalid delta rejected | US-08 |
| QA-18 | Staff adjustment -1 races checkout of last unit | Only one reduction; stock not negative | US-08 |
| QA-19 | Nonstaff login admin; limited staff attempts unauthorized change | Access denied, no mutation | US-09 |
| QA-20 | Try direct admin order/status/stock field edit/delete | No bypass, invalid mutation denied | US-08/09 |
| QA-21 | Mobile-width storefront, invalid fields, API unavailable, expired token | Usable layout, clear errors, auth handled | NFR-03/07 |
| QA-22 | Start Compose, record service health, row counts and a media checksum, then recreate application containers with named volumes intact | All three healthy; counts and media checksum match; logs are structured | NFR-04 |
| QA-23 | Submit checkout with supplied price/total or user ID | 400, no mutation | US-04 |
| QA-24 | Desktop and mobile catalog with 24 demo products. Apply filters and sort, Load More, then open a product and return | Applied filters, appended products and scroll position are restored; sort order and displayed product count agree with matching products | Commercial storefront |
| QA-25 | Sign in as A and B, save and remove wishlist items, and open a product gallery | Wishlists are isolated per user; gallery images open in the published order | Commercial storefront |
| QA-26 | Use migrated fixtures with a missing or unresolved historical payment, an approved historical payment and an already cancelled order. Inspect customer details and admin as authorized users | Minimal legacy status or record is read-only; unresolved orders cannot progress and retain stock; approved order follows staff transitions; active legacy cancellations are blocked and a repeat on an already cancelled order restores nothing | Historical payments |
| QA-27 | Submit a checkout payload with obsolete online fields. Probe the retired payment options and order payment routes | Checkout returns 400 and leaves cart, orders and stock unchanged; retired payment API routes return 404 | Offline scope |
| QA-28 | Authenticated staff on separate sessions race shipping and staff cancellation of the same confirmed offline order | One valid outcome commits. A shipped order keeps stock allocated; a cancelled order restores stock once | GWT-12 |

For manual race checks use two authenticated API clients or parallel requests, capture responses and final quantities. Compare race observations with the [automated PostgreSQL concurrency cases](../requirements/critical-scenarios.md). Add regression cases for defects. Mark Pass/Fail/Blocked/Not Run with evidence; do not prefill passes. Severity: blocker (cannot run/core corruption), high (security/core flow failure), medium (noncore functional), low (cosmetic).
