# Contributing

## Set up

Windows: follow the Quick start in the [README](README.md), then `.venv\Scripts\python.exe -m pip install
--require-hashes -r backend\requirements-dev.lock`. Linux or macOS: `make setup`.

Optional hooks: `pip install pre-commit && pre-commit install`.

## Before a pull request

Run `.\scripts\check.ps1` (or `make check`). For screen changes also run the browser test:
`pytest -m e2e` after `npm run build`. On Windows set `E2E_BROWSER_CHANNEL=msedge` to use Edge.

## Rules

- Branch from `main`; keep a pull request to one change.
- Add or update tests with every behaviour change.
- A model change needs an Alembic migration.
- After editing `backend/requirements*.txt`, refresh the lockfiles from `backend`:
  `uv pip compile --universal --generate-hashes --python-version 3.13 requirements.txt -o requirements.lock`
  and the same for `requirements-dev.txt`.
- Never commit `.env`, databases or real user data.
- Before adding a store, read its terms and `robots.txt`.
