# ADR-0002 — Technology stack

**Status:** Implemented. Final team review and dependency-license review records pending.

## Context

The project needs a documented HTTP API, migrations, staff administration, browser storefront and reproducible PostgreSQL concurrency tests.

## Decision

Use Python 3.12, Django 5.2 LTS, DRF, Unfold, PostgreSQL 16, SimpleJWT and drf-spectacular. Use Next.js, TypeScript, Tailwind and npm for the storefront. Commit both dependency lockfiles. Use pytest-django and Ruff for backend verification, Docker Compose for local services, and GitHub Actions with Semgrep and Trivy for automated gates.

Use uv in host development and image builds. The backend runtime omits uv and pip and runs installed commands directly.

## Alternatives

FastAPI with SQLAlchemy would require custom staff administration and additional integration. Django templates could simplify deployment but would give up the selected storefront stack. SQLite would not verify the PostgreSQL locking behavior required by the project.

## Consequences

The team maintains Python and Node dependency graphs and image bases. Django supplies migrations, permissions and the admin foundation. PostgreSQL tests exercise the same row-lock semantics as the application. The [verified CI run](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868) covers the final infrastructure remediation and both image scans.
