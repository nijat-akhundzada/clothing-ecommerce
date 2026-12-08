# 09 — Containers, CI, security and local operations
**Owner:** Firuz | **Depends on:** runtime spec 03; dependency manifests coordinated with developer | **Branch:** infra/local-ci

Create backend/Dockerfile, frontend/Dockerfile, `.dockerignore` files, Compose, `.env.example`, root `.gitignore`, pre-commit, workflow, optional Makefile. Build with lockfiles, DB health check, automatic migration on backend startup, frontend API build arg, media/database volumes, no published DB port unless documented local test need. Add backend healthcheck using Python stdlib or available tool; frontend health optional. Container local run as nonroot where practical. No VPS/cloud deploy.

CI: PR/main trigger, backend Ruff lint/format, migrations check, PostgreSQL service and test DB, pytest coverage artifact; frontend lint/typecheck/build; build both images; Semgrep scan tracked source (document rule set and gate), Trivy scan images with documented severity and fixability policy; upload results even if failing where practical. Pin actions/images appropriately. No hidden skips; report actual scan findings. Avoid handling secrets from untrusted PRs; minimal workflow permissions. Add pre-commit hooks. Create PR template if not present; repo owner configures main protection and collaborators.

Acceptance: clean checkout with env preparation starts via docker compose up --build, all services healthy, migrations applied, data persists across restart, admin static/media reachable, frontend API reachable. Save actual commands/output and CI run link. Confirm protected branch separately. Coordinate with developer on missing manifests/settings rather than inventing stubs that pass CI. Do not modify business logic.

## Implementation evidence

Merged in PR #7. [CI run 47924151868](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868) passed all six jobs, including 91 tests (98% statement coverage), zero Semgrep findings and zero fixable HIGH/CRITICAL Trivy findings on the backend and frontend application images. Local Compose startup, all three health checks and database/media persistence were reported verified. Runtime commands are in README; uv is build-only. See README for the local signed Debian snapshot workaround. Required CI checks are enforced on main.
