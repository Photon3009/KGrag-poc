"""
API Endpoints for Automated Editorial Pipeline
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from .auto_pipeline_orchestrator import AutoPipelineOrchestrator
from .slack_publisher import SlackPublisher
from .scheduler_service import PipelineScheduler

logger = logging.getLogger(__name__)

# Create router for automated pipeline endpoints
router = APIRouter(prefix="/api/automated", tags=["automated-pipeline"])

# Global orchestrator instance
orchestrator = AutoPipelineOrchestrator()
slack_publisher = SlackPublisher()

# Initialize scheduler service with the main orchestrator
scheduler_service = PipelineScheduler(orchestrator=orchestrator)


# Request/Response models
class StartPipelineRequest(BaseModel):
    max_topics: int = 3


class ScheduleOneTimeRequest(BaseModel):
    run_datetime: str
    auto_publish: bool = True
    job_id: Optional[str] = None


class ScheduleDailyRequest(BaseModel):
    hour: int
    minute: int
    timezone: str = "UTC"
    auto_publish: bool = True
    job_id: Optional[str] = None


class PipelineStatusResponse(BaseModel):
    status: str
    current_step: Optional[str] = None
    progress: int
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    errors: List[str] = []
    results: Dict[str, Any] = {}


class DraftResponse(BaseModel):
    id: str
    topic: str
    content: str
    confidence_score: float
    source_articles: List[Dict[str, Any]]
    key_points: List[str]
    context_summary: Dict[str, Any]
    fact_check_result: Optional[Dict[str, Any]] = None
    created_at: str
    status: str
    version: int


class PipelineSummaryResponse(BaseModel):
    pipeline_status: str
    completion_time: Optional[str] = None
    total_drafts: int
    average_confidence: float
    topics_discovered: int
    errors: List[str] = []


@router.post("/start-pipeline")
async def start_automated_pipeline(
    request: StartPipelineRequest, background_tasks: BackgroundTasks
) -> Dict[str, Any]:
    """
    Start the automated editorial pipeline

    Args:
        request: Pipeline configuration (max_topics)
        background_tasks: FastAPI background tasks

    Returns:
        Initial pipeline status
    """
    try:
        logger.info(f"Starting automated pipeline with max_topics={request.max_topics}")

        # Prepare a new run, return immediately as running
        orchestrator.prepare_new_run()

        # Start pipeline in background (uses prepared run_id)
        background_tasks.add_task(
            orchestrator.run_automated_pipeline, request.max_topics
        )

        # Return initial status
        initial_status = orchestrator.get_pipeline_status()
        initial_status["message"] = "Automated pipeline started successfully"

        return initial_status

    except Exception as e:
        logger.error(f"Error starting automated pipeline: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to start pipeline: {str(e)}"
        )


@router.get("/pipeline-status")
async def get_pipeline_status() -> Dict[str, Any]:
    """
    Get current status of the automated pipeline

    Returns:
        Current pipeline status and progress
    """
    try:
        # Get status from the main orchestrator (shared with scheduler)
        status = orchestrator.get_pipeline_status()

        # Add scheduled job information
        scheduled_jobs = scheduler_service.get_scheduled_jobs()
        running_jobs = [
            job for job in scheduled_jobs.values() if job.get("status") == "running"
        ]
        status["scheduled_job_running"] = len(running_jobs) > 0
        status["running_job_count"] = len(running_jobs)

        logger.info(f"Returning pipeline status: {status}")
        return status

    except Exception as e:
        logger.error(f"Error getting pipeline status: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to get pipeline status: {str(e)}"
        )


@router.get("/drafts")
async def get_all_drafts() -> List[Dict[str, Any]]:
    """
    Get all generated drafts from the latest pipeline run

    Returns:
        List of all generated drafts with metadata
    """
    try:
        # Get drafts from the main orchestrator (shared with scheduler)
        drafts = await orchestrator.get_all_drafts()
        logger.info(f"Returning {len(drafts)} drafts")
        return drafts

    except Exception as e:
        logger.error(f"Error getting all drafts: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get drafts: {str(e)}")


@router.get("/drafts/{draft_id}", response_model=DraftResponse)
async def get_draft_by_id(draft_id: str) -> DraftResponse:
    """
    Get a specific draft by ID

    Args:
        draft_id: Unique identifier for the draft

    Returns:
        Draft details with metadata
    """
    try:
        draft = await orchestrator.get_draft_by_id(draft_id)

        if not draft:
            raise HTTPException(status_code=404, detail="Draft not found")

        return DraftResponse(**draft)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting draft {draft_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get draft: {str(e)}")


@router.get("/summary")
async def get_pipeline_summary() -> Dict[str, Any]:
    """
    Get summary of the latest pipeline run

    Returns:
        Pipeline summary with statistics
    """
    try:
        summary = await orchestrator.get_pipeline_summary()
        logger.info(f"Returning pipeline summary: {summary}")
        return summary

    except Exception as e:
        logger.error(f"Error getting pipeline summary: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to get pipeline summary: {str(e)}"
        )


@router.post("/stop-pipeline")
async def stop_pipeline() -> Dict[str, Any]:
    """
    Stop the currently running pipeline

    Returns:
        Confirmation message
    """
    try:
        # Note: This is a simple implementation
        # In a production system, you'd want more sophisticated pipeline management
        current_status = orchestrator.get_pipeline_status()

        if current_status["status"] == "running":
            # Set status to stopped (this is a simplified approach)
            orchestrator.pipeline_status["status"] = "stopped"
            orchestrator.pipeline_status["end_time"] = datetime.now().isoformat()

            return {"message": "Pipeline stopped successfully", "status": "stopped"}
        else:
            return {
                "message": "No running pipeline to stop",
                "status": current_status["status"],
            }

    except Exception as e:
        logger.error(f"Error stopping pipeline: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to stop pipeline: {str(e)}"
        )


@router.get("/health")
async def health_check() -> Dict[str, Any]:
    """
    Health check endpoint for the automated pipeline

    Returns:
        Health status of the automated pipeline components
    """
    try:
        # Check if orchestrator is properly initialized
        status = orchestrator.get_pipeline_status()

        return {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "pipeline_status": status["status"],
            "components": {
                "topic_discovery": "active",
                "draft_generator": "active",
                "orchestrator": "active",
            },
        }

    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            "status": "unhealthy",
            "timestamp": datetime.now().isoformat(),
            "error": str(e),
        }


# Additional utility endpoints
@router.get("/topics")
async def get_discovered_topics() -> List[Dict[str, Any]]:
    """
    Get the topics discovered in the latest pipeline run

    Returns:
        List of discovered topics with metadata
    """
    try:
        status = orchestrator.get_pipeline_status()
        return status["results"].get("discovered_topics", [])

    except Exception as e:
        logger.error(f"Error getting discovered topics: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get topics: {str(e)}")


@router.get("/statistics")
async def get_pipeline_statistics() -> Dict[str, Any]:
    """
    Get detailed statistics from the latest pipeline run

    Returns:
        Detailed pipeline statistics
    """
    try:
        status = orchestrator.get_pipeline_status()
        return status["results"].get("statistics", {})

    except Exception as e:
        logger.error(f"Error getting pipeline statistics: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to get statistics: {str(e)}"
        )


@router.post("/publish")
async def publish_to_slack(channel_name: str = "daily-news-test") -> Dict[str, Any]:
    """
    Publish latest generated drafts to Slack channel.
    """
    try:
        drafts = await orchestrator.get_all_drafts()
        if not drafts:
            raise HTTPException(
                status_code=400, detail="No drafts available to publish"
            )

        result = slack_publisher.publish_drafts(drafts, channel_name)
        if not result.get("ok"):
            raise HTTPException(
                status_code=500, detail=f"Slack publish failed: {result}"
            )

        return {"message": "Drafts published to Slack", "result": result}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error publishing to Slack: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to publish to Slack: {str(e)}"
        )


@router.post("/schedule/one-time")
async def schedule_one_time_run(request: ScheduleOneTimeRequest) -> Dict[str, Any]:
    """
    Schedule a one-time pipeline run at a specific datetime.
    """
    try:
        # Parse datetime string - ensure it's treated as UTC
        if request.run_datetime.endswith("Z"):
            run_dt = datetime.fromisoformat(request.run_datetime.replace("Z", "+00:00"))
        else:
            # If no timezone info, assume it's already UTC
            run_dt = datetime.fromisoformat(request.run_datetime)
            if run_dt.tzinfo is None:
                run_dt = run_dt.replace(tzinfo=timezone.utc)

        # Generate job ID if not provided
        if not request.job_id:
            job_id = f"one_time_{int(run_dt.timestamp())}"
        else:
            job_id = request.job_id

        # Start scheduler if not running
        if not scheduler_service.is_scheduler_running():
            scheduler_service.start_scheduler()

        success = scheduler_service.schedule_one_time(
            job_id, run_dt, request.auto_publish
        )

        if success:
            return {
                "message": "Pipeline scheduled successfully",
                "job_id": job_id,
                "scheduled_time": request.run_datetime,
                "auto_publish": request.auto_publish,
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to schedule pipeline")

    except ValueError as e:
        raise HTTPException(
            status_code=400, detail=f"Invalid datetime format: {str(e)}"
        )
    except Exception as e:
        logger.error(f"Error scheduling one-time run: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to schedule: {str(e)}")


@router.post("/schedule/daily")
async def schedule_daily_run(request: ScheduleDailyRequest) -> Dict[str, Any]:
    """
    Schedule a daily pipeline run at a specific time.
    """
    try:
        # Validate hour and minute
        if not (0 <= request.hour <= 23):
            raise HTTPException(status_code=400, detail="Hour must be between 0 and 23")
        if not (0 <= request.minute <= 59):
            raise HTTPException(
                status_code=400, detail="Minute must be between 0 and 59"
            )

        # Generate job ID if not provided
        if not request.job_id:
            job_id = f"daily_{request.hour:02d}_{request.minute:02d}_{request.timezone}"
        else:
            job_id = request.job_id

        # Start scheduler if not running
        if not scheduler_service.is_scheduler_running():
            scheduler_service.start_scheduler()

        success = scheduler_service.schedule_daily(
            job_id, request.hour, request.minute, request.timezone, request.auto_publish
        )

        if success:
            return {
                "message": "Daily pipeline scheduled successfully",
                "job_id": job_id,
                "hour": request.hour,
                "minute": request.minute,
                "timezone": request.timezone,
                "auto_publish": request.auto_publish,
            }
        else:
            raise HTTPException(
                status_code=500, detail="Failed to schedule daily pipeline"
            )

    except Exception as e:
        logger.error(f"Error scheduling daily run: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to schedule: {str(e)}")


@router.get("/schedule/jobs")
async def get_scheduled_jobs() -> Dict[str, Any]:
    """
    Get all scheduled jobs.
    """
    try:
        jobs = scheduler_service.get_scheduled_jobs()
        return {
            "scheduler_running": scheduler_service.is_scheduler_running(),
            "jobs": jobs,
        }
    except Exception as e:
        logger.error(f"Error getting scheduled jobs: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get jobs: {str(e)}")


@router.delete("/schedule/jobs/{job_id}")
async def cancel_scheduled_job(job_id: str) -> Dict[str, Any]:
    """
    Cancel a scheduled job.
    """
    try:
        # Debug: Log available jobs
        available_jobs = scheduler_service.get_scheduled_jobs()
        logger.info(f"Attempting to cancel job: {job_id}")
        logger.info(f"Available jobs: {list(available_jobs.keys())}")

        success = scheduler_service.cancel_job(job_id)
        if success:
            return {"message": f"Job {job_id} cancelled successfully"}
        else:
            logger.warning(f"Job {job_id} not found in scheduler")
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    except Exception as e:
        logger.error(f"Error cancelling job {job_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to cancel job: {str(e)}")


@router.get("/debug")
async def debug_pipeline() -> Dict[str, Any]:
    """
    Debug endpoint to check pipeline state

    Returns:
        Complete pipeline state for debugging
    """
    try:
        status = orchestrator.get_pipeline_status()
        logger.info(f"Debug - Pipeline status: {status}")

        return {
            "pipeline_status": status,
            "has_results": bool(status.get("results")),
            "discovered_topics_count": len(
                status.get("results", {}).get("discovered_topics", [])
            ),
            "generated_drafts_count": len(
                status.get("results", {}).get("generated_drafts", [])
            ),
            "fact_checked_drafts_count": len(
                status.get("results", {}).get("fact_checked_drafts", [])
            ),
            "has_statistics": bool(status.get("results", {}).get("statistics")),
            "scheduled_jobs": scheduler_service.get_scheduled_jobs(),
            "scheduler_running": scheduler_service.is_scheduler_running(),
        }

    except Exception as e:
        logger.error(f"Error in debug endpoint: {e}")
        return {"error": str(e)}
