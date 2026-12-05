# Defense rehearsal (approximately 25 minutes total)

## Before defense
- [ ] Confirm teacher approval, repo access, protected main and reviewed PRs.
- [ ] Verify clean local Compose startup, seed instructions, staff account provisioning, green CI and scan evidence. Use disposable demo database; don't delete team data.
- [ ] Check docs/diagrams reflect code. Each member knows their own commits and relevant tests; all understand checkout locking/cancellation.

## 3-minute demo (assignment)
1. Start application in clean environment using `docker compose up` (prebuild images and document setup where permitted). Show latest green pipeline if it actually exists.
2. Browse clothing, show size/color and stock. Add last unit and place an order; show corresponding admin order and inventory decrement.
3. Show concurrency test and final DB assertion; cancel eligible order, show stock restored and repeat no-op. If time limited, prepare two users/test data and show automated race result.

## 10-minute live change (assignment)
Teacher gives small requirement; team implement and explain. Practice changes in disposable branch: reduce cart quantity cap with tests, add catalog filter, change eligible staff transition with tests. These are rehearsal examples only, not baseline requirements. Run relevant tests, explain why files/constraints changed. Do not pre-implement arbitrary change.

## Individual questions (3 minutes/member)
- Developer: why modular monolith, lock order, atomic transaction, rollback, immutable snapshots, ownership, test independence.
- Firuz: why health checks/dependency order, migration startup, coverage, Docker layers, Semgrep vs Trivy, CI failure handling, no VPS.
- Elman: story to acceptance/test traceability, ADR alternatives, C4 context vs container, actual docs alignment.
- Askar: setup, expected vs actual, race test limitations, defect reproduction, regression evidence, blocked cases.

Teacher may pick each member's commits. Team must be able to explain every line, including AI-generated code. Do not say AI wrote it as explanation. Keep last minutes for questions; document actual unmet gates rather than fabricate evidence.
