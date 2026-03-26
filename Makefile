.PHONY: dev dev-infra dev-api dev-web dev-worker test lint migrate

dev-infra:
	docker-compose up -d postgres redis

dev-api:
	cd apps/api && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-web:
	cd apps/web && npm run dev

dev-worker:
	cd workers/audit-worker && celery -A celery_config worker --loglevel=info

dev: dev-infra
	@echo "Infrastructure started. Run in separate terminals:"
	@echo "  make dev-api"
	@echo "  make dev-web"
	@echo "  make dev-worker"

test-api:
	cd apps/api && python -m pytest tests/ -v

test-core:
	cd packages/geo-core && python -m pytest tests/ -v

test: test-core test-api

migrate:
	cd apps/api && alembic upgrade head

migrate-new:
	cd apps/api && alembic revision --autogenerate -m "$(msg)"
