"""
Data Chunking Service using LangChain for Knowledge Graph Pipeline
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
import logging
import json

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document
from langchain_community.document_loaders import TextLoader
from langchain_community.document_loaders.json_loader import JSONLoader

logger = logging.getLogger(__name__)


class DataChunkingService:
    """Service for chunking data from various sources for KG processing"""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        # Initialize text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    def chunk_yahoo_finance_data(self, yahoo_data: Dict[str, Any]) -> List[Document]:
        """Chunk Yahoo Finance market data into documents"""
        documents = []

        try:
            if (
                "asian_markets_overview" in yahoo_data
                and "asian_markets" in yahoo_data["asian_markets_overview"]
            ):
                markets = yahoo_data["asian_markets_overview"]["asian_markets"]

                for market_name, market_data in markets.items():
                    if "error" not in market_data:
                        # Create structured text for each market
                        market_text = self._format_market_data(market_name, market_data)

                        # Create document with metadata
                        doc = Document(
                            page_content=market_text,
                            metadata={
                                "source": "yahoo_finance",
                                "data_type": "market_data",
                                "market_name": market_name,
                                "symbol": market_data.get("ticker", ""),
                                "timestamp": market_data.get("last_updated", ""),
                                "chunk_type": "market_overview",
                            },
                        )
                        documents.append(doc)

            # Chunk individual market data
            if "key_individual_markets" in yahoo_data:
                for symbol, market_data in yahoo_data["key_individual_markets"].items():
                    if "error" not in market_data:
                        market_text = self._format_individual_market_data(
                            symbol, market_data
                        )

                        doc = Document(
                            page_content=market_text,
                            metadata={
                                "source": "yahoo_finance",
                                "data_type": "individual_market",
                                "symbol": symbol,
                                "timestamp": market_data.get("last_updated", ""),
                                "chunk_type": "individual_market",
                            },
                        )
                        documents.append(doc)

        except Exception as e:
            logger.error(f"Error chunking Yahoo Finance data: {str(e)}")

        return documents

    def chunk_gdelt_data(self, gdelt_data: Dict[str, Any]) -> List[Document]:
        """Chunk GDELT news data into documents"""
        documents = []

        try:
            if "news_by_topics" in gdelt_data:
                for topic_name, topic_data in gdelt_data["news_by_topics"].items():
                    if "articles" in topic_data:
                        for article in topic_data["articles"]:
                            # Create structured text for each article
                            article_text = self._format_news_article(
                                article, topic_name
                            )

                            doc = Document(
                                page_content=article_text,
                                metadata={
                                    "source": "gdelt",
                                    "data_type": "news_article",
                                    "topic": topic_name,
                                    "title": article.get("title", ""),
                                    "url": article.get("url", ""),
                                    "date": article.get("date", ""),
                                    "domain": article.get("domain", ""),
                                    "chunk_type": "news_article",
                                },
                            )
                            documents.append(doc)

        except Exception as e:
            logger.error(f"Error chunking GDELT data: {str(e)}")

        return documents

    def chunk_trading_economics_data(self, te_data: Dict[str, Any]) -> List[Document]:
        """Chunk Trading Economics data into documents"""
        documents = []

        try:
            if "market_overview" in te_data:
                overview = te_data["market_overview"]

                # Chunk commodities data
                if (
                    "commodities" in overview
                    and "commodities" in overview["commodities"]
                ):
                    for commodity in overview["commodities"]["commodities"]:
                        commodity_text = self._format_commodity_data(commodity)

                        doc = Document(
                            page_content=commodity_text,
                            metadata={
                                "source": "trading_economics",
                                "data_type": "commodity",
                                "symbol": commodity.get("symbol", ""),
                                "name": commodity.get("name", ""),
                                "timestamp": commodity.get("last_updated", ""),
                                "chunk_type": "commodity",
                            },
                        )
                        documents.append(doc)

                # Chunk bonds data
                if "bonds" in overview and "bonds" in overview["bonds"]:
                    for bond in overview["bonds"]["bonds"]:
                        bond_text = self._format_bond_data(bond)

                        doc = Document(
                            page_content=bond_text,
                            metadata={
                                "source": "trading_economics",
                                "data_type": "bond",
                                "symbol": bond.get("symbol", ""),
                                "name": bond.get("name", ""),
                                "country": bond.get("country", ""),
                                "timestamp": bond.get("last_updated", ""),
                                "chunk_type": "bond",
                            },
                        )
                        documents.append(doc)

                # Chunk currencies data
                if "currencies" in overview and "currencies" in overview["currencies"]:
                    for currency in overview["currencies"]["currencies"]:
                        currency_text = self._format_currency_data(currency)

                        doc = Document(
                            page_content=currency_text,
                            metadata={
                                "source": "trading_economics",
                                "data_type": "currency",
                                "symbol": currency.get("symbol", ""),
                                "name": currency.get("name", ""),
                                "timestamp": currency.get("last_updated", ""),
                                "chunk_type": "currency",
                            },
                        )
                        documents.append(doc)

                # Chunk economic indicators
                if (
                    "economic_indicators" in overview
                    and "economic_indicators" in overview["economic_indicators"]
                ):
                    for indicator in overview["economic_indicators"][
                        "economic_indicators"
                    ]:
                        indicator_text = self._format_economic_indicator(indicator)

                        doc = Document(
                            page_content=indicator_text,
                            metadata={
                                "source": "trading_economics",
                                "data_type": "economic_indicator",
                                "country": indicator.get("country", ""),
                                "indicator": indicator.get("indicator", ""),
                                "category": indicator.get("category", ""),
                                "timestamp": indicator.get("last_updated", ""),
                                "chunk_type": "economic_indicator",
                            },
                        )
                        documents.append(doc)

        except Exception as e:
            logger.error(f"Error chunking Trading Economics data: {str(e)}")

        return documents

    def chunk_all_data(self, all_data: Dict[str, Any]) -> List[Document]:
        """Chunk all data from all sources"""
        all_documents = []

        try:
            if "sources" in all_data:
                sources = all_data["sources"]

                # Chunk Yahoo Finance data
                if "yahoo_finance" in sources:
                    yahoo_docs = self.chunk_yahoo_finance_data(sources["yahoo_finance"])
                    all_documents.extend(yahoo_docs)

                # Chunk GDELT data
                if "gdelt" in sources:
                    gdelt_docs = self.chunk_gdelt_data(sources["gdelt"])
                    all_documents.extend(gdelt_docs)

                # Chunk Trading Economics data
                if "trading_economics" in sources:
                    te_docs = self.chunk_trading_economics_data(
                        sources["trading_economics"]
                    )
                    all_documents.extend(te_docs)

        except Exception as e:
            logger.error(f"Error chunking all data: {str(e)}")

        return all_documents

    def _format_market_data(self, market_name: str, market_data: Dict[str, Any]) -> str:
        """Format market data into readable text"""
        return f"""
