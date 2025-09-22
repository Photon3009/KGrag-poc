"""
API Endpoints V2
REST API endpoints for the automated article picking pipeline
"""

import logging
from datetime import datetime, timezone
from typing import Dict, List, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .pipeline_orchestrator_v2 import PipelineOrchestratorV2
from .scheduler_service_v2 import SchedulerServiceV2
from .slack_publisher_v2 import SlackPublisherV2

logger = logging.getLogger(__name__)

# Initialize services
orchestrator = PipelineOrchestratorV2()
scheduler_service = SchedulerServiceV2(orchestrator=orchestrator)
slack_publisher = SlackPublisherV2()

# Start the scheduler
scheduler_service.start_scheduler()

# Create router
router = APIRouter(prefix="/api/automated-v2", tags=["Automated Pipeline V2"])


# Request models
class ScheduleOneTimeRequest(BaseModel):
    run_datetime: str  # ISO format datetime
    category: str = None
    auto_publish: bool = True


class ScheduleDailyRequest(BaseModel):
    times: List[Dict[str, int]] = None  # [{"hour": 9, "minute": 0}, ...]
    timezone: str = "UTC"
    category: str = None
    auto_publish: bool = True


class ManualRunRequest(BaseModel):
    category: str = None
    auto_publish: bool = True


class TestSlackRequest(BaseModel):
    channel: str
    message: str


# API Endpoints


@router.get("/status")
async def get_pipeline_status() -> Dict[str, Any]:
    """Get current pipeline status"""
    try:
        status = orchestrator.get_pipeline_status()
        scheduler_status = scheduler_service.get_scheduler_status()

        return {
            "pipeline_status": status,
            "scheduler_status": scheduler_status,
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"Error getting pipeline status: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get status: {str(e)}")


@router.post("/run")
async def run_pipeline_manually(request: ManualRunRequest) -> Dict[str, Any]:
    """Run the pipeline manually"""
    try:
        logger.info(f"Manual pipeline run requested (category: {request.category})")

        result = await orchestrator.run_article_picking_pipeline(
            category=request.category
        )

        return {
            "success": result.get("status") == "completed",
            "result": result,
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"Error running pipeline manually: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to run pipeline: {str(e)}")


@router.post("/test")
async def test_pipeline() -> Dict[str, Any]:
    """Test the pipeline without posting to Slack"""
    try:
        result = await orchestrator.test_pipeline()
        return {"test_result": result, "timestamp": datetime.now().isoformat()}
    except Exception as e:
        logger.error(f"Error testing pipeline: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to test pipeline: {str(e)}"
        )


@router.post("/schedule/one-time")
async def schedule_one_time_run(request: ScheduleOneTimeRequest) -> Dict[str, Any]:
    """Schedule a one-time pipeline run"""
    try:
        # Parse datetime
        if request.run_datetime.endswith("Z"):
            run_dt = datetime.fromisoformat(request.run_datetime.replace("Z", "+00:00"))
        else:
            run_dt = datetime.fromisoformat(request.run_datetime)
            if run_dt.tzinfo is None:
                run_dt = run_dt.replace(tzinfo=timezone.utc)

        # Schedule the job
        job_id = scheduler_service.schedule_one_time_run(
            run_datetime=run_dt,
            category=request.category,
            auto_publish=request.auto_publish,
        )

        if job_id:
            return {
                "success": True,
                "job_id": job_id,
                "scheduled_time": run_dt.isoformat(),
                "message": f"One-time run scheduled for {run_dt.strftime('%Y-%m-%d %H:%M:%S')} UTC",
            }
        else:
            raise HTTPException(
                status_code=500, detail="Failed to schedule one-time run"
            )

    except Exception as e:
        logger.error(f"Error scheduling one-time run: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to schedule run: {str(e)}")


