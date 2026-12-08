# Critical test review

Date: 2026-12-08. Source revision: `e2ee7112a4d792f2b39b1f88f5f0a3914fc96196`. Review type: AI-assisted source inspection; human team confirmation pending.

## Review findings

| File | Reviewed behavior and assertions |
|---|---|
| [test_concurrency.py](../../backend/tests/test_concurrency.py) | Six race tests: independent carts competing for the final unit; duplicate checkout; concurrent cancellation; competing stock adjustments; checkout versus stock adjustment; shipping versus cancellation. The helper requires PostgreSQL/autocommit, creates independent thread connections, verifies distinct PostgreSQL backend PIDs, synchronizes starts with a barrier, bounds lock/statement/thread waits, propagates unexpected exceptions and closes connections. Tests assert exact winner/error combinations and final orders, lines, stock and cart state. |
| [test_orders.py](../../backend/tests/test_orders.py) | Current-price snapshots and immutable lines; insufficient stock; injected late checkout failure restores cart and stock and removes orders/lines; input validation; customer isolation; repeat cancellation; parameterized transition and cancellation matrices; staff authorization; injected partial restoration failure rolls back; deactivated category/product/variant rejects checkout without mutation. |
| [test_legacy_payments.py](../../backend/tests/test_legacy_payments.py) | Unapproved/missing legacy payments cannot be fulfilled or cancelled; stock and payment data stay unchanged. Approved historical fulfillment works without changing payment or stock. Admin payment edits forbidden. Offline checkout rejects obsolete online fields, creates no payment record, and former payment routes return 404. |
| [test_admin.py](../../backend/tests/test_admin.py) | Stock view/change permissions, CSRF enforcement, invalid adjustment rejection, protected variant relationships, fulfillment permission and state checks, no direct order mutation or privilege escalation. |
| [conftest.py](../../backend/tests/conftest.py) | Separate customer fixtures, normalized catalog variants, deterministic initial stock (one unit for first variant, zero for second), authenticated API client. |

All thirteen baseline scenarios are mapped in [critical-scenarios.md](../requirements/critical-scenarios.md). The actual source was inspected for setup, operation, error paths and persisted-state assertions. No blocking defect was identified in this scoped inspection. The barrier aligns worker starts but does not force every possible transaction interleaving; tests are evidence, not a formal proof of race freedom. API force_authenticate fixtures test authorization/business rules rather than real JWT issuance. No claim of exhaustive correctness.

## Execution evidence

[CI run 48056833910](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/48056833910) passed all six required checks before transaction-documentation merge. [Infrastructure run 47924151868](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868) recorded 91 passing PostgreSQL tests and 98% statement coverage. The reviewer did not rerun tests during this source-only inspection.

## Team confirmation

The assignment requires the team to write or review critical tests line by line. This document records an AI-assisted inspection, not a substitute for human review. A team member should read the linked sources and confirm the findings, then record actual reviewer name, date, reviewed revision/files and any corrections in this document or the PR review. No human sign-off is asserted here.
