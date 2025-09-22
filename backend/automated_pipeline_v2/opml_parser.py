"""
OPML Parser for RSS Feed Management
Parses OPML files to extract RSS feed URLs and metadata
"""

import xml.etree.ElementTree as ET
import logging
from typing import List, Dict, Any
import os

logger = logging.getLogger(__name__)


class OPMLParser:
    """Parser for OPML files containing RSS feed definitions"""

    def __init__(self, opml_file_path: str = None):
        """
        Initialize OPML parser

        Args:
            opml_file_path: Path to OPML file. If None, uses default tech news feeds
        """
        self.opml_file_path = opml_file_path or self._get_default_opml_path()

    def _get_default_opml_path(self) -> str:
        """Get default OPML file path"""
        # Use the provided OPML file path
        return r"c:\Users\acer\Downloads\tech_news_starter_feeds.opml"

    def parse_opml(self) -> List[Dict[str, Any]]:
        """
        Parse OPML file and extract RSS feed information

        Returns:
            List of dictionaries containing feed information
        """
        try:
            if not os.path.exists(self.opml_file_path):
                logger.error(f"OPML file not found: {self.opml_file_path}")
                return []

            tree = ET.parse(self.opml_file_path)
            root = tree.getroot()

            feeds = []
            self._extract_feeds(root, feeds)

            logger.info(f"Parsed {len(feeds)} RSS feeds from OPML file")
            return feeds

        except Exception as e:
            logger.error(f"Error parsing OPML file: {e}")
            return []

    def _extract_feeds(
        self, element: ET.Element, feeds: List[Dict[str, Any]], category: str = ""
    ):
        """
        Recursively extract RSS feeds from OPML structure

        Args:
            element: XML element to process
            feeds: List to store extracted feeds
            category: Current category name
        """
        # Check if this is an RSS feed
        if element.get("type") == "rss":
            feed_info = {
                "title": element.get("text", "Unknown"),
                "url": element.get("xmlUrl", ""),
                "html_url": element.get("htmlUrl", ""),
                "category": category.strip(),
                "source": "opml",
            }

            if feed_info["url"]:  # Only add if URL is present
                feeds.append(feed_info)
                logger.debug(f"Added feed: {feed_info['title']} - {feed_info['url']}")

        # Process child elements
        for child in element:
            # Update category if this is a category outline
            current_category = category
            if child.get("text") and not child.get("type"):
                current_category = f"{category} > {child.get('text')}".strip(" > ")

            self._extract_feeds(child, feeds, current_category)

    def get_feeds_by_category(self, category: str = None) -> List[Dict[str, Any]]:
        """
        Get feeds filtered by category

        Args:
            category: Category to filter by (optional)

        Returns:
            List of feeds in the specified category
        """
        all_feeds = self.parse_opml()

        if not category:
            return all_feeds

        return [
            feed
            for feed in all_feeds
            if category.lower() in feed.get("category", "").lower()
        ]

    def get_random_feed(self) -> Dict[str, Any]:
        """
        Get a random feed from the OPML file

        Returns:
            Random feed dictionary or empty dict if no feeds found
        """
        import random

        feeds = self.parse_opml()
        if not feeds:
            return {}

        return random.choice(feeds)

    def get_feed_categories(self) -> List[str]:
        """
        Get list of all unique categories in the OPML file

        Returns:
            List of unique category names
        """
        feeds = self.parse_opml()
        categories = set()

        for feed in feeds:
            category = feed.get("category", "").strip()
            if category:
                categories.add(category)

        return sorted(list(categories))

    def validate_feeds(self) -> Dict[str, Any]:
        """
        Validate that all feeds in OPML are accessible

        Returns:
            Dictionary with validation results
        """
        import requests

        feeds = self.parse_opml()
        results = {
            "total_feeds": len(feeds),
            "valid_feeds": 0,
            "invalid_feeds": 0,
            "errors": [],
        }

        for feed in feeds:
            try:
                response = requests.head(feed["url"], timeout=10)
                if response.status_code == 200:
                    results["valid_feeds"] += 1
                else:
                    results["invalid_feeds"] += 1
                    results["errors"].append(
                        f"{feed['title']}: HTTP {response.status_code}"
                    )
            except Exception as e:
                results["invalid_feeds"] += 1
                results["errors"].append(f"{feed['title']}: {str(e)}")

        return results
