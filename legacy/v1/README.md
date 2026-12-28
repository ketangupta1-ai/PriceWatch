# Price Tracker

Tracks product prices, keeps the history in SQLite, draws price charts, and emails you when a price drops.

**Stack:** Python, requests + BeautifulSoup, SQLite, APScheduler, Flask, SMTP.

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On Linux or macOS, activate with `source .venv/bin/activate`.

## Try it

```powershell
python -m price_tracker demo     # offline: a fake shop drops its price and an alert fires
python -m price_tracker add https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html --target 40
python -m price_tracker serve --schedule    # dashboard at http://127.0.0.1:5000
```

`books.toscrape.com` is a site built for scraping practice. Its prices never change, so use `demo` to see a drop.

## Email alerts

1. Copy `.env.example` to `.env`.
2. Fill in `SMTP_USER`, `SMTP_PASSWORD` and `ALERT_TO`. For Gmail, use an
   [app password](https://myaccount.google.com/apppasswords), not your normal password.
3. Run `python -m price_tracker test-email`.

Without these settings, alerts are printed to the log instead.

When an alert is sent:

| Product has | Alert when |
|---|---|
| No target price | the price falls below the previous one |
| A target price | the price reaches the target or lower, then again only if it falls further. It re-arms after the price goes back above the target |

If the email fails to send, it is retried at the next check, provided the price still qualifies.

## Commands

All start with `python -m price_tracker`.

| Command | What it does |
|---|---|
| `add URL [--target 499] [--selector ".price"] [--name "..."]` | Start tracking a page |
| `list` | Show tracked products |
| `check [--id N]` | Check prices once |
| `history N [--chart chart.svg]` | Show history, optionally save a chart |
| `target N 450` / `target N none` | Set or clear a target |
| `remove N` | Stop tracking |
| `run [--interval 30]` | Check on a schedule until Ctrl+C |
| `serve [--port 5000] [--schedule]` | Web dashboard |
| `test-email` | Verify email settings |
| `demo [--send]` | Walkthrough; `--send` emails the demo alert |

## Scheduling

- **While a terminal is open:** `run`, or `serve --schedule`. The interval is `CHECK_INTERVAL_MINUTES`.
- **Unattended on Windows:** register `run_check.bat` with Task Scheduler. This runs it hourly while you are logged in:

```powershell
schtasks /Create /SC HOURLY /TN "PriceTracker" /TR "`"$PWD\run_check.bat`""
```

Output goes to `data\check.log`. Remove the task with `schtasks /Delete /TN "PriceTracker"`.

- **Linux cron:** `0 * * * * cd /path/to/project && .venv/bin/python -m price_tracker check`

Use one method at a time. Two schedulers running together can send the same alert twice.

## Tracking other sites

First check that the site allows it: read its terms of use. Many large shops, including Amazon and Flipkart, forbid scraping.

The tracker reads the price from, in order:

1. your `--selector` (in the browser: right-click the price, Inspect, copy a CSS selector),
2. a built-in preset (`SITE_PRESETS` in `price_tracker/scraper.py`),
3. the page's structured data (JSON-LD, price meta tags, `itemprop="price"`).

Pick a selector that matches only the current price. The first number in the matched text is used.
Pages that draw the price with JavaScript will not work.

## Scraping rules it follows

- Reads `robots.txt` before each page and each redirect, and refuses disallowed pages.
- Does not scrape if `robots.txt` cannot be read (401, 403, 429, server errors).
- Waits at least `REQUEST_DELAY_SECONDS` between requests to a site, or longer if the site asks.
- Identifies itself as `PriceTrackerBot/1.0`.

## Layout

```
price_tracker/
  scraper.py    robots.txt, rate limit, page parsing
  money.py      price parsing and formatting
  tracker.py    add, check, decide when to alert
  db.py         SQLite: products, price_history, alerts
  alerts.py     email
  scheduler.py  interval job
  chart.py      SVG price chart
  cli.py        commands
  web.py        dashboard (templates/)
  demo.py       offline walkthrough
tests/          pytest suite
```

## Tests

```powershell
pip install -r requirements-dev.txt
pytest
```

The tests use no network and send no email.

## Limits

The dashboard has no login and listens on `127.0.0.1` only. Do not expose it to a network as it is.
