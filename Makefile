.PHONY: install test lint fmt up down migrate run-once api worker beat

install:
	poetry install
	poetry run playwright install chromium

test:
	poetry run pytest -q

lint:
	poetry run ruff check superfood tests
	poetry run mypy superfood

fmt:
	poetry run ruff check --fix superfood tests
	poetry run ruff format superfood tests

up:
	docker compose up -d

down:
	docker compose down

migrate:
	poetry run alembic upgrade head

run-once:
	poetry run superfood run-once --platform gofood --city jakarta --limit 5

api:
	poetry run uvicorn superfood.api.main:app --reload

worker:
	poetry run celery -A superfood.scheduler.celery_app worker -l info -Q scrape,parse,export

beat:
	poetry run celery -A superfood.scheduler.celery_app beat -l info
