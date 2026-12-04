"""Duck Cloud AI Provider (Free Web Cloud, zero API key, zero login)."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, BrowserContext, Page

import config
from llm.engine.base import BaseAIProvider

logger = logging.getLogger("ppt-bot")


class DuckCloudProvider(BaseAIProvider):
    """Duck.ai Free Web-Cloud AI Provider.
    
    Provides high-speed responses with no registration or API keys needed.
    Runs silently off-screen with persistent session preferences.
    """

    def __init__(self, profile_dir: Optional[Path] = None, timeout_seconds: int = 45) -> None:
        self._profile_dir = profile_dir or (config.PROFILES_DIR / "duckai")
        self._timeout_seconds = timeout_seconds
        self._lock = asyncio.Lock()

    @property
    def name(self) -> str:
        return "duck"

    @property
    def display_name(self) -> str:
        return "🦙 Duck Cloud AI (Instant)"

    @property
    def description(self) -> str:
        return "Fast free cloud model via Duck.ai. Zero login, no token limits."

    async def ask(self, prompt: str) -> str:
        """Sends prompt to Duck.ai and returns the generated response text."""
        async with self._lock:
            return await self._execute_query(prompt)

    async def _execute_query(self, prompt: str) -> str:
        self._profile_dir.mkdir(parents=True, exist_ok=True)
        
        async with async_playwright() as pw:
            # Launch persistent context off-screen to run completely invisible
            context: BrowserContext = await pw.chromium.launch_persistent_context(
                user_data_dir=str(self._profile_dir),
                channel="chrome",
                headless=False,
                viewport={"width": 1280, "height": 800},
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-blink-features=AutomationControlled",
                    "--window-position=-3500,-3500",
                    "--window-size=1280,800",
                ],
                ignore_default_args=["--enable-automation"],
            )

            try:
                page: Page = context.pages[0] if context.pages else await context.new_page()
                page.set_default_timeout(self._timeout_seconds * 1000)

                logger.info("Navigating to Duck.ai...")
                await page.goto("https://duckduckgo.com/aichat", wait_until="domcontentloaded")
                await asyncio.sleep(1.5)

                # Dismiss one-time agreement modal if present
                for btn_sel in [
                    "button:has-text('Get Started')",
                    "button:has-text('Agree')",
                    "button:has-text('Continue')",
                    "button:has-text('I Agree')",
                ]:
                    try:
                        btn = await page.query_selector(btn_sel)
                        if btn and await btn.is_visible():
                            logger.info("Accepting Duck.ai terms modal...")
                            await btn.click()
                            await asyncio.sleep(1)
                            break
                    except Exception:
                        pass

                # Locate prompt input textarea
                textarea = await page.wait_for_selector("textarea", timeout=12000)
                if not textarea:
                    raise RuntimeError("Could not find Duck.ai prompt input field.")

                # Type prompt and send
                await textarea.fill(prompt)
                await asyncio.sleep(0.3)

                send_btn = await page.query_selector(
                    "button[type='submit'], button[aria-label*='Send'], button:has-text('Ask')"
                )
                if send_btn and await send_btn.is_enabled():
                    await send_btn.click()
                else:
                    await textarea.press("Enter")

                logger.info("Prompt sent to Duck.ai; waiting for answer...")

                # Poll for completion
                start_time = asyncio.get_event_loop().time()
                last_captured = ""

                while (asyncio.get_event_loop().time() - start_time) < self._timeout_seconds:
                    await asyncio.sleep(1.2)

                    # Extract current response candidates from the page
                    extracted = await page.evaluate(
                        """() => {
                            const stopBtn = document.querySelector("button[aria-label*='Stop']");
                            const isGenerating = !!stopBtn;
                            
                            // Find elements rendered by streamdown markdown or message paragraphs
                            const streamdownDivs = Array.from(document.querySelectorAll("div:has(> [data-streamdown]), div[class*='space-y-4']"));
                            if (streamdownDivs.length > 0) {
                                const lastDiv = streamdownDivs[streamdownDivs.length - 1];
                                const text = lastDiv.innerText.trim();
                                if (text.length > 0) {
                                    return { text, isGenerating };
                                }
                            }
                            
                            // Fallback: check paragraphs excluding system prompts
                            const ps = Array.from(document.querySelectorAll("p"))
                                .map(p => p.innerText.trim())
                                .filter(p => p && !p.includes("DuckDuckGo") && !p.includes("Privacy") && !p.includes("mistakes"));
                            if (ps.length > 0) {
                                return { text: ps[ps.length - 1], isGenerating };
                            }
                            
                            return { text: "", isGenerating };
                        }"""
                    )

                    text = extracted.get("text", "").strip()
                    is_generating = extracted.get("isGenerating", False)

                    if text and text != prompt:
                        last_captured = text

                    # If text was captured and generation has finished (stop button gone)
                    if last_captured and not is_generating:
                        # Allow tiny buffer for final render tokens
                        await asyncio.sleep(0.5)
                        logger.info("Duck.ai query completed successfully (%d chars)", len(last_captured))
                        return last_captured

                if last_captured:
                    return last_captured

                raise TimeoutError(f"Duck.ai did not return an answer within {self._timeout_seconds}s.")

            finally:
                await context.close()
