# PriceWatch

[![CI](https://github.com/ketangupta1-ai/PriceWatch/actions/workflows/ci.yml/badge.svg)](https://github.com/ketangupta1-ai/PriceWatch/actions/workflows/ci.yml)
[![Security](https://github.com/ketangupta1-ai/PriceWatch/actions/workflows/security.yml/badge.svg)](https://github.com/ketangupta1-ai/PriceWatch/actions/workflows/security.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A multi-user price tracker. Paste a product link, choose the price you want to pay, and get an email when it drops.

![Overview screen](docs/screenshots/overview.png)

*Screenshots use made-up sample data.*

## Contents

[Features](#features) · [How it works](#how-it-works) · [Quick start](#quick-start) · [Using the app](#using-the-app) ·
[Settings](#settings) · [Commands](#commands) · [API](#api) · [Develop](#develop) · [Deploy](#deploy-with-docker) ·
[Security](#security) · [Stores](#stores-and-scraping-rules) · [Troubleshooting](#troubleshooting) · [Limits](#limits)

## Features

- Tracks prices on a schedule (hourly by default) and keeps the history
- Email alerts when the price reaches your target, or on any drop
- No alert for out-of-stock items; a drop over 40% is read twice before you are told
- Failing pages are retried less often, and you get one email about them
- Overview with "Ready to buy" and biggest drops, product cards, price chart and store description
- Accounts with email confirmation and password reset
- SQLite out of the box, PostgreSQL through Docker Compose, daily SQLite backups

| Products | Product page |
|---|---|
| ![Products as cards](docs/screenshots/products.png) | ![Product page with chart](docs/screenshots/product.png) |

**Stack:** FastAPI, SQLAlchemy, Alembic, APScheduler, BeautifulSoup, React, TypeScript, Tailwind CSS, Recharts.

## How it works

### Architecture

```mermaid
flowchart LR
    U([You in a browser]) -->|HTTPS| FE[React app]
    FE -->|/api| API[FastAPI: accounts and products]
    API --> SVC[Tracker service]
    SCH[Scheduler: every minute] --> SVC
    SVC --> SCR[Scraper: robots.txt, rate limit, network guard]
    SCR -->|reads product pages| SHOP[(Online stores)]
    API --> DB[(SQLite or PostgreSQL)]
    SVC --> DB
    SVC --> MAIL[Mail sender]
    MAIL -->|SMTP| INBOX([Your inbox])
    SCH -->|daily| BK[(Backups, SQLite only)]
```

### What happens on each price check

```mermaid
flowchart TD
    A([Product is due, or you press Check now]) --> B{Allowed by robots.txt<br/>and a public address?}
    B -- No --> F
    B -- Yes --> C[Download the page]
    C --> D{Price found?<br/>selector, site preset or page data}
    D -- No --> F[Record the failure and wait longer<br/>each time, up to 24 hours]
    F --> G{5 failures in a row?}
    G -- Yes --> H[Email you once]
    D -- Yes --> I{In stock?}
    I -- No --> J[Mark out of stock. No alert]
    I -- Yes --> K{Fell more than 40%<br/>and not seen twice yet?}
    K -- Yes --> L[Hold it and read again in 5 minutes]
    K -- No --> M[Save the price and history]
    M --> N{Reached your price,<br/>or dropped when none is set?}
    N -- No --> O([Wait for the next check])
    N -- Yes --> P{Email confirmed?}
    P -- No --> O
    P -- Yes --> Q[Send the alert<br/>retried next check if it fails]
```

"Reached your price" means at or below it, and you are told again only if it falls further.
A history point is saved when the price changes, and once a day while it holds.

## Quick start

You need Windows, [Python](https://www.python.org/downloads/) 3.13 or newer and [Node.js](https://nodejs.org/) 24.

```powershell
git clone https://github.com/ketangupta1-ai/PriceWatch.git
cd PriceWatch
copy .env.example .env                                  # then fill in the email settings
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
.\start.bat
```

Open http://127.0.0.1:8000, create an account and click the link in the confirmation email.
Alerts go only to confirmed addresses. Without email settings, links and alerts are written to the server log.

`start.bat` builds the front end only when `frontend\dist` is missing. After pulling or changing front-end
code, run `npm run build` in `frontend`. After changing back-end code, restart the app.

On Linux or macOS, use `.venv/bin/python` and run the same steps by hand:

```bash
(cd frontend && npm ci && npm run build)
.venv/bin/python -m uvicorn app.main:create_app --factory --app-dir backend
```

## Using the app

1. **Add product:** paste the address of one product's page. Set the price you want, or leave it empty.
2. **Overview:** see what has reached your price and what has fallen most.
3. **Products:** filter by *At your price*, *Price dropped*, *Out of stock* or *Needs attention*.
4. **Open a product:** description, chart (7, 30, 90 days or all), alerts, and your target price.
5. **Price not found?** Under *More options*, paste a CSS selector: right-click the price, choose
   *Inspect*, then *Copy → Copy selector*.

To see full charts without waiting, add sample products to your account:

```powershell
cd backend
..\.venv\Scripts\python.exe -m app.cli seed-sample you@example.com
```

## Settings

Set these in `.env`. Never commit that file.

| Name | Default | Purpose |
|---|---|---|
| `APP_URL` | `http://127.0.0.1:8000` | Public address, used in email links. Use `https://` in production |
| `SMTP_HOST`, `SMTP_PORT` | empty, `587` | Mail server (`smtp.gmail.com` for Gmail) |
| `SMTP_USER`, `SMTP_PASSWORD` | empty | Sign-in. For Gmail, an [App password](https://myaccount.google.com/apppasswords) |
| `ALERT_FROM` | `SMTP_USER` | Sender address |
| `CHECK_INTERVAL_MINUTES` | `60` | Time between checks of a product |
| `REQUEST_DELAY_SECONDS` | `2` | Minimum gap between requests to one store |
| `MAX_PRODUCTS_PER_USER` | `50` | Per-account limit |
| `ALLOW_REGISTRATION` | `true` | Set `false` to stop new sign-ups |
| `RUN_SCHEDULER` | `true` | Set `false` if checks run in a separate worker |
| `DATABASE_URL` | SQLite in `data/app.db` | For example `postgresql+psycopg://user:password@host:5432/tracker` |
| `POSTGRES_PASSWORD` | none | Needed only for Docker Compose |
| `ALLOW_PRIVATE_URLS` | `false` | Never enable on a shared server |

## Commands

Run from the `backend` folder with `..\.venv\Scripts\python.exe -m app.cli <command>`.

| Command | What it does |
|---|---|
| `test-email you@example.com` | Sends a test message |
| `seed-sample you@example.com` | Adds made-up products to an account |
| `backup` | Copies the SQLite database to `data/backups/` |
| `worker` | Runs scheduled checks in their own process |

The database is also backed up at start-up and daily, keeping 7 copies. They are on the same disk, so copy
them elsewhere if the history matters. For PostgreSQL, use `pg_dump`.

## API

Interactive docs: http://127.0.0.1:8000/api/docs. Requests that change data need the header
`X-Requested-With: price-tracker`.

| Method and path | Purpose |
|---|---|
| `POST /api/auth/register`, `login`, `logout` | Account and session |
| `GET /api/auth/me` | Who is signed in |
| `POST /api/auth/verify`, `resend`, `forgot`, `reset` | Email confirmation and password reset |
| `GET /api/overview` | Totals and recent alerts |
| `GET`, `POST /api/products` | List or add products |
| `GET`, `PATCH`, `DELETE /api/products/{id}` | Details, change name, target or selector, remove |
| `POST /api/products/{id}/check` | Check the price now |
| `GET /api/health` | Health check |

## Develop

Two terminals, from the project folder:

```powershell
.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir backend --reload
cd frontend; npm run dev            # http://localhost:5173, proxies /api
```

All checks (lint, SQL lint, tests with coverage, build):

```powershell
.venv\Scripts\python.exe -m pip install --require-hashes -r backend\requirements-dev.lock
.\scripts\check.ps1          # Linux or macOS: make setup && make check
```

| Level | Tool | Where |
|---|---|---|
| Unit and integration | pytest | `backend/tests` (SQLite; PostgreSQL with `TEST_DATABASE_URL`) |
| Data quality and migrations | SQL checks, Alembic, sqlfluff | [docs/DATA_QUALITY.md](docs/DATA_QUALITY.md) |
| Front end | Vitest, Testing Library | `frontend/src/**/*.test.*` |
| End to end | Playwright | `backend/tests/e2e`, run with `pytest -m e2e` after a build |
| Lint and format | Ruff, Biome | `pyproject.toml`, `frontend/biome.json` |

Database changes: edit `backend/app/db.py`, then in `backend` run
`..\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "..."` and review the file.
Migrations run at start-up.

```
backend/app/         main.py (app, security), auth.py, products.py (API), service.py (tracking, alerts),
                     scraper.py, net.py (network guard), backup.py, db.py, mail.py, config.py, cli.py
backend/migrations/  Alembic
backend/tests/       pytest, including e2e/
backend/sql/checks/  data-quality queries
frontend/src/        pages/, components/, api.ts
docs/                architecture, data quality, API examples, screenshots
scripts/             check.ps1
```

GitHub Actions runs these checks plus a browser test and Docker build (`ci.yml`), scans for secrets and
vulnerable dependencies (`security.yml`), and publishes a release for `v*` tags (`release.yml`).

## Deploy with Docker

Set `APP_URL`, the SMTP values and `POSTGRES_PASSWORD` (letters and digits) in `.env`, then:

```bash
docker compose up -d --build
```

The app listens on `127.0.0.1:8000`. Before exposing it:

- Put an HTTPS reverse proxy (Caddy, nginx) in front and set `APP_URL=https://your.domain`. That marks the
  cookie secure and allows that host name.
- Set `FORWARDED_ALLOW_IPS` to the proxy's address, so rate limits see real client IPs.
- Run one app process. To run checks separately, set `RUN_SCHEDULER=false` and start `python -m app.cli worker`.
- Back up the database (see [Commands](#commands)).

## Security

- Passwords are hashed with Argon2. Sessions are random tokens, stored hashed, in an HttpOnly cookie.
- Changing requests need a custom header, so other sites cannot forge them.
- Sign-in, sign-up, reset and check actions are rate limited.
- The scraper refuses private and internal network addresses.
- Each user can see only their own products.

## Stores and scraping rules

On 27 December 2026 these allowed product pages in `robots.txt`, showed no ban on automated access in their
terms, and gave a readable price. Terms change, so recheck them. All of them restrict copying their content,
so keep this for personal use.

| Store | Price shown |
|---|---|
| mdcomputers.in | offer price |
| vedantcomputers.com | sale price |
| theitdepot.com | sale price |
| evelta.com | including GST |
| electronicscomp.com | excluding GST |

Left out: stores whose terms forbid scraping (ThingBits, PrimeABGB, Meckeys, QuartzComponents, boAt) or that
refused the requests (Robu, Robocraze, Noise, Headphone Zone, SapnaOnline).

`robots.txt` is checked for every page and redirect, requests to a site are spaced out, and the bot
identifies itself as `PriceTrackerBot/1.0`. Read each site's terms before tracking it. Many large shops,
including Amazon and Flipkart, forbid scraping.

## Troubleshooting

| Problem | What to do |
|---|---|
| No email arrives | Run `test-email`, check spam, and confirm your address in the app |
| "Price was not found" | Add a CSS selector. Prices drawn by JavaScript are not supported |
| Changes do not show | Run `npm run build` in `frontend`, restart the app, press Ctrl+F5 |
| "Front end not built" | Run `npm ci` and `npm run build` in `frontend` |
| No description | Press *Check now*. Some stores do not provide one |

## Limits

- Rate limits are held in memory and reset on restart.
- Due products are checked one at a time, which suits hundreds of products, not many thousands.
- Out-of-stock detection works only when a store puts availability in its page data.
- A store's description is its own text; do not republish it.

## Project documents

[Architecture](docs/ARCHITECTURE.md) · [Data quality](docs/DATA_QUALITY.md) · [API examples](docs/API_EXAMPLES.md) ·
[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md) ·
[Changelog](CHANGELOG.md) · [MIT License](LICENSE)
