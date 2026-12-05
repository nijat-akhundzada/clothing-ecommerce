# Shared instructions for coding agents

Read START-HERE.md and docs/specs/00-project-foundation.md, then contracts 01–03 and the assigned spec. Work only on the assigned branch and files; inspect current repository before changes. Do not replace teammates' work. If a contract must change, document the reason and coordinate before implementation.

- Django 5.2 LTS + DRF + Unfold, Python 3.12, PostgreSQL, uv; Next.js + TypeScript + Tailwind, npm. One modular monolith, five Django apps. No new services, packages, or features without justification and license check.
- Keep business logic in services, explicit public module interfaces, ORM directly (no generic repository abstraction). Admin and API share services. Enforce authorization in backend, not just UI.
- Use atomic transactions, deterministic lock ordering, DB constraints, immutable order snapshots. Never modify stock or order status through a bypass. Test concurrency against real PostgreSQL with independent committed transactions.
- No credentials or tokens in commits/logs. Provide safe local defaults only; validate environment. Do not call external paid services or deploy to VPS.
- Implement small reviewable changes. Run relevant tests/lint; report exact commands and results, including failures or skipped checks. No invented coverage or green CI. Never weaken tests/scanners to pass.
- Keep migrations, tests and docs synchronized. Do not push directly to main, merge without review or manipulate protection. PR includes change, rationale, validation and AI-written portions. Human teammates review AI code, dependency licenses and every critical test.
- Finish each task with summary, changed paths, verification, blockers and next handoff. Stop when assigned acceptance criteria are met; avoid unrelated refactors.
