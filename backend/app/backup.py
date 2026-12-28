"""Copies of the SQLite database, kept beside it in backups/."""

import logging
import sqlite3
from contextlib import closing
from pathlib import Path

from sqlalchemy.engine import make_url

from .db import utcnow

log = logging.getLogger("app.backup")
KEEP = 7


def backup(database_url: str) -> Path | None:
    """Write a consistent copy. Returns None for databases other than a SQLite file."""
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite" or not url.database or not Path(url.database).is_file():
        return None
    source = Path(url.database)
    folder = source.parent / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"{source.stem}-{utcnow():%Y%m%d}.db"
    partial = target.with_suffix(".tmp")
    with closing(sqlite3.connect(source)) as live, closing(sqlite3.connect(partial)) as copy:
        live.backup(copy)
    partial.replace(target)
    # Only the dated files are rotated; anything else in the folder is left alone.
    for old in sorted(folder.glob(f"{source.stem}-{'[0-9]' * 8}.db"))[:-KEEP]:
        old.unlink()
    log.info("Database copied to %s", target)
    return target
