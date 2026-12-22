"""Background email polling scheduler (Phase 8).

Uses APScheduler to periodically poll connected Gmail accounts for new
placement-related emails and run them through the extraction pipeline.

The scheduler runs as a background thread within the FastAPI process.
Each user's Gmail account is polled independently at the configured interval.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.job import Job
from sqlalchemy.orm import Session

from app.core.database import get_session_factory
from app.core.logging import logger
from app.models.user import User
from app.services.gmail_service.processor import process_new_messages


class SchedulerService:
    """Manages background email polling for all users."""

    def __init__(self) -> None:
        self._scheduler: BackgroundScheduler | None = None
        self._lock = threading.Lock()
        self._jobs: dict[int, Job] = {}  # user_id -> Job

    def start(self) -> None:
        """Start the background scheduler."""
        if self._scheduler is not None and self._scheduler.running:
            return
        self._scheduler = BackgroundScheduler()
        self._scheduler.start()
        logger.info("Email polling scheduler started")

    def stop(self) -> None:
        """Stop the background scheduler."""
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=False)
            self._scheduler = None
            self._jobs.clear()
            logger.info("Email polling scheduler stopped")

    def is_running(self) -> bool:
        return self._scheduler is not None and self._scheduler.running

    def _job_func(self, user_id: int) -> None:
        """Job function that processes new Gmail messages for a user."""
        from app.core.database import get_session_factory

        db = get_session_factory()()
        try:
            logger.info("Scheduled Gmail polling started for user %s", user_id)
            summary = process_new_messages(user_id=user_id, max_results=50)
            logger.info(
                "Scheduled Gmail polling completed for user %s: fetched=%d stored=%d results=%d errors=%d",
                user_id,
                summary.fetched,
                summary.stored,
                summary.created_review_results,
                summary.errors,
            )
        except Exception:
            logger.exception("Scheduled Gmail polling failed for user %s", user_id)
        finally:
            db.close()

    def _reminder_job(self) -> None:
        """Daily deadline scan: persist offer and drive registration reminders."""
        from app.core.database import get_session_factory
        from app.services.reminder_service import generate_reminders

        db = get_session_factory()()
        try:
            summary = generate_reminders(db)
            db.commit()
            logger.info(
                "Scheduled reminder scan completed: created=%d (offers=%d, drives=%d)",
                summary["created"],
                summary["offer_reminders"],
                summary["drive_reminders"],
            )
        except Exception:
            db.rollback()
            logger.exception("Scheduled reminder scan failed")
        finally:
            db.close()

    def schedule_reminders(self, hour: int = 8, minute: int = 0) -> None:
        """Schedule the reminder scan daily and run it once at startup.

        The first run is immediate so a deployment that was down over a
        deadline boundary catches up on boot; dedupe keys make the immediate
        run and the cron run idempotent.
        """
        if self._scheduler is None:
            self.start()
        if self._scheduler is None:
            # ``start`` may be patched out in tests; nothing to attach to.
            return

        with self._lock:
            self._scheduler.add_job(
                self._reminder_job,
                trigger=CronTrigger(hour=hour, minute=minute),
                id="deadline_reminders",
                name="Daily deadline reminders",
                replace_existing=True,
                next_run_time=datetime.now(timezone.utc),
            )
            logger.info(
                "Scheduled daily deadline reminders at %02d:%02d", hour, minute
            )

    def schedule_user(self, user_id: int, interval_minutes: int = 15) -> None:
        """Schedule polling for a specific user.

        If the user already has a job, it is rescheduled.
        """
        if self._scheduler is None:
            self.start()

        with self._lock:
            # Remove existing job if present
            if user_id in self._jobs:
                try:
                    self._scheduler.remove_job(self._jobs[user_id].id)
                except Exception:
                    pass
                del self._jobs[user_id]

            job = self._scheduler.add_job(
                self._job_func,
                trigger=IntervalTrigger(minutes=interval_minutes),
                args=[user_id],
                id=f"gmail_poll_user_{user_id}",
                name=f"Gmail polling for user {user_id}",
                replace_existing=True,
                next_run_time=datetime.now(timezone.utc),
            )
            self._jobs[user_id] = job
            logger.info(
                "Scheduled Gmail polling for user %s every %d minutes",
                user_id,
                interval_minutes,
            )

    def unschedule_user(self, user_id: int) -> None:
        """Remove polling schedule for a specific user."""
        with self._lock:
            if user_id in self._jobs:
                try:
                    self._scheduler.remove_job(self._jobs[user_id].id)
                except Exception:
                    pass
                del self._jobs[user_id]
                logger.info("Unscheduled Gmail polling for user %s", user_id)

    def get_jobs(self) -> list[dict[str, Any]]:
        """Return information about all scheduled jobs."""
        if self._scheduler is None:
            return []
        jobs: list[dict[str, Any]] = []
        for job in self._scheduler.get_jobs():
            jobs.append(
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run": job.next_run_time.isoformat()
                    if job.next_run_time
                    else None,
                    "user_id": int(job.id.split("_")[-1])
                    if job.id.startswith("gmail_poll_user_")
                    else None,
                }
            )
        return jobs


# Global scheduler instance
scheduler = SchedulerService()


def start_scheduler() -> None:
    """Start the global scheduler and schedule users that opted into polling.

    Only users with ``polling_enabled`` and an active Gmail credential are
    scheduled. Scheduling every active user produced a job per officer that
    failed every interval with "no Gmail credentials" in the logs.
    """
    scheduler.start()
    from app.core.config import settings
    from app.core.database import get_session_factory
    from app.models.gmail_credentials import GmailCredential

    if settings.reminders_enabled:
        scheduler.schedule_reminders(
            hour=settings.reminder_hour,
            minute=settings.reminder_minute,
        )

    db = get_session_factory()()
    try:
        users = (
            db.query(User)
            .join(GmailCredential, GmailCredential.user_id == User.id)
            .filter(
                User.is_active.is_(True),
                User.polling_enabled.is_(True),
                GmailCredential.is_active.is_(True),
            )
            .all()
        )
        for user in users:
            interval = user.poll_interval_minutes or 15
            scheduler.schedule_user(user.id, interval_minutes=interval)
        logger.info("Scheduler started for %d user(s) with polling enabled", len(users))
    finally:
        db.close()


def stop_scheduler() -> None:
    """Stop the global scheduler."""
    scheduler.stop()


def get_scheduler() -> SchedulerService:
    """Get the global scheduler instance."""
    return scheduler
