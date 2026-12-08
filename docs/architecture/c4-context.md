# C4 — System context (final scope)
System boundary: one clothing shop. No active external payment or delivery systems in final scope.

```mermaid
flowchart LR
    G[Guest] -->|Browse clothing| S[Clothing E-commerce System]
    C[Customer] -->|Authenticate, cart, checkout, orders| S
    A[Shop staff] -->|Manage catalog, stock, orders| S
```

All interactions are through a browser. Guest and customer use storefront; staff uses Django admin. Historical payment data is internal only. This is a C4-style context diagram expressed in Mermaid, not a production deployment diagram.


---

**Review note (Elman, 2026-12-05):** Diagram rendered and checked on GitHub. Actors (guest, customer, staff) and the system boundary match the SRS. To be updated if the implementation changes.
