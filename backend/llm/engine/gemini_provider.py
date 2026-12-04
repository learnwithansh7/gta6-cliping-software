"""Google Gemini Free Web Cloud AI Provider (Zero API key, persistent off-screen profile)."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, BrowserContext, Page

import config
from llm.engine.base import BaseAIProvider

logger = logging.getLogger("ppt-bot")


class GeminiCloudProvider(BaseAIProvider):
    """Google Gemini Web Cloud AI Provider.
    
    Accesses Google Gemini via persistent browser session silently off-screen.
    No paid API keys required.
    """

    def __init__(self, profile_dir: Optional[Path] = None, timeout_seconds: int = 60) -> None:
        self._profile_dir = profile_dir or (config.PROFILES_DIR / "gemini")
        self._timeout_seconds = timeout_seconds
        self._lock = asyncio.Lock()

    @property
    def name(self) -> str:
        return "gemini"

    @property
    def display_name(self) -> str:
        return "✨ Google Gemini Free Web"

    @property
    def description(self) -> str:
        return "Google Gemini Cloud (Flash-Lite). High-speed reasoning with zero API cost."

    async def ask(self, prompt: str) -> str:
        """Sends prompt to Google Gemini and returns the generated response text."""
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

                logger.info("Navigating to Google Gemini...")
                await page.goto("https://gemini.google.com/app", wait_until="domcontentloaded")
                await asyncio.sleep(2)

                # Locate Gemini's prompt input box
                input_selector = (
                    "div[aria-label*='prompt' i], "
                    "rich-textarea div[contenteditable='true'], "
                    "div[contenteditable='true'][role='textbox'], "
                    "textarea"
                )
                input_box = await page.wait_for_selector(input_selector, timeout=15000)
                if not input_box:
                    raise RuntimeError("Could not find Google Gemini prompt input area.")

                # Click and input prompt
                await input_box.click()
                await input_box.fill(prompt)
                await asyncio.sleep(0.3)

                # Find send button or press Enter
                send_btn = await page.query_selector(
                    "button[aria-label*='Send' i], "
                    "button[aria-label*='Submit' i], "
                    "button.send-button"
                )
                if send_btn and await send_btn.is_enabled():
                    await send_btn.click()
                else:
                    await input_box.press("Enter")

                logger.info("Prompt sent to Google Gemini; waiting for response...")

                # Wait for reply to stream and complete
                start_time = asyncio.get_event_loop().time()
                last_captured = ""

                while (asyncio.get_event_loop().time() - start_time) < self._timeout_seconds:
                    await asyncio.sleep(1.2)

                    extracted = await page.evaluate(
                        """() => {
                            const stopBtn = document.querySelector("button[aria-label*='Stop'], button[aria-label*='stop']");
                            const isGenerating = !!stopBtn;

                            const candidates = [
                                ".model-response-text",
                                "message-content .markdown",
                                "message-content",
                                "model-response .markdown",
                                "model-response",
                                ".response-content"
                            ];

                            for (const sel of candidates) {
                                const elements = Array.from(document.querySelectorAll(sel));
                                if (elements.length > 0) {
                                    const lastEl = elements[elements.length - 1];
                                    const txt = (lastEl.innerText || "").trim();
                                    if (txt.length > 0) {
                                        return { text: txt, isGenerating: isGenerating };
                                    }
                                }
                            }

                            return { text: "", isGenerating: isGenerating };
                        }"""
                    )

                    text = extracted.get("text", "").strip()
                    if text.lower().startswith("gemini said"):
                        text = text[len("gemini said"):].strip()
                    is_generating = extracted.get("isGenerating", False)

                    if text and text != prompt:
                        last_captured = text

                    if last_captured and not is_generating:
                        # Allow slight delay for markdown rendering completion
                        await asyncio.sleep(0.5)
                        logger.info("Google Gemini query completed successfully (%d chars)", len(last_captured))
                        return last_captured

                if last_captured:
                    return last_captured

                raise TimeoutError(f"Google Gemini did not return an answer within {self._timeout_seconds}s.")

            finally:
                await context.close()
