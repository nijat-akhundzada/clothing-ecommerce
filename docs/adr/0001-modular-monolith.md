# ADR-0001 — Modular monolith
Status: Implemented; pending final team review.

Context: Four students, one-day implementation target, mandatory modular monolith with at least three public module interfaces. Need transactional consistency across cart, stock and orders.

Decision: One Django backend, five core Django apps plus a historical payment-record app, explicit public interfaces and PostgreSQL shared database; separate Next.js storefront container, built-in admin. One Git repository.

Alternatives: microservices (distributed coordination and deployment overhead), unstructured monolith (weak boundaries), separate admin SPA (unnecessary work).

Consequences: simple local execution and atomic checkout; boundaries require discipline because DB shared. Coupling reviewed in PRs. No external message bus. Verify module boundaries against actual code.
