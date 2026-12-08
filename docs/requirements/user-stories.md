# User stories and acceptance criteria (9)
**Final scope — pending team review.** Critical scenarios are elaborated in `critical-scenarios.md`.

| ID | Story | Acceptance criteria |
|---|---|---|
| US-01 | As a guest, I want to browse clothing so I can choose an item. | Only active catalog entries visible; category, search, size/color, price, availability and featured filters work; galleries visible; size/color, current price and availability shown; inactive detail returns 404. |
| US-02 | As a customer, I want an account so my shopping history is private. | Register with unique username and validated password; login issues JWT; invalid credentials rejected; staff privilege cannot be supplied at registration; protected API requires authentication. |
| US-03 | As a customer, I want to update my cart before ordering. | Add/update/remove variant; positive quantity only; duplicate variant becomes one line (POST adds, PUT sets); wishlist is personal and unique per product; cart does not change stock; only own cart accessible. |
| US-04 | As a customer, I want to place an order without buying unavailable items. | Offline-only checkout; nonempty cart, valid recipient fields, active items and sufficient stock required; current price calculated server-side; atomic order/lines/decrement/clear; concurrent requests cannot oversell or duplicate same cart contents. |
| US-05 | As a customer, I want to see my own orders. | History and detail accessible only to owner; snapshots survive price/label changes; totals equal line totals. |
| US-06 | As a customer or staff member, I want to cancel eligible orders. | Customer may cancel own pending offline order; authorized staff may cancel pending/confirmed offline orders; shipped/delivered rejected; stock restored once even under concurrent cancellation. |
| US-07 | As staff, I want to manage the clothing catalog. | Categories/products/variants editable according to permissions; product-size-color unique; prices nonnegative; image upload supported; deactivation hides catalog; historical references protected. |
| US-08 | As staff, I want to adjust variant stock safely. | Signed adjustments use transactional service; stock cannot become negative; concurrent adjustments/checkout retain consistency; stock read-only outside approved actions. |
| US-09 | As staff, I want to manage order fulfillment and view customers. | Staff can see orders and customers per permissions; pending → confirmed → shipped → delivered only; cancel through service; historical online fulfillment requires recorded approval and normal cancellation is blocked; no direct status or snapshot editing or order deletion. |
