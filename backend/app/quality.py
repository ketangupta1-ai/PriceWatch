"""Data-quality checks. Each file in sql/checks returns the rows that break one rule."""

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .config import BACKEND_DIR

CHECKS_DIR = BACKEND_DIR / "sql" / "checks"


def run_checks(engine: Engine) -> dict[str, int]:
    """Return {check name: number of offending rows}. All zero means the data is consistent."""
    results = {}
    with engine.connect() as connection:
        for path in sorted(CHECKS_DIR.glob("*.sql")):
            results[path.stem] = len(connection.execute(text(path.read_text(encoding="utf-8"))).all())
    return results