Market: {market_name}
Symbol: {market_data.get('ticker', 'N/A')}
Current Price: {market_data.get('current_price', 'N/A')}
Previous Close: {market_data.get('previous_close', 'N/A')}
Change: {market_data.get('change', 'N/A')} ({market_data.get('change_percent', 'N/A')}%)
Volume: {market_data.get('volume', 'N/A')}
52-Week High: {market_data.get('high_52w', 'N/A')}
52-Week Low: {market_data.get('low_52w', 'N/A')}
Market Cap: {market_data.get('market_cap', 'N/A')}
PE Ratio: {market_data.get('pe_ratio', 'N/A')}
Company Name: {market_data.get('company_name', 'N/A')}
Sector: {market_data.get('sector', 'N/A')}
Industry: {market_data.get('industry', 'N/A')}
Last Updated: {market_data.get('last_updated', 'N/A')}
        """.strip()

    def _format_individual_market_data(
        self, symbol: str, market_data: Dict[str, Any]
    ) -> str:
        """Format individual market data into readable text"""
        return f"""
Individual Market Data for {symbol}
Current Price: {market_data.get('current_price', 'N/A')}
Previous Close: {market_data.get('previous_close', 'N/A')}
Change: {market_data.get('change', 'N/A')} ({market_data.get('change_percent', 'N/A')}%)
Volume: {market_data.get('volume', 'N/A')}
52-Week High: {market_data.get('high_52w', 'N/A')}
52-Week Low: {market_data.get('low_52w', 'N/A')}
Market Cap: {market_data.get('market_cap', 'N/A')}
PE Ratio: {market_data.get('pe_ratio', 'N/A')}
Company Name: {market_data.get('company_name', 'N/A')}
Sector: {market_data.get('sector', 'N/A')}
Industry: {market_data.get('industry', 'N/A')}
Last Updated: {market_data.get('last_updated', 'N/A')}
        """.strip()

    def _format_news_article(self, article: Dict[str, Any], topic: str) -> str:
        """Format news article into readable text"""
        return f"""
