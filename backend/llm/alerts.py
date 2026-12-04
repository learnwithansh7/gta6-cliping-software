"""Alerts module to notify administrator via Telegram."""

from __future__ import annotations

import logging
import httpx
import config

logger = logging.getLogger("ppt-bot")


def send_admin_alert(message: str) -> bool:
    """Sends a synchronous or fire-and-forget alert message to ADMIN_TELEGRAM_ID."""
    token = config.TELEGRAM_BOT_TOKEN
    admin_id = config.ADMIN_TELEGRAM_ID

    if not token or not admin_id:
        logger.debug("Cannot send admin alert: TELEGRAM_BOT_TOKEN or ADMIN_TELEGRAM_ID not set.")
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": admin_id,
        "text": f"🚨 *[ppt-bot Alert]*\n\n{message}",
        "parse_mode": "Markdown",
    }

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(url, json=payload)
            if resp.status_code == 200:
                logger.info("Admin alert sent successfully.")
                return True
            else:
                logger.error("Failed to send admin alert, status: %s, response: %s", resp.status_code, resp.text)
                return False
    except Exception as exc:
        logger.exception("Error sending admin alert: %s", exc)
        return False
