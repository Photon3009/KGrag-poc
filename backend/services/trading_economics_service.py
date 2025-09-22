"""
Trading Economics Service for fetching economic data
"""

import requests
from typing import Dict, List, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class TradingEconomicsService:
    """Service for fetching economic data from Trading Economics"""

    BASE_URL = "https://api.tradingeconomics.com"

    def __init__(self, credentials="guest:guest"):
        self.credentials = credentials

    def fetch_commodities(self) -> Dict[str, Any]:
        """Fetch commodity market data."""
        url = f"{self.BASE_URL}/markets/commodities"
        params = {"c": self.credentials}

        try:
            resp = requests.get(url, params=params, timeout=30)

            if resp.status_code != 200:
                return {"error": f"Trading Economics API returned status {resp.status_code}"}

            if "application/json" not in resp.headers.get("Content-Type", ""):
                return {"error": "Invalid response format from Trading Economics API"}

            data = resp.json()
            results = []

            for item in data:
                results.append(
                    {
                        "source": "TradingEconomics",
                        "symbol": item.get("Ticker"),
                        "name": item.get("Name"),
                        "date": item.get("Date"),
                        "last": item.get("Last"),
                        "daily_change": item.get("DailyChange"),
                        "ytd_change": item.get("YTDChange"),
                        "last_updated": datetime.now().isoformat(),
                    }
                )

            return {
                "source": "TradingEconomics",
                "commodities": results,
                "total_count": len(results),
                "last_updated": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error fetching commodities: {str(e)}")
            return {"error": f"Failed to fetch commodities: {str(e)}"}

    def fetch_bonds(self) -> Dict[str, Any]:
        """Fetch bond market data."""
        url = f"{self.BASE_URL}/markets/bonds"
        params = {"c": self.credentials}

        try:
            resp = requests.get(url, params=params, timeout=30)

            if resp.status_code != 200:
                return {"error": f"Trading Economics API returned status {resp.status_code}"}

            data = resp.json()
            results = []

            for item in data:
                results.append(
                    {
                        "source": "TradingEconomics",
                        "symbol": item.get("Ticker"),
                        "name": item.get("Name"),
                        "country": item.get("Country"),
                        "date": item.get("Date"),
                        "last": item.get("Last"),
                        "daily_change": item.get("DailyChange"),
                        "ytd_change": item.get("YTDChange"),
                        "last_updated": datetime.now().isoformat(),
                    }
                )

            return {
                "source": "TradingEconomics",
                "bonds": results,
                "total_count": len(results),
                "last_updated": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error fetching bonds: {str(e)}")
            return {"error": f"Failed to fetch bonds: {str(e)}"}

    def fetch_currencies(self) -> Dict[str, Any]:
        """Fetch currency market data."""
        url = f"{self.BASE_URL}/markets/currencies"
        params = {"c": self.credentials}

        try:
            resp = requests.get(url, params=params, timeout=30)

            if resp.status_code != 200:
                return {"error": f"Trading Economics API returned status {resp.status_code}"}

            data = resp.json()
            results = []

            for item in data:
                results.append(
                    {
                        "source": "TradingEconomics",
                        "symbol": item.get("Ticker"),
                        "name": item.get("Name"),
                        "date": item.get("Date"),
                        "last": item.get("Last"),
                        "daily_change": item.get("DailyChange"),
                        "ytd_change": item.get("YTDChange"),
                        "last_updated": datetime.now().isoformat(),
                    }
                )

            return {
                "source": "TradingEconomics",
                "currencies": results,
                "total_count": len(results),
                "last_updated": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error fetching currencies: {str(e)}")
            return {"error": f"Failed to fetch currencies: {str(e)}"}

    def fetch_asian_economic_indicators(self) -> Dict[str, Any]:
        """Fetch economic indicators for Asian countries."""
        asian_countries = [
            "China",
            "Japan",
            "India",
            "South Korea",
            "Indonesia",
            "Thailand",
            "Malaysia",
            "Singapore",
            "Philippines",
            "Vietnam",
            "Taiwan",
            "Hong Kong",
            "Bangladesh",
            "Pakistan",
            "Sri Lanka",
        ]

        all_indicators = []

        for country in asian_countries:
            try:
                url = f"{self.BASE_URL}/country/{country}"
                params = {"c": self.credentials}

                resp = requests.get(url, params=params, timeout=30)

                if resp.status_code == 200:
                    data = resp.json()
                    for indicator in data:
                        all_indicators.append(
                            {
                                "source": "TradingEconomics",
                                "country": country,
                                "indicator": indicator.get("Category"),
                                "title": indicator.get("Indicator"),
                                "date": indicator.get("DateTime"),
                                "value": indicator.get("Value"),
                                "unit": indicator.get("Unit"),
                                "last_updated": datetime.now().isoformat(),
                            }
                        )

            except Exception as e:
                logger.warning(f"Error fetching indicators for {country}: {str(e)}")
                continue

        return {
            "source": "TradingEconomics",
            "economic_indicators": all_indicators,
            "total_count": len(all_indicators),
            "countries_covered": len(asian_countries),
            "last_updated": datetime.now().isoformat(),
        }

    def fetch_market_overview(self) -> Dict[str, Any]:
        """Fetch comprehensive market overview including commodities, bonds, and currencies."""
        try:
            commodities = self.fetch_commodities()
            bonds = self.fetch_bonds()
            currencies = self.fetch_currencies()
            economic_indicators = self.fetch_asian_economic_indicators()

            return {
                "source": "TradingEconomics",
                "commodities": commodities,
                "bonds": bonds,
                "currencies": currencies,
                "economic_indicators": economic_indicators,
                "last_updated": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error fetching market overview: {str(e)}")
            return {"error": f"Failed to fetch market overview: {str(e)}"}


# # ---------------- MAIN TEST ---------------- #
# if __name__ == "__main__":
#     service = TradingEconomicsService(credentials="guest:guest")

#     print("\n=== Commodities ===")
#     print(service.fetch_commodities())

#     print("\n=== Bonds ===")
#     print(service.fetch_bonds())

#     print("\n=== Currencies ===")
#     print(service.fetch_currencies())

#     print("\n=== Asian Indicators ===")
#     indicators = service.fetch_asian_economic_indicators()
#     print(f"Total indicators: {indicators['total_count']}")

    # print("\n=== Full Market Overview ===")
    # overview = service.fetch_market_overview()
    # print("Overview keys:", overview.keys())
    # print(overview)
