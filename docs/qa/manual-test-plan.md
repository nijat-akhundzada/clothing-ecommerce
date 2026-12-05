# Manual QA test plan — Askar
Status: Not executed. Use disposable PostgreSQL database/Compose instance and record commit SHA, browser/API client, time, role and seed data. Create separate customers A/B and a permitted staff user; do not share passwords in reports. Verify expected results through API/admin; concurrency tests must also run automatically on PostgreSQL. Each test starts from known state; reset via agreed seed/setup or isolated test data, never destructive reset shared DB.

| Case | Setup / Steps | Expected | Story |
|---|---|---|---|
| QA-01 | Guest browse/filter, open detail, select size/color | Active items only, correct price/availability | US-01 |
| QA-02 | Register valid user, attempt duplicate/weak password and staff field | Valid user created nonstaff; invalid input rejected | US-02 |
| QA-03 | Login correct/incorrect; call /auth/me/ without token | Valid login works; invalid/anonymous denied | US-02 |
| QA-04 | Add variant, update same line, remove; try qty 0, -1, 1.5, 100 | Single line, valid total, invalid 400, stock unchanged | US-03 |
| QA-05 | Checkout empty cart / blank recipient fields | 409 empty / 400 invalid; no order | US-04 |
| QA-06 | Available variant qty 2, stock >=2, complete checkout | 201; PENDING; server total; stock -2; empty cart | US-04 |
| QA-07 | Cart two variants, one unavailable; checkout | 409; no order or decrement; cart unchanged | US-04 |
| QA-08 | Two users each cart same last unit; send simultaneous requests | One success, one conflict; stock 0; one order | US-04 |
| QA-09 | Same cart double-submit checkout from API client | One order from original contents; no duplicate decrement | US-04 |
| QA-10 | B request A's order GET and cancel | 404; A order/stock unchanged | US-05/06 |
| QA-11 | Staff edit product price after purchase | Existing order price and total unchanged | US-05 |
| QA-12 | Cancel own pending order twice, including near simultaneous | CANCELLED, restore once; repeat no-op | US-06 |
| QA-13 | Staff confirm; customer attempts cancel; staff cancels | Customer conflict; staff restores once | US-06 |
| QA-14 | Ship/deliver order then cancel; attempt skip status | Rejected; stock unchanged | US-09 |
| QA-15 | Staff create category/product/variant, upload image, duplicate size/color | Valid catalog, stock initialized 0; duplicate rejected | US-07 |
| QA-16 | Deactivate product/variant/category after cart add | Hidden from catalog, checkout conflict, cart retained | US-07 |
| QA-17 | Staff adjust +5 then -2, then delta below zero | Stock +3, invalid delta rejected | US-08 |
| QA-18 | Staff adjustment -1 races checkout of last unit | Only one reduction; stock not negative | US-08 |
| QA-19 | Nonstaff login admin; limited staff attempts unauthorized change | Access denied, no mutation | US-09 |
| QA-20 | Try direct admin order/status/stock field edit/delete | No bypass, invalid mutation denied | US-08/09 |
| QA-21 | Mobile-width storefront, invalid fields, API unavailable, expired token | Usable layout, clear errors, auth handled | NFR-03/07 |
| QA-22 | Clean Compose start, health, restart without deleting volumes | Services available, data persists; logs structured | NFR-04 |
| QA-23 | Submit checkout with supplied price/total or user ID | 400, no mutation | US-04 |

For manual race checks use two authenticated API clients or parallel requests, capture responses and final quantities. Do not certify race safety from manual evidence alone. Add regression cases for defects. Mark Pass/Fail/Blocked/Not Run with evidence; do not prefill passes. Severity: blocker (cannot run/core corruption), high (security/core flow failure), medium (noncore functional), low (cosmetic).
