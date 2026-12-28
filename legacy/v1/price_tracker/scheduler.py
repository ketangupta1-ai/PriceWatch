"""Run price checks at a fixed interval with APScheduler."""

from __future__ import annotations

from datetime import datetime

from apscheduler.schedulers.base import BaseScheduler

from .tracker import Tracker


def schedule_checks(scheduler: BaseScheduler, tracker: Tracker, minutes: int) -> BaseScheduler:
    scheduler.add_job(
        tracker.check_all,
        "interval",
        minutes=minutes,
        next_run_time=datetime.now().astimezone(),  # first check immediately
        max_instances=1,
        coalesce=True,
        misfire_grace_time=None,  # after sleep or hibernation, still run once
    )
    return scheduler
