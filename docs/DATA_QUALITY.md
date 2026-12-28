# Data-quality checks

Each file in [`backend/sql/checks`](../backend/sql/checks) is a query returning the rows that break one rule.

| Check | Rule |
|---|---|
| `orphan_price_points`, `orphan_alerts` | Referential integrity |
| `non_positive_prices` | Range: prices are above zero |
| `products_without_history` | Completeness |
| `latest_price_reconciliation` | The current price equals the newest history point (in stock) |
| `duplicate_tracking` | Uniqueness per user and URL |

Run them from `backend`:

```powershell
..\.venv\Scripts\python.exe -m app.cli check-data   # exit code 1 if any row is returned
```

CI lints the SQL with `sqlfluff`, tests that the checks catch bad data, runs migrations up and down, checks
that models and migrations agree, and repeats the tests on PostgreSQL.

To add a check, put a `.sql` file in the folder with a comment saying the rule, and add a test.
