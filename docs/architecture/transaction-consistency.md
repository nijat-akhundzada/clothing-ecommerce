# Transaction consistency: checkout and cancellation

**Status:** Reviewed against the final offline-only application merged in PR #8 (`backend/apps/orders/services.py`, `backend/apps/inventory/services.py`, `backend/apps/cart/services.py`, `backend/apps/catalog/services.py`) and the tests in `backend/tests/`.

This is the main engineering challenge of the project: stock must never be oversold, and cancelling an order must give the stock back exactly once.

## 1. The problem: overselling

Overselling means selling more units than exist. Example: one unit of a shirt is left, and two customers check out at the same moment.

Checking `stock >= quantity` before writing is not enough. Both requests can read "1 left" before either one writes, both pass the check, and both create an order. This is a race condition. Stock would end up at -1, or two customers would be promised one shirt.

## 2. The solution: one transaction with row locks

PostgreSQL row-level locks make the second request wait until the first one finishes. `checkout()` in `apps/orders/services.py` runs inside `transaction.atomic()` and does the following:

1. Lock the customer's cart row (`select_for_update`).
2. Read the cart items, ordered by variant ID. If the cart is empty, fail with `empty_cart`.
3. Lock the categories, products and variants involved, each ordered by primary key (`lock_sellable_variants`). Fail if anything is inactive or changed.
4. Lock the stock rows, ordered by variant ID (`lock_stocks`).
5. **Only now** check that every stock row has enough quantity. Fail with `insufficient_stock` otherwise.
6. Create the order and its items. Each item stores a copy of the product name, size, colour and unit price at purchase time.
7. Subtract the stock (`allocate_locked`) and empty the cart.

The check in step 5 happens after the locks are held, so no other transaction can change the quantity between the check and the write.

### Deterministic lock order

Checkout acquires locks in a consistent order: cart, then categories, products and variants, then stock. Catalog rows are ordered by primary key and stock rows by variant ID. This reduces deadlock risk between competing checkouts; it is not a guarantee that every possible database deadlock is eliminated. Cancellation instead locks the order before the stock rows.

### Atomicity

If anything fails after step 1, PostgreSQL rolls back the whole transaction: no order, no order items, stock unchanged, cart unchanged. There are no partial results.

## 3. Cancellation and exactly-once stock restore

For new offline orders, `cancel_order()` is also one transaction:

1. Lock the order row (`select_for_update`). A customer can only find their own orders; another customer's order returns 404.
2. If the order is already `CANCELLED`, return it and do nothing else.
3. Check the order can be cancelled: customers only while `PENDING`; staff while `PENDING` or `CONFIRMED`.
4. Reject cancellation of historical United Payment orders that have not already been cancelled.
5. Lock the stock rows (ordered by variant ID), add the quantities back, and set the status to `CANCELLED`.

Two simultaneous cancel requests both try to lock the same order row. The second one waits. When it gets the lock, it sees `CANCELLED` (step 2) and returns without touching stock. Stock is therefore restored once.

## 4. Sequence diagram

```mermaid
sequenceDiagram
    participant A as Customer A
    participant B as Customer B
    participant API as Django API
    participant DB as PostgreSQL

    A->>API: POST checkout
    B->>API: POST checkout
    API->>DB: BEGIN, lock stock row (A)
    API->>DB: BEGIN, lock stock row (B), waits
    Note over DB: stock = 1
    API->>DB: A: check 1 >= 1, create order, stock = 0, COMMIT
    DB-->>API: lock released for B
    API->>DB: B: check 0 >= 1 fails, ROLLBACK
    API-->>A: 201 order created
    API-->>B: 409 insufficient_stock
```

## 5. Database protections

These are a safety net behind the application logic:

- `Stock.quantity` has a check constraint `stock_nonnegative` (>= 0).
- Stock adjustments are also range-checked in code (`_apply_delta`), so a quantity can never leave 0 to 2,147,483,647.
- Foreign keys from orders, order items and stock use `PROTECT`, so referenced rows cannot be deleted by accident.
- `OrderItem` has a unique constraint `unique_order_variant` and check constraints on quantity (1 to 99) and price.

## 6. How the tests prove it

| Scenario | Test | File |
|---|---|---|
| Two customers race for the last unit | `test_independent_customers_cannot_oversell` | `tests/test_concurrency.py` |
| Same cart checked out twice at once | `test_same_cart_can_only_checkout_once` | `tests/test_concurrency.py` |
| Two cancels at once restore stock once | `test_concurrent_cancellation_restores_stock_once` | `tests/test_concurrency.py` |
| Two stock adjustments at once | `test_concurrent_stock_adjustments_use_current_quantity` | `tests/test_concurrency.py` |
| Insufficient stock and rollback of a late failure | `test_unavailable_lines_and_late_failure_roll_back` | `tests/test_orders.py` |
| Cancellation rolls back after partial restore | `test_cancellation_rolls_back_after_partial_restoration` | `tests/test_orders.py` |
| Order snapshot keeps old price | `test_checkout_uses_current_price_and_keeps_snapshot` | `tests/test_orders.py` |
| Ownership and repeated cancellation | `test_order_ownership_and_idempotent_cancellation` | `tests/test_orders.py` |
| Allowed and forbidden status changes | `test_transition_matrix`, `test_cancellation_matrix` | `tests/test_orders.py` |

The concurrency tests use real threads, a barrier so both requests start together, and separate PostgreSQL connections. They run against PostgreSQL, not SQLite, because row locks are what is being tested.

## 7. Known limits

- There is no idempotency key on the checkout endpoint. Double submission is handled by the cart lock: the second request finds an empty cart.
- Customers can cancel only `PENDING` orders; this is a business rule, not a technical limit.
- New checkout is offline-only, so eligible offline cancellation restores stock and no refund is processed.
- Historical United Payment records are retained read-only. Non-cancelled historical online orders cannot be cancelled through ordinary order actions; fulfillment requires recorded payment approval. Unresolved orders retain their stock allocations.
