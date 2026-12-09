.PHONY: setup test lint fmt eval

setup:
	python3 -m venv .venv
	.venv/bin/pip install -e ".[dev]"

test:
	.venv/bin/pytest

lint:
	.venv/bin/ruff check .

fmt:
	.venv/bin/ruff check --fix . && .venv/bin/ruff format .

# Calls the real Claude API (costs cents). Needs ANTHROPIC_API_KEY in env or .env.
eval:
	.venv/bin/python -m evals.run
