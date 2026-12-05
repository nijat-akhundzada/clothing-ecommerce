# Clothing E-commerce — specification package

**Status:** Implementation baseline proposal, not a completed application. All documents are drafts for team review; no test, CI, deployment, or teacher approval is claimed.

## How to use
1. Create GitHub repository `clothing-ecommerce`; add the four members and teacher. Obtain custom-topic approval.
2. Extract this archive into the repository root. Review proposed decisions below and commit the baseline together. Do not overwrite existing code or documentation blindly.
3. Read `AGENTS.md`, `docs/specs/00-project-foundation.md`, and `docs/specs/01-domain-and-data.md` through `03-runtime-contract.md` before implementation.
4. Assign independent branches using `docs/delivery/team-work-plan.md`. Each member owns their documents/code, reviews them personally and records AI assistance in PRs.
5. Use the implementation specs 04–10 as work packages. These are specifications, not generated application source. Use `docs/delivery/agent-prompts.md` to brief each coding agent.
6. Verify the assignment checklist and QA report before the defense. Do not label any evidence as passing until it actually passes.

## Reading map
- `docs/requirements/`: SRS, nine stories, critical Given–When–Then scenarios.
- `docs/architecture/`: module boundaries, database diagram, C4 context and container diagrams.
- `docs/adr/`: architecture, technology, transaction and authentication decisions (draft).
- `docs/specs/`: foundation, data/API/runtime contracts, seven implementation work packages.
- `docs/qa/`: manual test plan and report template.
- `docs/delivery/`: tasks, prompts, assignment traceability and defense checklist.
- `README.md`: application README draft to be validated by Elman; `AGENTS.md`: shared agent instructions.

## Proposed choices added to make implementation unambiguous
These are defaults, not prior explicit approvals: AZN only, variant-level price, integer IDs, customer login with unique username, guest browsing but login required for cart/checkout, payment offline, no taxes or shipping fees in this MVP, one persistent cart per customer, status transitions and cancellation permissions as in the foundation. Local product media is mounted as a volume. JWT tokens are held in browser memory only (reload requires login); Django admin uses sessions. Frontend npm, local ports 3000/8000, PostgreSQL 16, Node 22 LTS, and API v1 are proposed pins/conventions; verify compatible patched releases and lockfiles during implementation. No payment integration, external hosting, custom dashboard or background jobs. Dashboard metrics are optional. No production-readiness claim.

The original foundation remains included. More detailed contracts in 01–03 refine its illustrative interfaces. If anything conflicts, stop and reconcile in a reviewed documentation PR; do not silently change scope. Source: uploaded semester assignment (3 pages) and the team's agreed project/stack/roles. The university's seven-week assignment is being compressed into a one-day MVP sprint, not a guarantee that every check can be completed in one day.
