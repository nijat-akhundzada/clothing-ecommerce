# ADR-0003 — Checkout and cancellation consistency

**Status:** Implemented. Final team review pending.

## Context

Concurrent checkout, staff stock adjustments and cancellations can oversell the last unit or restore stock twice. The cart records customer intent and reserves no inventory.

## Decision

Checkout locks the customer’s cart, then the catalog eligibility rows and the stock rows in deterministic order. In one PostgreSQL transaction it validates availability, snapshots current product labels and prices, creates an offline pending order, deducts stock and clears the cart. A failed transaction leaves stock, cart lines and orders unchanged. A concurrent checkout of the same cart serializes and sees an empty cart after the first success.

Staff fulfillment and cancellation serialize on the order row. Eligible offline cancellations restore stock once under stock locks. Repeated authorized cancellation returns the existing cancelled order. Staff adjustments use the same stock locking discipline. Historical active online orders are blocked from cancellation and require stored approval for fulfillment. Unresolved historical stock remains allocated.

## Alternatives

Conditional stock updates could also protect individual rows but still need coordination for multi-line checkout. Distributed locks and expiring reservations introduce extra failure modes and background work for this local scope.

## Consequences

Contending requests may wait for row locks, so transactions should remain short. Immutable order snapshots preserve historical totals. The automated races use separate PostgreSQL connections and committed transactions, and check final order, cart and stock state. See the [critical scenarios](../requirements/critical-scenarios.md) and the [verified backend test run](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868).
