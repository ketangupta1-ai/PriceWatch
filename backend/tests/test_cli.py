import sys

from app import cli, mail
from app.config import Settings


def run(monkeypatch, database_url, *args) -> int:
    settings = Settings(_env_file=None, database_url=database_url)
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(sys, "argv", ["app.cli", *args])
    try:
        cli.main()
    except SystemExit as error:
        return 0 if error.code is None else error.code
    return 0


def test_seed_check_and_backup(client, database_url, monkeypatch, capsys):
    assert run(monkeypatch, database_url, "seed-sample", "me@example.com") == 0
    assert run(monkeypatch, database_url, "check-data") == 0
    assert run(monkeypatch, database_url, "backup") == 0
    assert "FAIL" not in capsys.readouterr().out
    assert len(client.get("/api/products").json()) == 4


def test_seed_needs_an_account(app, database_url, monkeypatch):
    assert run(monkeypatch, database_url, "seed-sample", "nobody@example.com") != 0


def test_test_email_exit_code(database_url, monkeypatch):
    monkeypatch.setattr(mail, "send", lambda *args: "failed")
    assert run(monkeypatch, database_url, "test-email", "a@example.com") == 1
