# Clothing E-commerce

Single-store clothing shop: customer storefront, Django Unfold administration, catalog, inventory, cart and orders. Critical behavior: atomic checkout prevents overselling; cancellation restores stock exactly once.

**Current status:** specification-only draft. Commands below are the intended runtime contract, not verified commands from a working implementation. Elman must update this README after Firuz and the developer verify a clean checkout.

## Local setup (planned)
Prerequisites: Docker Engine with Compose v2, Git. Copy `.env.example` to `.env` and set local credentials. Run:

```sh
cp .env.example .env
docker compose up --build
```

Compose must apply migrations before serving the backend. In another terminal, create staff account using `docker compose exec backend uv run python manage.py createsuperuser`; run the planned idempotent seed command `docker compose exec backend uv run python manage.py seed_demo` for sample catalog data (no fixed staff password).

- Storefront: http://localhost:3000
- Admin: http://localhost:8000/admin/
- API: http://localhost:8000/api/v1/
- API docs: http://localhost:8000/api/docs/
- Health: http://localhost:8000/health/

## Tests (planned)
`docker compose exec backend uv run pytest --cov=apps --cov=common --cov-report=term-missing --cov-report=xml` (development database role must support a separate test database). Do not use production or shared data. Frontend: `cd frontend && npm ci && npm run lint && npm run typecheck && npm run build`.

See `START-HERE.md`, `docs/` and `AGENTS.md`. Document actual CI, scanner and test results after execution; include limitations and any seed instructions. No VPS deployment in scope.
