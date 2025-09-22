"""
Automated Pipeline Orchestrator
Main orchestrator for the automated editorial pipeline
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
import uuid

from .topic_discovery_service import TopicDiscoveryService
from .auto_draft_generator import AutoDraftGenerator

logger = logging.getLogger(__name__)


class AutoPipelineOrchestrator:
    """Main orchestrator for the automated editorial pipeline"""

    def __init__(self):
        self.topic_discovery = TopicDiscoveryService()
        self.draft_generator = AutoDraftGenerator()

        # Pipeline status tracking
        self.pipeline_status = {
            "status": "idle",  # idle, running, completed, failed
            "current_step": None,
            "progress": 0,
            "total_steps": 3,  # Reduced from 4 since we skip fact-checking
            "start_time": None,
            "end_time": None,
            "errors": [],
            "results": {
                "discovered_topics": [],
                "generated_drafts": [],
                "fact_checked_drafts": [],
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

    async def run_automated_pipeline(self, max_topics: int = 3) -> Dict[str, Any]:
        """
        Run the complete automated pipeline

        Args:
            max_topics: Maximum number of topics to discover and generate drafts for

        Returns:
            Complete pipeline results with drafts and metadata
        """
        try:
            # If no run has been prepared (e.g., direct call), prepare one
            if (
                not self.pipeline_status.get("status")
                or self.pipeline_status["status"] == "idle"
            ):
                self.prepare_new_run()

            logger.info(f"Starting automated pipeline for {max_topics} topics")

            # Step 1: Discover trending topics
            self._update_pipeline_status("discovering_topics", 1)
            logger.info("Step 1: Discovering trending topics...")

            discovered_topics = await self.topic_discovery.discover_trending_topics(
                max_topics
            )

            if not discovered_topics:
                self.pipeline_status["status"] = "failed"
                self.pipeline_status["errors"].append("No trending topics discovered")
                return self.pipeline_status

            self.pipeline_status["results"]["discovered_topics"] = discovered_topics
            logger.info(f"Discovered {len(discovered_topics)} topics")

            # Step 2: Generate drafts for discovered topics
            self._update_pipeline_status("generating_drafts", 2)
            logger.info("Step 2: Generating drafts for discovered topics...")

            generated_drafts = await self.draft_generator.generate_drafts_for_topics(
                discovered_topics
            )

            if not generated_drafts:
                self.pipeline_status["status"] = "failed"
                self.pipeline_status["errors"].append("No drafts generated")
                return self.pipeline_status

            self.pipeline_status["results"]["generated_drafts"] = generated_drafts
            logger.info(f"Generated {len(generated_drafts)} drafts")

            # Step 3: Skip fact-checking (commented out for performance)
            # self._update_pipeline_status("fact_checking_drafts", 3)
            # logger.info("Step 3: Performing fact-checking on generated drafts...")

            # fact_checked_drafts = []
            # for draft in generated_drafts:
            #     try:
            #         enhanced_draft = (
            #             await self.draft_generator.enhance_draft_with_fact_checking(
            #                 draft
            #             )
            #         )
            #         fact_checked_drafts.append(enhanced_draft)
            #     except Exception as e:
            #         logger.error(
            #             f"Error fact-checking draft {draft.get('id', 'Unknown')}: {e}"
            #         )
            #         # Keep the original draft if fact-checking fails
            #         fact_checked_drafts.append(draft)

            # Skip fact-checking and use generated drafts directly
            fact_checked_drafts = generated_drafts
            self.pipeline_status["results"]["fact_checked_drafts"] = fact_checked_drafts
            logger.info(
                f"Skipped fact-checking, using {len(fact_checked_drafts)} generated drafts directly"
            )

            # Step 3: Finalize results (was step 4, now step 3 since we skip fact-checking)
            self._update_pipeline_status("finalizing_results", 3)
            logger.info("Step 3: Finalizing pipeline results...")

            # Calculate final statistics
            final_stats = self._calculate_final_statistics(fact_checked_drafts)
            self.pipeline_status["results"]["statistics"] = final_stats

            # Pipeline completed successfully
            self.pipeline_status["status"] = "completed"
            self.pipeline_status["end_time"] = datetime.now().isoformat()
            self.pipeline_status["progress"] = 100

            logger.info("Automated pipeline completed successfully")
            return self.pipeline_status

        except Exception as e:
            logger.error(f"Automated pipeline failed: {str(e)}")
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
            "total_steps": 3,  # Reduced from 4 since we skip fact-checking
            "start_time": None,
            "end_time": None,
            "errors": [],
            "results": {
                "discovered_topics": [],
                "generated_drafts": [],
                "fact_checked_drafts": [],
            },
        }

    def _update_pipeline_status(self, current_step: str, step_number: int):
        """Update pipeline status with current step and progress"""
        self.pipeline_status["current_step"] = current_step
        self.pipeline_status["progress"] = int(
            (step_number / self.pipeline_status["total_steps"]) * 100
        )

    def _calculate_final_statistics(
        self, drafts: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Calculate final statistics for the pipeline results"""
        try:
            if not drafts:
                return {
                    "total_drafts": 0,
                    "average_confidence": 0,
                    "high_confidence_drafts": 0,
                    "topics_covered": 0,
                    "total_sources": 0,
                }

            # Calculate statistics
            total_drafts = len(drafts)
            confidence_scores = [draft.get("confidence_score", 0) for draft in drafts]
            average_confidence = (
                sum(confidence_scores) / len(confidence_scores)
                if confidence_scores
                else 0
            )
            high_confidence_drafts = len(
                [score for score in confidence_scores if score >= 80]
            )

            # Count unique topics
            topics = set(draft.get("topic", "") for draft in drafts)
            topics_covered = len(topics)

            # Count total sources
            total_sources = sum(
                len(draft.get("source_articles", [])) for draft in drafts
            )

            return {
                "total_drafts": total_drafts,
                "average_confidence": round(average_confidence, 1),
                "high_confidence_drafts": high_confidence_drafts,
                "topics_covered": topics_covered,
                "total_sources": total_sources,
                "confidence_distribution": {
                    "high": len([s for s in confidence_scores if s >= 80]),
                    "medium": len([s for s in confidence_scores if 60 <= s < 80]),
                    "low": len([s for s in confidence_scores if s < 60]),
                },
            }

        except Exception as e:
            logger.error(f"Error calculating final statistics: {e}")
            return {
                "total_drafts": len(drafts),
                "average_confidence": 0,
                "high_confidence_drafts": 0,
                "topics_covered": 0,
                "total_sources": 0,
            }

    def get_pipeline_status(self) -> Dict[str, Any]:
        """Get current pipeline status"""
        return self.pipeline_status.copy()

    async def get_draft_by_id(self, draft_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific draft by ID from the latest pipeline run"""
        try:
            fact_checked_drafts = self.pipeline_status["results"].get(
                "fact_checked_drafts", []
            )

            for draft in fact_checked_drafts:
                if draft.get("id") == draft_id:
                    return draft

            return None

        except Exception as e:
            logger.error(f"Error getting draft by ID {draft_id}: {e}")
            return None

    async def get_all_drafts(self) -> List[Dict[str, Any]]:
        """Get all drafts from the latest pipeline run"""
        try:
            return self.pipeline_status["results"].get("fact_checked_drafts", [])
        except Exception as e:
            logger.error(f"Error getting all drafts: {e}")
            return []

    async def get_pipeline_summary(self) -> Dict[str, Any]:
        """Get a summary of the latest pipeline run"""
        try:
            results = self.pipeline_status["results"]
            statistics = results.get("statistics", {})

            return {
                "pipeline_status": self.pipeline_status["status"],
                "completion_time": self.pipeline_status.get("end_time"),
                "total_drafts": statistics.get("total_drafts", 0),
                "average_confidence": statistics.get("average_confidence", 0),
                "topics_discovered": len(results.get("discovered_topics", [])),
                "errors": self.pipeline_status.get("errors", []),
            }

        except Exception as e:
            logger.error(f"Error getting pipeline summary: {e}")
            return {"pipeline_status": "error", "error": str(e)}
