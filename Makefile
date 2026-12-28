.PHONY: setup lint test e2e build check

setup:
	python -m venv .venv
	.venv/bin/pip install --require-hashes -r backend/requirements-dev.lock
	cd frontend && npm ci

lint:
	.venv/bin/ruff check .
	.venv/bin/ruff format --check .
	.venv/bin/sqlfluff lint backend/sql
	cd frontend && npm run lint

test:
	.venv/bin/pytest --cov
	cd frontend && npm run coverage

build:
	cd frontend && npm run build

e2e: build
	.venv/bin/pytest -m e2e

check: lint test build