@router.post("/schedule/daily")
async def schedule_daily_runs(request: ScheduleDailyRequest) -> Dict[str, Any]:
    """Schedule daily pipeline runs (3 times per day)"""
    try:
        success = scheduler_service.schedule_daily_article_picking(
            times=request.times,
            timezone=request.timezone,
            category=request.category,
            auto_publish=request.auto_publish,
        )

        if success:
            return {
                "success": True,
                "message": "Daily runs scheduled successfully",
                "schedule": {
                    "times": request.times
                    or scheduler_service.default_schedule["times"],
                    "timezone": request.timezone,
                    "category": request.category,
                    "auto_publish": request.auto_publish,
                },
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to schedule daily runs")

    except Exception as e:
        logger.error(f"Error scheduling daily runs: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to schedule daily runs: {str(e)}"
        )


@router.get("/schedule/jobs")
async def get_scheduled_jobs() -> Dict[str, Any]:
    """Get all scheduled jobs"""
    try:
        jobs = scheduler_service.get_scheduled_jobs()
        next_runs = scheduler_service.get_next_run_times()

        return {
            "jobs": jobs,
            "next_runs": next_runs,
            "total_jobs": len(jobs),
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"Error getting scheduled jobs: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get jobs: {str(e)}")


@router.delete("/schedule/jobs/{job_id}")
async def cancel_scheduled_job(job_id: str) -> Dict[str, Any]:
    """Cancel a scheduled job"""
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


@router.get("/feeds")
async def get_feeds_info() -> Dict[str, Any]:
    """Get information about RSS feeds"""
    try:
        feeds = orchestrator.get_feeds_info()
        categories = orchestrator.get_available_categories()

        return {
            "feeds": feeds,
            "categories": categories,
            "total_feeds": len(feeds),
            "total_categories": len(categories),
        }
    except Exception as e:
        logger.error(f"Error getting feeds info: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to get feeds info: {str(e)}"
        )


@router.get("/feeds/validate")
async def validate_feeds() -> Dict[str, Any]:
    """Validate all RSS feeds"""
    try:
        validation_result = orchestrator.validate_feeds()
        return validation_result
    except Exception as e:
        logger.error(f"Error validating feeds: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to validate feeds: {str(e)}"
        )


@router.get("/usage-stats")
async def get_usage_statistics() -> Dict[str, Any]:
    """Get article usage statistics"""
    try:
        stats = orchestrator.get_usage_statistics()
        return stats
    except Exception as e:
        logger.error(f"Error getting usage statistics: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to get usage statistics: {str(e)}"
        )


@router.post("/publish")
async def publish_to_slack(channel_name: str = "tech-news-daily") -> Dict[str, Any]:
    """Publish latest selected article to Slack channel"""
    try:
        # Get the latest selected article from pipeline status
        status = orchestrator.get_pipeline_status()
        selected_article = status.get("results", {}).get("selected_article")

        if not selected_article:
            raise HTTPException(
                status_code=404, detail="No article available to publish"
            )

        # Publish to Slack
        result = slack_publisher.post_article_with_blocks(
            selected_article, channel_name
        )

        if result.get("ok"):
            return {
                "success": True,
                "message": f"Article published to #{channel_name}",
                "article_title": selected_article.get("title"),
                "slack_result": result,
            }
        else:
            raise HTTPException(
                status_code=500,
                detail=f"Failed to publish to Slack: {result.get('error')}",
            )

    except Exception as e:
        logger.error(f"Error publishing to Slack: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to publish: {str(e)}")


@router.get("/debug")
async def debug_pipeline() -> Dict[str, Any]:
    """Debug endpoint to check pipeline state"""
    try:
        return {
            "pipeline_status": orchestrator.get_pipeline_status(),
            "scheduler_status": scheduler_service.get_scheduler_status(),
            "usage_stats": orchestrator.get_usage_statistics(),
            "feeds_count": len(orchestrator.get_feeds_info()),
            "categories": orchestrator.get_available_categories(),
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"Error in debug endpoint: {e}")
        raise HTTPException(status_code=500, detail=f"Debug failed: {str(e)}")


@router.get("/debug/slack")
async def debug_slack_connection() -> Dict[str, Any]:
    """Debug endpoint to check Slack connection and channels"""
    try:
        # List all available channels
        all_channels = slack_publisher.list_all_channels()

        # Test channel creation
        channel_result = slack_publisher.create_channel("tech-news-daily")

        # Test getting channel ID
        channel_id = slack_publisher.get_channel_id("tech-news-daily")

        # Test joining channel
        join_result = slack_publisher.join_channel("tech-news-daily")

        return {
            "slack_debug": {
                "all_channels": all_channels,
                "channel_creation": channel_result,
                "channel_id": channel_id,
                "join_result": join_result,
                "default_channel": slack_publisher.default_channel,
                "bot_token_set": bool(slack_publisher.bot_token),
            },
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.error(f"Error in Slack debug endpoint: {e}")
        raise HTTPException(status_code=500, detail=f"Slack debug failed: {str(e)}")


@router.post("/test-slack")
async def test_slack_message(request: TestSlackRequest) -> Dict[str, Any]:
    """Test sending a message to a specific Slack channel"""
    try:
        logger.info(f"Testing Slack message to channel: {request.channel}")

        # Create a test article object
        test_article = {
            "title": request.message,
            "link": "https://example.com/test",
            "summary": f"This is a test message: {request.message}",
            "feed_title": "Test Source",
            "published": datetime.now().isoformat(),
            "author": "Automated Pipeline V2 Test",
        }

        # Try to post the test message
        result = slack_publisher.post_article_with_blocks(test_article, request.channel)

        if result.get("ok"):
            return {
                "success": True,
                "message": f"Test message sent successfully to #{request.channel}",
                "channel": request.channel,
                "message_ts": result.get("message_ts"),
                "slack_result": result,
            }
        else:
            error_msg = result.get("error", "Unknown error")
            logger.error(
                f"Failed to send test message to {request.channel}: {error_msg}"
            )
            raise HTTPException(
                status_code=500, detail=f"Failed to send test message: {error_msg}"
            )

    except Exception as e:
        logger.error(f"Error testing Slack message: {e}")
        raise HTTPException(status_code=500, detail=f"Test failed: {str(e)}")


@router.post("/schedule/start-daily")
async def start_daily_schedule() -> Dict[str, Any]:
    """Start the default daily schedule (3 times per day)"""
    try:
        success = scheduler_service.schedule_daily_article_picking()

        if success:
            return {
                "success": True,
                "message": "Daily schedule started (3 times per day: 9 AM, 2 PM, 6 PM UTC)",
                "schedule": scheduler_service.default_schedule,
            }
        else:
            raise HTTPException(
                status_code=500, detail="Failed to start daily schedule"
            )

    except Exception as e:
        logger.error(f"Error starting daily schedule: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to start daily schedule: {str(e)}"
        )


@router.post("/schedule/stop")
async def stop_schedule() -> Dict[str, Any]:
    """Stop all scheduled jobs"""
    try:
        # Cancel all jobs
        jobs = scheduler_service.get_scheduled_jobs()
        cancelled_count = 0

        for job_id in list(jobs.keys()):
            if scheduler_service.cancel_job(job_id):
                cancelled_count += 1

        return {
            "success": True,
            "message": f"Stopped {cancelled_count} scheduled jobs",
            "cancelled_jobs": cancelled_count,
        }

    except Exception as e:
        logger.error(f"Error stopping schedule: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to stop schedule: {str(e)}"
        )


@router.post("/reset-used-articles")
async def reset_used_articles() -> Dict[str, Any]:
    """Reset the used articles list to allow reusing all articles"""
    try:
        article_picker.reset_used_articles()
        return {
            "success": True,
            "message": "Used articles list has been reset. All articles can now be reused.",
        }
    except Exception as e:
        logger.error(f"Error resetting used articles: {e}")
        raise HTTPException(
            status_code=500, detail=f"Failed to reset used articles: {str(e)}"
        )
