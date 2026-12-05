# 10 — Final integration and delivery
**Owners:** All | **Depends on:** 04–09 | **Branches:** scoped fixes, docs/final-review, qa/regression

Developer merges reviewed PRs, runs complete test suite with PostgreSQL and reviews critical tests line-by-line with team. Firuz verifies clean Compose and CI scanner evidence. Elman updates SRS, stories, ADRs, C4 and README to match actual app; render diagrams, link evidence. Askar runs manual QA, records build/commit, test outcome and reproducible defects. Re-run failed cases after fixes. Repo owner verifies GitHub collaborators and main protection (one approval, green CI, no direct push); document unavailable enforcement honestly.

Final gates: all critical business rules pass automated tests; no unresolved blocker on core flow/stock/ownership; clean startup; CI checks and scans verified or explicitly marked unresolved; all docs accurate; demo rehearsed. Do not invent coverage, vulnerability results, teacher approval or QA results. Freeze features; prioritize fixes. Final defense checklist in delivery folder. If day ends before full completion, report exact unmet requirements and evidence; do not misrepresent status.
