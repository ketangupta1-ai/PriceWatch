# Architecture

The [README](../README.md#how-it-works) has the system and price-check flowcharts.

## Layers

| Layer | Modules | Responsibility | May use |
|---|---|---|---|
| HTTP | `main.py`, `auth.py`, `products.py`, `schemas.py`, `deps.py` | Routes, validation, sessions | service, db |
| Domain | `service.py`, `money.py` | Tracking and alert rules | scraper, mail, db |
| Adapters | `scraper.py`, `net.py`, `mail.py`, `backup.py`, `quality.py` | Network, mail, files, checks | config |
| Data | `db.py`, `migrations/` | Tables and schema history | |

The front end has `pages/` (one per route), `components/`, and `api.ts`, its only way to the server.

## Data model

| Table | Holds | Notes |
|---|---|---|
| `users` | account | unique email |
| `sessions`, `email_tokens` | hashed tokens with expiry | removed every 6 hours once expired |
| `products` | tracked page, current price, alert state | unique per user and URL; `version` guards concurrent checks |
| `price_points` | price history | on change, and once a day while unchanged |
| `alerts` | alerts raised and their delivery status | |

Money is stored as integer hundredths, never as floating point. Times are UTC.

## Decisions

- **SQLite by default, PostgreSQL optional.** One file is enough for personal use; CI tests both.
- **One process.** The scheduler and rate limiter are in memory. `app.cli worker` can run checks apart.
- **No open transaction during downloads.** A slow store cannot lock the database.
- **Optimistic locking.** `version` stops a manual check and a scheduled one overwriting each other.
- **Doubt before alerting.** Out-of-stock prices are held, and large drops are read twice.

## Scaling

Due products are checked one after another, 100 per pass. Beyond a few thousand products, move checks to
several workers that claim rows, and move rate limits to a shared store.
