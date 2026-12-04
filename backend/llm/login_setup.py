"""Interactive login setup tool for persistent ChatGPT profiles.

Run via:
    python -m llm.login_setup account1
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path
from playwright.async_api import async_playwright

import config
from llm.selectors import (
    CHATGPT_BASE_URL,
    LOGIN_BUTTON_SELECTORS,
    LOGIN_URL_PATTERNS,
    PROMPT_TEXTAREA_SELECTORS,
)

logger = logging.getLogger("ppt-bot")

PROFILE_BUTTON_SELECTORS = [
    "[data-testid='profile-button']",
    "[data-testid='accounts-profile-button']",
    "button[aria-label*='profile' i]",
    "button[aria-label*='user' i]",
    "button[aria-label*='account' i]",
    "img[alt*='User']",
]


async def run_login_setup(profile_name: str) -> bool:
    """Opens Google Chrome with a persistent user data directory and verifies login."""
    profile_dir = config.PROFILES_DIR / profile_name
    profile_dir.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 65)
    print(f" CHATGPT PROFILE LOGIN SETUP : {profile_name}")
    print(f" Profile Directory: {profile_dir}")
    print("=" * 65)
    print("Opening Google Chrome browser window...")
    print("Please log into your ChatGPT account in the browser.")
    print("=" * 65 + "\n")

    async with async_playwright() as pw:
        # Launch using installed Google Chrome channel with persistent profile
        try:
            context = await pw.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir),
                channel="chrome",
                headless=False,
                viewport={"width": 1280, "height": 800},
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-blink-features=AutomationControlled",
                ],
            )
        except Exception as exc:
            # Fallback to standard Chromium if Chrome channel is unavailable
            print(f"Note: Chrome channel launch note ({exc}); falling back to standard Chromium binary.")
            context = await pw.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir),
                headless=False,
                viewport={"width": 1280, "height": 800},
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-blink-features=AutomationControlled",
                ],
            )

        page = context.pages[0] if context.pages else await context.new_page()

        try:
            print("Navigating to https://chatgpt.com/ ...")
            await page.goto(CHATGPT_BASE_URL, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            print(f"Navigation message: {e}. You can continue logging in.")

        print("\n--> Log into your account in the browser.")
        print("--> Complete any 2FA or verification if prompted.")
        # Wait for user input in terminal
        input("\n>>> Press [ENTER] here in the terminal once you are logged in... <<< ")

        print("\nVerifying login status...")
        await asyncio.sleep(2)

        current_url = page.url.lower()
        is_login_url = any(p in current_url for p in LOGIN_URL_PATTERNS)

        # Check for profile avatar / button
        has_profile_btn = False
        for sel in PROFILE_BUTTON_SELECTORS:
            try:
                el = await page.query_selector(sel)
                if el and await el.is_visible():
                    has_profile_btn = True
                    break
            except Exception:
                pass

        # Check for prompt textarea
        has_prompt_box = False
        for sel in PROMPT_TEXTAREA_SELECTORS:
            try:
                el = await page.query_selector(sel)
                if el and await el.is_visible():
                    has_prompt_box = True
                    break
            except Exception:
                pass

        # Check if login buttons are present
        has_login_btn = False
        for sel in LOGIN_BUTTON_SELECTORS:
            try:
                el = await page.query_selector(sel)
                if el and await el.is_visible():
                    has_login_btn = True
                    break
            except Exception:
                pass

        is_authenticated = (has_profile_btn or has_prompt_box) and not is_login_url and not has_login_btn

        print("\n" + "=" * 65)
        if is_authenticated:
            print(f"LOGIN OK - Profile '{profile_name}' is logged in and ready!")
            print("=" * 65 + "\n")
        else:
            print(f"NOT LOGGED IN - Profile '{profile_name}' does not appear to be logged in.")
            print("Please run this setup again and complete the login process.")
            print("=" * 65 + "\n")

        await context.close()
        return is_authenticated


def main() -> None:
    if len(sys.argv) > 1:
        target_profile = sys.argv[1].strip()
    elif config.CHATGPT_PROFILES:
        target_profile = config.CHATGPT_PROFILES[0]
    else:
        target_profile = "account1"

    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    success = asyncio.run(run_login_setup(target_profile))
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
