# FORMA Clothing E-commerce

FORMA is a single-store clothing shop with a commercial storefront, wishlists, product galleries, persistent carts, and Django Unfold administration. Customers pay offline. Stock is allocated when an order is placed, and authorized staff confirm, ship, and mark it delivered.

## Quick start (Docker Compose)

Prerequisites: Git, Docker Engine/Desktop with Compose v2. From the repository root, copy `.env.example` to `.env`, replace the placeholder database password and Django secret key (generate a random key with `python -c "import secrets; print(secrets.token_urlsafe(50))"` if Python is available), and keep the local origins unchanged.

```sh
cp .env.example .env
# Edit .env before starting.
docker compose up --build -d --wait
```

Seed the optional 24-product demo catalog and create a staff account:

```sh
docker compose exec backend python manage.py seed_demo --expanded --commercial-gallery
make createsuperuser
make test
```

Storefront: http://localhost:3000; admin: http://localhost:8000/admin/; API: http://localhost:8000/api/v1/; Swagger: http://localhost:8000/api/docs/; health: http://localhost:8000/health/. `make health` checks the stack. `docker compose down` stops it while preserving the named database and media volumes; never use `down -v` on data you want to retain.

The backend runtime intentionally omits uv and pip; use `python`, `pytest` and `ruff` directly inside the container. This is a local development deployment, not a production server. During local security verification a Debian mirror supplied metadata ahead of the host clock; an official signed Debian snapshot was used locally with signature verification enabled. The committed Dockerfile uses live repositories and passed hosted CI. If metadata validation fails, check the host clock and trusted mirror; do not disable signature verification.

## Verified delivery evidence

[CI run 47924151868](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868): 91 PostgreSQL tests, 98% statement coverage, all six jobs passed, Semgrep zero findings and Trivy zero fixable HIGH/CRITICAL findings on both application images under the configured policy. Local Docker startup and database/media persistence were reported verified. All six checks are required on protected `main`. Formal manual QA and teacher approval remain separate evidence items.

## Local development (without Compose)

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
