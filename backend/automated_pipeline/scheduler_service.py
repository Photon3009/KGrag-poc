"""
Scheduler Service for Automated Pipeline
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
import pytz

from .auto_pipeline_orchestrator import AutoPipelineOrchestrator
from .slack_publisher import SlackPublisher

logger = logging.getLogger(__name__)


class PipelineScheduler:
    def __init__(self, orchestrator=None):
        self.scheduler = AsyncIOScheduler()
        # Use the provided orchestrator or create a new one
        self.orchestrator = orchestrator or AutoPipelineOrchestrator()
        self.slack_publisher = SlackPublisher()
        self.scheduled_jobs: Dict[str, Dict[str, Any]] = {}
        self._is_running = False

    def start_scheduler(self):
        """Start the scheduler service"""
        if not self._is_running:
            self.scheduler.start()
            self._is_running = True
            logger.info("Pipeline scheduler started")

    def stop_scheduler(self):
        """Stop the scheduler service"""
        if self._is_running:
            self.scheduler.shutdown()
            self._is_running = False
            logger.info("Pipeline scheduler stopped")

    async def _run_scheduled_pipeline(self, job_id: str, auto_publish: bool = True):
        """Internal method to run the pipeline and optionally publish to Slack"""
        try:
            logger.info(f"Running scheduled pipeline job: {job_id}")

            # Update job status to running
            if job_id in self.scheduled_jobs:
                self.scheduled_jobs[job_id]["status"] = "running"

            # Run the automated pipeline
            await self.orchestrator.run_automated_pipeline()

            # Get the generated drafts
            drafts = await self.orchestrator.get_all_drafts()

            if auto_publish and drafts:
                # Publish to Slack
                result = self.slack_publisher.publish_drafts(drafts, "daily-news-test")
                if result.get("ok"):
                    logger.info(
                        f"Scheduled job {job_id} completed and published to Slack"
                    )
                else:
                    logger.error(
                        f"Scheduled job {job_id} completed but failed to publish to Slack: {result}"
                    )
            else:
                logger.info(f"Scheduled job {job_id} completed")

            # Update job status to completed
            if job_id in self.scheduled_jobs:
                self.scheduled_jobs[job_id]["status"] = "completed"

        except Exception as e:
            logger.error(f"Error in scheduled pipeline job {job_id}: {e}")
            # Update job status to failed
            if job_id in self.scheduled_jobs:
                self.scheduled_jobs[job_id]["status"] = "failed"

    def schedule_one_time(
        self, job_id: str, run_datetime: datetime, auto_publish: bool = True
    ) -> bool:
        """Schedule a one-time pipeline run at a specific datetime"""
        try:
            # Ensure datetime is timezone-aware
            if run_datetime.tzinfo is None:
                run_datetime = run_datetime.replace(tzinfo=timezone.utc)

            # Add job to scheduler
            self.scheduler.add_job(
                self._run_scheduled_pipeline,
                trigger=DateTrigger(run_date=run_datetime),
                args=[job_id, auto_publish],
                id=job_id,
                name=f"Pipeline Run - {job_id}",
                replace_existing=True,
            )

            # Store job info
            self.scheduled_jobs[job_id] = {
                "type": "one_time",
                "scheduled_time": run_datetime.isoformat(),
                "auto_publish": auto_publish,
                "status": "scheduled",
            }

            logger.info(f"Scheduled one-time pipeline run: {job_id} at {run_datetime}")
            return True

        except Exception as e:
            logger.error(f"Error scheduling one-time job {job_id}: {e}")
            return False

    def schedule_daily(
        self,
        job_id: str,
        hour: int,
        minute: int,
        timezone_str: str = "UTC",
        auto_publish: bool = True,
    ) -> bool:
        """Schedule a daily pipeline run at a specific time"""
        try:
            tz = pytz.timezone(timezone_str)

            # Add job to scheduler
            self.scheduler.add_job(
                self._run_scheduled_pipeline,
                trigger=CronTrigger(hour=hour, minute=minute, timezone=tz),
                args=[job_id, auto_publish],
                id=job_id,
                name=f"Daily Pipeline Run - {job_id}",
                replace_existing=True,
            )

            # Store job info
            self.scheduled_jobs[job_id] = {
                "type": "daily",
                "hour": hour,
                "minute": minute,
                "timezone": timezone_str,
                "auto_publish": auto_publish,
                "status": "scheduled",
            }

            logger.info(
                f"Scheduled daily pipeline run: {job_id} at {hour:02d}:{minute:02d} {timezone_str}"
            )
            return True

        except Exception as e:
            logger.error(f"Error scheduling daily job {job_id}: {e}")
            return False

    def cancel_job(self, job_id: str) -> bool:
        """Cancel a scheduled job"""
        try:
            if job_id in self.scheduled_jobs:
                job_status = self.scheduled_jobs[job_id].get("status", "unknown")
                logger.info(f"Cancelling job {job_id} with status: {job_status}")

                # Try to remove from scheduler (might not exist if already executed)
                try:
                    self.scheduler.remove_job(job_id)
                    logger.info(f"Removed job {job_id} from scheduler")
                except Exception as scheduler_error:
                    logger.warning(
                        f"Job {job_id} not found in scheduler (may have already executed): {scheduler_error}"
                    )

                # Remove the job completely from scheduled_jobs
                del self.scheduled_jobs[job_id]
                logger.info(f"Cancelled and removed scheduled job: {job_id}")
                return True
            else:
                logger.warning(f"Job {job_id} not found in scheduled_jobs")
                return False
        except Exception as e:
            logger.error(f"Error cancelling job {job_id}: {e}")
            return False

    def get_scheduled_jobs(self) -> Dict[str, Dict[str, Any]]:
        """Get all scheduled jobs"""
        return self.scheduled_jobs.copy()

    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific job"""
        return self.scheduled_jobs.get(job_id)

    def is_scheduler_running(self) -> bool:
        """Check if scheduler is running"""
        return self._is_running


# Global scheduler instance - will be created in api_endpoints.py with proper orchestrator
