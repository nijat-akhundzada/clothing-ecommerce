# C4 system context

```mermaid
flowchart LR
    G["Guest"] -->|Browses the catalog| S["FORMA clothing e-commerce"]
    C["Customer"] -->|Manages wishlist and cart, places offline orders| S
    C -->|Views order history and cancels eligible orders| S
    A["Shop staff"] -->|Manages catalog, stock and fulfillment| S
    A -->|Reviews historical payment records with permission| S
```

FORMA serves one clothing shop. Guests and customers use the storefront, and shop staff use Django Unfold in their browsers. Customers arrange payment offline. Historical payment records are internal. The application makes no calls to an external payment or delivery system.

See the [container diagram](c4-container.md) for the local runtime boundary.
