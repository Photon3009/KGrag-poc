"""
Yahoo Finance Service for fetching market data
"""

import yfinance as yf
import pandas as pd
from typing import Dict, List, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class YahooFinanceService:
    """Service for fetching data from Yahoo Finance API"""

    def __init__(self, ticker_symbol: str = None):
        self.ticker_symbol = ticker_symbol
        if ticker_symbol:
            self.ticker = yf.Ticker(ticker_symbol)

        # Extended list of Asian market indices
        self.asian_indices = {
            # Japan
            # "NIKKEI_225": "^N225",
  
            # China
            # "SHANGHAI_COMPOSITE": "000001.SS",
            # "SHENZHEN_COMPONENT": "399001.SZ",
            # "CSI_300": "000300.SS",

            # India
            "SENSEX": "^BSESN",
            "NIFTY_50": "^NSEI",
            "NIFTY_BANK": "^NSEBANK",
    
            # South Korea
            # "KOSPI": "^KS11",
            # "KOSDAQ": "^KQ11",
            # "KOSPI_200": "^KS200",

            # # Taiwan
            # "TAIWAN_WEIGHTED": "^TWII",

            # # Singapore
            # "STRAITS_TIMES": "^STI",
         
            # # Indonesia
            # "JAKARTA_COMPOSITE": "^JKSE",
        
            # # Malaysia
            # "KUALA_LUMPUR": "^KLSE",
         
            # # Thailand
            # "SET_INDEX": "^SET",
     
            # # Australia
            # "ASX_200": "^AXJO",
            # "ALL_ORDINARIES": "^AORD",

            # # New Zealand
            # "NZX_50": "^NZ50",
        }

    def fetch_history(self, period="1mo", interval="1d"):
        """Fetch historical price data for an index/stock."""
        if not self.ticker_symbol:
            raise ValueError("No ticker symbol provided")

        data = self.ticker.history(period=period, interval=interval)
        results = []

        for date, row in data.iterrows():
            results.append(
                {
                    "source": "YahooFinance",
                    "ticker": self.ticker_symbol,
                    "date": date.strftime("%Y-%m-%d"),
                    "open": float(row["Open"]) if pd.notna(row["Open"]) else None,
                    "close": float(row["Close"]) if pd.notna(row["Close"]) else None,
                    "high": float(row["High"]) if pd.notna(row["High"]) else None,
                    "low": float(row["Low"]) if pd.notna(row["Low"]) else None,
                    "volume": int(row["Volume"]) if pd.notna(row["Volume"]) else None,
                }
            )
        return results

    def fetch_current_data(self, symbol: str = None):
        """Fetch current market data for a specific symbol."""
        ticker_symbol = symbol or self.ticker_symbol
        if not ticker_symbol:
            raise ValueError("No ticker symbol provided")

        try:
            ticker = yf.Ticker(ticker_symbol)
            hist = ticker.history(period="7d",interval="1d")
            info = ticker.info

            if hist.empty:
                return {"error": f"No data found for {ticker_symbol}"}

            current_price = hist["Close"].iloc[-1]
            previous_close = hist["Close"].iloc[-2] if len(hist) > 1 else current_price
            change = current_price - previous_close
            change_percent = (
                (change / previous_close) * 100 if previous_close != 0 else 0
            )

            return {
                "source": "YahooFinance",
                "ticker": ticker_symbol,
                "current_price": float(current_price),
                "previous_close": float(previous_close),
                "change": float(change),
                "change_percent": float(change_percent),
                "volume": (
                    int(hist["Volume"].iloc[-1])
                    if pd.notna(hist["Volume"].iloc[-1])
                    else None
                ),
                "high_52w": info.get("fiftyTwoWeekHigh"),
                "low_52w": info.get("fiftyTwoWeekLow"),
                "market_cap": info.get("marketCap"),
                "company_name": info.get("longName", ticker_symbol),
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "last_updated": datetime.now().isoformat(),
            }
        except Exception as e:
            logger.error(f"Error fetching data for {ticker_symbol}: {str(e)}")
            return {"error": f"Failed to fetch data for {ticker_symbol}: {str(e)}"}

    def fetch_asian_markets_overview(self):
        """Fetch overview of all Asian markets."""
        results = {}

        for market_name, symbol in self.asian_indices.items():
            try:
                data = self.fetch_current_data(symbol)
                results[market_name] = data
            except Exception as e:
                logger.error(f"Error fetching {market_name}: {str(e)}")
                results[market_name] = {"error": str(e)}

        return {
            "source": "YahooFinance",
            "asian_markets": results,
            "total_markets": len(self.asian_indices),
            "last_updated": datetime.now().isoformat(),
        }

    def get_available_indices(self):
        """Get list of available Asian indices."""
        return {
            "indices": self.asian_indices,
            "total_count": len(self.asian_indices),
            "last_updated": datetime.now().isoformat(),
        }


# def main():
#     service = YahooFinanceService("^HSI")

#     # print("\n=== Historical Data (1mo) for Hang Seng Index ===")
#     # history = service.fetch_history(period="1mo")
#     # for record in history[:5]:  # print only first 5
#     #     print(record)

#     # print("\n=== Current Data for Hang Seng Index ===")
#     # current = service.fetch_current_data()
#     # print(current)

#     print("\n=== Asian Markets Overview (sample) ===")
#     overview = service.fetch_asian_markets_overview()
#     # Just show first 3 markets to keep output short
#     for k, v in list(overview["asian_markets"].items()):
#         print(k, ":", v)


# if __name__ == "__main__":
#     main()