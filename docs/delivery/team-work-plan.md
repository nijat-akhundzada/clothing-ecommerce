# Parallel one-day sprint

| Owner | First branch | Deliverable / handoff |
|---|---|---|
| Developer (Nijat) | feat/backend-foundation | Django skeleton, deps and API/runtime contract; then 05–08 and automated tests |
| Firuz | infra/local-ci | Spec 09; Docker/Compose, CI, scanners, run evidence; no VPS |
| Elman | docs/requirements | Own and verify SRS, stories, GWT, ADRs, diagrams, README; then docs/final-review |
| Askar | qa/test-plan | Review manual plan, prepare data/cases, execute after working build; qa/regression |

## Sequence (target, not guarantee)
- Start: freeze baseline, create repo, collaborators, custom-topic approval, branch protection. Developer commits skeleton/manifests early. Everyone reads 00–03.
- Parallel build: developer identity/catalog/stock then cart/orders; Firuz infrastructure on separate branch using exact runtime contract; Elman documents and reviews contracts; Askar prepares tests and verifies endpoints as soon as available.
- Integrate: reviewed PRs for foundation, infrastructure, backend, admin, frontend; manual QA runs incrementally. Prioritize backend concurrency/permissions before storefront polish. Don't let documentation or QA owners write business code to manufacture contributions.
- Final block: feature freeze, test/scan/Compose verification, defect fixes, docs sync and defense rehearsal. If time short, drop optional dashboard and UI polish first. If frontend incomplete, demo HTTP API + admin and disclose; frontend optional for assignment.

Handoff protocol: each PR states changes, rationale, tests, AI-generated portions, dependency/license checks, known gaps. At least one teammate review; no self-approval or direct push to protected main. Each owner reviews their AI work and can explain commits. Repo owner invites teacher and verifies settings. If GitHub cannot enforce protection on current plan/repo, resolve or document teacher-approved alternative; do not claim protection active without checking.

Shared-file ownership: developer backend/frontend code/dependency manifests; Firuz Dockerfiles/Compose/workflow/env/pre-commit; Elman docs + README; Askar docs/qa + defects. Shared changes coordinated. Root AGENTS.md baseline shared. Keep main buildable; use small branches from latest main. No arbitrary additional scope.
