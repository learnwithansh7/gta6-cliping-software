"""Interactive Google Gemini Profile Setup tool.

Run via:
    python -m llm.gemini_setup
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from playwright.async_api import async_playwright

import config

async def run_gemini_setup() -> bool:
    profile_dir = config.PROFILES_DIR / "gemini"
    profile_dir.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 65)
    print(" GOOGLE GEMINI PROFILE SETUP")
    print(f" Profile Directory: {profile_dir}")
    print("=" * 65)
    print("Opening Google Chrome window for Google Gemini...")
    print("You can sign in with your Google account if you wish (optional).")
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
            print("Navigating to https://gemini.google.com/app ...")
            await page.goto("https://gemini.google.com/app", wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            print(f"Navigation note: {e}")

        print("\n--> Log in to your Google Account if desired.")
        input("\n>>> Press [ENTER] here in the terminal once ready... <<< ")

        await asyncio.sleep(1)
        print("Profile setup complete! Closing browser.")
        await context.close()
        return True

def main() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(run_gemini_setup())

if __name__ == "__main__":
    main()
