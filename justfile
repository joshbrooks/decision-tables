# Everything that must pass before a commit
check: lint types test

lint:
    uv run ruff check
    uv run ruff format --check

types:
    uv run pyright
    uv run mypy

test *args:
    uv run pytest --cov {{args}}

# The tests on every Python version we support
test-all:
    uv run --isolated --python 3.13 pytest -q
    uv run --isolated --python 3.14 pytest -q
    uv run --isolated --python 3.15 pytest -q
