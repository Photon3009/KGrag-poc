"""
Pipeline Orchestrator V2
Main orchestrator for the automated RSS article picking and Slack publishing pipeline
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import uuid

from .opml_parser import OPMLParser
from .article_picker import ArticlePicker
from .slack_publisher_v2 import SlackPublisherV2

logger = logging.getLogger(__name__)


class PipelineOrchestratorV2:
    """Main orchestrator for the automated RSS article picking pipeline"""

    def __init__(
        self, opml_file_path: str = None, slack_channel: str = "tech-news-daily"
    ):
        """
        Initialize Pipeline Orchestrator V2

        Args:
            opml_file_path: Path to OPML file containing RSS feeds
            slack_channel: Slack channel to post articles to
        """
        self.opml_parser = OPMLParser(opml_file_path)
        self.article_picker = ArticlePicker(opml_file_path)
        self.slack_publisher = SlackPublisherV2()
        self.slack_channel = slack_channel

        # Pipeline status tracking
        self.pipeline_status = {
            "status": "idle",  # idle, running, completed, failed
            "current_step": None,
            "progress": 0,
            "total_steps": 3,
            "start_time": None,
            "end_time": None,
            "errors": [],
            "last_run": None,
            "results": {
                "selected_article": None,
                "slack_post_result": None,
                "feeds_processed": 0,
                "articles_available": 0,
            },
        }
        self.current_run_id: Optional[str] = None

    def prepare_new_run(self):
        """Prepare a fresh run_id and set running status immediately."""
        self._reset_pipeline_status()
        self.current_run_id = str(uuid.uuid4())
        self.pipeline_status["run_id"] = self.current_run_id
        self.pipeline_status["status"] = "running"
        self.pipeline_status["start_time"] = datetime.now().isoformat()

    async def run_article_picking_pipeline(
        self, category: str = None
    ) -> Dict[str, Any]:
        """
        Run the complete article picking and publishing pipeline

        Args:
            category: Optional category to pick articles from

        Returns:
            Complete pipeline results
        """
        try:
            # If no run has been prepared, prepare one
            if (
                not self.pipeline_status.get("status")
                or self.pipeline_status["status"] == "idle"
            ):
                self.prepare_new_run()

            logger.info(
                f"Starting article picking pipeline (category: {category or 'any'})"
            )

            # Step 1: Parse OPML and validate feeds
            self._update_pipeline_status("parsing_feeds", 1)
            logger.info("Step 1: Parsing OPML feeds...")

            feeds = self.opml_parser.parse_opml()
            if not feeds:
                self.pipeline_status["status"] = "failed"
                self.pipeline_status["errors"].append("No RSS feeds found in OPML file")
                return self.pipeline_status

            self.pipeline_status["results"]["feeds_processed"] = len(feeds)
            logger.info(f"Parsed {len(feeds)} RSS feeds")

            # Step 2: Pick topic and draft article
            self._update_pipeline_status("picking_article", 2)
            logger.info("Step 2: Picking topic and drafting article...")

            drafted_article = await self.article_picker.pick_and_draft_article(
                max_articles_per_feed=3, category=category
            )

            if not drafted_article:
                self.pipeline_status["status"] = "failed"
                self.pipeline_status["errors"].append(
                    "No articles available to pick and draft"
                )
                return self.pipeline_status

            # Check if this is the "no articles" case
            if drafted_article.get("topic") == "no_articles":
                self.pipeline_status["status"] = "completed"
                self.pipeline_status["results"]["drafted_article"] = drafted_article
                logger.info("No new articles available - all articles have been used")
                return self.pipeline_status

            self.pipeline_status["results"]["drafted_article"] = drafted_article
            logger.info(
                f"Drafted article: {drafted_article['title']} ({drafted_article.get('word_count', 0)} words)"
            )

            # Step 3: Post to Slack
            self._update_pipeline_status("posting_to_slack", 3)
            logger.info("Step 3: Posting article to Slack...")

            slack_result = self.slack_publisher.post_article_with_blocks(
                drafted_article, self.slack_channel
            )

            if not slack_result.get("ok"):
                self.pipeline_status["status"] = "failed"
                self.pipeline_status["errors"].append(
                    f"Slack posting failed: {slack_result.get('error')}"
                )
                return self.pipeline_status

            self.pipeline_status["results"]["slack_post_result"] = slack_result
            logger.info(
                f"Successfully posted to Slack: {slack_result.get('message_ts')}"
            )

            # Pipeline completed successfully
            self.pipeline_status["status"] = "completed"
            self.pipeline_status["end_time"] = datetime.now().isoformat()
            self.pipeline_status["last_run"] = datetime.now().isoformat()
            self.pipeline_status["progress"] = 100

            logger.info("Article picking pipeline completed successfully")
            return self.pipeline_status

        except Exception as e:
            logger.error(f"Article picking pipeline failed: {str(e)}")
            self.pipeline_status["status"] = "failed"
            self.pipeline_status["end_time"] = datetime.now().isoformat()
            self.pipeline_status["errors"].append(str(e))
            return self.pipeline_status

    def _reset_pipeline_status(self):
        """Reset pipeline status to initial state"""
        self.pipeline_status = {
            "status": "idle",
            "current_step": None,
            "progress": 0,
            "total_steps": 3,
            "start_time": None,
            "end_time": None,
            "errors": [],
            "last_run": self.pipeline_status.get("last_run"),
            "results": {
                "selected_article": None,
                "slack_post_result": None,
                "feeds_processed": 0,
                "articles_available": 0,
            },
        }

    def _update_pipeline_status(self, current_step: str, step_number: int):
        """Update pipeline status with current step and progress"""
        self.pipeline_status["current_step"] = current_step
        self.pipeline_status["progress"] = int(
            (step_number / self.pipeline_status["total_steps"]) * 100
        )

    def get_pipeline_status(self) -> Dict[str, Any]:
        """Get current pipeline status"""
        return self.pipeline_status.copy()

    def get_usage_statistics(self) -> Dict[str, Any]:
        """Get article usage statistics"""
        return self.article_picker.get_usage_stats()

    def get_available_categories(self) -> List[str]:
        """Get available RSS feed categories"""
        return self.opml_parser.get_feed_categories()

    def get_feeds_info(self) -> List[Dict[str, Any]]:
        """Get information about all RSS feeds"""
        return self.opml_parser.parse_opml()

    def validate_feeds(self) -> Dict[str, Any]:
        """Validate all RSS feeds"""
        return self.opml_parser.validate_feeds()

    async def test_pipeline(self) -> Dict[str, Any]:
        """
        Test the pipeline without posting to Slack

        Returns:
            Test results
        """
        try:
            logger.info("Running pipeline test...")

            # Test OPML parsing
            feeds = self.opml_parser.parse_opml()
            if not feeds:
                return {"ok": False, "error": "No feeds found in OPML"}

            # Test article picking
            article = await self.article_picker.pick_random_article(
                max_articles_per_feed=2
            )
            if not article:
                return {"ok": False, "error": "No articles available"}

            # Test Slack connection (without posting)
            channel_result = self.slack_publisher.create_channel(self.slack_channel)

            return {
                "ok": True,
                "feeds_count": len(feeds),
                "test_article": {
                    "title": article["title"],
                    "source": article["feed_title"],
                    "link": article["link"],
                },
                "slack_channel_ok": channel_result.get("ok", False),
                "usage_stats": self.article_picker.get_usage_stats(),
            }

        except Exception as e:
            logger.error(f"Pipeline test failed: {e}")
            return {"ok": False, "error": str(e)}
