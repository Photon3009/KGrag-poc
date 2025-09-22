"""
Data Orchestrator Service - Coordinates all data sources for the AI Editorial Pipeline
"""

from typing import Dict, List, Any
from datetime import datetime
import logging

from .rss_feed_service import RSSFeedService



from .yahoo_finance_service import YahooFinanceService
from .gdelt_service import GDELTService
from .trading_economics_service import TradingEconomicsService

logger = logging.getLogger(__name__)

rss_feed_service = RSSFeedService()



class DataOrchestrator:
    """Main orchestrator service that coordinates all data sources"""

    def __init__(self):
        self.yahoo_service = YahooFinanceService()
        self.gdelt_service = GDELTService()
        self.trading_economics_service = TradingEconomicsService()

        # Topic configuration
        self.current_topic = (
            "Market, business and industry developments in Asian countries"
        )
        self.data_sources = {
            "yahoo_finance": "Stock indices & markets data",
            "gdelt": "News and regulatory data",
            "trading_economics": "Economic indicators, commodities, bonds, currencies",
        }

    def fetch_all_data_for_topic(self, days: int = 7) -> Dict[str, Any]:
        """
        Fetch data from all sources for the current topic

        Args:
            days: Number of days to look back for data (used for historical data)

        Returns:
            Comprehensive data from all sources
        """
        try:
            logger.info(f"Starting data fetch for topic: {self.current_topic}")

            # Fetch data from all sources
            yahoo_data = self._fetch_yahoo_data()
            # trading_economics_data = self._fetch_trading_economics_data()
            relevant_articles = rss_feed_service.search_articles(self.current_topic, top_k=3)
            rss_data = prepare_rss_context(relevant_articles)

            # Process results
            data = {
                "topic": self.current_topic,
                "fetch_timestamp": datetime.now().isoformat(),
                "data_period_days": days,
                "sources": {
                    "rss_data": rss_data,
                    # "yahoo_finance": yahoo_data,
                    # "trading_economics": trading_economics_data,
                }
            }

            logger.info("Data fetch completed successfully")
            return data

        except Exception as e:
            logger.error(f"Error in data orchestration: {str(e)}")
            return {"error": f"Failed to orchestrate data fetch: {str(e)}"}

    def _fetch_yahoo_data(self) -> Dict[str, Any]:
        """Fetch Yahoo Finance data"""
        try:
            # Get Asian markets overview
            asian_markets = self.yahoo_service.fetch_asian_markets_overview()

            # Get some key individual market data
            key_markets = ["^N225", "^HSI", "000001.SS", "^BSESN", "^NSEI"]
            individual_markets = {}

            for symbol in key_markets:
                try:
                    market_data = self.yahoo_service.fetch_current_data(symbol)
                    individual_markets[symbol] = market_data
                except Exception as e:
                    logger.warning(f"Failed to fetch data for {symbol}: {str(e)}")
                    individual_markets[symbol] = {"error": str(e)}

            return {
                "asian_markets_overview": asian_markets,
                "key_individual_markets": individual_markets,
                "source": "Yahoo Finance",
                "last_updated": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error fetching Yahoo Finance data: {str(e)}")
            return {"error": str(e)}

    def _fetch_gdelt_data(self) -> Dict[str, Any]:
        """Fetch GDELT data"""
        try:
            # Get news by topics using the new method
            news_by_topics = self.gdelt_service.fetch_by_topics(maxrecords=10)

            return {
                "news_by_topics": news_by_topics,
                "source": "GDELT",
                "last_updated": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error fetching GDELT data: {str(e)}")
            return {"error": str(e)}

    def _fetch_trading_economics_data(self) -> Dict[str, Any]:
        """Fetch Trading Economics data"""
        try:
            # Get comprehensive market overview
            market_overview = self.trading_economics_service.fetch_market_overview()

            return {
                "market_overview": market_overview,
                "source": "Trading Economics",
                "last_updated": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error fetching Trading Economics data: {str(e)}")
            return {"error": str(e)}

    # def _generate_data_summary(self, results: List[Any]) -> Dict[str, Any]:
    #     """Generate a summary of the fetched data"""
    #     summary = {
    #         "total_sources": len(self.data_sources),
    #         "successful_sources": 0,
    #         "failed_sources": 0,
    #         "data_points": 0,
    #         "last_updated": datetime.now().isoformat(),
    #     }

    #     for result in results:
    #         if isinstance(result, dict) and "error" not in result:
    #             summary["successful_sources"] += 1
    #             summary["data_points"] += self._count_data_points(result)
    #         else:
    #             summary["failed_sources"] += 1

    #     return summary

    def _count_data_points(self, data: Dict[str, Any]) -> int:
        """Count data points in a nested dictionary"""
        count = 0
        for key, value in data.items():
            if isinstance(value, dict):
                count += self._count_data_points(value)
            elif isinstance(value, list):
                count += len(value)
            elif value is not None:
                count += 1
        return count

    def get_structured_data_for_kg(self, days: int = 7) -> Dict[str, Any]:
        """
        Get structured data specifically formatted for knowledge graph creation

        Args:
            days: Number of days to look back

        Returns:
            Structured data ready for KG creation
        """
        try:
            # Fetch all data
            raw_data = self.fetch_all_data_for_topic(days)

            if "error" in raw_data:
                return raw_data

            # Structure data for knowledge graph
            kg_data = {
                "entities": self._extract_entities(raw_data),
                "relationships": self._extract_relationships(raw_data),
                "facts": self._extract_facts(raw_data),
                "metadata": {
                    "topic": self.current_topic,
                    "sources": list(self.data_sources.keys()),
                    "extraction_timestamp": datetime.now().isoformat(),
                    "data_period_days": days,
                },
            }

            return kg_data

        except Exception as e:
            logger.error(f"Error structuring data for KG: {str(e)}")
            return {"error": f"Failed to structure data for KG: {str(e)}"}

    def _extract_entities(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract entities from the fetched data"""
        entities = []

        # Extract markets from Yahoo Finance data
        if "sources" in data and "yahoo_finance" in data["sources"]:
            yahoo_data = data["sources"]["yahoo_finance"]
            if (
                "asian_markets_overview" in yahoo_data
                and "asian_markets" in yahoo_data["asian_markets_overview"]
            ):
                for market_name, market_data in yahoo_data["asian_markets_overview"][
                    "asian_markets"
                ].items():
                    if "error" not in market_data:
                        entities.append(
                            {
                                "type": "Market",
                                "id": market_name.lower().replace(" ", "_"),
                                "name": market_name,
                                "symbol": market_data.get("ticker"),
                                "current_price": market_data.get("current_price"),
                                "change_percent": market_data.get("change_percent"),
                                "source": "yahoo_finance",
                            }
                        )

        # Extract countries from Trading Economics data
        if "sources" in data and "trading_economics" in data["sources"]:
            te_data = data["sources"]["trading_economics"]
            if (
                "market_overview" in te_data
                and "economic_indicators" in te_data["market_overview"]
            ):
                countries = set()
                for indicator in te_data["market_overview"]["economic_indicators"]:
                    if "country" in indicator:
                        countries.add(indicator["country"])

                for country in countries:
                    entities.append(
                        {
                            "type": "Country",
                            "id": country.lower().replace(" ", "_"),
                            "name": country,
                            "region": "Asia",
                            "source": "trading_economics",
                        }
                    )

        return entities

    def _extract_relationships(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract relationships from the fetched data"""
        relationships = []

        # Market-Country relationships (inferred from market names)
        market_country_mapping = {
            "NIKKEI_225": "Japan",
            "HANG_SENG": "Hong Kong",
            "SHANGHAI_COMPOSITE": "China",
            "SENSEX": "India",
            "NIFTY_50": "India",
            "KOSPI": "South Korea",
            "TAIWAN_WEIGHTED": "Taiwan",
            "STRAITS_TIMES": "Singapore",
            "JAKARTA_COMPOSITE": "Indonesia",
            "KUALA_LUMPUR": "Malaysia",
        }

        for market, country in market_country_mapping.items():
            relationships.append(
                {
                    "source": market.lower().replace(" ", "_"),
                    "target": country.lower().replace(" ", "_"),
                    "relationship_type": "located_in",
                    "source_type": "Market",
                    "target_type": "Country",
                }
            )

        return relationships

    def _extract_facts(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract facts from the fetched data"""
        facts = []

        # Market price facts
        if "sources" in data and "yahoo_finance" in data["sources"]:
            yahoo_data = data["sources"]["yahoo_finance"]
            if (
                "asian_markets_overview" in yahoo_data
                and "asian_markets" in yahoo_data["asian_markets_overview"]
            ):
                for market_name, market_data in yahoo_data["asian_markets_overview"][
                    "asian_markets"
                ].items():
                    if "error" not in market_data and market_data.get("current_price"):
                        facts.append(
                            {
                                "subject": market_name,
                                "predicate": "current_price",
                                "object": market_data["current_price"],
                                "unit": "index_points",
                                "timestamp": market_data.get("last_updated"),
                                "source": "yahoo_finance",
                            }
                        )

        # News facts from GDELT
        if "sources" in data and "gdelt" in data["sources"]:
            gdelt_data = data["sources"]["gdelt"]
            if "news_by_topics" in gdelt_data:
                for topic_name, topic_data in gdelt_data["news_by_topics"].items():
                    if "articles" in topic_data:
                        for article in topic_data["articles"][
                            :3
                        ]:  # Limit to first 3 per topic
                            facts.append(
                                {
                                    "subject": "Asian Markets",
                                    "predicate": "news_article",
                                    "object": article.get("title", ""),
                                    "url": article.get("url"),
                                    "timestamp": article.get("date"),
                                    "topic": topic_name,
                                    "source": "gdelt",
                                }
                            )

        return facts

    def set_topic(self, topic: str):
        """Set the current topic for data fetching"""
        self.current_topic = topic
        logger.info(f"Topic updated to: {topic}")

    def get_available_sources(self) -> Dict[str, str]:
        """Get list of available data sources"""
        return self.data_sources.copy()

def prepare_rss_context(articles: List[Dict[str, Any]]) -> str:
    """Prepare RSS articles context for LLM prompt"""
    if not articles:
        return "No relevant articles found in the RSS feed database."

    context_parts = []

    for i, article in enumerate(articles, 1):
        article_context = f"""
Chunk {i}:
Title: {article.get('title', 'N/A')}
Source: {article.get('source', 'N/A')}
Content: {article.get('content', 'N/A')}...
"""
        context_parts.append(article_context)

    return "\n".join(context_parts)