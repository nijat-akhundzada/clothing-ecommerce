# Module architecture

FORMA is a modular monolith. One Django backend serves the DRF API and Unfold admin. The Next.js storefront consumes the public API. PostgreSQL holds application state.

```mermaid
flowchart TD
    API[DRF API] --> I[Identity]
    API --> C[Catalog and wishlist]
    API --> T[Cart]
    API --> O[Orders]
    A[Django Unfold admin] --> I
    A --> C
    A --> V[Inventory]
    A --> O
    A -->|Permissioned read| P[Historical payment records]
    O --> T
    O --> C
    O --> V
    O -->|Read approval and status| P
    T -->|Variant eligibility and price| C
    C -->|Initialize variant stock| V
```

| Module | Responsibility and representative service interface |
|---|---|
| Identity | Customer registration through `register_customer`. Django auth handles staff identity and permissions. |
| Catalog | Categories, products, variants, galleries, filters and wishlists. Uses `list_active_products`, `lock_sellable_variants`, `save_variant` and `add_wish`. |
| Cart | Persistent lines and totals. Uses `read_cart`, `set_item`, `add_item` and `remove_item`, plus locked read and clear operations for checkout. |
| Inventory | Owns every stock write, including `initialize_stock`, `adjust_stock`, `allocate_locked` and `restore_locked`. |
| Orders | Owns transaction boundaries for `checkout`, `cancel_order` and `transition_order`, plus customer-scoped order history. |
| Historical payments | Retains the payment model and migrations. Admin shows a permissioned read-only record. Orders read stored status and enforce historical fulfillment and cancellation restrictions. |

The arrows show service calls and historical reads. ORM relationships can run in a different direction. Inventory stores a variant foreign key while catalog calls inventory to initialize stock. Admin and API use shared services for stock, checkout, and order transitions. `common` holds shared infrastructure helpers for errors, health and structured logging.

New orders use offline payment. Historical online orders need a stored approval before fulfillment. Active historical online orders cannot be cancelled in FORMA. Unresolved orders keep their allocated stock. The archived provider code lives on the [archive branch](https://github.com/nijat-akhundzada/clothing-ecommerce/tree/archive/united-payment-integration).

See the [ER diagram](data-model.md) for persisted relationships and [ADR-0003](../adr/0003-transaction-consistency.md) for locking.
