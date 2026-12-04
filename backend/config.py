"""Compatibility config for the free-web-ai-pipeline (backend/llm)."""

from pathlib import Path
import os

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_PPT_BOT_PROFILES = Path(r"D:\ppt-bot\storage\profiles")

PROFILES_DIR: Path = _PPT_BOT_PROFILES if _PPT_BOT_PROFILES.exists() else (_PROJECT_ROOT / "data" / "profiles")
LOGS_DIR: Path = _PROJECT_ROOT / "data" / "logs"
LOGS_DIR.mkdir(parents=True, exist_ok=True)

CHATGPT_AUTH_MODE: str = "profile"
CHATGPT_PROFILES: list[str] = ["account1"]
CHATGPT_SESSION_TOKENS: list[str] = []
CHATGPT_HEADLESS: bool = False
CHATGPT_TIMEOUT_SECONDS: int = 90
CHATGPT_COOLDOWN_MINUTES: int = 30

TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
ADMIN_TELEGRAM_ID: str = os.getenv("ADMIN_TELEGRAM_ID", "")
