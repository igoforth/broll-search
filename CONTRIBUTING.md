# Contributing

Thanks for your interest in contributing to broll-search!

## Development Setup

1. Fork and clone the repository
2. Follow the [Setup instructions](README.md#setup)
3. Install dev dependencies: `uv sync --group dev`

## Running Tests

```bash
# Unit tests (no GPU/API required)
uv run pytest -m "not e2e and not slow"

# All tests
uv run pytest
```

## Code Style

This project uses [Ruff](https://docs.astral.sh/ruff/) for linting and formatting:

```bash
uv run ruff check .
uv run ruff format .
```

Frontend:

```bash
cd frontend
pnpm lint
```

## Pull Requests

1. Create a branch from `main`
2. Make your changes
3. Ensure tests pass and linting is clean
4. Open a PR with a clear description of the change

## Project Structure

- `src/` — Python backend (FastAPI)
- `src/api/` — API routes and schemas
- `src/jobs/` — Async job pipeline (ingest, transcribe, caption, embed)
- `src/services/` — Model wrappers and business logic
- `src/db/` — SQLAlchemy models and migrations
- `frontend/` — Next.js web UI
- `tests/` — pytest test suite
