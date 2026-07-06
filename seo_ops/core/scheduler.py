"""
Cron-style scheduler. Wraps APScheduler so each JobConfig runs on its
own schedule indefinitely (long-running process), OR can be invoked
once for a single job via the CLI's `run` command (no scheduler needed
for that path -- useful when n8n itself is the scheduler, and this
tool is only called as a webhook target).
"""

import logging
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from seo_ops.core.config import AppConfig, JobConfig
from seo_ops.core.task_base import get_task
from seo_ops.core.claude_client import summarize_task_result
from seo_ops.core.notifier import dispatch

logger = logging.getLogger("seo_ops.scheduler")


def execute_job(job: JobConfig, config: AppConfig) -> dict:
    logger.info("Running job '%s' (task=%s)", job.name, job.task)
    task = get_task(job.task)
    result = task.run(job.params)
    result_dict = result.to_dict()

    summary = result.summary
    if job.summarize_with_claude:
        summary = summarize_task_result(
            result_dict, api_key=config.claude_api_key, model=config.claude_model
        )

    outcomes = dispatch(job.notify, job.name, result_dict, summary, config)
    logger.info("Job '%s' complete. Notify outcomes: %s", job.name, outcomes)
    return {"result": result_dict, "summary": summary, "notify_outcomes": outcomes}


def run_once(job_name: str, config: AppConfig) -> dict:
    job = next((j for j in config.jobs if j.name == job_name), None)
    if job is None:
        raise ValueError(f"No job named '{job_name}' in config.")
    return execute_job(job, config)


def run_all_once(config: AppConfig) -> list:
    return [execute_job(job, config) for job in config.jobs if job.enabled]


def start_scheduler(config: AppConfig):
    scheduler = BlockingScheduler(timezone=config.timezone)
    for job in config.jobs:
        if not job.enabled:
            continue
        scheduler.add_job(
            execute_job,
            CronTrigger.from_crontab(job.schedule, timezone=config.timezone),
            args=[job, config],
            id=job.name,
            name=job.name,
            misfire_grace_time=3600,
        )
        logger.info("Scheduled job '%s' -> %s", job.name, job.schedule)

    logger.info("Scheduler starting with %d job(s). Ctrl+C to stop.", len(scheduler.get_jobs()))
    scheduler.start()
