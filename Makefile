PYTHON ?= python3
# The environment lives in .venv.nosync, which iCloud Drive does not sync. In a synced
# folder iCloud marks files hidden, and Python 3.13+ ignores hidden .pth files, which
# breaks editable installs. .venv is a symlink to it so editors and tools find it.
VENV_DIR := .venv.nosync
VENV := .venv
BIN := $(VENV)/bin

.DEFAULT_GOAL := help
.PHONY: help setup lint format typecheck test check clean

help: ## List available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

setup: ## Create .venv, install the package with all extras, and install git hooks
	$(PYTHON) -m venv $(VENV_DIR)
	ln -sfn $(VENV_DIR) $(VENV)
	$(BIN)/python -m pip install --upgrade pip
	$(BIN)/python -m pip install -e ".[ml,dev]"
	$(BIN)/pre-commit install

lint: ## Lint and check formatting
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .

format: ## Apply lint fixes and formatting
	$(BIN)/ruff check --fix .
	$(BIN)/ruff format .

typecheck: ## Type-check the package
	$(BIN)/mypy

test: ## Run the test suite
	$(BIN)/pytest

check: lint typecheck test ## Run everything CI runs

clean: ## Remove caches and build output
	rm -rf .pytest_cache .mypy_cache .ruff_cache build dist src/*.egg-info
