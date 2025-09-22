"""
Scheduler Service V2
Manages scheduled runs for the article picking pipeline (3 times daily)
"""

import logging
from datetime import datetime, time, timedelta
from typing import Dict, List, Any, Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
import pytz

from .pipeline_orchestrator_v2 import PipelineOrchestratorV2

logger = logging.getLogger(__name__)


class SchedulerServiceV2:
    """Scheduler service for automated article picking pipeline"""

    def __init__(self, orchestrator: PipelineOrchestratorV2 = None):
        """
        Initialize Scheduler Service V2

        Args:
            orchestrator: Pipeline orchestrator instance
        """
        self.orchestrator = orchestrator or PipelineOrchestratorV2()
        self.scheduler = AsyncIOScheduler()
        self.scheduled_jobs = {}
        self.is_running = False

        # Default schedule: 3 times daily at 9 AM, 2 PM, and 6 PM UTC
        self.default_schedule = {
            "times": [
                {"hour": 9, "minute": 0},  # 9:00 AM UTC
                {"hour": 14, "minute": 0},  # 2:00 PM UTC
                {"hour": 18, "minute": 0},  # 6:00 PM UTC
            ],
            "timezone": "UTC",
        }

    def start_scheduler(self):
        """Start the scheduler"""
        if not self.is_running:
            self.scheduler.start()
            self.is_running = True
            logger.info("Scheduler V2 started")

    def stop_scheduler(self):
        """Stop the scheduler"""
        if self.is_running:
            self.scheduler.shutdown()
            self.is_running = False
            logger.info("Scheduler V2 stopped")

    def schedule_daily_article_picking(
        self,
        times: List[Dict[str, int]] = None,
        timezone: str = "UTC",
        category: str = None,
        auto_publish: bool = True,
    ) -> bool:
        """
        Schedule daily article picking at specified times

        Args:
            times: List of time dictionaries with 'hour' and 'minute' keys
            timezone: Timezone for scheduling
            category: Optional category to pick articles from
            auto_publish: Whether to automatically publish to Slack

        Returns:
            True if scheduling successful, False otherwise
        """
        try:
            if not times:
                times = self.default_schedule["times"]

            # Clear existing daily jobs
            self._clear_daily_jobs()

            # Schedule jobs for each time
            for i, time_config in enumerate(times):
                hour = time_config.get("hour", 9)
                minute = time_config.get("minute", 0)

                job_id = f"daily_article_pick_{i+1}"

                # Create job function with parameters
                job_func = self._create_job_function(category, auto_publish)

                # Schedule the job
                trigger = CronTrigger(hour=hour, minute=minute, timezone=timezone)

                job = self.scheduler.add_job(
                    job_func,
                    trigger=trigger,
                    id=job_id,
                    name=f"Daily Article Pick {i+1} ({hour:02d}:{minute:02d})",
                    replace_existing=True,
                )

                # Store job info
                self.scheduled_jobs[job_id] = {
                    "id": job_id,
                    "type": "daily",
                    "hour": hour,
                    "minute": minute,
                    "timezone": timezone,
                    "category": category,
                    "auto_publish": auto_publish,
                    "status": "scheduled",
                    "next_run": (
                        job.next_run_time.isoformat() if job.next_run_time else None
                    ),
                    "created_at": datetime.now().isoformat(),
                }

                logger.info(
                    f"Scheduled daily job {job_id} at {hour:02d}:{minute:02d} {timezone}"
                )

            return True

        except Exception as e:
            logger.error(f"Error scheduling daily article picking: {e}")
            return False

    def schedule_one_time_run(
        self, run_datetime: datetime, category: str = None, auto_publish: bool = True
    ) -> str:
        """
        Schedule a one-time article picking run

        Args:
            run_datetime: When to run the pipeline
            category: Optional category to pick articles from
            auto_publish: Whether to automatically publish to Slack

        Returns:
            Job ID if successful, None otherwise
        """
        try:
            job_id = f"one_time_{int(run_datetime.timestamp())}"

            # Create job function
            job_func = self._create_job_function(category, auto_publish)

            # Schedule the job
            job = self.scheduler.add_job(
                job_func,
                trigger="date",
                run_date=run_datetime,
                id=job_id,
                name=f"One-time Article Pick ({run_datetime.strftime('%Y-%m-%d %H:%M')})",
                replace_existing=True,
            )

            # Store job info
            self.scheduled_jobs[job_id] = {
                "id": job_id,
                "type": "one_time",
                "scheduled_time": run_datetime.isoformat(),
                "category": category,
                "auto_publish": auto_publish,
                "status": "scheduled",
                "next_run": run_datetime.isoformat(),
                "created_at": datetime.now().isoformat(),
            }

            logger.info(f"Scheduled one-time job {job_id} for {run_datetime}")
            return job_id

        except Exception as e:
            logger.error(f"Error scheduling one-time run: {e}")
            return None

    def _create_job_function(self, category: str = None, auto_publish: bool = True):
        """Create a job function with the specified parameters"""

        async def job_function():
            job_id = None
            try:
                # Find the job ID from the current job context
                for jid, job_info in self.scheduled_jobs.items():
                    if job_info.get("status") == "scheduled":
                        # This is a simple way to identify the running job
                        # In a real implementation, you might want to pass job_id as parameter
                        job_id = jid
                        break

                if job_id and job_id in self.scheduled_jobs:
                    self.scheduled_jobs[job_id]["status"] = "running"
                    self.scheduled_jobs[job_id][
                        "started_at"
                    ] = datetime.now().isoformat()

                logger.info(
                    f"Starting scheduled article picking job (category: {category})"
                )

                # Run the pipeline
                result = await self.orchestrator.run_article_picking_pipeline(category)

                if result.get("status") == "completed":
                    logger.info("Scheduled article picking completed successfully")
                    if job_id and job_id in self.scheduled_jobs:
                        self.scheduled_jobs[job_id]["status"] = "completed"
                        self.scheduled_jobs[job_id][
                            "completed_at"
                        ] = datetime.now().isoformat()
                        self.scheduled_jobs[job_id]["result"] = result
                else:
                    logger.error(
                        f"Scheduled article picking failed: {result.get('errors')}"
                    )
                    if job_id and job_id in self.scheduled_jobs:
                        self.scheduled_jobs[job_id]["status"] = "failed"
                        self.scheduled_jobs[job_id][
                            "failed_at"
                        ] = datetime.now().isoformat()
                        self.scheduled_jobs[job_id]["error"] = result.get(
                            "errors", ["Unknown error"]
                        )

            except Exception as e:
                logger.error(f"Error in scheduled job: {e}")
                if job_id and job_id in self.scheduled_jobs:
                    self.scheduled_jobs[job_id]["status"] = "failed"
                    self.scheduled_jobs[job_id][
                        "failed_at"
                    ] = datetime.now().isoformat()
                    self.scheduled_jobs[job_id]["error"] = [str(e)]

        return job_function

    def _clear_daily_jobs(self):
        """Clear all existing daily jobs"""
        jobs_to_remove = []
        for job_id, job_info in self.scheduled_jobs.items():
            if job_info.get("type") == "daily":
                jobs_to_remove.append(job_id)

        for job_id in jobs_to_remove:
            try:
                self.scheduler.remove_job(job_id)
                del self.scheduled_jobs[job_id]
                logger.info(f"Removed daily job: {job_id}")
            except Exception as e:
                logger.warning(f"Error removing job {job_id}: {e}")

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

    def get_next_run_times(self) -> List[Dict[str, Any]]:
        """Get next run times for all scheduled jobs"""
        next_runs = []

        for job_id, job_info in self.scheduled_jobs.items():
            if job_info.get("status") == "scheduled":
                try:
                    # Get the actual job from scheduler
                    job = self.scheduler.get_job(job_id)
                    if job and job.next_run_time:
                        next_runs.append(
                            {
                                "job_id": job_id,
                                "next_run": job.next_run_time.isoformat(),
                                "job_info": job_info,
                            }
                        )
                except Exception as e:
                    logger.warning(f"Error getting next run time for job {job_id}: {e}")

        return next_runs

    def update_schedule(
        self,
        times: List[Dict[str, int]] = None,
        timezone: str = "UTC",
        category: str = None,
        auto_publish: bool = True,
    ) -> bool:
        """
        Update the daily schedule

        Args:
            times: New schedule times
            timezone: Timezone for scheduling
            category: Category to pick articles from
            auto_publish: Whether to auto-publish

        Returns:
            True if update successful
        """
        try:
            logger.info("Updating daily schedule...")
            return self.schedule_daily_article_picking(
                times, timezone, category, auto_publish
            )
        except Exception as e:
            logger.error(f"Error updating schedule: {e}")
            return False

    def get_scheduler_status(self) -> Dict[str, Any]:
        """Get scheduler status information"""
        return {
            "is_running": self.is_running,
            "total_jobs": len(self.scheduled_jobs),
            "scheduled_jobs": len(
                [
                    j
                    for j in self.scheduled_jobs.values()
                    if j.get("status") == "scheduled"
                ]
            ),
            "running_jobs": len(
                [
                    j
                    for j in self.scheduled_jobs.values()
                    if j.get("status") == "running"
                ]
            ),
            "completed_jobs": len(
                [
                    j
                    for j in self.scheduled_jobs.values()
                    if j.get("status") == "completed"
                ]
            ),
            "failed_jobs": len(
                [j for j in self.scheduled_jobs.values() if j.get("status") == "failed"]
            ),
            "next_runs": self.get_next_run_times(),
        }
