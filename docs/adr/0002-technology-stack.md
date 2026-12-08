# ADR-0002 — Technology selection
Status: Implemented; pending final team review.

Context: Need HTTP API, migrations, tests, admin and fast delivery. Team agreed Django over FastAPI to avoid custom admin construction.

Decision: Python 3.12, Django 5.2 LTS, DRF, Unfold, Django ORM, PostgreSQL, uv; SimpleJWT for customer API, Django sessions/permissions for admin; drf-spectacular; Next.js/TypeScript/Tailwind/npm; pytest-django, Ruff/pre-commit, Docker Compose, GitHub Actions, Semgrep and Trivy.

Alternatives: FastAPI + SQLAlchemy + custom admin (more integration work); Django templates (simpler deployment but agreed Next.js storefront); SQLite (not sufficient for required PostgreSQL concurrency verification); Jazzmin (viable, Unfold preferred for modern admin).

Consequences: two build ecosystems, built-in admin saves development time. Lockfiles committed; patched dependencies and six-job CI verified in PR #7. License review remains a separate evidence item.
