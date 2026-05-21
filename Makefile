.PHONY: dev up down migrate test lint fmt

# Development
dev:
	docker compose up --build

up:
	docker compose up -d

down:
	docker compose down

# Database
migrate:
	cd backend && alembic upgrade head

migrate-new:
	cd backend && alembic revision --autogenerate -m "$(msg)"

# Backend
test:
	cd backend && python -m pytest tests/ -v

lint:
	cd backend && ruff check src/ tests/

fmt:
	cd backend && ruff format src/ tests/

# Frontend
fe-dev:
	cd frontend && npm run dev

fe-build:
	cd frontend && npm run build

fe-lint:
	cd frontend && npm run lint
