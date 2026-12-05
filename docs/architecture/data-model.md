# Logical ER diagram

```mermaid
erDiagram
    USER ||--o| CART : owns
    USER ||--o{ ORDER : places
    CATEGORY ||--o{ PRODUCT : groups
    PRODUCT ||--o{ VARIANT : offers
    VARIANT ||--|| STOCK : tracks
    CART ||--o{ CART_ITEM : contains
    VARIANT ||--o{ CART_ITEM : selected
    ORDER ||--|{ ORDER_ITEM : contains
    VARIANT ||--o{ ORDER_ITEM : referenced
```

Authoritative fields and constraints: `../specs/01-domain-and-data.md`. Cart can be absent before first use. Exactly one stock row per variant is a service invariant; checkout must fail safely if missing. Orders require at least one line by checkout service. Order items store historical snapshots. All foreign keys to historical items protected. Elman updates diagram after migrations are finalized.
