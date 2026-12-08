# C4 — Container diagram (final local architecture)

```mermaid
flowchart TB
    C[Guest / Customer] -->|HTTP browser| F[Next.js storefront container]
    C -->|REST JSON / JWT from browser| B[Django + DRF backend container]
    A[Shop staff] -->|HTTP / session + CSRF| B
    subgraph S[Clothing E-commerce System]
        F
        B
        D[(PostgreSQL container)]
        M[(Local media volume)]
        B -->|Django ORM / SQL| D
        B -->|Read/write images| M
    end
```

Storefront JS runs in customer browser and calls backend directly through the configured public API origin. Backend hosts API and Unfold admin, contains five core domain modules and historical payment records. PostgreSQL is the only application database. Media volume is storage, not a separate service. Compose network runs locally. No VPS, API gateway, Redis, message queue or external service. Host ports are bound to loopback and PostgreSQL is internal. The team should verify final rendering before submission.


---

**Review note (Elman, 2026-12-05):** Diagram rendered and checked on GitHub. Containers (Next.js storefront, Django + DRF backend with Unfold admin, PostgreSQL, local media volume) match ADR-0001 and ADR-0002. To be updated if the implementation changes.
