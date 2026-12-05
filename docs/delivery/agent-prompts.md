# Copy-ready AI agent briefs
Use these after baseline is committed. All agents must read AGENTS.md and relevant specs; don't send credentials. Human owners review and commit changes.

## Developer — Codex
> Implement the Single-store Clothing E-commerce MVP in this repository. Read AGENTS.md and docs/specs/00–03 first. Start with spec 04 only on feat/backend-foundation; publish compatible pinned manifests, custom user before migrations, auth/API/health/logging and tests. Then implement specs 05, 06, 07, 08 in small reviewed PRs, preserving contracts. Use Django/DRF/Unfold/PostgreSQL/uv and Next.js/TypeScript/Tailwind/npm. Critical checkout/cancellation tests must use real PostgreSQL transactions. Do not add unapproved features, change infra-owned files, or bypass service invariants. Run actual checks; report commands/results/blockers. Stop at each work package for review.

## Firuz — infrastructure agent
> Read AGENTS.md, foundation, specs 01–03 and 09. On infra/local-ci implement Dockerfiles, Compose, env example, pre-commit, GitHub Actions lint/test/coverage/build, Semgrep and Trivy. Coordinate dependency manifests with developer. Local containers only, no VPS. No business logic changes. Verify clean startup and actual CI/scanner results; disclose failures. Follow PR template and license checks.

## Elman — documentation agent
> Read AGENTS.md, foundation, specs 01–03, assignment checklist and draft docs. Own docs/requirements, docs/architecture, docs/adr and README. Review nine user stories, acceptance criteria and GWT scenarios; render C4 context/container diagrams; finalize ADRs for architecture/technology and supporting decisions. Do not invent code, test results or teacher approval. Reconcile docs with actual implementation before submission. Commit on docs/ branches and record AI use.

## Askar — manual QA agent
> Read AGENTS.md, specs 01–03, docs/qa/manual-test-plan.md and critical-scenarios.md. Prepare test data, run actual browser/API/admin tests against disposable local Compose; capture expected/actual and redacted evidence, log reproducible bugs and retest fixes. Do not modify developer business code. Automated concurrency tests are developer-owned; manual tests complement them. Mark unexecuted cases honestly. Update QA report in qa/ branches.

## Final review agent
> Compare actual repository against docs/delivery/assignment-checklist.md and spec 10. Verify clean startup, automated tests, coverage, scanner outputs, CI, docs, branch protection and manual QA evidence. Produce a gap list with exact commands/links; do not fake green status. Prioritize mandatory defects over optional features.
