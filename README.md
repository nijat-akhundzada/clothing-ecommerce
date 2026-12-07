# FORMA Clothing E-commerce

FORMA is a single-store clothing shop with a commercial storefront, wishlists, product galleries, persistent carts, and Django Unfold administration. Customers pay offline. Stock is allocated when an order is placed, and authorized staff confirm, ship, and mark it delivered.

## Local development

Use PostgreSQL 16, Python 3.12 with uv, and Node.js 22 with npm. Create a local PostgreSQL database named `clothing` and a role named `clothing`, or set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `DB_HOST`, and `DB_PORT` to match your local service.

From the repository root, start the API:

```sh
cd backend
uv sync --locked
uv run python manage.py migrate
uv run python manage.py seed_demo --expanded --commercial-gallery
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Start the storefront in a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

- Storefront at http://localhost:3000
- Admin at http://localhost:8000/admin/
- API docs at http://localhost:8000/api/docs/

## Checks

Run backend checks from `backend/` with a local PostgreSQL role that can create a separate test database.

```sh
uv run pytest --cov=apps --cov=common --cov-report=term-missing
uv run ruff check .
uv run ruff format --check .
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py spectacular --validate --fail-on-warn
```

From `frontend/`, run `npm run lint`, `npm run typecheck`, and `npm run build`.

The [commercial storefront specification](docs/specs/11-commercial-upgrade.md) describes offline checkout, deployment coordination, and how historical online orders and inventory are preserved.
