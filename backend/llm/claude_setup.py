"""Interactive Claude Profile Setup tool.

Run via:
    python -m llm.claude_setup
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from playwright.async_api import async_playwright

import config

CLAUDE_LOGIN_URL = "https://claude.ai/login"

async def run_claude_setup() -> bool:
    profile_dir = config.PROFILES_DIR / "claude"
    profile_dir.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 65)
    print(" CLAUDE WEB PROFILE LOGIN SETUP")
    print(f" Profile Directory: {profile_dir}")
    print("=" * 65)
    print("Opening Google Chrome browser window for Claude...")
    print("Please log into your free Claude account in the browser.")
    print("=" * 65 + "\n")

    async with async_playwright() as pw:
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

        page = context.pages[0] if context.pages else await context.new_page()

        try:
            print("Navigating to https://claude.ai/login ...")
            await page.goto(CLAUDE_LOGIN_URL, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            print(f"Navigation note: {e}")

        print("\n--> Log into your Claude account in the browser.")
        input("\n>>> Press [ENTER] here in the terminal once you are logged in... <<< ")

        await asyncio.sleep(2)
        current_url = page.url.lower()
        is_authenticated = "login" not in current_url and "logout" not in current_url

        print("\n" + "=" * 65)
        if is_authenticated:
            print("LOGIN SUCCESSFUL - Claude profile is logged in and ready!")
        else:
            print("NOTE: You may still need to complete login on next attempt.")
        print("=" * 65 + "\n")

        await context.close()
        return is_authenticated

def main() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(run_claude_setup())

if __name__ == "__main__":
    main()
