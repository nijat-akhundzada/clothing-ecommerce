# Software Requirements Specification (SRS)
**Final implementation scope — pending team review.**

## Purpose and actors
A reusable single-store clothing shop, delivering a small but complete purchasing flow. Guest browses; customer registers/logs in, manages cart and own orders; staff manages store through Django admin. No marketplace or tenant separation. Staff accounts are provisioned via Django, not public registration.

## Functional requirements
| ID | Requirement | Story |
|---|---|---|
| FR-01 | Browse active categories/products and select active size/color variants, price and availability; search/filter/sort catalog, browse galleries and collections | US-01 |
| FR-02 | Register, authenticate and access own account | US-02 |
| FR-03 | Maintain one cart with positive quantities and unique variant lines; no stock reservation; maintain a personal wishlist | US-03 |
| FR-04 | Validate and atomically check out cart offline with recipient, phone and delivery address; compute total from current prices | US-04 |
| FR-05 | Show customer own order history/detail with immutable line snapshots | US-05 |
| FR-06 | Cancel own pending offline order; authorized staff may cancel pending/confirmed offline orders; restore stock exactly once | US-06 |
| FR-07 | Staff manage categories/products/variants and images | US-07 |
| FR-08 | Staff adjust stock without permitting negative quantities or lost updates | US-08 |
| FR-09 | Staff view orders/customers and perform only allowed status transitions | US-09 |

## Non-functional requirements
- NFR-01: modular monolith, at least three public module interfaces; five core domain apps plus read-only legacy payment records and one relational database with migrations, HTTP API.
- NFR-02: correctness under concurrent PostgreSQL transactions; no overselling, partial checkout or repeated stock restoration.
- NFR-03: server-enforced ownership and staff permissions, password hashing, input validation and no secret logging. Development-only defaults must be labeled.
- NFR-04: one-command local startup via Compose after documented environment preparation; structured logs and health endpoint.
- NFR-05: unit/integration tests, coverage report, formatter/linter and pre-commit, CI lint/test/build plus Semgrep and Trivy.
- NFR-06: protected main, one approval and passing CI, PR template and AI disclosure; team can explain all code. Required SRS/stories, ADRs, C4 diagrams and README.
- NFR-07: basic responsive storefront; visible validation and out-of-stock feedback. No target traffic, latency or coverage threshold invented from the assignment.

## Exclusions and assumptions
New online payment, discounts, shipping fee/tax calculation, carrier integration, multi-store, guest checkout, email verification/password reset, full-text search infrastructure and analytics are excluded. New checkout is an offline order request, not a payment transaction. Historical United Payment records remain read-only; active historical online orders cannot be cancelled and fulfillment requires recorded approval. Unresolved stock allocations are retained. Currency AZN, quantity integer, local image storage. No separate admin frontend and no VPS deployment. Commercial use requires further security, privacy, hosting and payment work.

## Acceptance and traceability
Use `user-stories.md`, `business-rules.md`, `critical-scenarios.md`, and `../delivery/assignment-checklist.md`. Final evidence must reflect actual implementation, not proposed behavior. Teacher approval of custom topic is required.
