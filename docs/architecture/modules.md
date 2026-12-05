# Module structure and dependency rules

```mermaid
flowchart TD
    API[DRF endpoints] --> I[Identity]
    API --> C[Catalog]
    API --> T[Cart]
    API --> O[Orders]
    A[Django Unfold admin] --> C
    A --> V[Inventory]
    A --> O
    A --> I
    O --> T
    O --> C
    O --> V
    T --> C
    C -->|Initialize stock only| V
```

Arrows represent business-service dependencies, not FK import relations; inventory may reference Variant via string FK without invoking catalog services. Shared `common` contains config-neutral exceptions, health/logging helpers, no domain decisions. Use Django apps (`apps/identity`, etc.) with models, services/public, admin, serializers/views/urls where needed and migrations. Modules can use Django auth user model through settings. Orders owns checkout/cancellation orchestration, inventory owns every quantity write, cart owns every cart mutation, catalog owns variant lifecycle. Admin/REST never bypass these interfaces. See spec 01 for lock order and migration sequence.

Backend config: `config/settings.py`, `urls.py`, `wsgi.py`, `asgi.py`; root `manage.py`. Tests under `backend/tests/unit` and `backend/tests/integration` or app-local tests with clear markers, choose consistent layout. Frontend `app/` routes + `components/`, `features/`, `lib/`. No bespoke repository or UoW framework; Django ORM and atomic transaction boundaries suffice.
