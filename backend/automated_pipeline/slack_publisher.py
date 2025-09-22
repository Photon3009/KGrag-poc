"""
Slack Publisher for Automated Pipeline
"""

import os
import logging
import requests
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


class SlackPublisher:
    def __init__(self, bot_token: Optional[str] = None):
        self.bot_token = bot_token or os.getenv("SLACK_BOT_TOKEN")
        if not self.bot_token:
            logger.warning("SLACK_BOT_TOKEN is not set. Slack publishing will fail.")
        self.api_base = "https://slack.com/api"

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.bot_token}",
            "Content-Type": "application/json; charset=utf-8",
        }

    def _ensure_channel(self, channel_name: str) -> Optional[str]:
        try:
            # Try to find existing channel
            resp = requests.get(
                f"{self.api_base}/conversations.list",
                headers=self._headers(),
                params={"limit": 1000},
                timeout=15,
            )
            data = resp.json()
            if data.get("ok"):
                for ch in data.get("channels", []):
                    if ch.get("name") == channel_name:
                        return ch.get("id")

            # Create channel if not exists
            resp = requests.post(
                f"{self.api_base}/conversations.create",
                headers=self._headers(),
                json={"name": channel_name},
                timeout=15,
            )
            data = resp.json()
            if data.get("ok"):
                return data["channel"]["id"]

            logger.error(f"Failed to create channel: {data}")
            return None
        except Exception as e:
            logger.error(f"Error ensuring Slack channel: {e}")
            return None

    def _post_message(self, channel_id: str, text: str) -> bool:
        try:
            resp = requests.post(
                f"{self.api_base}/chat.postMessage",
                headers=self._headers(),
                json={"channel": channel_id, "text": text},
                timeout=15,
            )
            data = resp.json()
            if not data.get("ok"):
                logger.error(f"Failed to post message: {data}")
            return bool(data.get("ok"))
        except Exception as e:
            logger.error(f"Error posting to Slack: {e}")
            return False

    def publish_drafts(
        self, drafts: List[Dict[str, Any]], channel_name: str
    ) -> Dict[str, Any]:
        if not self.bot_token:
            return {"ok": False, "error": "SLACK_BOT_TOKEN not set"}

        channel_id = self._ensure_channel(channel_name)
        if not channel_id:
            return {"ok": False, "error": "Unable to create/find Slack channel"}

        results = []
        success_count = 0
        for i, draft in enumerate(drafts):
            title = draft.get("topic", f"Article {i+1}")
            content = draft.get("content", "")
            confidence = draft.get("confidence_score", 0)
            fc = draft.get("fact_check_result")
            fc_summary = "No fact check"
            if fc:
                if fc.get("has_kg_data"):
                    if fc.get("discrepancies"):
                        fc_summary = f"Fact-check: {len(fc.get('discrepancies', []))} discrepancies"
                    else:
                        fc_summary = "Fact-check: No discrepancies"
                else:
                    fc_summary = "Fact-check: No KG data"

            text = f"*{title}*\nConfidence: {confidence}%\n{fc_summary}\n\n{content}"
            ok = self._post_message(channel_id, text)
            results.append({"title": title, "ok": ok})
            if ok:
                success_count += 1

        return {"ok": success_count == len(drafts), "posted": results}

