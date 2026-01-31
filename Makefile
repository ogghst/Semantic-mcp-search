.PHONY: install dev lint format test test-cov type-check security clean all help

# Default target
.DEFAULT_GOAL := help

# Variables
PYTHON := python
PIP := pip
PYTEST := pytest
BANDIT := bandit
RUFF := ruff
MYPY := mypy

## install: Install production dependencies
install:
	@echo "Installing production dependencies..."
	$(PYTHON) -m pip install --upgrade pip
	$(PIP) install -e .

## dev: Install development dependencies
dev:
	@echo "Installing development dependencies..."
	$(PYTHON) -m pip install --upgrade pip
	$(PIP) install -e ".[dev]"

## lint: Run Ruff linter
lint:
	@echo "Running Ruff linter..."
	$(RUFF) check .

## format: Run Ruff formatter
format:
	@echo "Running Ruff formatter..."
	$(RUFF) format .

## format-check: Check code formatting
format-check:
	@echo "Checking code formatting..."
	$(RUFF) format --check .

## test: Run pytest tests
test:
	@echo "Running tests..."
	$(PYTEST) -v

## test-cov: Run pytest with coverage report
test-cov:
	@echo "Running tests with coverage..."
	$(PYTEST) --cov=. --cov-report=term-missing --cov-report=html

## type-check: Run MyPy type checker
type-check:
	@echo "Running MyPy type checker..."
	$(MYPY) .

## security: Run Bandit security linter
security:
	@echo "Running Bandit security linter..."
	$(BANDIT) -r . -c pyproject.toml

## clean: Clean build artifacts and cache files
clean:
	@echo "Cleaning build artifacts..."
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".coverage" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name "*.pyo" -delete 2>/dev/null || true
	find . -type f -name "*.coverage" -delete 2>/dev/null || true
	find . -type f -name ".coverage.*" -delete 2>/dev/null || true
	rm -rf htmlcov/ dist/ build/ .coverage 2>/dev/null || true
	@echo "Clean complete!"

## all: Run full quality check (lint + type-check + test)
all: lint type-check test
	@echo ""
	@echo "=========================================="
	@echo "All quality checks passed successfully!"
	@echo "=========================================="

## ci: Run full CI pipeline (format-check + lint + type-check + test + security)
ci: format-check lint type-check test security
	@echo ""
	@echo "=========================================="
	@echo "CI pipeline passed successfully!"
	@echo "=========================================="

## pre-commit-install: Install pre-commit hooks
pre-commit-install:
	@echo "Installing pre-commit hooks..."
	pre-commit install

## pre-commit-run: Run all pre-commit hooks manually
pre-commit-run:
	@echo "Running pre-commit hooks..."
	pre-commit run --all-files

## help: Show this help message
help:
	@echo "Semantic MCP Search - Development Tooling"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@echo "Available targets:"
	@sed -n 's/^##//p' $(MAKEFILE_LIST) | column -t -s ':' | sed -e 's/^/ /'
	@echo ""
	@echo "Examples:"
	@echo "  make install      - Install production dependencies"
	@echo "  make dev          - Install development dependencies"
	@echo "  make all          - Run all quality checks"
	@echo "  make ci           - Run full CI pipeline"
