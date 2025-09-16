.PHONY: help install test lint format clean dev dagster

help:  ## Show this help message
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-15s %s\n", $$1, $$2}'

install:  ## Install dependencies
	pip install -r requirements.txt
	pip install -e .

install-dev:  ## Install development dependencies
	pip install -r requirements.txt
	pip install -e ".[dev]"

test:  ## Run tests
	pytest

test-unit:  ## Run unit tests only
	pytest tests/unit/ -m "not slow"

test-integration:  ## Run integration tests
	pytest tests/integration/

test-backtesting:  ## Run backtesting tests
	pytest tests/backtesting/ -m "slow"

lint:  ## Run linting
	flake8 src/ tests/
	mypy src/

format:  ## Format code
	black src/ tests/
	isort src/ tests/

format-check:  ## Check formatting without making changes
	black --check src/ tests/
	isort --check-only src/ tests/

clean:  ## Clean up generated files
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.coverage" -delete
	rm -rf htmlcov/
	rm -rf .pytest_cache/
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/

dev:  ## Start development environment
	docker-compose up postgres -d
	sleep 5
	dagster dev

dagster:  ## Start Dagster development server
	dagster dev

dagster-daemon:  ## Start Dagster daemon only
	dagster-daemon run

db-start:  ## Start PostgreSQL database
	docker-compose up postgres -d

db-stop:  ## Stop PostgreSQL database
	docker-compose stop postgres

db-reset:  ## Reset database (WARNING: destroys all data)
	docker-compose down -v
	docker-compose up postgres -d

validate-dev:  ## Validate development tooling setup
	python3 scripts/dev_setup.py

pre-commit-install:  ## Install pre-commit hooks
	pip install pre-commit
	pre-commit install

pre-commit-run:  ## Run pre-commit hooks on all files
	pre-commit run --all-files

check-all:  ## Run all code quality checks
	$(MAKE) format-check
	$(MAKE) lint
	$(MAKE) test-unit

setup:  ## Complete project setup
	cp .env.example .env
	$(MAKE) install-dev
	$(MAKE) validate-dev
	$(MAKE) db-start
	@echo "Setup complete! Edit .env file and run 'make dev'"