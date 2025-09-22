"""
Market Data Service for Yahoo Finance and Trading Economics
Builds knowledge graphs from market data for editorial context
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
import json
from services.yahoo_finance_service import YahooFinanceService
from services.trading_economics_service import TradingEconomicsService
from services.neo4j_service import Neo4jService
from services.llm_graph_transformer import LLMGraphTransformer
from services.hierarchical_kg_service import HierarchicalKGService

logger = logging.getLogger(__name__)


class MarketDataService:
    """Service for managing market data and building knowledge graphs"""

    def __init__(self):
        self.yahoo_service = YahooFinanceService()
        self.trading_economics_service = TradingEconomicsService()
        self.neo4j_service = Neo4jService()
        self.llm_transformer = LLMGraphTransformer()
        self.hierarchical_kg_service = HierarchicalKGService()

        # Available market indices for selection
        self.available_markets = {
            "US Markets": {
                "S&P 500": "^GSPC",
                "Dow Jones": "^DJI",
                "NASDAQ": "^IXIC",
                "Russell 2000": "^RUT",
            },
            "Asian Markets": {
                "SENSEX": "^BSESN",
                "NIFTY 50": "^NSEI",
                "NIFTY Bank": "^NSEBANK",
            },
            "European Markets": {
                "FTSE 100": "^FTSE",
                "DAX": "^GDAXI",
                "CAC 40": "^FCHI",
            },
            "Commodities": {
                "Gold": "GC=F",
                "Silver": "SI=F",
                "Crude Oil": "CL=F",
                "Natural Gas": "NG=F",
            },
            "Currencies": {
                "USD/INR": "USDINR=X",
                "EUR/USD": "EURUSD=X",
                "GBP/USD": "GBPUSD=X",
            },
        }

    async def get_available_markets(self) -> Dict[str, Dict[str, str]]:
        """Get list of available markets for selection"""
        return self.available_markets

    async def fetch_market_data(self, selected_markets: List[str]) -> Dict[str, Any]:
        """Fetch data for selected markets"""
        try:
            logger.info(f"Fetching data for {len(selected_markets)} markets")

            market_data = {
                "yahoo_finance": {},
                "trading_economics": {},
                "timestamp": datetime.now().isoformat(),
                "selected_markets": selected_markets,
            }

            # Fetch Yahoo Finance data for selected markets
            for market_name in selected_markets:
                ticker_symbol = self._find_ticker_symbol(market_name)
                if ticker_symbol:
                    try:
                        yahoo_service = YahooFinanceService(ticker_symbol)
                        data = yahoo_service.fetch_current_data()
                        if data and "error" not in data:
                            market_data["yahoo_finance"][market_name] = data
                            logger.info(f"Successfully fetched data for {market_name}")
                        else:
                            logger.warning(
                                f"Failed to fetch data for {market_name}: {data.get('error', 'Unknown error')}"
                            )
                    except Exception as e:
                        logger.error(
                            f"Error fetching Yahoo Finance data for {market_name}: {e}"
                        )
                        market_data["yahoo_finance"][market_name] = {"error": str(e)}

            # Fetch Trading Economics data
            try:
                commodities_data = self.trading_economics_service.fetch_commodities()
                if "error" not in commodities_data:
                    market_data["trading_economics"]["commodities"] = commodities_data

                currencies_data = self.trading_economics_service.fetch_currencies()
                if "error" not in currencies_data:
                    market_data["trading_economics"]["currencies"] = currencies_data

                logger.info("Successfully fetched Trading Economics data")
            except Exception as e:
                logger.error(f"Error fetching Trading Economics data: {e}")
                market_data["trading_economics"] = {"error": str(e)}

            return market_data

        except Exception as e:
            logger.error(f"Error in fetch_market_data: {e}")
            return {"error": str(e)}

    def _find_ticker_symbol(self, market_name: str) -> Optional[str]:
        """Find ticker symbol for a market name"""
        for category, markets in self.available_markets.items():
            if market_name in markets:
                return markets[market_name]
        return None

    async def build_knowledge_graph(
        self, market_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build hierarchical knowledge graph from market data"""
        try:
            logger.info("Building hierarchical knowledge graph from market data")

            # Use hierarchical KG service to create structured knowledge graph
            hierarchical_result = (
                await self.hierarchical_kg_service.create_hierarchical_structure(
                    market_data
                )
            )

            if hierarchical_result and "error" not in hierarchical_result:
                logger.info("Successfully created hierarchical knowledge graph")
                return {
                    "success": True,
                    "kg_nodes": hierarchical_result.get("graph_documents", 0),
                    "kg_relationships": hierarchical_result.get("graph_documents", 0),
                    "hierarchy": hierarchical_result.get("hierarchy", {}),
                    "neo4j_result": hierarchical_result.get("neo4j_result", {}),
                    "timestamp": datetime.now().isoformat(),
                }
            else:
                logger.error(
                    f"Failed to create hierarchical knowledge graph: {hierarchical_result.get('error', 'Unknown error')}"
                )
                return {
                    "error": f"Hierarchical knowledge graph construction failed: {hierarchical_result.get('error', 'Unknown error')}"
                }

        except Exception as e:
            logger.error(f"Error in build_knowledge_graph: {e}")
            return {"error": str(e)}

    async def process_markets_and_build_kg(
        self, selected_markets: List[str]
    ) -> Dict[str, Any]:
        """Complete workflow: fetch market data and build knowledge graph"""
        try:
            logger.info(
                f"Starting complete workflow for {len(selected_markets)} markets"
            )

            # Step 1: Fetch market data
            market_data = await self.fetch_market_data(selected_markets)
            if "error" in market_data:
                return market_data

            # Step 2: Build knowledge graph
            kg_result = await self.build_knowledge_graph(market_data)
            if "error" in kg_result:
                return kg_result

            # Combine results
            return {
                "success": True,
                "market_data_summary": {
                    "yahoo_markets": len(market_data.get("yahoo_finance", {})),
                    "trading_economics_data": len(
                        market_data.get("trading_economics", {})
                    ),
                    "selected_markets": selected_markets,
                },
                "knowledge_graph": kg_result,
                "timestamp": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error in process_markets_and_build_kg: {e}")
            return {"error": str(e)}

    async def get_kg_stats(self) -> Dict[str, Any]:
        """Get knowledge graph statistics"""
        try:
            return self.neo4j_service.get_graph_statistics()
        except Exception as e:
            logger.error(f"Error getting KG stats: {e}")
            return {"error": str(e)}

    async def search_kg_context(self, query: str, limit: int = 5) -> Dict[str, Any]:
        """Search knowledge graph for relevant context"""
        try:
            # Use the new graph_retrieve method for better context
            graph_context = self.neo4j_service.graph_retrieve(query)

            # Also get individual entities for detailed information
            entities = self.neo4j_service.search_entities(query, limit)
            print(f"❤️graph context: {graph_context}")
            print(f"❤️entities: {entities}")

            if entities and len(entities) > 0:
                # Format the results for editorial context
                context_parts = []

                if graph_context and graph_context != "No graph data available":
                    context_parts.append("=== KNOWLEDGE GRAPH RELATIONSHIPS ===")
                    context_parts.append(graph_context)
                    context_parts.append("")

                if entities:
                    context_parts.append(
                        "=== RELEVANT MARKET ENTITIES FOR FACT-CHECKING ==="
                    )
                    for i, entity in enumerate(entities[:limit], 1):
                        entity_id = entity.get("id", "Unknown")
                        entity_type = entity.get("type", "Unknown")
                        entity_properties = entity.get("properties", {})

                        # Get entity name from properties or use ID
                        entity_name = entity_properties.get("name", entity_id)

                        # Extract financial metrics from properties
                        value = entity_properties.get("value", "N/A")
                        timestamp = entity_properties.get("timestamp", "N/A")
                        change = entity_properties.get("change", "N/A")
                        change_percent = entity_properties.get("change_percent", "N/A")

                        # Create a detailed description from available properties
                        description_parts = []
                        
                        # Add financial metrics first if available
                        financial_metrics = []
                        if value != "N/A":
                            financial_metrics.append(f"value: {value}")
                        if timestamp != "N/A":
                            financial_metrics.append(f"timestamp: {timestamp}")
                        if change != "N/A":
                            financial_metrics.append(f"change: {change}")
                        if change_percent != "N/A":
                            financial_metrics.append(f"change_percent: {change_percent}")
                        
                        if financial_metrics:
                            description_parts.extend(financial_metrics)
                        
                        # Add other properties (excluding name, type, and the financial metrics we already added)
                        excluded_keys = {"name", "type", "value", "timestamp", "change", "change_percent"}
                        for key, prop_value in entity_properties.items():
                            if key not in excluded_keys and prop_value is not None:
                                description_parts.append(f"{key}: {prop_value}")

                        # Add entity ID as a property for reference
                        description_parts.append(f"entity_id: {entity_id}")

                        description = (
                            ", ".join(description_parts)
                            if description_parts
                            else f"entity_id: {entity_id}"
                        )

                        context_parts.append(
                            f"{i}. {entity_name} ({entity_type}): {description}"
                        )

                context_text = (
                    "\n".join(context_parts)
                    if context_parts
                    else "No relevant market context found."
                )

                return {
                    "success": True,
                    "query": query,
                    "context_text": context_text,
                    "entities": entities,  # Add entities to response for frontend
                    "nodes_found": len(entities),
                    "relationships_found": 0,  # We're only searching entities for now
                    "timestamp": datetime.now().isoformat(),
                }
            else:
                return {
                    "success": True,
                    "query": query,
                    "context_text": "No relevant market context found.",
                    "entities": [],  # Add empty entities list for frontend
                    "nodes_found": 0,
                    "relationships_found": 0,
                    "timestamp": datetime.now().isoformat(),
                }

        except Exception as e:
            logger.error(f"Error in search_kg_context: {e}")
            return {"error": str(e)}

    async def get_fact_checking_data(self, query: str) -> Dict[str, Any]:
        """Get data for fact-checking based on query"""
        try:
            return await self.hierarchical_kg_service.get_fact_checking_data(query)
        except Exception as e:
            logger.error(f"Error getting fact-checking data: {e}")
            return {"error": str(e)}

    async def get_news_generation_context(self, topic: str) -> Dict[str, Any]:
        """Get context for news generation based on topic"""
        try:
            return await self.hierarchical_kg_service.get_news_generation_context(topic)
        except Exception as e:
            logger.error(f"Error getting news generation context: {e}")
            return {"error": str(e)}
