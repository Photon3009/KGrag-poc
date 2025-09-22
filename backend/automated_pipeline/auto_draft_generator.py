"""
Automated Draft Generator
Generates editorial drafts for discovered topics with confidence scoring
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
import os
import uuid
import re
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema.output_parser import StrOutputParser

logger = logging.getLogger(__name__)


class AutoDraftGenerator:
    """Service for automatically generating editorial drafts for discovered topics"""

    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            temperature=0.2,
            api_key=os.getenv("OPENAI_API_KEY"),
        )

    async def generate_drafts_for_topics(
        self, topics: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Generate editorial drafts for a list of discovered topics

        Args:
            topics: List of discovered topics with metadata

        Returns:
            List of generated drafts with confidence scores
        """
        try:
            logger.info(f"Generating drafts for {len(topics)} topics")

            generated_drafts = []

            for topic_data in topics:
                try:
                    draft = await self._generate_single_draft(topic_data)
                    if draft:
                        generated_drafts.append(draft)
                        logger.info(
                            f"Generated draft for topic: {topic_data.get('topic', 'Unknown')}"
                        )
                except Exception as e:
                    logger.error(
                        f"Error generating draft for topic {topic_data.get('topic', 'Unknown')}: {e}"
                    )
                    continue

            logger.info(f"Successfully generated {len(generated_drafts)} drafts")
            return generated_drafts

        except Exception as e:
            logger.error(f"Error in batch draft generation: {e}")
            return []

    async def _generate_single_draft(
        self, topic_data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Generate a single draft for a topic"""
        try:
            topic = topic_data.get("topic", "")
            source_articles = topic_data.get("source_articles", [])
            key_points = topic_data.get("key_points", [])

            if not topic:
                logger.warning("No topic provided for draft generation")
                return None

            # Get context for the topic
            context = await self._get_topic_context(topic, source_articles)

            # Generate the draft content
            draft_content = await self._generate_draft_content(
                topic, context, key_points
            )

            # Calculate confidence score
            confidence_score = self._calculate_confidence_score(
                topic_data, context, draft_content
            )

            # Create draft object
            draft = {
                "id": str(uuid.uuid4()),
                "topic": topic,
                "content": draft_content,
                "confidence_score": confidence_score,
                "source_articles": source_articles,
                "key_points": key_points,
                "context_summary": {
                    "rss_articles": len(source_articles),
                    "kg_nodes": context.get("total_kg_nodes", 0),
                    "unique_sources": len(
                        set(article.get("source", "") for article in source_articles)
                    ),
                },
                "article_extraction_stats": context.get("article_extraction_stats", []),
                "created_at": datetime.now().isoformat(),
                "status": "auto_generated",
                "version": 1,
            }

            return draft

        except Exception as e:
            logger.error(f"Error generating single draft: {e}")
            return None

    async def _get_topic_context(
        self, topic: str, source_articles: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Get comprehensive context for a topic"""
        try:
            # Get RSS articles context
            rss_context = self._prepare_rss_context(source_articles)

            # Skip KG context processing in automated pipeline
            # kg_context = await self._get_kg_context(topic)

            # Compute extraction stats from vector store for this topic
            article_extraction_stats = []
            try:
                from services.rss_feed_service import RSSFeedService

                rss_service = RSSFeedService()
                vectorstore = rss_service._get_vectorstore()
                if vectorstore:
                    docs = vectorstore.similarity_search(topic, k=20)
                    per_article: Dict[str, Dict[str, Any]] = {}
                    for d in docs:
                        md = d.metadata or {}
                        url_key = md.get("url")
                        key = (
                            url_key
                            if url_key
                            else f"{md.get('source','N/A')}|{md.get('title','N/A')}"
                        )
                        if key not in per_article:
                            per_article[key] = {
                                "source": md.get("source", "N/A"),
                                "title": md.get("title", "N/A"),
                                "url": md.get("url", ""),
                                "extracted_chars": 0,
                                "chunks": 0,
                            }
                        per_article[key]["extracted_chars"] += len(d.page_content or "")
                        per_article[key]["chunks"] += 1
                    article_extraction_stats = list(per_article.values())
            except Exception as e:
                logger.warning(f"Error computing article extraction stats: {e}")

            return {
                "rss_context": rss_context,
                "kg_context": None,  # Skip KG context in automated pipeline
                "total_rss_articles": len(source_articles),
                "total_kg_nodes": 0,  # No KG processing in automated pipeline
                "article_extraction_stats": article_extraction_stats,
            }

        except Exception as e:
            logger.error(f"Error getting topic context: {e}")
            return {
                "rss_context": "",
                "kg_context": None,  # Skip KG context in automated pipeline
                "total_rss_articles": 0,
                "total_kg_nodes": 0,  # No KG processing in automated pipeline
                "article_extraction_stats": [],
            }

    def _prepare_rss_context(self, source_articles: List[Dict[str, Any]]) -> str:
        """Prepare RSS articles as context"""
        if not source_articles:
            return (
                "No relevant articles found. Using general knowledge about the topic."
            )

        context_parts = []
        for i, article in enumerate(source_articles):
            context_parts.append(
                f"""
Article {i + 1}:
Title: {article.get('title', 'N/A')}
Source: {article.get('source', 'N/A')}
Date: {article.get('created_at', 'N/A')}
"""
            )

        return "\n".join(context_parts)

    # Commented out KG context method - not needed in automated pipeline
    # async def _get_kg_context(self, topic: str) -> Dict[str, Any]:
    #     """Get Knowledge Graph context for the topic"""
    #     try:
    #         from services.neo4j_service import Neo4jService

    #         neo4j_service = Neo4jService()

    #         # Search for relevant KG entities
    #         entities = neo4j_service.search_entities(topic, limit=10)

    #         if entities:
    #             return {
    #                 "entities": entities,
    #                 "context": f"Found {len(entities)} relevant entities in knowledge graph",
    #             }
    #         else:
    #             return {
    #                 "entities": [],
    #                 "context": "No relevant knowledge graph data found",
    #             }

    #     except Exception as e:
    #         logger.error(f"Error getting KG context: {e}")
    #         return {"entities": [], "context": "Error retrieving knowledge graph data"}

    async def _generate_draft_content(
        self, topic: str, context: Dict[str, Any], key_points: List[str]
    ) -> str:
        """Generate the actual draft content using LLM"""
        try:
            rss_context = context.get("rss_context", "")
            # Skip KG context in automated pipeline
            # kg_context = context.get("kg_context", "")

            # Create comprehensive prompt for draft generation
            key_points_text = (
                "\n".join(f"- {point}" for point in key_points)
                if key_points
                else "No specific key points provided"
            )
            # Skip KG context text in automated pipeline
            # kg_context_text = kg_context.get(
            #     "context", "No knowledge graph data available"
            # )

            prompt = (
                """
            You are an expert editorial writer. Write a comprehensive, engaging news article about: """
                + topic
                + """
            
            SOURCE MATERIAL - USE ONLY THESE PROVIDED SOURCES:
            
            RSS ARTICLES CONTEXT:
            """
                + rss_context
                + """
            
            KEY POINTS TO COVER:
            """
                + key_points_text
                + """
            
            CRITICAL INSTRUCTIONS:
            - If source material is available, use ONLY the information provided in the sources above
            - If no source material is available, you may use your general knowledge about the topic
            - DO NOT make assumptions, inferences, or add information not explicitly stated
            - If the provided sources don't contain enough information, acknowledge this limitation
            - Focus on the most recent and relevant information
            
            VECTOR CHUNK VERIFICATION REQUIREMENTS:
            - Before using any information, VERIFY that it's relevant to the topic """
                + topic
                + """
            - Cross-check that the information is consistent and accurate
            - Only use information that directly relates to the topic
            - If information seems irrelevant, DO NOT use it
            
            ARTICLE REQUIREMENTS:
            - Write in a professional, journalistic style
            - Start with a compelling headline and lead paragraph
            - Structure with clear sections and proper paragraphs
            - Include ONLY facts and data points from the provided sources
            - Make it engaging and informative for readers
            - Aim for 600-1000 words
            - Use proper news article formatting (no bullet points, proper paragraphs)
            - Write in third person, objective tone
            - End with a strong conclusion
            - If information is incomplete, acknowledge this in the article
            
            Write ONLY the article content. Do not include any metadata, response formatting, or additional commentary. Start directly with the headline and article content.
            """
            )

            # Generate content using LLM
            response = await self.llm.ainvoke(prompt)
            content = (
                response.content if hasattr(response, "content") else str(response)
            )

            # Clean the content
            cleaned_content = self._clean_draft_content(content)

            return cleaned_content

        except Exception as e:
            logger.error(f"Error generating draft content: {e}")
            return f"Error generating content for topic '{topic}': {str(e)}"

    def _clean_draft_content(self, content: str) -> str:
        """Clean and format the generated draft content"""
        try:
            # Remove any technical references or metadata
            lines = content.split("\n")
            cleaned_lines = []

            for line in lines:
                line = line.strip()
                # Skip lines that look like metadata or technical references
                if (
                    line.startswith("Title:")
                    or line.startswith("Source:")
                    or line.startswith("Date:")
                    or line.startswith("URL:")
                    or line.startswith("Article")
                    and ":" in line
                ):
                    continue
                cleaned_lines.append(line)

            # Join lines and clean up extra whitespace
            cleaned_content = "\n".join(cleaned_lines)
            cleaned_content = re.sub(
                r"\n\s*\n\s*\n", "\n\n", cleaned_content
            )  # Remove excessive line breaks

            return cleaned_content.strip()

        except Exception as e:
            logger.error(f"Error cleaning draft content: {e}")
            return content

    def _calculate_confidence_score(
        self, topic_data: Dict[str, Any], context: Dict[str, Any], content: str
    ) -> float:
        """Calculate confidence same as manual flow (backend/main.py.calculate_confidence_score)."""
        try:
            extraction_stats: List[Dict[str, Any]] = context.get(
                "article_extraction_stats", []
            )

            rss_articles: List[Dict[str, Any]] = []
            if extraction_stats:
                for a in extraction_stats:
                    url = (a.get("url") or a.get("title") or "").strip()
                    length = int(a.get("extracted_chars", 0))
                    if url:
                        rss_articles.append(
                            {
                                "url": url,
                                # synthesize content string to reflect extracted volume
                                "content": (
                                    ("x" * min(length, 10000)) if length > 0 else ""
                                ),
                            }
                        )
            else:
                # Fallback to provided source_articles
                for art in topic_data.get("source_articles", []):
                    url = (art.get("url") or art.get("title") or "").strip()
                    if url:
                        rss_articles.append({"url": url, "content": ""})

            combined_context = {"rss_articles": rss_articles}
            score = self._calculate_confidence_score_internal(combined_context)
            return float(score)

        except Exception as e:
            logger.error(f"Error calculating confidence score: {e}")
            return 50.0  # Default moderate confidence

    def _calculate_confidence_score_internal(
        self, combined_context: Dict[str, Any]
    ) -> float:
        """
        Calculate confidence score based on source diversity and content quality
        (Copied from backend/main.py to avoid circular imports)

        Factors:
        1. Number of unique RSS article sources
        2. Total amount of content available
        3. Source diversity (different domains/sources)
        """
        try:
            rss_articles = combined_context.get("rss_articles", [])

            # Base score starts at 0
            confidence = 0.0

            # Factor 1: RSS Article Source Diversity (0-40 points)
            if rss_articles:
                unique_sources = set()
                for article in rss_articles:
                    source = article.get("url", "").strip()
                    if source:
                        unique_sources.add(source.lower())

                source_diversity_score = min(
                    len(unique_sources) * 8, 40
                )  # Max 40 points
                confidence += source_diversity_score

                # Bonus for having multiple articles from different sources
                if len(unique_sources) > 1:
                    confidence += min(len(rss_articles) * 2, 10)  # Max 10 bonus points

            # Factor 2: Content Quality Indicators (0-20 points)
            total_content_length = 0
            for article in rss_articles:
                content = article.get("content", "")
                if content:
                    total_content_length += len(content)

            # Quality score based on content length (more content = higher confidence)
            if total_content_length > 0:
                quality_score = min(total_content_length / 1000, 20)  # Max 20 points
                confidence += quality_score

            # Normalize to 0-100 scale (now max possible is 70 points)
            confidence = min(confidence, 100.0)

            return round(confidence, 1)

        except Exception as e:
            logger.error(f"Error calculating confidence score: {e}")
            return 0.0

    # Commented out fact-checking method - not needed in automated pipeline
    # async def enhance_draft_with_fact_checking(
    #     self, draft: Dict[str, Any]
    # ) -> Dict[str, Any]:
    #     """Enhance draft with fact-checking results"""
    #     try:
    #         # Import here to avoid circular imports
    #         from main import perform_fact_check

    #         # Prepare KG context for fact-checking
    #         kg_context = await self._get_kg_context(draft["topic"])

    #         if kg_context.get("entities"):
    #             # Create KG context string for fact-checking
    #             kg_context_parts = []
    #             for entity in kg_context["entities"]:
    #                 props = (
    #                     entity.get("properties", {}) if isinstance(entity, dict) else {}
    #                 )
    #                 value = entity.get("value") or props.get("value", "N/A")
    #                 timestamp = entity.get("timestamp") or props.get("timestamp", "N/A")
    #                 kg_context_parts.append(
    #                     f"Entity: {entity.get('id', 'N/A')} (Type: {entity.get('type', 'N/A')}) - Value: {value} - Timestamp: {timestamp}"
    #                 )
    #             kg_context_str = "\n".join(kg_context_parts)

    #             logger.info(
    #                 f"🔍 Fact-checking draft '{draft['topic']}' with {len(kg_context['entities'])} KG entities"
    #             )
    #             logger.info(f"📊 KG Context: {kg_context_str[:200]}...")

    #             # Perform fact-checking
    #             fact_check_result = await perform_fact_check(
    #                 draft["content"], draft["topic"], kg_context_str
    #             )

    #             logger.info(
    #                 f"✅ Fact-check result: has_kg_data={fact_check_result.get('has_kg_data')}, discrepancies={len(fact_check_result.get('discrepancies', []))}"
    #             )

    #             # Add fact-check results to draft and include KG context used
    #             if isinstance(fact_check_result, dict):
    #                 fact_check_result["kg_context"] = kg_context_str
    #             draft["fact_check_result"] = fact_check_result

    #             # Adjust confidence score based on fact-check results
    #             if fact_check_result.get("has_kg_data", False):
    #                 if fact_check_result.get("discrepancies", []):
    #                     # Reduce confidence if discrepancies found
    #                     draft["confidence_score"] = max(
    #                         0, draft["confidence_score"] - 10
    #                     )
    #                 else:
    #                     # Increase confidence if no discrepancies
    #                     draft["confidence_score"] = min(
    #                         100, draft["confidence_score"] + 5
    #                     )
    #         else:
    #             # Ensure UI always sees a fact_check_result, even without KG
    #             draft["fact_check_result"] = {
    #                 "has_kg_data": False,
    #                 "discrepancies": [],
    #                 "notes": "No KG data available for this topic",
    #             }

    #         return draft

    #     except Exception as e:
    #         logger.error(f"Error enhancing draft with fact-checking: {e}")
    #         return draft
