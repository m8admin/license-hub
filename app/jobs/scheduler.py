import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from app.config import TIMEZONE

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler(timezone=TIMEZONE)


def setup_scheduler():
    from app.jobs.backup import job_backup

    scheduler.add_job(job_backup, CronTrigger(hour=3, minute=0), id="backup", replace_existing=True)
    scheduler.start()
    logger.info("Scheduler started with 1 job")
