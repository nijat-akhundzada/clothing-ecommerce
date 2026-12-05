# Project Foundation Specification

**Project:** Single-store Clothing E-commerce  
**Repository (proposed):** `clothing-ecommerce`  
**Status:** Draft for team approval  
**Implementation target:** One-day MVP sprint

## 1. Objective

Build a reusable online clothing shop with a customer storefront and a Django administration panel. Deliver a small, working product with understandable code, documented business rules, automated tests and reproducible local execution. The central engineering challenge is preventing overselling during concurrent checkout and restoring stock exactly once when an order is cancelled.

The project is a custom university assignment topic and requires teacher approval. This foundation is a team working agreement, not a replacement for the SRS, ADRs or C4 diagrams.

## 2. Scope

### In scope

- Public storefront: active categories, clothing products, prices, images and size/color variants.
- Customer registration, login, cart, checkout, own order history and eligible order cancellation.
- Staff administration through Django Unfold: categories, products, variants, stock, orders and customers.
- Stock tracking per variant; transactional checkout and cancellation.
- HTTP API, PostgreSQL migrations, automated tests, Docker Compose, CI, security scans, structured logs and health endpoint.

### Out of scope

- Online payments, payment gateways, delivery integrations and live tracking.
- Multi-store or marketplace functionality, discounts, recommendations and advanced analytics.
- Redis, message brokers, background workers, microservices and VPS deployment.
- A separate custom admin frontend. Dashboard analytics are optional only after mandatory work is complete.

## 3. Technical foundation

| Area | Choice |
| --- | --- |
| Backend | Python 3.12, Django 5.2 LTS, Django REST Framework |
| Admin | Django Unfold; Django staff permissions |
| Persistence | PostgreSQL, Django ORM and migrations |
| API | REST, drf-spectacular, JWT for customer API authentication |
| Frontend | Next.js, TypeScript, Tailwind CSS |
| Dependencies | uv (backend); npm with committed lockfile (frontend, proposed) |
| Tests | pytest, pytest-django, coverage |
| Quality | Ruff formatting/lint, pre-commit; frontend lint/type-check |
| Infrastructure | Docker, Docker Compose, GitHub Actions |
| Security checks | Semgrep, Trivy |
| Operations | Structured JSON logs, `/health/` |
| Collaboration | GitHub monorepo; protected main; small reviewed PRs; Codex permitted |

Pin resolved compatible dependencies in lockfiles. No extra dependency without a clear need and a license check.

## 4. Architecture and module ownership

One Django modular monolith, one PostgreSQL database, one Next.js customer frontend. Django admin and DRF endpoints call the same application services for critical operations.

| Module | Responsibility | Public operations (illustrative) |
| --- | --- | --- |
| identity | Customer accounts and permissions | account lookup and authorization |
| catalog | Categories, products and variants | read sellable variants and current prices |
| inventory | Stock per variant | lock/read stock, allocate, restore, adjust |
| cart | Customer cart and quantities | read locked cart, modify, clear |
| orders | Checkout, order snapshots, lifecycle | checkout, cancel, transition status |

Use Django apps as module boundaries. Expose explicit functions through `public.py` or documented service interfaces. Cross-module Django model references may express necessary foreign keys, but business mutations must not bypass the owning module's service. Avoid unnecessary repository abstractions over Django ORM. The orders service owns the outer checkout/cancellation transaction.

### Repository layout

```text
clothing-ecommerce/
├── .github/
│   ├── workflows/ci.yml
│   └── pull_request_template.md
├── backend/
│   ├── config/
│   ├── apps/
│   │   ├── identity/
│   │   ├── catalog/
│   │   ├── inventory/
│   │   ├── cart/
│   │   └── orders/
│   ├── common/
│   ├── tests/
│   ├── manage.py
│   ├── pyproject.toml
│   ├── uv.lock
│   └── Dockerfile
├── frontend/
│   ├── app/
│   ├── components/
│   ├── features/
│   ├── lib/
│   ├── public/
│   ├── package.json
│   ├── package-lock.json
│   └── Dockerfile
├── docs/
│   ├── requirements/
│   ├── architecture/
│   ├── adr/
│   ├── specs/00-project-foundation.md
│   └── qa/
├── scripts/
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── docker-compose.yml
├── Makefile
├── AGENTS.md
└── README.md
```

Typical Django app: `models.py`, `services.py`, `public.py`, `admin.py`, `serializers.py`, `views.py`, `urls.py`, `migrations/`. Create only files needed by that app. Keep media files and secrets out of Git.

## 5. Proposed business rules for approval

