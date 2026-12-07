.PHONY: up up-d down ps logs migrate seed createsuperuser test lint health

up:
	docker compose up --build

up-d:
	docker compose up --build -d

down:
	docker compose down

ps:
	docker compose ps

logs:
	docker compose logs -f

migrate:
	docker compose exec backend uv run --no-sync python manage.py migrate --noinput

seed:
	docker compose exec backend uv run --no-sync python manage.py seed_demo

createsuperuser:
	docker compose exec backend uv run --no-sync python manage.py createsuperuser

test:
	docker compose exec backend uv run --no-sync pytest --cov=apps --cov=common --cov-report=term-missing --cov-report=xml

lint:
	docker compose exec backend uv run --no-sync ruff check .
	docker compose exec backend uv run --no-sync ruff format --check .
	cd frontend && npm run lint && npm run typecheck

health:
	docker compose ps
	curl -sf http://localhost:8000/health/
