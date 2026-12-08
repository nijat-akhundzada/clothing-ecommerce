# University assignment traceability

Source is the supplied three-page assignment, `Semestr layihəsi tapşırıq və qaydalar.docx`. The original period was seven weeks. The project plan lists four members, within the permitted range of three to four. The assignment allocates five points to documentation and five to the final presentation.

| Requirement | Owner | Evidence and status |
|---|---|---|
| Custom topic with a difficult part and teacher approval | Developer | Checkout and inventory concurrency are documented. Teacher approval confirmed by project owner on 2026-12-08; retain the original approval record if requested. |
| One GitHub repository with all four members and teacher access | Developer | Repository exists. Access for all four members and teacher confirmed by project owner on 2026-12-08. |
| Modular monolith with at least three public module interfaces | Developer | Implemented. [Module architecture](../architecture/modules.md) identifies five core modules and their service interfaces. |
| Database migrations and HTTP API | Developer | Implemented. [ER diagram](../architecture/data-model.md), committed Django migrations, and the [API contract](../specs/02-api-contract.md). |
| README with startup and test commands | Elman / Firuz | [README](../../README.md) documents environment setup, Compose startup, seed and tests. The infrastructure verification reported all three services healthy and database/media persistence. |
| Six to ten stories with acceptance criteria | Elman | Nine [user stories](../requirements/user-stories.md) documented. Final team review pending. |
| Given/When/Then scenarios for the critical part | Elman / Developer | [Critical scenarios](../requirements/critical-scenarios.md) map checkout and stock rules to automated tests. |
| At least two ADRs | Elman | Four records document the [architecture](../adr/0001-modular-monolith.md), [stack](../adr/0002-technology-stack.md), [transactions](../adr/0003-transaction-consistency.md), and [authentication](../adr/0004-authentication.md). Final team review pending. |
| C4 context and container diagrams | Elman | [Context](../architecture/c4-context.md) and [container](../architecture/c4-container.md) diagrams present. Final team review pending. |
| Formatter, linter and pre-commit | Firuz / Developer | Ruff checks passed in the verified run. [Pre-commit hooks](../../.pre-commit-config.yaml) are configured. |
| Protected main with review and mandatory green CI | Developer / Firuz | Verified via [GitHub branch protection](https://github.com/nijat-akhundzada/clothing-ecommerce/settings/branches). Requires one approval and six named CI checks, with the head up to date. Dismisses stale approvals, enforces the rules for administrators and blocks force pushes and deletion. |
| PR template covers change, rationale, verification and AI assistance | Firuz | [PR template](../../.github/pull_request_template.md) present. |
| Unit and integration tests for critical behavior | Developer | 91 tests passed on PostgreSQL, with 98% statement coverage. See the [critical-scenario mappings](../requirements/critical-scenarios.md). |
| GitHub Actions lint, tests, coverage and builds | Firuz | Backend quality, Backend testing, Frontend quality, Container builds, Security scan (Semgrep), and Security scan (Trivy) all passed in the evidence run. |
| Dockerfiles and Compose for application and database | Firuz | [Compose](../../docker-compose.yml) defines backend, frontend and PostgreSQL plus named volumes. uv is build-only in the [backend image](../../backend/Dockerfile). |
| Structured logs and health endpoint | Developer / Firuz | Implemented. [Runtime contract](../specs/03-runtime-contract.md) describes the checks and logging. Record a redacted sample in the final handoff. |
| Semgrep and Trivy | Firuz | Verified run reported zero Semgrep findings and zero fixable HIGH/CRITICAL Trivy findings for both application images. |
| Small AI-assisted PRs with human review, including dependency licenses | All | PR and review history available in GitHub. See [dependency review](dependency-review.md) for direct dependency and npm lockfile review; remaining exact-release/transitive scope and team confirmation are stated there. |
| Line-by-line review or authorship of critical tests | All | Critical automated tests are linked above. See [critical test review](critical-test-review.md) for AI-assisted source inspection; human team confirmation remains pending. |
| Defense demo, live change and individual questions | All | [Defense checklist](defense-checklist.md) prepared. Project owner will handle rehearsal and defense; no separate slide deck required by the written assignment. |
| Manual QA, a team-added quality task | Askar | [Plan](../qa/manual-test-plan.md) prepared. Optional team-added task, not an explicit assignment requirement; formal execution not claimed. |
| Next.js storefront, optional for the assignment | Developer | Implemented. Formal manual storefront QA remains pending. |

Infrastructure verification refers to [GitHub Actions run 47924151868](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868) for the PR #7 remediation. It records an automated result for that revision.