News Article - Topic: {topic}
Title: {article.get('title', 'N/A')}
Date: {article.get('date', 'N/A')}
Domain: {article.get('domain', 'N/A')}
Language: {article.get('language', 'N/A')}
URL: {article.get('url', 'N/A')}
Query: {article.get('query', 'N/A')}
Last Updated: {article.get('last_updated', 'N/A')}
        """.strip()

    def _format_commodity_data(self, commodity: Dict[str, Any]) -> str:
        """Format commodity data into readable text"""
        return f"""
Commodity Data
Symbol: {commodity.get('symbol', 'N/A')}
Name: {commodity.get('name', 'N/A')}
Date: {commodity.get('date', 'N/A')}
Last Price: {commodity.get('last', 'N/A')}
Daily Change: {commodity.get('daily_change', 'N/A')}
YTD Change: {commodity.get('ytd_change', 'N/A')}
Last Updated: {commodity.get('last_updated', 'N/A')}
        """.strip()

    def _format_bond_data(self, bond: Dict[str, Any]) -> str:
        """Format bond data into readable text"""
        return f"""
Bond Data
Symbol: {bond.get('symbol', 'N/A')}
Name: {bond.get('name', 'N/A')}
Country: {bond.get('country', 'N/A')}
Date: {bond.get('date', 'N/A')}
Last Price: {bond.get('last', 'N/A')}
Daily Change: {bond.get('daily_change', 'N/A')}
YTD Change: {bond.get('ytd_change', 'N/A')}
Last Updated: {bond.get('last_updated', 'N/A')}
        """.strip()

    def _format_currency_data(self, currency: Dict[str, Any]) -> str:
        """Format currency data into readable text"""
        return f"""
Currency Data
Symbol: {currency.get('symbol', 'N/A')}
Name: {currency.get('name', 'N/A')}
Date: {currency.get('date', 'N/A')}
Last Price: {currency.get('last', 'N/A')}
Daily Change: {currency.get('daily_change', 'N/A')}
YTD Change: {currency.get('ytd_change', 'N/A')}
Last Updated: {currency.get('last_updated', 'N/A')}
        """.strip()

    def _format_economic_indicator(self, indicator: Dict[str, Any]) -> str:
        """Format economic indicator into readable text"""
        return f"""
Economic Indicator
Country: {indicator.get('country', 'N/A')}
Indicator: {indicator.get('indicator', 'N/A')}
Category: {indicator.get('category', 'N/A')}
Title: {indicator.get('title', 'N/A')}
Date: {indicator.get('date', 'N/A')}
Value: {indicator.get('value', 'N/A')}
Unit: {indicator.get('unit', 'N/A')}
Last Updated: {indicator.get('last_updated', 'N/A')}
        """.strip()
