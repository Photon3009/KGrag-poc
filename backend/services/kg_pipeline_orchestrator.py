"""
Knowledge Graph Pipeline Orchestrator - Main service for coordinating the entire KG pipeline
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
import logging
import asyncio
from concurrent.futures import ThreadPoolExecutor

from .data_orchestrator import DataOrchestrator
from .data_chunking_service import DataChunkingService
from .llm_graph_transformer import LLMGraphTransformer
from .neo4j_service import Neo4jService

logger = logging.getLogger(__name__)


class KGPipelineOrchestrator:
    """Main orchestrator for the Knowledge Graph pipeline"""

    def __init__(self):
        # Initialize all services
        self.data_orchestrator = DataOrchestrator()
        self.chunking_service = DataChunkingService(chunk_size=1000, chunk_overlap=200)
        self.llm_transformer = LLMGraphTransformer()
        self.neo4j_service = Neo4jService()

        # Pipeline status
        self.pipeline_status = {
            "status": "idle",
            "current_step": None,
            "progress": 0,
            "total_steps": 5,
            "start_time": None,
            "end_time": None,
            "errors": [],
            "results": {},
        }

    def run_full_pipeline(self, topic: str = None, days: int = 7) -> Dict[str, Any]:
        """Run the complete KG pipeline"""
        try:
            # Reset pipeline status
            self._reset_pipeline_status()
            self.pipeline_status["status"] = "running"
            self.pipeline_status["start_time"] = datetime.now().isoformat()

            # Step 1: Fetch data from all sources
            self._update_pipeline_status("fetching_data", 1)
            logger.info("Step 1: Fetching data from all sources")
            all_data = self.data_orchestrator.fetch_all_data_for_topic(days)

            if "error" in all_data:
                raise Exception(f"Data fetching failed: {all_data['error']}")

            self.pipeline_status["results"]["data_fetch"] = {
                "status": "success",
                "sources": list(all_data.get("sources", {}).keys()),
                "summary": all_data.get("summary", {}),
            }

            # Step 2: Chunk the data
            self._update_pipeline_status("chunking_data", 2)
            logger.info("Step 2: Chunking data into documents")
            documents = self.chunking_service.chunk_all_data(all_data)

            self.pipeline_status["results"]["data_chunking"] = {
                "status": "success",
                "total_documents": len(documents),
                "document_types": self._get_document_type_counts(documents),
            }

            # Step 3: Transform to graph documents
            self._update_pipeline_status("transforming_to_graph", 3)
            logger.info("Step 3: Transforming documents to graph documents")
            graph_documents = self.llm_transformer.transform_to_graph_documents(
                documents
            )

            # Get transformation statistics
            transform_stats = self.llm_transformer.get_entity_statistics(
                graph_documents
            )

            self.pipeline_status["results"]["graph_transformation"] = {
                "status": "success",
                "total_graph_documents": len(graph_documents),
                "statistics": transform_stats,
            }

            # Step 4: Add to Neo4j
            self._update_pipeline_status("adding_to_neo4j", 4)
            logger.info("Step 4: Adding graph documents to Neo4j")
            neo4j_results = self.neo4j_service.add_graph_documents(graph_documents)

            self.pipeline_status["results"]["neo4j_insertion"] = {
                "status": "success",
                "results": neo4j_results,
            }

            # Step 5: Setup indexes
            self._update_pipeline_status("setting_up_indexes", 5)
            logger.info("Step 5: Setting up Neo4j indexes")
            index_results = self.neo4j_service.setup_indexes()

            self.pipeline_status["results"]["index_setup"] = {
                "status": "success",
                "results": index_results,
            }

            # Pipeline completed successfully
            self.pipeline_status["status"] = "completed"
            self.pipeline_status["end_time"] = datetime.now().isoformat()
            self.pipeline_status["progress"] = 100

            # Get final graph statistics
            final_stats = self.neo4j_service.get_graph_statistics()
            self.pipeline_status["results"]["final_statistics"] = final_stats

            logger.info("KG Pipeline completed successfully")
            return self.pipeline_status

        except Exception as e:
            logger.error(f"KG Pipeline failed: {str(e)}")
            self.pipeline_status["status"] = "failed"
            self.pipeline_status["end_time"] = datetime.now().isoformat()
            self.pipeline_status["errors"].append(str(e))
            return self.pipeline_status

    def run_pipeline_step(self, step: str, **kwargs) -> Dict[str, Any]:
        """Run a specific pipeline step"""
        try:
            if step == "fetch_data":
                return self._run_fetch_data_step(**kwargs)
            elif step == "chunk_data":
                return self._run_chunk_data_step(**kwargs)
            elif step == "transform_graph":
                return self._run_transform_graph_step(**kwargs)
            elif step == "add_to_neo4j":
                return self._run_add_to_neo4j_step(**kwargs)
            elif step == "setup_indexes":
                return self._run_setup_indexes_step(**kwargs)
            else:
                raise ValueError(f"Unknown pipeline step: {step}")

        except Exception as e:
            logger.error(f"Pipeline step {step} failed: {str(e)}")
            return {"status": "failed", "error": str(e)}

    def _run_fetch_data_step(self, days: int = 7) -> Dict[str, Any]:
        """Run data fetching step"""
        all_data = self.data_orchestrator.fetch_all_data_for_topic(days)
        return {
            "status": "success",
            "data": all_data,
            "sources": list(all_data.get("sources", {}).keys()),
        }

    def _run_chunk_data_step(self, all_data: Dict[str, Any]) -> Dict[str, Any]:
        """Run data chunking step"""
        documents = self.chunking_service.chunk_all_data(all_data)
        return {
            "status": "success",
            "documents": documents,
            "total_documents": len(documents),
            "document_types": self._get_document_type_counts(documents),
        }

    def _run_transform_graph_step(self, documents: List) -> Dict[str, Any]:
        """Run graph transformation step"""
        graph_documents = self.llm_transformer.transform_to_graph_documents(documents)
        stats = self.llm_transformer.get_entity_statistics(graph_documents)
        return {
            "status": "success",
            "graph_documents": graph_documents,
            "statistics": stats,
        }

    def _run_add_to_neo4j_step(self, graph_documents: List) -> Dict[str, Any]:
        """Run Neo4j insertion step"""
        results = self.neo4j_service.add_graph_documents(graph_documents)
        return {"status": "success", "results": results}

    def _run_setup_indexes_step(self) -> Dict[str, Any]:
        """Run index setup step"""
        results = self.neo4j_service.setup_indexes()
        return {"status": "success", "results": results}

    def get_pipeline_status(self) -> Dict[str, Any]:
        """Get current pipeline status"""
        return self.pipeline_status.copy()

    def get_graph_statistics(self) -> Dict[str, Any]:
        """Get current graph statistics"""
        try:
            return self.neo4j_service.get_graph_statistics()
        except Exception as e:
            logger.error(f"Error getting graph statistics: {str(e)}")
            return {"error": str(e)}

    def search_graph(self, query: str, limit: int = 10) -> Dict[str, Any]:
        """Search the knowledge graph"""
        try:
            entities = self.neo4j_service.search_entities(query, limit)
            return {
                "status": "success",
                "query": query,
                "entities_found": len(entities),
                "entities": entities,
            }
        except Exception as e:
            logger.error(f"Error searching graph: {str(e)}")
            return {"status": "failed", "error": str(e)}

    def get_topic_analysis(self, topic: str) -> Dict[str, Any]:
        """Get analysis for a specific topic"""
        try:
            analysis = self.neo4j_service.get_topic_analysis(topic)
            return {"status": "success", "analysis": analysis}
        except Exception as e:
            logger.error(f"Error getting topic analysis: {str(e)}")
            return {"status": "failed", "error": str(e)}

    def clear_graph(self) -> Dict[str, Any]:
        """Clear the entire knowledge graph"""
        try:
            results = self.neo4j_service.clear_database()
            return {"status": "success", "results": results}
        except Exception as e:
            logger.error(f"Error clearing graph: {str(e)}")
            return {"status": "failed", "error": str(e)}

    def _reset_pipeline_status(self):
        """Reset pipeline status"""
        self.pipeline_status = {
            "status": "idle",
            "current_step": None,
            "progress": 0,
            "total_steps": 5,
            "start_time": None,
            "end_time": None,
            "errors": [],
            "results": {},
        }

    def _update_pipeline_status(self, current_step: str, step_number: int):
        """Update pipeline status"""
        self.pipeline_status["current_step"] = current_step
        self.pipeline_status["progress"] = int(
            (step_number / self.pipeline_status["total_steps"]) * 100
        )

    def _get_document_type_counts(self, documents: List) -> Dict[str, int]:
        """Get counts of different document types"""
        type_counts = {}
        for doc in documents:
            chunk_type = doc.metadata.get("chunk_type", "unknown")
            type_counts[chunk_type] = type_counts.get(chunk_type, 0) + 1
        return type_counts

    def get_entity_relationships(
        self, entity_id: str, depth: int = 2
    ) -> Dict[str, Any]:
        """Get relationships for a specific entity"""
        try:
            relationships = self.neo4j_service.get_entity_relationships(
                entity_id, depth
            )
            return {"status": "success", "relationships": relationships}
        except Exception as e:
            logger.error(f"Error getting entity relationships: {str(e)}")
            return {"status": "failed", "error": str(e)}

    def close(self):
        """Close all services"""
        try:
            self.neo4j_service.close()
        except Exception as e:
            logger.error(f"Error closing services: {str(e)}")
