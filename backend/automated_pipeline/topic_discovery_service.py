"""
Topic Discovery Service
Discovers the best trending topics from vector chunks in the database
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import os
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema.output_parser import StrOutputParser
import json
import re

logger = logging.getLogger(__name__)


class TopicDiscoveryService:
    """Service for discovering trending topics from stored vector chunks"""

    def __init__(self):
        self.llm = ChatOpenAI(
            model="gpt-3.5-turbo",
            temperature=0.3,
            api_key=os.getenv("OPENAI_API_KEY"),
        )

    async def discover_trending_topics(self, limit: int = 3) -> List[Dict[str, Any]]:
        """
        Discover trending topics from vector chunks in the database

        Args:
            limit: Number of topics to discover (default: 3)

        Returns:
            List of discovered topics with metadata
        """
        try:
            logger.info(f"Starting topic discovery for {limit} topics")

            # Get recent vector chunks from database
            recent_chunks = await self._get_recent_vector_chunks()

            if not recent_chunks:
                logger.warning("No recent vector chunks found")
                # Return some sample topics for testing if no data is available
                return self._get_sample_topics(limit)

            # Analyze chunks to discover trending topics
            trending_topics = await self._analyze_chunks_for_topics(
                recent_chunks, limit
            )

            logger.info(f"Discovered {len(trending_topics)} trending topics")
            return trending_topics

        except Exception as e:
            logger.error(f"Error in topic discovery: {e}")
            return []

    async def _get_recent_vector_chunks(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get most recent vector chunks based on published date"""
        try:
            # Import here to avoid circular imports
            from services.rss_feed_service import RSSFeedService

            try:
                rss_service = RSSFeedService()
                vectorstore = rss_service._get_vectorstore()

                if not vectorstore:
                    logger.warning("Vector store not available")
                    return []
            except Exception as e:
                logger.error(f"Error initializing RSS service: {e}")
                return []

            try:
                # Retrieve a bigger batch (since Pinecone doesn’t support ORDER BY directly)
                docs = vectorstore.similarity_search(" ", k=200)

                chunks = []
                for doc in docs:
                    metadata = doc.metadata
                    published = metadata.get("published")

                    try:
                        published_dt = datetime.fromisoformat(published)
                    except Exception:
                        try:
                            # Handle RSS style dates like "Thu, 04 Sep 2025 13:41:40 +0530"
                            published_dt = datetime.strptime(
                                published, "%a, %d %b %Y %H:%M:%S %z"
                            )
                        except Exception:
                            published_dt = datetime.min

                    chunks.append(
                        {
                            "title": metadata.get("title", "N/A"),
                            "content": doc.page_content,
                            "source": metadata.get("source", "N/A"),
                            "published": published,
                            "url": metadata.get("url", "N/A"),
                            "published_dt": published_dt,
                        }
                    )

                # Sort by most recent published date
                chunks.sort(key=lambda x: x["published_dt"], reverse=True)

                # Return top N
                recent_chunks = chunks[:limit]

                logger.info(f"Retrieved {len(recent_chunks)} most recent chunks from vector database")
                return recent_chunks

            except Exception as e:
                logger.error(f"Error querying vector store: {e}")
                return []

        except Exception as e:
            logger.error(f"Error retrieving vector chunks: {e}")
            return []

    async def _analyze_chunks_for_topics(
        self, chunks: List[Dict[str, Any]], limit: int
    ) -> List[Dict[str, Any]]:
        """Analyze chunks to discover trending topics using LLM"""
        try:
            # Prepare context for LLM analysis
            context_text = self._prepare_chunks_context(chunks)

            # Create prompt for topic discovery
            prompt = (
                """
            You are an expert news editor analyzing recent articles to identify the most trending and newsworthy topics.
            
            RECENT ARTICLES DATA:
            """
                + context_text
                + """
            
            TASK: Identify the top """
                + str(limit)
                + """ most trending, newsworthy, and engaging topics from the articles above.
            
            CRITERIA FOR SELECTION:
            1. Recency: Prefer topics from the most recent articles
            2. Newsworthiness: Topics that are significant, impactful, or trending
            3. Engagement: Topics that would be interesting to readers
            4. Uniqueness: Avoid duplicate or very similar topics
            5. Completeness: Topics that have enough information for a full article
            
            RESPONSE FORMAT (JSON):
            Return a JSON object with this exact structure:
            {
                "topics": [
                    {
                        "topic": "Specific topic title",
                        "relevance_score": 0.95,
                        "recency_score": 0.90,
                        "newsworthiness_score": 0.85,
                        "source_articles": [
                            {
                                "title": "Article title",
                                "source": "Source name",
                                "created_at": "2024-01-15T10:30:00"
                            }
                        ],
                        "key_points": [
                            "Key point 1",
                            "Key point 2",
                            "Key point 3"
                        ],
                        "estimated_confidence": 0.88
                    }
                ]
            }
            
            Return ONLY the JSON response. Do not include any other text.
            """
            )

            # Use LLM to analyze and discover topics
            response = await self.llm.ainvoke(prompt)

            # Parse the response
            response_text = (
                response.content if hasattr(response, "content") else str(response)
            )
            topics_data = self._parse_topics_response(response_text)

            # Sort by combined score and return top topics
            sorted_topics = sorted(
                topics_data.get("topics", []),
                key=lambda x: (
                    x.get("relevance_score", 0) * 0.4
                    + x.get("recency_score", 0) * 0.3
                    + x.get("newsworthiness_score", 0) * 0.3
                ),
                reverse=True,
            )

            return sorted_topics[:limit]

        except Exception as e:
            logger.error(f"Error analyzing chunks for topics: {e}")
            return []

    def _prepare_chunks_context(self, chunks: List[Dict[str, Any]]) -> str:
        """Prepare chunks data as context for LLM analysis"""
        context_parts = []

        for i, chunk in enumerate(chunks[:20]):  # Limit to 20 most recent chunks
            context_parts.append(
                f"""
Article {i + 1}:
Title: {chunk.get('title', 'N/A')}
Source: {chunk.get('source', 'N/A')}
Date: {chunk.get('created_at', 'N/A')}
Content: {chunk.get('content', 'N/A')[:500]}...
URL: {chunk.get('url', 'N/A')}
"""
            )

        return "\n".join(context_parts)

    def _parse_topics_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM response to extract topics data"""
        try:
            # Extract JSON from response
            json_match = re.search(r"\{.*\}", response, re.DOTALL)
            if not json_match:
                logger.error("No JSON found in LLM response")
                return {"topics": []}

            data = json.loads(json_match.group())
            return data

        except json.JSONDecodeError as e:
            logger.error(f"Error parsing JSON response: {e}")
            return {"topics": []}
        except Exception as e:
            logger.error(f"Error parsing topics response: {e}")
            return {"topics": []}

    async def get_topic_analysis(self, topic: str) -> Dict[str, Any]:
        """Get detailed analysis for a specific topic"""
        try:
            # Get chunks related to this topic
            related_chunks = await self._get_chunks_for_topic(topic)

            if not related_chunks:
                return {
                    "topic": topic,
                    "analysis": "No recent data found for this topic",
                    "confidence": 0.0,
                }

            # Analyze the topic
            analysis = await self._analyze_specific_topic(topic, related_chunks)

            return {
                "topic": topic,
                "analysis": analysis,
                "related_chunks_count": len(related_chunks),
                "confidence": min(0.9, len(related_chunks) * 0.1 + 0.5),
            }

        except Exception as e:
            logger.error(f"Error analyzing topic {topic}: {e}")
            return {
                "topic": topic,
                "analysis": f"Error analyzing topic: {str(e)}",
                "confidence": 0.0,
            }

    async def _get_chunks_for_topic(self, topic: str) -> List[Dict[str, Any]]:
        """Get chunks related to a specific topic"""
        try:
            from services.rss_feed_service import RSSFeedService

            try:
                rss_service = RSSFeedService()
                vectorstore = rss_service._get_vectorstore()

                if not vectorstore:
                    logger.warning("Vector store not available")
                    return []
            except Exception as e:
                logger.error(f"Error initializing RSS service: {e}")
                return []

            # Search for chunks related to the topic using similarity search
            try:
                docs = vectorstore.similarity_search(topic, k=10)

                chunks = []
                for doc in docs:
                    metadata = doc.metadata
                    chunks.append(
                        {
                            "title": metadata.get("title", "N/A"),
                            "content": doc.page_content,
                            "source": metadata.get("source", "N/A"),
                            "created_at": metadata.get("scraped_at", "N/A"),
                        }
                    )

                return chunks

            except Exception as e:
                logger.error(f"Error searching vector store for topic {topic}: {e}")
                return []

        except Exception as e:
            logger.error(f"Error getting chunks for topic {topic}: {e}")
            return []

    async def _analyze_specific_topic(
        self, topic: str, chunks: List[Dict[str, Any]]
    ) -> str:
        """Analyze a specific topic using related chunks"""
        try:
            context = self._prepare_chunks_context(chunks)

            prompt = (
                """
            Analyze the following topic: """
                + topic
                + """
            
            RELATED ARTICLES:
            """
                + context
                + """
            
            Provide a comprehensive analysis of this topic including:
            1. Current trends and developments
            2. Key facts and data points
            3. Potential angles for news coverage
            4. Reader interest factors
            
            Keep the analysis concise but informative.
            """
            )

            response = await self.llm.ainvoke(prompt)
            analysis = (
                response.content if hasattr(response, "content") else str(response)
            )

            return analysis

        except Exception as e:
            logger.error(f"Error analyzing specific topic: {e}")
            return f"Error analyzing topic: {str(e)}"

    def _get_sample_topics(self, limit: int) -> List[Dict[str, Any]]:
        """Get sample topics for testing when no real data is available"""
        sample_topics = [
            {
                "topic": "Artificial Intelligence in Healthcare",
                "relevance_score": 0.95,
                "recency_score": 0.90,
                "newsworthiness_score": 0.85,
                "source_articles": [
                    {
                        "title": "AI Revolutionizes Medical Diagnosis",
                        "source": "Tech News",
                        "created_at": "2024-01-15T10:30:00",
                    }
                ],
                "key_points": [
                    "AI is transforming medical diagnosis and treatment",
                    "Machine learning algorithms are improving accuracy",
                    "Healthcare providers are adopting AI solutions rapidly",
                ],
                "estimated_confidence": 0.88,
            },
            {
                "topic": "Climate Change and Renewable Energy",
                "relevance_score": 0.92,
                "recency_score": 0.88,
                "newsworthiness_score": 0.90,
                "source_articles": [
                    {
                        "title": "Renewable Energy Breakthroughs",
                        "source": "Environmental News",
                        "created_at": "2024-01-14T15:20:00",
                    }
                ],
                "key_points": [
                    "Solar and wind energy costs continue to decline",
                    "New battery technologies are improving energy storage",
                    "Governments are increasing renewable energy targets",
                ],
                "estimated_confidence": 0.85,
            },
            {
                "topic": "Cryptocurrency Market Trends",
                "relevance_score": 0.88,
                "recency_score": 0.95,
                "newsworthiness_score": 0.82,
                "source_articles": [
                    {
                        "title": "Bitcoin and Altcoin Market Analysis",
                        "source": "Financial News",
                        "created_at": "2024-01-16T09:15:00",
                    }
                ],
                "key_points": [
                    "Bitcoin price volatility continues to impact markets",
                    "Institutional adoption of cryptocurrency is growing",
                    "Regulatory developments are shaping the industry",
                ],
                "estimated_confidence": 0.80,
            },
        ]

        return sample_topics[:limit]
