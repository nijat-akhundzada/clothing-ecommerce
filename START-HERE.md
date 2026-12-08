# FORMA Clothing E-commerce — project guide

**Status:** Final offline-only application and infrastructure are implemented and merged into main. The project is a local academic modular monolith with a separate Next.js storefront. Formal manual QA and teacher approval must still be recorded; this is not a production deployment.

## Start here

1. Follow [README.md](README.md) for Docker Compose startup, seeding, admin creation and tests.
2. Read [SRS](docs/requirements/srs.md), [user stories](docs/requirements/user-stories.md), [critical scenarios](docs/requirements/critical-scenarios.md) and [architecture](docs/architecture/modules.md).
3. Review the [commercial extension and historical payment rules](docs/specs/11-commercial-upgrade.md). New checkout is offline only; the retired provider implementation is preserved on `archive/united-payment-integration`.
4. Check [assignment traceability](docs/delivery/assignment-checklist.md), [manual QA plan](docs/qa/manual-test-plan.md) and [defense checklist](docs/delivery/defense-checklist.md).

## Reading map

- `docs/requirements/`: SRS, nine stories, business rules and 13 critical Given–When–Then scenarios.
- `docs/architecture/`: module boundaries, ER diagram, C4 context/container diagrams.
- `docs/adr/`: architecture, stack, transaction and authentication decisions.
- `docs/specs/`: original baseline and implementation work packages; spec 11 describes the final storefront extension and legacy payment handling. Historical planning language is not evidence of execution.
- `docs/qa/`: manual plan and report template; record actual results.
- `docs/delivery/`: team plan, traceability and defense preparation.

The final scope excludes external hosting, active online payment, marketplace and carrier integrations. Use the README for current runtime commands. See [verified CI](https://github.com/nijat-akhundzada/clothing-ecommerce/actions/runs/47924151868) for integrated test/build/security evidence.
