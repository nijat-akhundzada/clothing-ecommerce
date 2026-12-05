# C4 — System context (draft)
System boundary: one clothing shop. No external payment or delivery systems in MVP.

```mermaid
flowchart LR
    G[Guest] -->|Browse clothing| S[Clothing E-commerce System]
    C[Customer] -->|Authenticate, cart, checkout, orders| S
    A[Shop staff] -->|Manage catalog, stock, orders| S
```

All interactions are through a browser. Guest and customer use storefront; staff uses Django admin. Elman owns rendering/review and updates the final diagram to match implementation. This is a C4-style context diagram expressed in Mermaid, not a verified deployment diagram.


---

**Review note (Elman, 2026-12-05):** Diagram rendered and checked on GitHub. Actors (guest, customer, staff) and the system boundary match the SRS. To be updated if the implementation changes.
