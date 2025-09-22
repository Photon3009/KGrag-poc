"""
Article Picker Service
Picks one article from RSS feeds and ensures no repetition
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import feedparser
import random
import json
import os
from .opml_parser import OPMLParser
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

logger = logging.getLogger(__name__)


class ArticlePicker:
    """Service for picking articles from RSS feeds with repetition prevention"""

    def __init__(self, opml_file_path: str = None):
        """
        Initialize Article Picker

        Args:
            opml_file_path: Path to OPML file containing RSS feeds
        """
        self.opml_parser = OPMLParser(opml_file_path)
        self.used_articles_file = "used_articles.json"
        self.used_articles = self._load_used_articles()
        self.llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7, max_tokens=500)

    def _load_used_articles(self) -> Dict[str, List[str]]:
        """Load previously used articles to prevent repetition"""
        try:
            if os.path.exists(self.used_articles_file):
                with open(self.used_articles_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    logger.info(
                        f"Loaded {sum(len(articles) for articles in data.values())} used articles"
                    )
                    return data
        except Exception as e:
            logger.warning(f"Error loading used articles: {e}")

        return {}

    def _save_used_articles(self):
        """Save used articles to prevent repetition"""
        try:
            with open(self.used_articles_file, "w", encoding="utf-8") as f:
                json.dump(self.used_articles, f, indent=2, ensure_ascii=False)
            logger.debug("Saved used articles")
        except Exception as e:
            logger.error(f"Error saving used articles: {e}")

    def _cleanup_old_articles(self, days_to_keep: int = 7):
        """Remove articles older than specified days to prevent file from growing too large"""
        cutoff_date = datetime.now() - timedelta(days=days_to_keep)

        for date_key in list(self.used_articles.keys()):
            try:
                article_date = datetime.fromisoformat(date_key)
                if article_date < cutoff_date:
                    del self.used_articles[date_key]
                    logger.debug(f"Removed old articles from {date_key}")
            except ValueError:
                # Invalid date format, remove the key
                del self.used_articles[date_key]
                logger.warning(f"Removed invalid date key: {date_key}")

    def _is_article_used(self, article_url: str) -> bool:
        """Check if an article has been used before"""
        for articles in self.used_articles.values():
            if article_url in articles:
                return True
        return False

    def _mark_article_as_used(self, article_url: str):
        """Mark an article as used"""
        today = datetime.now().strftime("%Y-%m-%d")
        if today not in self.used_articles:
            self.used_articles[today] = []

        if article_url not in self.used_articles[today]:
            self.used_articles[today].append(article_url)
            self._save_used_articles()

    async def fetch_articles_from_feed(
        self, feed_url: str, max_articles: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Fetch articles from a single RSS feed

        Args:
            feed_url: URL of the RSS feed
            max_articles: Maximum number of articles to fetch

        Returns:
            List of article dictionaries
        """
        try:
            logger.info(f"Fetching articles from: {feed_url}")

            # Parse RSS feed
            feed = feedparser.parse(feed_url)

            if feed.bozo:
                logger.warning(
                    f"Feed parsing warning for {feed_url}: {feed.bozo_exception}"
                )

            articles = []
            for entry in feed.entries[:max_articles]:
                article = {
                    "title": entry.get("title", "No Title"),
                    "link": entry.get("link", ""),
                    "summary": entry.get("summary", ""),
                    "published": entry.get("published", ""),
                    "author": entry.get("author", ""),
                    "feed_title": feed.feed.get("title", "Unknown Feed"),
                    "feed_url": feed_url,
                    "tags": [tag.term for tag in entry.get("tags", [])],
                    "content": (
                        entry.get("content", [{}])[0].get("value", "")
                        if entry.get("content")
                        else ""
                    ),
                }

                # Only add if we have a valid link
                if article["link"]:
                    articles.append(article)

            logger.info(f"Fetched {len(articles)} articles from {feed_url}")
            return articles

        except Exception as e:
            logger.error(f"Error fetching articles from {feed_url}: {e}")
            return []

    async def fetch_all_articles(
        self, max_articles_per_feed: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Fetch articles from all RSS feeds in OPML file

        Args:
            max_articles_per_feed: Maximum articles to fetch per feed

        Returns:
            List of all articles from all feeds
        """
        feeds = self.opml_parser.parse_opml()
        if not feeds:
            logger.error("No feeds found in OPML file")
            return []

        logger.info(f"Fetching articles from {len(feeds)} feeds")

        all_articles = []

        # Fetch articles from all feeds concurrently
        tasks = []
        for feed in feeds:
            task = self.fetch_articles_from_feed(feed["url"], max_articles_per_feed)
            tasks.append(task)

        # Wait for all feeds to complete
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Error fetching from feed {feeds[i]['title']}: {result}")
            else:
                all_articles.extend(result)

        logger.info(f"Total articles fetched: {len(all_articles)}")
        return all_articles

    def _is_tech_article(self, article: Dict[str, Any]) -> bool:
        """
        Check if an article is tech-related based on title and content

        Args:
            article: Article dictionary

        Returns:
            True if article appears to be tech-related
        """
        title = article.get("title", "").lower()
        summary = article.get("summary", "").lower()
        content = article.get("content", "").lower()

        # Tech-related keywords
        tech_keywords = [
            "ai",
            "artificial intelligence",
            "machine learning",
            "ml",
            "deep learning",
            "software",
            "programming",
            "coding",
            "developer",
            "development",
            "tech",
            "technology",
            "computer",
            "computing",
            "digital",
            "app",
            "application",
            "mobile",
            "web",
            "internet",
            "cloud",
            "data",
            "database",
            "algorithm",
            "api",
            "framework",
            "platform",
            "startup",
            "venture",
            "funding",
            "investment",
            "ipo",
            "microsoft",
            "google",
            "apple",
            "amazon",
            "meta",
            "facebook",
            "nvidia",
            "intel",
            "amd",
            "tesla",
            "openai",
            "anthropic",
            "javascript",
            "python",
            "java",
            "react",
            "angular",
            "vue",
            "aws",
            "azure",
            "gcp",
            "kubernetes",
            "docker",
            "devops",
            "cybersecurity",
            "security",
            "hack",
            "breach",
            "vulnerability",
            "blockchain",
            "crypto",
            "bitcoin",
            "ethereum",
            "nft",
            "gaming",
            "vr",
            "ar",
            "metaverse",
            "robotics",
            "automation",
        ]

        # Non-tech keywords to exclude
        non_tech_keywords = [
            "politics",
            "political",
            "election",
            "government",
            "policy",
            "sports",
            "football",
            "basketball",
            "soccer",
            "baseball",
            "entertainment",
            "movie",
            "film",
            "celebrity",
            "hollywood",
            "weather",
            "climate",
            "environment",
            "health",
            "medical",
            "crime",
            "arrest",
            "police",
            "court",
            "legal",
            "law",
            "business",
            "economy",
            "finance",
            "stock",
            "market",
            "trading",
        ]

        # Check for non-tech keywords first (higher priority)
        text_to_check = f"{title} {summary} {content}"
        for keyword in non_tech_keywords:
            if keyword in text_to_check:
                logger.debug(
                    f"Article filtered out (non-tech): {title[:50]}... (keyword: {keyword})"
                )
                return False

        # Check for tech keywords
        for keyword in tech_keywords:
            if keyword in text_to_check:
                logger.debug(
                    f"Article accepted (tech): {title[:50]}... (keyword: {keyword})"
                )
                return True

        # If no clear tech keywords found, be conservative and exclude
        logger.debug(f"Article filtered out (no tech keywords): {title[:50]}...")
        return False

    async def pick_random_article(
        self, max_articles_per_feed: int = 5
    ) -> Optional[Dict[str, Any]]:
        """
        Pick a random tech-related article that hasn't been used before

        Args:
            max_articles_per_feed: Maximum articles to fetch per feed

        Returns:
            Random unused tech article or None if no unused articles found
        """
        # Clean up old articles first
        self._cleanup_old_articles()

        # Fetch all articles
        all_articles = await self.fetch_all_articles(max_articles_per_feed)

        if not all_articles:
            logger.warning("No articles found")
            return None

        # Filter for tech articles first
        tech_articles = [
            article for article in all_articles if self._is_tech_article(article)
        ]
        logger.info(
            f"Filtered {len(tech_articles)} tech articles from {len(all_articles)} total articles"
        )

        if not tech_articles:
            logger.warning("No tech articles found")
            return None

        # Filter out used articles
        unused_articles = [
            article
            for article in tech_articles
            if not self._is_article_used(article["link"])
        ]

        if not unused_articles:
            logger.warning("All tech articles have been used before")
            return None  # Return None instead of resetting to indicate no new articles

        if not unused_articles:
            logger.error("No tech articles available to pick")
            return None

        # Pick a random article
        selected_article = random.choice(unused_articles)

        # Mark as used
        self._mark_article_as_used(selected_article["link"])

        logger.info(
            f"Selected tech article: {selected_article['title']} from {selected_article['feed_title']}"
        )
        return selected_article

    async def pick_article_by_category(
        self, category: str, max_articles_per_feed: int = 5
    ) -> Optional[Dict[str, Any]]:
        """
        Pick a random tech article from a specific category

        Args:
            category: Category to pick from
            max_articles_per_feed: Maximum articles to fetch per feed

        Returns:
            Random unused tech article from category or None if not found
        """
        # Get feeds from specific category
        category_feeds = self.opml_parser.get_feeds_by_category(category)

        if not category_feeds:
            logger.warning(f"No feeds found for category: {category}")
            return None

        logger.info(
            f"Picking article from category '{category}' with {len(category_feeds)} feeds"
        )

        # Fetch articles from category feeds only
        all_articles = []
        for feed in category_feeds:
            articles = await self.fetch_articles_from_feed(
                feed["url"], max_articles_per_feed
            )
            all_articles.extend(articles)

        if not all_articles:
            logger.warning(f"No articles found in category: {category}")
            return None

        # Filter for tech articles first
        tech_articles = [
            article for article in all_articles if self._is_tech_article(article)
        ]
        logger.info(
            f"Filtered {len(tech_articles)} tech articles from {len(all_articles)} total articles in category '{category}'"
        )

        if not tech_articles:
            logger.warning(f"No tech articles found in category: {category}")
            return None

        # Filter out used articles
        unused_articles = [
            article
            for article in tech_articles
            if not self._is_article_used(article["link"])
        ]

        if not unused_articles:
            logger.warning(
                f"All tech articles in category '{category}' have been used before"
            )
            return None  # Return None instead of using all articles

        # Pick a random article
        selected_article = random.choice(unused_articles)

        # Mark as used
        self._mark_article_as_used(selected_article["link"])

        logger.info(
            f"Selected tech article from category '{category}': {selected_article['title']}"
        )
        return selected_article

    def get_usage_stats(self) -> Dict[str, Any]:
        """Get statistics about article usage"""
        total_used = sum(len(articles) for articles in self.used_articles.values())
        days_with_articles = len(self.used_articles)

        return {
            "total_articles_used": total_used,
            "days_with_articles": days_with_articles,
            "average_articles_per_day": (
                total_used / days_with_articles if days_with_articles > 0 else 0
            ),
            "used_articles_by_date": self.used_articles,
        }

    def reset_used_articles(self):
        """Reset the used articles list to allow reusing all articles"""
        self.used_articles = {}
        self._save_used_articles()
        logger.info("Reset used articles list - all articles can now be reused")

    def _extract_topic_keywords(self, article: Dict[str, Any]) -> List[str]:
        """
        Extract topic keywords from an article for grouping

        Args:
            article: Article dictionary

        Returns:
            List of topic keywords
        """
        title = article.get("title", "").lower()
        summary = article.get("summary", "").lower()
        content = article.get("content", "").lower()

        # Combine all text
        text = f"{title} {summary} {content}"

        # Define topic categories and their keywords
        topic_keywords = {
            "ai_ml": [
                "ai",
                "artificial intelligence",
                "machine learning",
                "deep learning",
                "neural network",
                "gpt",
                "openai",
                "anthropic",
                "llm",
                "chatbot",
            ],
            "programming": [
                "programming",
                "coding",
                "developer",
                "software",
                "javascript",
                "python",
                "java",
                "react",
                "angular",
                "vue",
                "framework",
            ],
            "cloud": [
                "aws",
                "azure",
                "gcp",
                "google cloud",
                "microsoft azure",
                "kubernetes",
                "docker",
                "devops",
                "infrastructure",
            ],
            "security": [
                "security",
                "cybersecurity",
                "hack",
                "breach",
                "vulnerability",
                "malware",
                "ransomware",
                "phishing",
            ],
            "mobile": [
                "mobile",
                "ios",
                "android",
                "app",
                "smartphone",
                "iphone",
                "samsung",
            ],
            "hardware": [
                "nvidia",
                "intel",
                "amd",
                "cpu",
                "gpu",
                "processor",
                "chip",
                "semiconductor",
            ],
            "crypto": [
                "crypto",
                "cryptocurrency",
                "bitcoin",
                "ethereum",
                "blockchain",
                "nft",
                "defi",
            ],
            "gaming": [
                "gaming",
                "game",
                "playstation",
                "xbox",
                "nintendo",
                "steam",
                "vr",
                "ar",
                "metaverse",
            ],
            "startup": [
                "startup",
                "funding",
                "venture",
                "investment",
                "ipo",
                "unicorn",
                "series a",
                "series b",
            ],
            "company": [
                "microsoft",
                "google",
                "apple",
                "amazon",
                "meta",
                "facebook",
                "tesla",
                "netflix",
            ],
        }

        # Find matching topics
        matched_topics = []
        for topic, keywords in topic_keywords.items():
            for keyword in keywords:
                if keyword in text:
                    matched_topics.append(topic)
                    break

        return matched_topics

    def _group_articles_by_topic(
        self, articles: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Group articles by similar topics

        Args:
            articles: List of articles to group

        Returns:
            Dictionary with topic as key and list of articles as value
        """
        topic_groups = {}

        for article in articles:
            topics = self._extract_topic_keywords(article)

            # If article matches multiple topics, add to the first one
            if topics:
                primary_topic = topics[0]
                if primary_topic not in topic_groups:
                    topic_groups[primary_topic] = []
                topic_groups[primary_topic].append(article)
            else:
                # If no specific topic found, add to general category
                if "general" not in topic_groups:
                    topic_groups["general"] = []
                topic_groups["general"].append(article)

        return topic_groups

    def _cluster_articles_by_headline_similarity(
        self, articles: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Cluster articles by headline similarity to find common stories across feeds

        Args:
            articles: List of articles to cluster

        Returns:
            Dictionary with cluster key and list of similar articles
        """
        import re
        from difflib import SequenceMatcher

        def normalize_title(title: str) -> str:
            """Normalize title for comparison"""
            # Remove common words and normalize
            title = re.sub(
                r"\b(the|a|an|in|on|at|to|for|of|with|by|from|and|or|but)\b",
                "",
                title.lower(),
            )
            title = re.sub(r"[^\w\s]", "", title)
            title = re.sub(r"\s+", " ", title).strip()
            return title

        def similarity(a: str, b: str) -> float:
            """Calculate similarity between two titles"""
            return SequenceMatcher(None, a, b).ratio()

        clusters = {}
        used_articles = set()

        for i, article in enumerate(articles):
            if i in used_articles:
                continue

            title = article.get("title", "")
            normalized_title = normalize_title(title)

            if not normalized_title:
                continue

            # Find similar articles
            similar_articles = [article]
            used_articles.add(i)

            for j, other_article in enumerate(articles[i + 1 :], i + 1):
                if j in used_articles:
                    continue

                other_title = other_article.get("title", "")
                other_normalized = normalize_title(other_title)

                if not other_normalized:
                    continue

                # Check similarity
                sim = similarity(normalized_title, other_normalized)
                if (
                    sim > 0.4
                ):  # Increased to 40% similarity threshold for better matching
                    similar_articles.append(other_article)
                    used_articles.add(j)

            # Only keep clusters with multiple articles from different feeds
            if len(similar_articles) >= 2:
                unique_feeds = set()
                for art in similar_articles:
                    unique_feeds.add(art.get("feed_title", "Unknown"))

                if len(unique_feeds) >= 2:  # Must be from at least 2 different feeds
                    cluster_key = f"story_{len(clusters)}"
                    clusters[cluster_key] = similar_articles
                    logger.info(
                        f"Created story cluster '{cluster_key}' with {len(similar_articles)} articles from {len(unique_feeds)} feeds"
                    )

        return clusters

    def _select_best_story_cluster(
        self, story_clusters: Dict[str, List[Dict[str, Any]]]
    ) -> Optional[str]:
        """
        Select the best story cluster based on feed diversity and article count

        Args:
            story_clusters: Dictionary with cluster key and list of articles

        Returns:
            Best cluster key or None if no suitable cluster found
        """
        if not story_clusters:
            return None

        cluster_scores = {}

        for cluster_key, articles in story_clusters.items():
            # Count unique feeds
            unique_feeds = set()
            for article in articles:
                unique_feeds.add(article.get("feed_title", "Unknown"))

            feed_count = len(unique_feeds)
            article_count = len(articles)

            # Score: prioritize feed diversity heavily
            score = (feed_count * 3) + article_count
            cluster_scores[cluster_key] = score

            logger.info(
                f"Story cluster '{cluster_key}': {article_count} articles, {feed_count} feeds, score: {score}"
            )

        # Select cluster with highest score
        best_cluster = max(cluster_scores.items(), key=lambda x: x[1])
        logger.info(
            f"Selected story cluster '{best_cluster[0]}' with score {best_cluster[1]}"
        )

        return best_cluster[0]

    def _calculate_topic_scores(
        self, topic_groups: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, float]:
        """
        Calculate scores for topics based on frequency across different RSS feeds

        Args:
            topic_groups: Dictionary with topic as key and list of articles as value

        Returns:
            Dictionary with topic as key and score as value
        """
        topic_scores = {}

        for topic, articles in topic_groups.items():
            if len(articles) < 2:  # Skip topics with less than 2 articles
                continue

            # Count unique RSS feeds for this topic
            unique_feeds = set()
            for article in articles:
                feed_title = article.get("feed_title", "Unknown")
                unique_feeds.add(feed_title)

            # Calculate score based on:
            # 1. Number of unique feeds (higher = better)
            # 2. Total number of articles (higher = better)
            # 3. Feed diversity bonus
            feed_count = len(unique_feeds)
            article_count = len(articles)

            # Base score from article count
            base_score = article_count

            # Feed diversity bonus (more feeds = higher score)
            diversity_bonus = feed_count * 2

            # Final score
            final_score = base_score + diversity_bonus

            topic_scores[topic] = final_score

            logger.info(
                f"Topic '{topic}': {article_count} articles, {feed_count} feeds, score: {final_score}"
            )

        return topic_scores

    def _select_best_topic(
        self, topic_groups: Dict[str, List[Dict[str, Any]]]
    ) -> Optional[str]:
        """
        Select the best topic based on frequency across RSS feeds

        Args:
            topic_groups: Dictionary with topic as key and list of articles as value

        Returns:
            Best topic name or None if no suitable topic found
        """
        # Calculate scores for all topics
        topic_scores = self._calculate_topic_scores(topic_groups)

        if not topic_scores:
            logger.warning("No topics with sufficient articles found")
            return None

        # Sort topics by score (highest first)
        sorted_topics = sorted(topic_scores.items(), key=lambda x: x[1], reverse=True)

        logger.info(f"Topic scores: {sorted_topics}")

        # Select from top 3 topics (weighted random selection)
        top_topics = sorted_topics[:3]

        if len(top_topics) == 1:
            selected_topic = top_topics[0][0]
        else:
            # Weighted random selection (higher score = higher probability)
            weights = [score for _, score in top_topics]
            total_weight = sum(weights)

            # Normalize weights
            normalized_weights = [w / total_weight for w in weights]

            # Random selection based on weights
            import random

            rand_val = random.random()
            cumulative = 0

            for i, weight in enumerate(normalized_weights):
                cumulative += weight
                if rand_val <= cumulative:
                    selected_topic = top_topics[i][0]
                    break
            else:
                selected_topic = top_topics[-1][0]  # Fallback to last topic

        logger.info(
            f"Selected topic '{selected_topic}' with score {topic_scores[selected_topic]}"
        )
        return selected_topic

    async def _generate_specific_title(
        self, topic: str, articles: List[Dict[str, Any]]
    ) -> str:
        """
        Generate a specific, detailed title based on the articles

        Args:
            topic: Topic name
            articles: List of articles on the same topic

        Returns:
            Specific, detailed title
        """
        try:
            # Prepare article titles for the LLM
            article_titles = []
            for i, article in enumerate(articles[:5], 1):  # Limit to 5 articles
                title = article.get("title", "No Title")
                source = article.get("feed_title", "Unknown Source")
                article_titles.append(f"Article {i}: {title} (Source: {source})")

            # Create prompt for title generation
            prompt = f"""You are a tech journalist. Based on the following article titles, generate a specific, detailed news headline that captures the MAIN STORY.

Article Titles:
{chr(10).join(article_titles)}

CRITICAL REQUIREMENTS:
- Look at ALL the article titles above and identify the ONE MAIN STORY they're covering
- Create a specific, detailed headline about ONLY that main story
- Include specific company names, product names, or key details when available
- Use format like: "Company Unveils New Product: Key Features & Release Date"
- Make it engaging and informative
- Keep it under 80 characters
- Focus on the most significant development from the articles
- Use proper capitalization and punctuation
- Do NOT create generic headlines like "Tech Update" or "Industry News"

Generate the headline now:"""

            # Get response from LLM
            response = await self.llm.ainvoke([HumanMessage(content=prompt)])
            title = response.content if hasattr(response, "content") else str(response)

            # Clean up the title
            title = title.strip().strip('"').strip("'")

            # Fallback if title is too generic or long
            if len(title) > 100 or any(
                generic in title.lower()
                for generic in ["update", "news", "developments", "industry"]
            ):
                # Extract key details from articles for fallback title
                companies = set()
                products = set()
                for article in articles[:3]:
                    title_text = article.get("title", "").lower()
                    if "apple" in title_text:
                        companies.add("Apple")
                    if "google" in title_text:
                        companies.add("Google")
                    if "microsoft" in title_text:
                        companies.add("Microsoft")
                    if "nvidia" in title_text:
                        companies.add("NVIDIA")
                    if "openai" in title_text:
                        companies.add("OpenAI")
                    if "macbook" in title_text:
                        products.add("MacBook")
                    if "iphone" in title_text:
                        products.add("iPhone")
                    if "gpt" in title_text:
                        products.add("GPT")
                    if "chatgpt" in title_text:
                        products.add("ChatGPT")

                if companies and products:
                    title = f"{', '.join(list(companies)[:2])} {topic.replace('_', ' ').title()} News: {', '.join(list(products)[:2])} Updates"
                elif companies:
                    title = f"{', '.join(list(companies)[:2])} {topic.replace('_', ' ').title()} Announcements"
                else:
                    title = f"Latest {topic.replace('_', ' ').title()} Developments"

            logger.info(f"Generated specific title: {title}")
            return title

        except Exception as e:
            logger.error(f"Error generating specific title: {e}")
            # Fallback to topic-based title
            return f"Latest {topic.replace('_', ' ').title()} News"

    async def _draft_article_from_topic(
        self, topic: str, articles: List[Dict[str, Any]]
    ) -> str:
        """
        Use LLM to draft a 200-word article from a group of similar articles

        Args:
            topic: Topic name
            articles: List of articles on the same topic

        Returns:
            Drafted article content
        """
        try:
            # Prepare article summaries for the LLM
            article_summaries = []
            for i, article in enumerate(articles[:5], 1):  # Limit to 5 articles
                title = article.get("title", "No Title")
                summary = article.get("summary", "")
                source = article.get("feed_title", "Unknown Source")

                # Clean summary
                import re

                clean_summary = re.sub(r"<[^>]+>", "", summary).strip()
                if len(clean_summary) > 200:
                    clean_summary = clean_summary[:200] + "..."

                article_summaries.append(
                    f"Article {i}: {title}\nSource: {source}\nSummary: {clean_summary}"
                )

            # Create prompt for LLM
            prompt = f"""You are a tech journalist. Write a concise 200-word news article about the MAIN STORY that appears in these articles. 

IMPORTANT: Look at the article titles and summaries below. Identify the ONE MAIN STORY that multiple articles are covering, then write ONLY about that story.

Articles:
{chr(10).join(article_summaries)}

CRITICAL REQUIREMENTS:
- Identify the ONE MAIN STORY from the article titles and summaries above
- Write exactly 200 words about ONLY that main story
- Do NOT mention any other topics, companies, or stories
- If articles cover different topics, focus on the most prominent/repeated story
- Use a professional, journalistic tone
- Include specific details, numbers, and facts from the articles
- Write in third person
- Do not include personal opinions or speculation
- End with a clear conclusion about this specific story's significance

Write the article now:"""

            # Get response from LLM
            response = await self.llm.ainvoke([HumanMessage(content=prompt)])
            content = (
                response.content if hasattr(response, "content") else str(response)
            )

            # Clean up the response
            content = content.strip()

            # Ensure it's around 200 words
            words = content.split()
            if len(words) > 250:
                content = " ".join(words[:250]) + "..."
            elif len(words) < 150:
                # If too short, add a brief conclusion
                content += f"\n\nThis development in {topic} represents an important step forward in the technology sector."

            logger.info(f"Drafted {len(words)} word article on topic: {topic}")
            return content

        except Exception as e:
            logger.error(f"Error drafting article: {e}")
            # Fallback to simple summary
            return f"Recent developments in {topic} show significant progress in the technology sector. Multiple sources report on various aspects of this topic, indicating growing interest and innovation in this area."

    async def pick_and_draft_article(
        self, max_articles_per_feed: int = 5, category: str = None
    ) -> Optional[Dict[str, Any]]:
        """
        Pick a random topic, find similar articles, and draft a new article

        Args:
            max_articles_per_feed: Maximum articles to fetch per feed
            category: Optional category to filter by

        Returns:
            Dictionary with drafted article content and metadata
        """
        try:
            # Clean up old articles first
            self._cleanup_old_articles()

            # Fetch all articles
            if category:
                category_feeds = self.opml_parser.get_feeds_by_category(category)
                if not category_feeds:
                    logger.warning(f"No feeds found for category: {category}")
                    return None

                all_articles = []
                for feed in category_feeds:
                    articles = await self.fetch_articles_from_feed(
                        feed["url"], max_articles_per_feed
                    )
                    all_articles.extend(articles)
            else:
                all_articles = await self.fetch_all_articles(max_articles_per_feed)

            if not all_articles:
                logger.warning("No articles found")
                return None

            # Filter for tech articles
            tech_articles = [
                article for article in all_articles if self._is_tech_article(article)
            ]
            logger.info(
                f"Filtered {len(tech_articles)} tech articles from {len(all_articles)} total articles"
            )

            if not tech_articles:
                logger.warning("No tech articles found")
                return None

            # Filter out used articles first
            unused_tech_articles = [
                article
                for article in tech_articles
                if not self._is_article_used(article["link"])
            ]

            if not unused_tech_articles:
                logger.warning(
                    "All tech articles have been used before - no new articles available"
                )
                return {
                    "title": "No New Articles Available",
                    "content": "All available tech articles have been used. Please wait for new articles to be published or reset the used articles list.",
                    "source_articles": [],
                    "topic": "no_articles",
                    "drafted": False,
                    "word_count": 0,
                }

            # First try to find common stories across multiple feeds (using only unused articles)
            story_clusters = self._cluster_articles_by_headline_similarity(
                unused_tech_articles
            )
            logger.info(f"Found {len(story_clusters)} story clusters")

            if story_clusters:
                # Select the best story cluster (most common across feeds)
                selected_cluster_key = self._select_best_story_cluster(story_clusters)
                cluster_articles = story_clusters[selected_cluster_key]

                logger.info(
                    f"Selected story cluster '{selected_cluster_key}' with {len(cluster_articles)} articles"
                )

                # Generate specific title based on the story cluster
                article_title = await self._generate_specific_title(
                    "story", cluster_articles
                )

                # Draft article focused on this specific story
                drafted_content = await self._draft_article_from_topic(
                    "story", cluster_articles
                )

                # Mark source articles as used
                for article in cluster_articles[:3]:
                    self._mark_article_as_used(article["link"])

                return {
                    "title": article_title,
                    "content": drafted_content,
                    "source_articles": cluster_articles,
                    "topic": "story_cluster",
                    "drafted": True,
                    "word_count": len(drafted_content.split()),
                }

            # Fallback to topic-based grouping if no story clusters found
            logger.info("No story clusters found, falling back to topic-based grouping")
            topic_groups = self._group_articles_by_topic(unused_tech_articles)
            logger.info(
                f"Grouped articles into {len(topic_groups)} topics: {list(topic_groups.keys())}"
            )

            # Select the best topic based on frequency across RSS feeds
            selected_topic = self._select_best_topic(topic_groups)

            if not selected_topic:
                logger.warning("No suitable topics found")
                # Fallback to single article from unused articles
                selected_article = random.choice(unused_tech_articles)
                return {
                    "title": selected_article.get("title", "Tech News Update"),
                    "content": selected_article.get("summary", "No summary available"),
                    "source_articles": [selected_article],
                    "topic": "general",
                    "drafted": False,
                }

            # Get articles for the selected topic
            topic_articles = topic_groups[selected_topic]

            logger.info(
                f"Selected topic '{selected_topic}' with {len(topic_articles)} articles"
            )

            # Generate specific title based on articles
            article_title = await self._generate_specific_title(
                selected_topic, topic_articles
            )

            # Draft article from topic
            drafted_content = await self._draft_article_from_topic(
                selected_topic, topic_articles
            )

            # Mark source articles as used to prevent repetition
            for article in topic_articles[:3]:  # Mark first 3 articles as used
                self._mark_article_as_used(article["link"])

            return {
                "title": article_title,
                "content": drafted_content,
                "source_articles": topic_articles,
                "topic": selected_topic,
                "drafted": True,
                "word_count": len(drafted_content.split()),
            }

        except Exception as e:
            logger.error(f"Error in pick_and_draft_article: {e}")
            return None
