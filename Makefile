SHELL := /bin/bash
.DEFAULT_GOAL := help

# This Makefile never does `include .env`: make would put the values into the recipe text and print
# them. The Python code reads .env itself, so no target here ever shows a secret.

.PHONY: help setup doctor check check-release format lint typecheck test test-live explain reset-exercises

help:
	@echo "targets:"
	@echo "  make setup            install Python 3.14 and sync dependencies with uv (from uv.lock)"
	@echo "  make doctor           verify .env, provider config, and one tiny live call per model"
	@echo "  make check            format check, ruff lint, pyright strict typecheck, and offline tests"
	@echo "  make check-release    everything in check, plus the pre-publish checks for maintainers"
	@echo "  make format           format all Python files with ruff"
	@echo "  make test             run fast offline unit tests (no API key needed)"
	@echo "  make test-live        run live API smoke tests (uses your .env key; costs a few cents)"
	@echo "  make explain          serve interactive HTML explainers (default http://127.0.0.1:8765)"
	@echo "  make reset-exercises  restore all exercises/ex*.py files back to blank stubs"

setup:
	uv python install 3.14
	uv sync --locked

doctor:
	uv run python -m agent_loop_101.doctor

format:
	uv run ruff format .

lint:
	uv run ruff format --check .
	uv run ruff check .

typecheck:
	uv run pyright

test:
	uv run pytest

test-live:
	uv run pytest -m live

check: lint typecheck test

check-release: check
	uv run pytest -m release

explain:
	uv run python -m agent_loop_101.explain_server

reset-exercises:
	./exercises/reset.sh all
