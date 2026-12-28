# PriceWatch

A multi-user price tracker. It scrapes product pages, keeps price history, charts it, and emails you when a price drops.

**Stack:** FastAPI, SQLAlchemy, Alembic, SQLite or PostgreSQL, APScheduler, BeautifulSoup, React, TypeScript, Tailwind CSS, Recharts.

## Run locally (Windows)

```powershell
python -m venv .venv                                   # first time only
.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
.\start.bat
```

Open http://127.0.0.1:8000, create an account, and click the link in the confirmation email.
Alerts are only sent to confirmed addresses. Email settings are in `.env` (see `.env.example`).

`start.bat` builds the front end only when `frontend\dist` is missing. After changing front-end code, run `npm run build` in `frontend`.

### Sample data

Practice-site prices never change, so you can add made-up products (labelled "sample") to see full charts:

```powershell
cd backend
..\.venv\Scripts\python.exe -m app.cli seed-sample you@example.com
```

## How alerts behave

- No alert while the page's structured data says the item is out of stock.
- A fall of more than 40% is read again about five minutes later before you are told.
- A failing page is retried less and less often (up to once a day). After 5 failures in a row you get one email.

## Backups

The SQLite database is copied to `data/backups/` at start-up and daily, keeping 7. To do it by hand, run
`..\.venv\Scripts\python.exe -m app.cli backup` in `backend`. The copies are on the same disk, so copy
them elsewhere if the history matters. PostgreSQL is not covered: use `pg_dump`.

## Develop

Two terminals, from the project folder:

```powershell
.venv\Scripts\python.exe -m uvicorn app.main:create_app --factory --app-dir backend --reload
cd frontend; npm run dev            # http://localhost:5173, proxies /api
```

Email links point to `APP_URL`. API docs are at http://127.0.0.1:8000/api/docs.

```powershell
cd backend;  ..\.venv\Scripts\python.exe -m pytest     # no network, no email
cd frontend; npm run build                             # type check and build
```

Database changes: edit `backend/app/db.py`, then in `backend` run `..\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "..."`, and review the file. Migrations run at startup.

## Deploy with Docker

Set `APP_URL`, the SMTP values and `POSTGRES_PASSWORD` (letters and digits) in `.env`, then:

```bash
docker compose up -d --build
```

The app listens on `127.0.0.1:8000`. Before exposing it:

- Put an HTTPS reverse proxy (Caddy, nginx) in front and set `APP_URL=https://your.domain`. That marks the cookie secure and allows that host name.
- Set `FORWARDED_ALLOW_IPS` to the proxy's address, so rate limits see real client IPs.
- Run one app process. To run checks separately, set `RUN_SCHEDULER=false` and start `python -m app.cli worker`.
- Back up the database (see Backups).

## Layout

```
backend/app/      main.py (app, security), auth.py, products.py (API), service.py (tracking, alerts),
                  scraper.py, net.py (network guard), db.py, mail.py, config.py, cli.py
backend/migrations/  Alembic
backend/tests/
frontend/src/     pages/, components/, api.ts
legacy/v1/        the first single-user Flask version, kept for reference
```

## Security

- Passwords are hashed with Argon2. Sessions are random tokens, stored hashed, in an HttpOnly cookie.
- Changing requests need a custom header, so other sites cannot forge them.
- Sign-in, sign-up, reset and check actions are rate limited.
- The scraper refuses private and internal network addresses. Never set `ALLOW_PRIVATE_URLS=true` on a shared server.
- Each user can see only their own products.

## Stores checked

On 27 December 2026 these allowed product pages in `robots.txt`, showed no ban on automated access in their terms, and gave a readable price. Terms change, so recheck them. All of them restrict copying their content, so keep this for personal use.

| Store | Price shown |
|---|---|
| mdcomputers.in | offer price |
| vedantcomputers.com | sale price |
| theitdepot.com | sale price |
| evelta.com | including GST |
| electronicscomp.com | excluding GST |

Left out: stores whose terms forbid scraping (ThingBits, PrimeABGB, Meckeys, QuartzComponents, boAt) or that refused the requests (Robu, Robocraze, Noise, Headphone Zone, SapnaOnline).

## Scraping rules

`robots.txt` is checked for every page and redirect, requests to a site are spaced out, and the bot identifies itself as `PriceTrackerBot/1.0`. Also read each site's terms of use. Many large shops, including Amazon and Flipkart, forbid scraping. Prices drawn by JavaScript are not supported.

## Limits

- Rate limits are held in memory and reset on restart.
- Due products are checked one at a time, which suits hundreds of products, not many thousands.
