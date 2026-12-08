# 03 — Runtime and integration contract (Firuz + developer)
**Implemented local runtime; verified in PR #7.** Keep all services local, no VPS.

| Service | Local address | Notes |
|---|---|---|
| db | `db:5432` internal | PostgreSQL 16, named volume; no host port required |
| backend | `localhost:8000` | Django WSGI dev server in local Compose; bind 0.0.0.0 inside container; host published on 127.0.0.1 |
| frontend | `localhost:3000` | Next.js build/start; bind 0.0.0.0 |

Compose dependencies: database health check `pg_isready`; backend waits for healthy DB then runs `python manage.py migrate --noinput` before app startup; frontend needs backend healthy for runtime, not network calls during frontend build. Use named media volume mounted at `/app/media`, dev local static/media serving, no production server claims. Backend working dir `/app`, frontend `/app`. Dockerfiles reproducible with uv.lock and package-lock.json; Python 3.12 and Node 22 chosen baseline; pin compatible patched images. Backend image contains dev test dependencies; uv is build-only and pip/ensurepip are removed from runtime. Use direct Python and pytest commands inside the container. Nonroot user where practical; no credentials in layers. Frontend `NEXT_PUBLIC_API_BASE_URL` build arg baked into bundle; use browser-visible `http://localhost:8000/api/v1` (not Compose hostname). Client-rendered authenticated flows; avoid frontend build fetching live API. Backend CORS exact `http://localhost:3000` via django-cors-headers; don't allow all origins. Django admin same-origin localhost:8000, CSRF enabled. Use localhost consistently, document if using 127.0.0.1.

## Environment contract
| Name | Local example / purpose |
|---|---|
| POSTGRES_DB | clothing |
| POSTGRES_USER | clothing |
| POSTGRES_PASSWORD | replace locally; no committed real secret |
| DB_HOST | db (fixed in Compose; localhost for a separate host-run DB) |
| DB_PORT | 5432 |
| DJANGO_SECRET_KEY | generate local random secret |
| DJANGO_DEBUG | true only local |
| DJANGO_ALLOWED_HOSTS | localhost,127.0.0.1,backend |
| CORS_ALLOWED_ORIGINS | http://localhost:3000 |
| NEXT_PUBLIC_API_BASE_URL | http://localhost:8000/api/v1 |
| PUBLIC_BACKEND_ORIGIN | http://localhost:8000 |
| LOG_LEVEL | INFO |

Backend reads POSTGRES_DB/USER/PASSWORD + DB_HOST/PORT. Validate required settings; no .env in Git; `.env.example` placeholders, never log passwords/JWT/contact data. Django test DB separate, CI role can create test DB. Startup `/health/` checks DB via SELECT 1; health checks must not depend on external services. JSON logs include level, timestamp, logger, request id, method, path (no query string), status, duration; sanitize errors and never log bodies/token/phone/address.

## Developer commands
- Backend: `uv sync --locked`, `uv run python manage.py migrate`, `uv run python manage.py runserver 0.0.0.0:8000`, `uv run pytest --cov=apps --cov=common --cov-report=term-missing --cov-report=xml`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run python manage.py makemigrations --check --dry-run`.
- Frontend: `npm ci`, `npm run dev`, `npm run lint`, `npm run typecheck`, `npm run build`, `npm run start`; use ESLint CLI rather than assuming Next lint subcommand. Define scripts in package.json.
- Compose: `docker compose up --build -d --wait`, `make test`, `docker compose exec backend python manage.py seed_demo --expanded --commercial-gallery`, `docker compose ps`, `docker compose logs`, `docker compose down` (preserve volumes). Destructive `down -v` only on disposable local data with warning.

## CI acceptance
GitHub Actions PR/main workflow: backend lint/format/migration check + PostgreSQL integration/unit tests + coverage artifact; frontend lint/typecheck/build; build both container images; Semgrep source scan and Trivy image scan (both images). Pin action versions, configure documented rules/severity gates (high/critical fixable image vulnerabilities and blocking Semgrep findings; disclose all scan findings and any exceptions, no silent suppression). Scanner outage/failure visible, not skipped as success. Branch protection requires approval and green checks; all six checks are configured as required on main. Pre-commit runs Ruff and appropriate basic checks. CI does not deploy. Firuz owns actual workflow and Dockerfiles, developer owns dependency manifests and startup application.
