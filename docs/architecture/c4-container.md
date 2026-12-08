# C4 container diagram

```mermaid
flowchart TB
    C["Guest or customer browser"]
    A["Staff browser"]
    subgraph S["FORMA local Docker Compose stack"]
        F["Next.js storefront · port 3000"]
        B["Django · DRF and Unfold · port 8000"]
        D[("PostgreSQL 16")]
        M[("Named media volume")]
        PV[("Named database volume")]
        B -->|Django ORM over Compose network| D
        B -->|Reads and writes product images| M
        D -->|Persists database files| PV
    end
    C -->|Loads storefront over loopback HTTP| F
    C -->|Calls REST API directly, JWT for protected routes| B
    A -->|Uses Unfold with Django session and CSRF| B
```

The storefront loads in the customer’s browser and calls the configured public API origin. Only the storefront and backend publish host ports, both bound to loopback. PostgreSQL is internal to the Compose network. Named volumes preserve database and media files when application containers are replaced.

The backend runs Django migrations at startup and then starts the local server. uv installs the locked dependencies at image build time. The runtime uses Python and the installed tools directly. The backend includes read-only historical payment data and no active payment gateway.

See the [runtime contract](../specs/03-runtime-contract.md) and [verified infrastructure run](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868).
