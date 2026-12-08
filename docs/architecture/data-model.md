# Logical ER diagram

```mermaid
erDiagram
    USER ||--o| CART : owns
    USER ||--o{ ORDER : places
    CATEGORY ||--o{ PRODUCT : groups
    PRODUCT ||--o{ VARIANT : offers
    PRODUCT ||--o{ PRODUCT_IMAGE : has
    USER ||--o{ WISHLIST_ITEM : saves
    PRODUCT ||--o{ WISHLIST_ITEM : saved
    ORDER ||--o| PAYMENT : historical_record
    VARIANT ||--|| STOCK : tracks
    CART ||--o{ CART_ITEM : contains
    VARIANT ||--o{ CART_ITEM : selected
    ORDER ||--|{ ORDER_ITEM : contains
    VARIANT ||--o{ ORDER_ITEM : referenced
```

Baseline fields and constraints: `../specs/01-domain-and-data.md`; final extensions: `../specs/11-commercial-upgrade.md` and Django migrations. Cart can be absent before first use. Exactly one stock row per variant is a service invariant; checkout must fail safely if missing. Orders require at least one line by checkout service. Order items store historical snapshots. All foreign keys to historical items protected. Legacy payment rows remain read-only; new orders do not create them.
