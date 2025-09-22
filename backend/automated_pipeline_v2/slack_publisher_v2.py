"""
Slack Publisher V2
Publishes single articles to Slack with enhanced formatting
"""

import logging
import requests
import os
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class SlackPublisherV2:
    """Enhanced Slack publisher for single article posts"""

    def __init__(self, bot_token: str = None):
        """
        Initialize Slack Publisher V2

        Args:
            bot_token: Slack bot token (if None, uses environment variable)
        """
        self.bot_token = bot_token or os.getenv("SLACK_BOT_TOKEN")
        self.base_url = "https://slack.com/api"
        self.default_channel = "tech-news-daily"

        if not self.bot_token:
            logger.error("Slack bot token not provided")
            raise ValueError("Slack bot token is required")

    def _make_slack_request(
        self, endpoint: str, data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Make a request to Slack API

        Args:
            endpoint: Slack API endpoint
            data: Request data

        Returns:
            API response
        """
        try:
            headers = {
                "Authorization": f"Bearer {self.bot_token}",
                "Content-Type": "application/json",
            }

            url = f"{self.base_url}/{endpoint}"
            response = requests.post(url, json=data, headers=headers)

            if response.status_code == 200:
                return response.json()
            else:
                logger.error(
                    f"Slack API error: {response.status_code} - {response.text}"
                )
                return {"ok": False, "error": f"HTTP {response.status_code}"}

        except Exception as e:
            logger.error(f"Error making Slack request: {e}")
            return {"ok": False, "error": str(e)}

    def create_channel(self, channel_name: str) -> Dict[str, Any]:
        """
        Create a Slack channel if it doesn't exist

        Args:
            channel_name: Name of the channel to create

        Returns:
            Channel creation result
        """
        try:
            # First check if channel already exists
            channel_id = self.get_channel_id(channel_name)
            if channel_id:
                logger.info(f"Channel {channel_name} already exists")
                return {"ok": True, "channel": {"name": channel_name, "id": channel_id}}

            # Try to create the channel
            data = {"name": channel_name, "is_private": False}
            result = self._make_slack_request("conversations.create", data)

            if result.get("ok"):
                logger.info(f"Created channel: {channel_name}")
                return result
            else:
                error = result.get("error", "Unknown error")
                if "name_taken" in error or "already_exists" in error:
                    logger.info(f"Channel {channel_name} already exists")
                    # Try to get the channel ID again after creation attempt
                    channel_id = self.get_channel_id(channel_name)
                    if channel_id:
                        return {
                            "ok": True,
                            "channel": {"name": channel_name, "id": channel_id},
                        }
                    else:
                        return {"ok": True, "channel": {"name": channel_name}}
                elif "not_authed" in error or "invalid_auth" in error:
                    logger.error(f"Slack authentication failed: {error}")
                    return {"ok": False, "error": f"Authentication failed: {error}"}
                elif "missing_scope" in error:
                    logger.error(f"Missing Slack permissions: {error}")
                    return {"ok": False, "error": f"Missing permissions: {error}"}
                elif "channel_not_found" in error:
                    # Channel doesn't exist and we can't create it
                    logger.error(f"Cannot create channel {channel_name}: {error}")
                    return {
                        "ok": False,
                        "error": f"Cannot create channel {channel_name}: {error}",
                    }
                else:
                    logger.error(f"Error creating channel: {error}")
                    return result

        except Exception as e:
            logger.error(f"Error creating channel: {e}")
            return {"ok": False, "error": str(e)}

    def get_channel_id(self, channel_name: str) -> Optional[str]:
        """
        Get channel ID by name, using the same approach as Pipeline V1

        Args:
            channel_name: Name of the channel

        Returns:
            Channel ID or None if not found
        """
        try:
            # Use the same approach as Pipeline V1 - simple GET request with limit
            headers = {
                "Authorization": f"Bearer {self.bot_token}",
                "Content-Type": "application/json; charset=utf-8",
            }

            import requests

            resp = requests.get(
                f"{self.base_url}/conversations.list",
                headers=headers,
                params={"limit": 1000},
                timeout=15,
            )

            data = resp.json()
            if data.get("ok"):
                channels = data.get("channels", [])
                logger.info(
                    f"Found {len(channels)} channels. Looking for: {channel_name}"
                )

                # Log all channel names for debugging
                channel_names = [ch.get("name") for ch in channels]
                logger.info(f"Available channels: {channel_names}")

                # Try exact match first
                for channel in channels:
                    if channel.get("name") == channel_name:
                        channel_id = channel.get("id")
                        logger.info(
                            f"Found channel {channel_name} with ID: {channel_id}"
                        )
                        return channel_id

                # If exact match fails, try common variations
                variations = []
                if channel_name == "tech-news-daily":
                    variations = ["daily-news-test", "tech-news", "daily-news"]
                elif channel_name == "daily-news-test":
                    variations = ["tech-news-daily", "daily-news", "tech-news"]

                for variation in variations:
                    for channel in channels:
                        if channel.get("name") == variation:
                            channel_id = channel.get("id")
                            logger.info(
                                f"Found variation channel {variation} with ID: {channel_id} (looking for {channel_name})"
                            )
                            return channel_id
            else:
                error = data.get("error", "Unknown error")
                logger.error(f"Failed to list channels: {error}")
                if "not_authed" in error or "invalid_auth" in error:
                    logger.error("Slack authentication failed - check bot token")
                elif "missing_scope" in error:
                    logger.error(
                        "Missing Slack permissions - bot needs channels:read scope"
                    )

            logger.warning(f"Channel {channel_name} not found in available channels")
            return None

        except Exception as e:
            logger.error(f"Error getting channel ID: {e}")
            return None

    def join_channel(self, channel_name: str) -> Dict[str, Any]:
        """
        Join a channel if the bot is not already a member

        Args:
            channel_name: Name of the channel to join

        Returns:
            Join result
        """
        try:
            # First get the channel ID
            channel_id = self.get_channel_id(channel_name)
            if not channel_id:
                return {"ok": False, "error": f"Channel {channel_name} not found"}

            # Try to join the channel
            data = {"channel": channel_id}
            result = self._make_slack_request("conversations.join", data)

            if result.get("ok"):
                logger.info(f"Successfully joined channel: {channel_name}")
                return result
            else:
                error = result.get("error", "Unknown error")
                if "already_in_channel" in error:
                    logger.info(f"Bot is already in channel: {channel_name}")
                    return {"ok": True, "already_member": True}
                else:
                    logger.error(f"Failed to join channel {channel_name}: {error}")
                    return result

        except Exception as e:
            logger.error(f"Error joining channel: {e}")
            return {"ok": False, "error": str(e)}

    def list_all_channels(self) -> Dict[str, Any]:
        """
        List all available channels for debugging, using Pipeline V1 approach

        Returns:
            Dictionary with all available channels
        """
        try:
            # Use the same approach as Pipeline V1
            headers = {
                "Authorization": f"Bearer {self.bot_token}",
                "Content-Type": "application/json; charset=utf-8",
            }

            import requests

            resp = requests.get(
                f"{self.base_url}/conversations.list",
                headers=headers,
                params={"limit": 1000},
                timeout=15,
            )

            data = resp.json()
            if data.get("ok"):
                channels = data.get("channels", [])
                channel_info = []
                for channel in channels:
                    channel_info.append(
                        {
                            "name": channel.get("name"),
                            "id": channel.get("id"),
                            "is_private": channel.get("is_private", False),
                            "is_member": channel.get("is_member", False),
                            "is_archived": channel.get("is_archived", False),
                        }
                    )

                return {
                    "ok": True,
                    "channels": channel_info,
                    "total_channels": len(channels),
                }
            else:
                return {
                    "ok": False,
                    "error": data.get("error", "Unknown error"),
                    "channels": [],
                }

        except Exception as e:
            logger.error(f"Error listing channels: {e}")
            return {"ok": False, "error": str(e), "channels": []}

    def format_article_message(self, article: Dict[str, Any]) -> str:
        """
        Format article data into a Slack message

        Args:
            article: Article data dictionary

        Returns:
            Formatted message string
        """
        try:
            # Extract article information
            title = article.get("title", "No Title")
            link = article.get("link", "")
            summary = article.get("summary", "")
            feed_title = article.get("feed_title", "Unknown Source")
            published = article.get("published", "")
            author = article.get("author", "")

            # Clean up summary (remove HTML tags)
            import re

            clean_summary = re.sub(r"<[^>]+>", "", summary)
            clean_summary = clean_summary.strip()

            # Truncate summary if too long
            if len(clean_summary) > 500:
                clean_summary = clean_summary[:500] + "..."

            # Format published date
            formatted_date = ""
            if published:
                try:
                    from dateutil import parser

                    parsed_date = parser.parse(published)
                    formatted_date = parsed_date.strftime("%B %d, %Y at %I:%M %p")
                except:
                    formatted_date = published

            # Build message
            message_parts = [
                f"📰 *{title}*",
                "",
                f"🔗 {link}",
                "",
                f"📡 *Source:* {feed_title}",
            ]

            if author:
                message_parts.append(f"✍️ *Author:* {author}")

            if formatted_date:
                message_parts.append(f"📅 *Published:* {formatted_date}")

            if clean_summary:
                message_parts.extend(["", "*Summary:*", clean_summary])

            # Add timestamp
            # message_parts.extend(
            #     [
            #         "",
            #         f"🤖 *Posted by Automated Pipeline V2* • {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            #     ]
            # )

            return "\n".join(message_parts)

        except Exception as e:
            logger.error(f"Error formatting article message: {e}")
            return f"📰 {article.get('title', 'Article')}\n🔗 {article.get('link', '')}"

    def post_article(
        self, article: Dict[str, Any], channel_name: str = None
    ) -> Dict[str, Any]:
        """
        Post a single article to Slack

        Args:
            article: Article data dictionary
            channel_name: Slack channel name (defaults to configured channel)

        Returns:
            Post result
        """
        try:
            channel = channel_name or self.default_channel

            # Ensure channel exists
            channel_result = self.create_channel(channel)
            if not channel_result.get("ok"):
                return channel_result

            # Get channel ID
            channel_id = self.get_channel_id(channel)
            if not channel_id:
                return {"ok": False, "error": f"Could not find channel: {channel}"}

            # Format message
            message = self.format_article_message(article)

            # Post message
            data = {
                "channel": channel_id,
                "text": message,
                "unfurl_links": True,
                "unfurl_media": True,
            }

            result = self._make_slack_request("chat.postMessage", data)

            if result.get("ok"):
                logger.info(f"Successfully posted article to #{channel}")
                return {
                    "ok": True,
                    "channel": channel,
                    "message_ts": result.get("ts"),
                    "article_title": article.get("title", "Unknown"),
                }
            else:
                logger.error(f"Error posting article: {result.get('error')}")
                return result

        except Exception as e:
            logger.error(f"Error posting article: {e}")
            return {"ok": False, "error": str(e)}

    def post_article_with_blocks(
        self, article: Dict[str, Any], channel_name: str = None
    ) -> Dict[str, Any]:
        """
        Post article using Slack Block Kit for better formatting

        Args:
            article: Article data dictionary
            channel_name: Slack channel name

        Returns:
            Post result
        """
        try:
            channel = channel_name or self.default_channel

            # Ensure channel exists
            channel_result = self.create_channel(channel)
            if not channel_result.get("ok"):
                return channel_result

            # Get channel ID
            channel_id = self.get_channel_id(channel)
            if not channel_id:
                # Try to join the channel if it exists but bot isn't a member
                logger.info(f"Channel {channel} not found, attempting to join...")
                join_result = self.join_channel(channel)
                if join_result.get("ok"):
                    # Try getting channel ID again after joining
                    channel_id = self.get_channel_id(channel)
                    if not channel_id:
                        return {
                            "ok": False,
                            "error": f"Could not find channel: {channel} after joining attempt",
                        }
                else:
                    return {
                        "ok": False,
                        "error": f"Could not find or join channel: {channel}. Error: {join_result.get('error')}",
                    }

            # Build blocks
            blocks = self._build_article_blocks(article)

            # Post message with blocks
            data = {"channel": channel_id, "blocks": blocks, "unfurl_links": True}

            result = self._make_slack_request("chat.postMessage", data)

            if result.get("ok"):
                logger.info(f"Successfully posted article with blocks to #{channel}")
                return {
                    "ok": True,
                    "channel": channel,
                    "message_ts": result.get("ts"),
                    "article_title": article.get("title", "Unknown"),
                }
            else:
                logger.error(
                    f"Error posting article with blocks: {result.get('error')}"
                )
                return result

        except Exception as e:
            logger.error(f"Error posting article with blocks: {e}")
            return {"ok": False, "error": str(e)}

    def _build_article_blocks(self, article: Dict[str, Any]) -> list:
        """
        Build Slack Block Kit blocks for article with simplified format

        Args:
            article: Article data dictionary (can be original article or drafted article)

        Returns:
            List of block objects
        """
        title = article.get("title", "No Title")

        # Check if this is a drafted article or original article
        is_drafted = article.get("drafted", False)

        if is_drafted:
            # For drafted articles, use the drafted content
            content = article.get("content", "")
            topic = article.get("topic", "general")
            word_count = article.get("word_count", 0)

            blocks = [
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"*{title}*"},
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": content},
                },
                {
                    "type": "context",
                    "elements": [
                        {
                            "type": "mrkdwn",
                            "text": f"Drafted from {len(article.get('source_articles', []))} articles • {word_count} words",
                        }
                    ],
                },
            ]
        else:
            # For original articles, use the existing logic
            link = article.get("link", "")
            summary = article.get("summary", "")

            # Clean up summary
            import re

            clean_summary = re.sub(r"<[^>]+>", "", summary)
            clean_summary = clean_summary.strip()

            # Truncate summary to keep it concise
            if len(clean_summary) > 300:
                clean_summary = clean_summary[:300] + "..."

            # If no summary available, create a simple one
            if not clean_summary:
                clean_summary = (
                    f"Read more about this tech news story from the link below."
                )

            blocks = [
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"*{title}*"},
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": clean_summary},
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"<{link}|Read full article>"},
                },
            ]

        return blocks
