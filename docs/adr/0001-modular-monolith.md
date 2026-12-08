# ADR-0001 — Modular monolith

**Status:** Implemented. Final team review pending.

## Context

FORMA needs explicit module boundaries and must update orders, stock and carts atomically. A small team maintains one repository and runs the system locally.

## Decision

Use one Django backend and one PostgreSQL database. Identity, catalog, cart, inventory and orders provide separate service interfaces. The historical payments app retains its data model and migrations. Django Unfold serves staff screens from the backend, while Next.js provides the storefront in its own container.

## Alternatives

Microservices would add distributed consistency and deployment work. A single unstructured Django app would obscure ownership of stock, order and cart mutations. A separate admin SPA would duplicate backend permission and form integration work.

## Consequences

One database transaction can span module boundaries. Shared storage makes it important that callers use the services that own writes. The storefront uses the HTTP API. Historical payment lookup remains internal to the backend and no provider runtime is required.

See [module architecture](../architecture/modules.md) and [checkout consistency](0003-transaction-consistency.md).
