# Security policy

## Supported versions

Only the latest commit on `main` receives fixes.

## Reporting a vulnerability

Please do not open a public issue. Use **Security → Report a vulnerability** on the GitHub repository
(private vulnerability reporting). Include the steps to reproduce and what an attacker could do.
This is a personal project, so replies are best effort.

## What protects the app

| Area | Control |
|---|---|
| Passwords | Argon2 hashes; a dummy hash is checked for unknown accounts to even out timing |
| Sessions and email links | Random tokens, stored only as SHA-256 hashes, with expiry |
| Cookies | `HttpOnly`, `SameSite=Lax`, `Secure` when `APP_URL` uses HTTPS |
| Forged requests | Changing requests need a custom header; no CORS is granted |
| Browser | Content-Security-Policy, `nosniff`, `no-referrer`, trusted-host check |
| Scraper | Private and internal addresses are refused at connection time; size, time and redirect limits |
| Access | Every product query is limited to the signed-in user |
| Secrets | Read from `.env` or the environment; `.env` is ignored by git and Docker |
| Containers | The app runs as an unprivileged user and listens on localhost in Compose |
| Pipelines | Read-only token by default, actions pinned by commit, secret scan, CodeQL, dependency audit |

## Known limits

- Rate limits are held in memory, per process.
- Registration tells the caller whether an email is already in use.
