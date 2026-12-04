"""ChatGPT session and profile pool manager.

Tracks account and profile states (active, cooling_down, dead, needs_login)
and rotates them in round-robin fashion with cooldown support.
Supports both persistent browser profiles (default) and cookie session tokens.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Optional

import config

logger = logging.getLogger("ppt-bot")


class NoTokenAvailable(Exception):
    """Raised when no active or eligible cooldown account/token is available."""


@dataclass
class TokenEntry:
    """Represents a credential unit (profile or cookie session) and its lifecycle state."""
    index: int  # 1-based index
    raw_token: str = ""
    profile_name: str = ""
    identifier: str = ""
    status: str = "active"  # "active" | "cooling_down" | "dead" | "needs_login"
    cooldown_until: Optional[datetime] = None

    @property
    def label(self) -> str:
        """User-safe identifier label for logging."""
        if self.profile_name:
            return f"profile '{self.profile_name}'"
        return f"token #{self.index}"


class TokenPool:
    """Pool manager for rotating ChatGPT persistent profiles or session tokens."""

    def __init__(
        self,
        raw_tokens: Optional[list[str]] = None,
        profiles: Optional[list[str]] = None,
        auth_mode: Optional[str] = None,
        cooldown_minutes: Optional[int] = None,
    ) -> None:
        self.cooldown_minutes = (
            cooldown_minutes if cooldown_minutes is not None else config.CHATGPT_COOLDOWN_MINUTES
        )

        # Infer mode if raw_tokens passed explicitly (e.g. from tests)
        if raw_tokens is not None and profiles is None and auth_mode is None:
            self.auth_mode = "cookie"
        else:
            self.auth_mode = auth_mode if auth_mode is not None else config.CHATGPT_AUTH_MODE

        if self.auth_mode == "profile":
            profile_list = profiles if profiles is not None else config.CHATGPT_PROFILES
            self.tokens: list[TokenEntry] = [
                TokenEntry(
                    index=i + 1,
                    identifier=p.strip(),
                    raw_token="",
                    profile_name=p.strip(),
                )
                for i, p in enumerate(profile_list)
                if p.strip()
            ]
        else:
            token_list = raw_tokens if raw_tokens is not None else config.CHATGPT_SESSION_TOKENS
            self.tokens = [
                TokenEntry(
                    index=i + 1,
                    identifier=f"token #{i + 1}",
                    raw_token=t.strip(),
                    profile_name="",
                )
                for i, t in enumerate(token_list)
                if t.strip()
            ]

        self._current_index = 0

    def total_count(self) -> int:
        """Returns the total number of registered accounts/tokens."""
        return len(self.tokens)

    def next_token(self) -> TokenEntry:
        """Finds and returns the next available active account/token.

        Checks for any expired cooldowns and restores them to active.
        Rotates in round-robin fashion.
        Raises NoTokenAvailable if none are available.
        """
        if not self.tokens:
            if self.auth_mode == "profile":
                raise NoTokenAvailable("No ChatGPT profiles configured in CHATGPT_PROFILES.")
            raise NoTokenAvailable("No ChatGPT session tokens configured in CHATGPT_SESSION_TOKENS.")

        now = datetime.now(timezone.utc)

        # 1. Check if any cooling_down entries have passed their cooldown period
        for entry in self.tokens:
            if entry.status == "cooling_down" and entry.cooldown_until:
                if now >= entry.cooldown_until:
                    entry.status = "active"
                    entry.cooldown_until = None
                    logger.info("%s cooldown expired; restored to active status", entry.label)

        # 2. Search for next active entry in round-robin order
        num_items = len(self.tokens)
        for offset in range(num_items):
            idx = (self._current_index + offset) % num_items
            entry = self.tokens[idx]
            if entry.status == "active":
                self._current_index = (idx + 1) % num_items
                return entry

        # 3. No active entry found
        active_count = sum(1 for t in self.tokens if t.status == "active")
        cooling_count = sum(1 for t in self.tokens if t.status == "cooling_down")
        unusable_count = sum(1 for t in self.tokens if t.status in ("dead", "needs_login"))
        logger.warning(
            "No active accounts available. Pool summary: active=%d, cooling_down=%d, unusable=%d",
            active_count,
            cooling_count,
            unusable_count,
        )
        raise NoTokenAvailable("All ChatGPT accounts are either cooling down, dead, or need login.")

    def mark_limited(self, entry: TokenEntry) -> None:
        """Marks an account/token as cooling_down for configured cooldown period."""
        now = datetime.now(timezone.utc)
        entry.status = "cooling_down"
        entry.cooldown_until = now + timedelta(minutes=self.cooldown_minutes)
        logger.warning(
            "%s marked as cooling_down for %d minutes",
            entry.label,
            self.cooldown_minutes,
        )

    def mark_dead(self, entry: TokenEntry, reason: str = "invalid session") -> None:
        """Marks an account/token as permanently dead."""
        entry.status = "dead"
        entry.cooldown_until = None
        logger.error("%s marked as dead (%s)", entry.label, reason)

    def mark_needs_login(self, entry: TokenEntry) -> None:
        """Marks a profile as requiring interactive re-login."""
        entry.status = "needs_login"
        entry.cooldown_until = None
        logger.error("%s marked as needs login", entry.label)

    def are_all_unusable(self) -> bool:
        """Returns True if no accounts/tokens remain in active state or expired cooldown."""
        now = datetime.now(timezone.utc)
        for entry in self.tokens:
            if entry.status == "active":
                return False
            if entry.status == "cooling_down" and entry.cooldown_until and now >= entry.cooldown_until:
                return False
        return True


# Global default token pool instance
_global_token_pool: Optional[TokenPool] = None


def get_token_pool() -> TokenPool:
    """Returns or initializes the global token pool singleton."""
    global _global_token_pool
    if _global_token_pool is None:
        _global_token_pool = TokenPool()
    return _global_token_pool
