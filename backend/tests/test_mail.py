import smtplib

import pytest

from app import mail
from app.config import Settings


class FakeSMTP:
    sent: list = []
    fail = False

    def __init__(self, host, port, **kwargs):
        self.port = port

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self, context):
        pass

    def login(self, user, password):
        if self.fail:
            raise smtplib.SMTPAuthenticationError(535, b"no")

    def send_message(self, message):
        self.sent.append(message)


@pytest.fixture(autouse=True)
def smtp(monkeypatch):
    FakeSMTP.sent, FakeSMTP.fail = [], False
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSMTP)


def settings(**extra):
    return Settings(
        _env_file=None, smtp_host="smtp.test", smtp_user="a@example.com", smtp_password="x", **extra
    )


@pytest.mark.parametrize("port", [587, 465])
def test_message_is_sent_with_a_one_line_subject(port):
    assert mail.send(settings(smtp_port=port), "b@example.com", "Price\ndrop", "body") == "sent"
    assert FakeSMTP.sent[0]["Subject"] == "Price drop"


def test_failure_is_reported():
    FakeSMTP.fail = True
    assert mail.send(settings(), "b@example.com", "s", "b") == "failed"


def test_without_settings_the_message_is_only_logged():
    assert mail.send(Settings(_env_file=None, smtp_host=""), "b@example.com", "s", "b") == "logged"
