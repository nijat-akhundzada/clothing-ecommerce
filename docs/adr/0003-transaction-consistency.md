# ADR-0003 — Checkout and cancellation consistency
Status: Implemented; pending final team review.

Context: Critical challenge is preventing overselling and restoring stock once. Concurrent customers, admin stock changes and duplicate requests can corrupt a naive read-then-write implementation.

Decision: PostgreSQL transactions + deterministic row locks, persistent cart lock, immutable order snapshots, order lock for cancellation/status, DB constraints. See spec 01 for lock order. Cart does not reserve stock. Repeated authorized cancellation returns unchanged order. Test committed transactions using independent connections.

Alternatives: optimistic stock update with conditional SQL (valid, more orchestration for multiple lines), distributed locks (not needed), stock reservation expiry (adds background work).

Consequences: lock contention during checkout; keep transactions short. No active payment integration; legacy online orders have separate fulfillment/cancellation guards, no claim of permanent client-request idempotency. Verify all mutation paths including admin.
