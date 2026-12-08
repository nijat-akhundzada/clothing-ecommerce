# Final delivery and defense checklist

## Verified delivery evidence

- [x] [GitHub Actions run 47924151868](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868) recorded 91 passing PostgreSQL tests and 98% statement coverage.
- [x] All six jobs passed in that run. Backend quality, Backend testing, Frontend quality, Container builds, Security scan (Semgrep), and Security scan (Trivy).
- [x] Semgrep reported zero findings. Trivy reported zero fixable HIGH/CRITICAL findings on both application images under the configured gate.
- [x] [Main branch protection](https://github.com/nijat-akhundzada/clothing-ecommerce/settings/branches) requires all six checks, an up-to-date branch and one approving review. Administration is covered by the policy.
- [x] Infrastructure verification for PR #7 reported all three Compose services healthy and reuse of the existing database/media volumes with matching database counts and media checksum. Backend image uses uv only during the build.

## Before submission

- [ ] Record the submission commit and current CI results. Keep the infrastructure run linked as evidence for the verified remediation.
- [ ] Confirm teacher approval of the topic and teacher/team repository access. Attach the actual evidence.
- [ ] Record teammate reviews for the final PRs, review or authorship of critical tests, and dependency license review.
- [ ] Complete the [manual QA plan](../qa/manual-test-plan.md), file defects and record retests or remaining blockers in the [QA report](../qa/test-report-template.md).
- [ ] Rehearse with a disposable database and isolated media. Check Compose health, demo products, staff login and a redacted structured log sample. Preserve shared volumes.
- [ ] Open the diagrams in the submitted GitHub revision. Confirm that each person can explain their contribution, tests and use of AI.

## Three-minute demo

1. Show Compose health and the verified CI run. Use the [README](../../README.md) for startup and seed instructions. Run `python`, `pytest` and `ruff` directly inside the backend container.
2. Browse and filter the storefront, select a variant, add it to the cart and place an offline order. Show the pending order, price snapshot, empty cart and inventory allocation in admin.
3. Demonstrate one PostgreSQL concurrency test. Show that cancelling a second eligible order restores stock once. Explain why a historical online order with no recorded approval cannot advance or release stock.

For fulfillment, walk through `PENDING → CONFIRMED → SHIPPED → DELIVERED` on an offline order. Use a separate eligible order for the cancellation demo.

## Ten-minute live change

Use a disposable branch for the teacher’s requested change. Identify the relevant contract and tests, make the smallest change, run the relevant checks and explain the result. Rehearse with a catalog filter or validation adjustment using separate data.

## Individual questions (three minutes per member)

- **Developer:** Explain module ownership, lock order, rollback, immutable snapshots, historical payment guards and how independent PostgreSQL connections verify the races.
- **Firuz:** Explain Compose dependency order, persistence, build-only uv, the Semgrep and Trivy gates, and failed-check handling.
- **Elman:** Trace a story through acceptance criteria and tests. Explain alternatives in the ADRs and the distinction between the context and container views.
- **Askar:** Explain setup, observed versus expected results, reproducible defect evidence and which manual checks remain untested.

Teacher approval, final team review, completed manual QA and the defense outcome require their own records.
