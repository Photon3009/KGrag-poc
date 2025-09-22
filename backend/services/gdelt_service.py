"""
Generalized GDELT Service for fetching Asian market and regulatory news
"""

import requests
from typing import Dict, List, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class GDELTService:
    """Service for fetching categorized news from GDELT"""

    BASE_URL = "https://api.gdeltproject.org/api/v2/doc/doc"

    # Default recommended topics for Asian financial monitoring
    DEFAULT_TOPICS = {
        "Weekly Roundup": [
            "Asian capital markets weekly roundup",
            "Hong Kong Exchange weekly performance",
            "China stock market weekly report",
            "India Sensex Nifty weekly performance",
            "Asian bond market weekly summary",
        ],
        "Price Action": [
            "Asian stock market price action",
            "Investors pulling out of Indonesian sovereign bonds",
            "Top gainers losers Asian stock markets",
            "Market movers Asia equities",
        ],
        "Exceptional Movements": [
            "Indian stock market YTD performance",
            "Asian market exceptional performance",
            "Biggest Asian stock rallies",
            "Asian stock market crashes",
        ],
        "Regulatory Issues": [
            "Asian central bank policy",
            "China regulatory changes",
            "Japan monetary policy",
            "India RBI policy",
            "Singapore government stock exchange support",
            "South Korea financial regulation",
            "ASEAN economic policy",
        ],
    }

    def __init__(self, query: str = None):
        self.query = query

    def fetch_articles(self, query: str = None, maxrecords=10) -> Dict[str, Any]:
        """Fetch latest news articles from GDELT about a query."""
        search_query = query or self.query
        if not search_query:
            raise ValueError("No query provided")

        params = {
            "query": search_query,
            "format": "json",
            "maxrecords": maxrecords,
            "sort": "DateDesc",
        }

        try:
            resp = requests.get(self.BASE_URL, params=params, timeout=30)
            if resp.status_code != 200:
                return {"error": f"GDELT API returned status {resp.status_code}"}

            data = resp.json()
            results = []

            for article in data.get("articles", []):
                results.append(
                    {
                        "source": "GDELT",
                        "query": search_query,
                        "date": article.get("seendate"),
                        "title": article.get("title"),
                        "url": article.get("url"),
                        "domain": article.get("domain"),
                        "language": article.get("language"),
                        "last_updated": datetime.now().isoformat(),
                    }
                )

            return {
                "source": "GDELT",
                "query": search_query,
                "articles": results,
                "total_count": len(results),
                "last_updated": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error fetching GDELT articles: {str(e)}")
            return {"error": f"Failed to fetch articles: {str(e)}"}

    def fetch_by_topics(
        self, topics: Dict[str, List[str]] = None, maxrecords=10
    ) -> Dict[str, Any]:
        """Fetch news grouped by multiple topics."""
        topics = topics or self.DEFAULT_TOPICS
        output = {}

        for topic, queries in topics.items():
            all_articles = []
            for q in queries:
                try:
                    result = self.fetch_articles(q, maxrecords=3)
                    if "articles" in result:
                        all_articles.extend(result["articles"])
                except Exception as e:
                    logger.warning(f"Error fetching topic {topic} for {q}: {str(e)}")
                    continue

            # Deduplicate by URL
            seen_urls = set()
            unique_articles = []
            for article in all_articles:
                if article.get("url") not in seen_urls:
                    seen_urls.add(article.get("url"))
                    unique_articles.append(article)

            output[topic] = {
                "source": "GDELT",
                "topic": topic,
                "articles": unique_articles[:maxrecords],
                "total_count": len(unique_articles),
                "last_updated": datetime.now().isoformat(),
            }

        return output


def main():
    service = GDELTService()

    # ✅ Use default recommended topics
    print("\n🌏 Fetching default Asian market topics...")
    news = service.fetch_by_topics(maxrecords=5)
    print(news)

    # ✅ Or pass your own custom topic list
    # custom_topics = {
    #     "Tech Sector": ["Asia tech companies", "China semiconductor policy"],
    #     "Energy": ["Asian oil market", "India renewable energy investments"],
    # }
    # print(service.fetch_by_topics(custom_topics, maxrecords=5))


if __name__ == "__main__":
    main()