1. Guests can browse; registered customers can manage only their own cart and orders. Staff manage shop data via permission-controlled admin.
2. Each product variant has a unique product/size/color combination and a nonnegative stock quantity. Inactive products/variants cannot be purchased. Prices are decimal values, not floats.
3. Adding to a cart does not reserve stock. Cart quantities must be positive; each variant appears at most once in a customer's cart.
4. Checkout uses the current server-side price, validates a nonempty cart and all requested variants, and atomically creates the order and its line-item snapshots, decreases inventory and clears the cart. If any line is unavailable, all changes roll back.
5. Serialize concurrent checkout for the same cart (lock a persistent cart row; cart mutations must use that same lock). Lock the required variant/stock rows in deterministic order inside `transaction.atomic()`, then check availability before decrementing. Stock changes in admin must use the same inventory locking rules. Database constraints enforce nonnegative stock. Never use SQLite to validate PostgreSQL concurrency behavior.
6. Proposed lifecycle: `PENDING → CONFIRMED → SHIPPED → DELIVERED`. Customers may cancel their own `PENDING` orders; staff may cancel `PENDING` or `CONFIRMED` orders. Other transitions are rejected; `CANCELLED` and `DELIVERED` are terminal. No refunds or external payment processing in this MVP.
7. Cancellation locks the order and affected stock rows, restores the original ordered quantities exactly once and changes status in a single transaction. Repeated cancellation must not increase stock again. Admin must not directly edit order status, order lines or delete orders in ways that bypass these rules.
8. Order lines retain product/variant labels, unit price and quantity as historical snapshots. Protect referenced records from destructive deletion; deactivate products instead where necessary.
9. Proposed minimal checkout collects recipient name, phone and delivery address; order placement is unpaid (payment on delivery or offline arrangement is outside the implemented workflow).

Elman should derive 6–10 user stories with acceptance criteria from this scope. Avoid adding features that are not approved.

## 6. Critical acceptance scenarios

| Given | When | Then |
| --- | --- | --- |
| A variant has one unit and two independent customers each request one | Both check out concurrently | Exactly one checkout succeeds; stock is zero and only one order exists for those requests |
| A cart contains multiple variants, one with insufficient stock | Customer checks out | No order or inventory changes are committed; cart remains intact |
| A customer has one populated cart | Two checkout requests for that same cart arrive | At most one order is created from that cart contents |
| An eligible order with allocated stock | Cancellation is requested twice, including concurrently | Stock is restored once and order ends cancelled |
| An order is already shipped or delivered | Cancellation is attempted | Request is rejected and stock is unchanged |
| Customer A owns an order | Customer B tries to view or cancel it | Access is denied; no order or stock changes occur |
| An order has a saved unit price | Staff later change the product price | Existing order total remains unchanged |

Automated PostgreSQL integration tests must cover the concurrent operations using independent database connections and actual commits. Unit/integration tests must cover every critical business rule; manual QA is complementary.

## 7. Team responsibilities and handoffs

| Owner | Scope | Required deliverables |
| --- | --- | --- |
| Nijat — Developer | Backend, customer frontend, admin configuration, database design and automated tests; integration and review | Django apps, migrations, API schema, storefront, Unfold admin, critical-rule tests |
| Firuz — DevOps | Local reproducibility and CI; no VPS deployment | Dockerfiles, Compose, env example, CI lint/test/coverage/build, Semgrep, Trivy; local run verification |
| Elman — Documentation | Assignment documentation | SRS with 6–10 stories and acceptance criteria, Given–When–Then scenarios, at least 2 ADRs (architecture and technology), C4 context and container diagrams, README |
| Askar — Manual QA | Functional and API verification, bug reporting, regression | Manual test cases, test results, reproducible defects, regression checklist and final QA report under `docs/qa/` |

All four members contribute identifiable commits and review a teammate's work. Add all team members and the teacher as GitHub collaborators. Protect `main`: no direct push, one approval and passing CI. Include what changed, why, how tested and what AI generated in PR descriptions. Each member must be able to explain their own contributions; the team must be able to explain the entire codebase. Review AI-added dependencies and licenses. Team members must write or review critical-rule tests line by line.

### Parallel work sequence

1. Approve foundation; developer initializes the repository and publishes contracts (runtime commands, configuration, endpoint and model conventions). Confirm teacher approval.
2. In parallel: developer builds application skeleton and business modules; Firuz builds infrastructure against the shared runtime contract; Elman writes requirements and initial architecture documents; Askar prepares manual scenarios and expected outcomes.
3. Publish API schema and working Compose environment; integrate frontend/admin, run automated and manual tests; record defects and fix them in small PRs.
4. Verify clean checkout startup, CI, documentation and demo; rehearse defense. Update docs to match actual behavior, not merely plans.

Proposed branch prefixes: `feat/*`, `infra/*`, `docs/*`, `qa/*`. Each person owns their deliverables; coordinate edits to shared files such as README and Compose.

## 8. Definition of done

- [ ] Custom topic approved and GitHub team/teacher access configured.
- [ ] At least three modules with clear public interfaces; all five planned modules working for the approved MVP.
- [ ] Database migrations and HTTP API work; storefront and staff admin demonstrate core flows.
- [ ] Unit and PostgreSQL integration tests pass, including all critical rules; coverage report generated.
- [ ] Local clean startup via `docker compose up` (setup instructions and required environment documented).
- [ ] Structured logs and health endpoint verified.
- [ ] CI passes lint, tests, coverage reporting, container build, Semgrep and Trivy checks; pre-commit configured.
- [ ] Protected main, reviewed PRs and AI disclosures in place.
- [ ] README, SRS/user stories, critical GWT scenarios, two ADRs, C4 context/container diagrams complete.
- [ ] Manual QA evidence and final regression documented; blocking defects resolved.
- [ ] Defense rehearsal: 3-minute clean demo, green CI, 10-minute live change and individual contribution questions.

No arbitrary coverage percentage is specified by the assignment; report actual coverage. Do not claim unverified checks or tests passed.
