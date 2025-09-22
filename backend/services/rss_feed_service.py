"""
RSS Feed Service for scraping and vector storage - Windows Compatible
"""

import os
import asyncio
import feedparser
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging
import requests
from bs4 import BeautifulSoup
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig, BrowserConfig
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone, ServerlessSpec

logger = logging.getLogger(__name__)


class RSSFeedService:
    """
    Service for RSS feed processing, scraping, and vector storage
    """

    def __init__(self):
        self.pinecone_api_key = os.getenv("PINECONE_API_KEY")
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.index_name = "rss-articles-index"

        # Initialize components
        self._initialize_pinecone()
        self._initialize_embeddings()
        self._initialize_text_splitter()

    def _initialize_pinecone(self):
        """Initialize Pinecone client and index"""
        if not self.pinecone_api_key:
            logger.warning("PINECONE_API_KEY not found. Vector storage will not work.")
            return

        try:
            self.pc = Pinecone(api_key=self.pinecone_api_key)

            # Create index if it doesn't exist
            if self.index_name not in self.pc.list_indexes().names():
                self.pc.create_index(
                    name=self.index_name,
                    dimension=1536,  # OpenAI text-embedding-3-small dimension
                    metric="cosine",
                    spec=ServerlessSpec(cloud="aws", region="us-east-1"),
                )
                logger.info(f"Created Pinecone index: {self.index_name}")
            else:
                logger.info(f"Using existing Pinecone index: {self.index_name}")

        except Exception as e:
            logger.error(f"Failed to initialize Pinecone: {e}")
            self.pc = None

    def _initialize_embeddings(self):
        """Initialize OpenAI embeddings"""
        if not self.openai_api_key:
            logger.warning("OPENAI_API_KEY not found. Embeddings will not work.")
            return

        try:
            self.embeddings = OpenAIEmbeddings(
                model="text-embedding-3-small", openai_api_key=self.openai_api_key
            )
            logger.info("Initialized OpenAI embeddings")
        except Exception as e:
            logger.error(f"Failed to initialize embeddings: {e}")
            self.embeddings = None

    def _initialize_text_splitter(self):
        """Initialize text splitter for chunking"""
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500, chunk_overlap=50
        )
        logger.info("Initialized text splitter")

    def _get_vectorstore(self):
        """Get or create vector store"""
        if not self.pc or not self.embeddings:
            return None

        try:
            return PineconeVectorStore.from_existing_index(
                self.index_name, self.embeddings
            )
        except Exception as e:
            logger.error(f"Failed to get vector store: {e}")
            return None

    def parse_rss_feed(self, url: str) -> List[Dict[str, Any]]:
        """
        Parse an RSS feed and return article information
        """
        try:
            feed = feedparser.parse(url)
            if feed.bozo:
                logger.warning(f"Failed to parse RSS feed {url}: {feed.bozo_exception}")
                return []

            articles = []
            for entry in feed.entries:
                article = {
                    "url": entry.get("link", ""),
                    "title": entry.get("title", ""),
                    "summary": entry.get("summary", ""),
                    "published": entry.get("published", ""),
                    "source": url,
                    "parsed_at": datetime.now().isoformat(),
                }
                articles.append(article)

            logger.info(f"Parsed {len(articles)} articles from {url}")
            return articles

        except Exception as e:
            logger.error(f"Error parsing RSS feed {url}: {e}")
            return []

    def scrape_with_requests(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Fallback scraping using requests and BeautifulSoup
        """
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
                "Accept-Encoding": "gzip, deflate",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1",
            }

            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.content, "html.parser")

            # Extract title
            title = ""
            title_tag = soup.find("title")
            if title_tag:
                title = title_tag.get_text(strip=True)

            # Extract main content (try common article selectors)
            content = ""
            content_selectors = [
                "article",
                ".article-content",
                ".post-content",
                ".entry-content",
                ".content",
                "main",
                '[role="main"]',
                ".story-body",
                ".article-body",
            ]

            for selector in content_selectors:
                content_elem = soup.select_one(selector)
                if content_elem:
                    # Remove script and style elements
                    for script in content_elem(["script", "style"]):
                        script.decompose()
                    content = content_elem.get_text(strip=True, separator=" ")
                    break

            # If no specific content found, get all paragraph text
            if not content:
                paragraphs = soup.find_all("p")
                content = " ".join([p.get_text(strip=True) for p in paragraphs])

            if content:
                return {
                    "url": url,
                    "title": title,
                    "content": content,
                    "scraped_at": datetime.now().isoformat(),
                    "method": "requests",
                }
            else:
                return None

        except Exception as e:
            logger.error(f"Requests scraping failed for {url}: {e}")
            return None

    async def scrape_article(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Scrape a single article with improved Windows compatibility
        """
        try:
            # First, try the simple requests method
            requests_result = self.scrape_with_requests(url)
            if requests_result:
                logger.info(f"Successfully scraped {url} using requests")
                return requests_result

            # If requests fails, try Crawl4AI with Windows-specific settings
            logger.info(f"Attempting Crawl4AI for {url}")

            # Windows-specific browser configuration
            browser_configs = [
                # Try with explicit Windows settings
                BrowserConfig(
                    headless=True,
                    browser_type="chromium",
                    use_managed_browser=True,  # Use managed browser if available
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                    },
                ),
                # Fallback to simpler config
                BrowserConfig(headless=True, browser_type="chromium"),
            ]

            for i, browser_cfg in enumerate(browser_configs):
                try:
                    logger.info(
                        f"Attempting to scrape {url} with Crawl4AI config {i+1}"
                    )

                    # Set asyncio policy for Windows
                    if os.name == "nt":  # Windows
                        asyncio.set_event_loop_policy(
                            asyncio.WindowsProactorEventLoopPolicy()
                        )

                    crawler_cfg = CrawlerRunConfig(
                        wait_for="networkidle",
                        timeout=30000,  # 30 seconds timeout
                        delay_before_return_html=2000,  # 2 seconds delay
                    )

                    async with AsyncWebCrawler(config=browser_cfg) as crawler:
                        result = await crawler.arun(url=url, config=crawler_cfg)

                        if result and result.markdown:
                            return {
                                "url": url,
                                "title": (
                                    result.metadata.get("title")
                                    if result.metadata
                                    else ""
                                ),
                                "content": result.markdown,
                                "scraped_at": datetime.now().isoformat(),
                                "method": "crawl4ai",
                            }

                except Exception as config_error:
                    logger.warning(
                        f"Crawl4AI config {i+1} failed for {url}: {str(config_error)}"
                    )
                    continue

            # If all methods fail, return a basic response
            logger.warning(f"All scraping methods failed for {url}")
            return {
                "url": url,
                "title": "Content unavailable",
                "content": f"Unable to scrape content from {url}. Please visit the link directly.",
                "scraped_at": datetime.now().isoformat(),
                "error": "All scraping methods failed",
            }

        except Exception as e:
            logger.error(f"Critical error scraping {url}: {e}")
            return {
                "url": url,
                "title": "Scraping error",
                "content": f"Error occurred while scraping {url}: {str(e)}",
                "scraped_at": datetime.now().isoformat(),
                "error": str(e),
            }

    async def select_best_rss_articles(
        self,
        articles: List[Dict[str, Any]],
        max_articles: int = 5,
        use_llm_selection: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Select the best n articles from RSS feed articles using LLM-based selection
        """
        if not articles:
            return []

        if len(articles) <= max_articles:
            logger.info(f"Only {len(articles)} articles found, returning all")
            return articles

        if not use_llm_selection:
            logger.info("LLM selection disabled, using first n articles")
            return articles[:max_articles]

        try:
            # Prepare article titles and sources for LLM selection
            article_list = []
            for i, article in enumerate(articles):
                article_list.append(
                    {
                        "index": i,
                        "title": article.get("title", ""),
                        "source": article.get("source", ""),
                        "url": article.get("url", ""),
                    }
                )

            # Create prompt for LLM to select best diverse articles
            from langchain_openai import ChatOpenAI
            from langchain_core.prompts import ChatPromptTemplate

            llm = ChatOpenAI(
                model="gpt-3.5-turbo", temperature=0.1, api_key=self.openai_api_key
            )

            prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        """You are an expert content curator for RSS feeds. Your task is to select the best {max_articles} articles from a list of RSS feed articles.

Selection Criteria:
1. Relevance: Articles should be newsworthy and informative
2. Diversity: Select articles that cover different topics and perspectives
3. Quality: Prefer articles from reputable sources
4. Recency: Prefer more recent articles when possible
5. Balance: Ensure a good mix of different types of content

Return ONLY a JSON array of the selected article indices (0-based), no other text.""",
                    ),
                    (
                        "human",
                        """Select the best {max_articles} diverse articles from these RSS feed articles:

{article_list}

Return the indices as a JSON array, e.g., [0, 3, 7, 12, 15]""",
                    ),
                ]
            )

            chain = prompt | llm

            # Format article list for the prompt
            article_list_text = "\n".join(
                [
                    f"{i}. {article['title']} (Source: {article['source']})"
                    for i, article in enumerate(article_list)
                ]
            )

            response = await chain.ainvoke(
                {"max_articles": max_articles, "article_list": article_list_text}
            )

            # Parse the LLM response
            import json
            import re

            # Extract JSON array from response
            json_match = re.search(r"\[[\d,\s]+\]", response.content)
            if json_match:
                selected_indices = json.loads(json_match.group())
                logger.info(f"LLM selected RSS article indices: {selected_indices}")

                # Return selected articles
                selected_articles = []
                for idx in selected_indices:
                    if 0 <= idx < len(articles):
                        selected_articles.append(articles[idx])

                logger.info(
                    f"Selected {len(selected_articles)} best articles out of {len(articles)} RSS articles"
                )
                return selected_articles
            else:
                logger.warning(
                    "Could not parse LLM response, falling back to first n articles"
                )
                return articles[:max_articles]

        except Exception as e:
            logger.error(f"Error in LLM-based RSS article selection: {e}")
            # Fallback to first n articles
            return articles[:max_articles]

    async def scrape_articles(
        self,
        articles: List[Dict[str, Any]],
        max_articles: int = 5,
        use_llm_selection: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Scrape multiple articles with improved error handling and LLM-based selection
        """
        # First, select the best articles using LLM
        selected_articles = await self.select_best_rss_articles(
            articles, max_articles, use_llm_selection
        )

        scraped_articles = []

        for i, article in enumerate(selected_articles, 1):
            logger.info(
                f"Scraping article {i}/{len(selected_articles)}: {article['url']}"
            )

            scraped = await self.scrape_article(article["url"])
            if scraped:
                # Merge with original article data
                scraped.update({k: v for k, v in article.items() if k not in scraped})
                scraped_articles.append(scraped)
                logger.info(f"Successfully scraped: {scraped['title'][:50]}...")
            else:
                logger.warning(f"Failed to scrape article: {article['url']}")

            # Add a small delay between requests to be respectful
            await asyncio.sleep(1)

        return scraped_articles

    def store_articles_in_vector_db(
        self, articles: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Store articles in vector database with embeddings
        """
        if not self.embeddings:
            return {"error": "Embeddings not available"}

        vectorstore = self._get_vectorstore()
        if not vectorstore:
            return {"error": "Vector store not available"}

        try:
            total_chunks = 0
            stored_articles = 0

            for article in articles:
                if not article.get("content") or article.get("error"):
                    logger.warning(
                        f"Skipping article with no content or error: {article['url']}"
                    )
                    continue

                # Create documents with metadata
                docs = self.text_splitter.create_documents(
                    [article["content"]],
                    metadatas=[
                        {
                            "url": article["url"],
                            "title": article["title"],
                            "source": article["source"],
                            "published": article.get("published", ""),
                            "scraped_at": article.get("scraped_at", ""),
                            "method": article.get("method", "unknown"),
                        }
                    ],
                )

                # Store in vector database
                vectorstore.add_documents(docs)
                total_chunks += len(docs)
                stored_articles += 1

                logger.info(f"Stored {len(docs)} chunks for {article['url']}")

            return {
                "success": True,
                "stored_articles": stored_articles,
                "total_chunks": total_chunks,
                "message": f"Successfully stored {stored_articles} articles with {total_chunks} chunks",
            }

        except Exception as e:
            logger.error(f"Error storing articles in vector DB: {e}")
            return {"error": str(e)}

    def search_articles(
        self, query: str, top_k: int = 5, similarity_threshold: float = 0.3
    ) -> List[Dict[str, Any]]:
        """
        Search articles using semantic similarity with score threshold
        """
        if not self.embeddings:
            return []

        vectorstore = self._get_vectorstore()
        if not vectorstore:
            return []

        try:
            # Use similarity_search_with_score to get similarity scores
            results = vectorstore.similarity_search_with_score(query, k=top_k)

            formatted_results = []
            for doc, score in results:
                # Only include results above the similarity threshold
                if score >= similarity_threshold:
                    formatted_results.append(
                        {
                            "content": doc.page_content,
                            "metadata": doc.metadata,
                            "title": doc.metadata.get("title", ""),
                            "source": doc.metadata.get("source", ""),
                            "method": doc.metadata.get("method", "unknown"),
                            "url": doc.metadata.get("url", ""),
                            "similarity_score": round(
                                score, 3
                            ),  # Round to 3 decimal places
                        }
                    )
                else:
                    logger.info(
                        f"Article '{doc.metadata.get('title', 'Unknown')}' below similarity threshold: {score:.3f} < {similarity_threshold}"
                    )

            logger.info(
                f"Found {len(formatted_results)} articles above similarity threshold {similarity_threshold}"
            )
            return formatted_results

        except Exception as e:
            logger.error(f"Error searching articles: {e}")
            return []

    async def select_best_articles(
        self,
        query: str,
        top_k: int = 5,
        similarity_threshold: float = 0.3,
        use_llm_selection: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Select the best n diverse articles using LLM-based selection
        """
        try:
            # If LLM selection is disabled, use regular search
            if not use_llm_selection:
                logger.info("LLM selection disabled, using regular search")
                return self.search_articles(query, top_k, similarity_threshold)

            # First, get more articles than needed (2x the target)
            candidate_articles = self.search_articles(
                query, top_k * 2, similarity_threshold
            )

            if not candidate_articles:
                logger.info("No candidate articles found for LLM selection")
                return []

            if len(candidate_articles) <= top_k:
                logger.info(
                    f"Only {len(candidate_articles)} articles found, returning all"
                )
                return candidate_articles

            # Prepare article titles and sources for LLM selection
            article_list = []
            for i, article in enumerate(candidate_articles):
                article_list.append(
                    {
                        "index": i,
                        "title": article.get("title", ""),
                        "source": article.get("source", ""),
                        "similarity_score": article.get("similarity_score", 0),
                    }
                )

            # Create prompt for LLM to select best diverse articles
            from langchain_openai import ChatOpenAI
            from langchain_core.prompts import ChatPromptTemplate

            llm = ChatOpenAI(
                model="gpt-3.5-turbo", temperature=0.1, api_key=self.openai_api_key
            )

            prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        """You are an expert content curator. Your task is to select the best {top_k} articles from a list of candidate articles for a given query.

Selection Criteria:
1. Relevance: Articles should be highly relevant to the query
2. Diversity: Select articles that cover different aspects or topics related to the query
3. Quality: Prefer articles from reputable sources
4. Balance: Ensure a good mix of perspectives and information types

Return ONLY a JSON array of the selected article indices (0-based), no other text.""",
                    ),
                    (
                        "human",
                        """Query: "{query}"

Select the best {top_k} diverse articles from these candidates:

{article_list}

Return the indices as a JSON array, e.g., [0, 3, 7, 12, 15]""",
                    ),
                ]
            )

            chain = prompt | llm

            # Format article list for the prompt
            article_list_text = "\n".join(
                [
                    f"{i}. {article['title']} (Source: {article['source']}, Score: {article['similarity_score']})"
                    for i, article in enumerate(article_list)
                ]
            )

            response = await chain.ainvoke(
                {"query": query, "top_k": top_k, "article_list": article_list_text}
            )

            # Parse the LLM response
            import json
            import re

            # Extract JSON array from response
            json_match = re.search(r"\[[\d,\s]+\]", response.content)
            if json_match:
                selected_indices = json.loads(json_match.group())
                logger.info(f"LLM selected article indices: {selected_indices}")

                # Return selected articles
                selected_articles = []
                for idx in selected_indices:
                    if 0 <= idx < len(candidate_articles):
                        selected_articles.append(candidate_articles[idx])

                logger.info(
                    f"Selected {len(selected_articles)} diverse articles out of {len(candidate_articles)} candidates"
                )
                return selected_articles
            else:
                logger.warning(
                    "Could not parse LLM response, falling back to top-k selection"
                )
                return candidate_articles[:top_k]

        except Exception as e:
            logger.error(f"Error in LLM-based article selection: {e}")
            # Fallback to regular search
            return self.search_articles(query, top_k, similarity_threshold)

    def get_vector_db_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the vector database
        """
        if not self.pc:
            return {"error": "Pinecone not available"}

        try:
            index = self.pc.Index(self.index_name)
            stats = index.describe_index_stats()

            return {
                "index_name": self.index_name,
                "total_vectors": stats.get("total_vector_count", 0),
                "dimension": stats.get("dimension", 0),
                "namespaces": stats.get("namespaces", {}),
            }

        except Exception as e:
            logger.error(f"Error getting vector DB stats: {e}")
            return {"error": str(e)}

    async def process_rss_feeds(
        self,
        feed_urls: List[str],
        max_articles_per_feed: int = 3,
        use_llm_selection: bool = True,
    ) -> Dict[str, Any]:
        """
        Complete pipeline: parse RSS feeds, scrape articles, and store in vector DB
        """
        try:
            logger.info(f"Processing {len(feed_urls)} RSS feeds")
            all_articles = []

            # Parse all RSS feeds
            for feed_url in feed_urls:
                articles = self.parse_rss_feed(feed_url)
                all_articles.extend(articles)

            logger.info(
                f"Found {len(all_articles)} total articles from {len(feed_urls)} feeds"
            )

            # Scrape articles with LLM-based selection
            scraped_articles = await self.scrape_articles(
                all_articles, max_articles_per_feed * len(feed_urls), use_llm_selection
            )

            # Store in vector database
            storage_result = self.store_articles_in_vector_db(scraped_articles)

            return {
                "success": True,
                "total_feeds": len(feed_urls),
                "total_articles_found": len(all_articles),
                "articles_scraped": len(scraped_articles),
                "storage_result": storage_result,
            }

        except Exception as e:
            logger.error(f"Error processing RSS feeds: {e}")
            return {"error": str(e)}
