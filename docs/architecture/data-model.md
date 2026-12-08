# Logical ER diagram

```mermaid
erDiagram
    USER ||--o| CART : owns
    USER ||--o{ ORDER : places
    USER ||--o{ WISH : saves
    CATEGORY ||--o{ PRODUCT : groups
    PRODUCT ||--o{ VARIANT : offers
    PRODUCT ||--o{ PRODUCT_IMAGE : has
    PRODUCT ||--o{ WISH : appears_in
    VARIANT ||--|| STOCK : tracks
    CART ||--o{ CART_ITEM : contains
    VARIANT ||--o{ CART_ITEM : selected
    ORDER ||--|{ ORDER_ITEM : contains
    VARIANT ||--o{ ORDER_ITEM : referenced
    ORDER ||--o| PAYMENT : has_legacy_record
```

The diagram shows logical cardinalities. A customer may have no cart until first use. The database enforces unique user carts, variant stock rows, cart and order lines per variant, wishes per user and product, and payment rows per historical order. Variant creation ensures a stock row exists. Checkout fails safely when it is missing and only creates orders with at least one line.

Order items retain immutable product name, size, color, quantity and price snapshots. Protected foreign keys preserve the user, order and variant references needed by history. Gallery and wishlist rows are associated with current products.

New orders are offline and carry no checkout key or payment row. Historical orders and payment rows retain their identifiers, recorded status and migration compatibility. Admin exposes a minimal read-only payment record. Active historical online orders cannot be cancelled through FORMA. Fulfillment requires a stored approval and still follows the normal staff transition sequence. Unresolved orders retain their allocated stock.

See the [domain contract](../specs/01-domain-and-data.md), [commercial scope](../specs/11-commercial-upgrade.md) and committed Django migrations.
