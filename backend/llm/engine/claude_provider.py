"""Anthropic Claude Free Web Cloud AI Provider (Persistent off-screen profile)."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, BrowserContext, Page

import config
from llm.engine.base import BaseAIProvider

logger = logging.getLogger("ppt-bot")


class ClaudeCloudProvider(BaseAIProvider):
    """Anthropic Claude 3.5 Sonnet Free Web Cloud Provider.
    
    Accesses Claude via persistent browser session silently off-screen.
    No paid API keys required.
    """

    def __init__(self, profile_dir: Optional[Path] = None, timeout_seconds: int = 75) -> None:
        self._profile_dir = profile_dir or (config.PROFILES_DIR / "claude")
        self._timeout_seconds = timeout_seconds
        self._lock = asyncio.Lock()

    @property
    def name(self) -> str:
        return "claude"

    @property
    def display_name(self) -> str:
        return "🧠 Claude 3.5 Sonnet Free Web"

    @property
    def description(self) -> str:
        return "Anthropic Claude 3.5 Sonnet. Advanced reasoning, coding, and comprehension."

    async def ask(self, prompt: str) -> str:
        """Sends prompt to Claude Web and returns the generated response text."""
        async with self._lock:
            return await self._execute_query(prompt)

    async def _execute_query(self, prompt: str) -> str:
        self._profile_dir.mkdir(parents=True, exist_ok=True)

        async with async_playwright() as pw:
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

                logger.info("Navigating to Claude Web...")
                await page.goto("https://claude.ai/new", wait_until="domcontentloaded")
                await asyncio.sleep(2)

                # Check if redirected to login page or unauthenticated landing
                current_url = page.url.lower()
                static_composer = await page.query_selector("#static-composer-input, a[href*='/login'], button[data-testid*='login']")
                login_btn = await page.query_selector("button:has-text('Log In'), button:has-text('Sign In'), a:has-text('Log in')")
                if "login" in current_url or "logout" in current_url or static_composer or login_btn:
                    raise PermissionError(
                        "⚠️ Claude 3.5 Sonnet requires a one-time browser login.\n\n"
                        "👉 Run this command in your terminal once to log in:\n"
                        "`python -m llm.claude_setup`\n\n"
                        "💡 Or use /model to switch to 🦙 Duck Cloud AI or ✨ Google Gemini (they work instantly with zero login)!"
                    )

                # Locate active ProseMirror editor or enabled textarea
                input_selector = (
                    "div.ProseMirror[contenteditable='true'], "
                    "fieldset div[contenteditable='true'], "
                    "div[role='textbox'], "
                    "textarea:not([disabled]):not(#static-composer-input)"
                )
                input_box = await page.wait_for_selector(input_selector, timeout=12000)
                if not input_box:
                    raise RuntimeError("Could not find Claude prompt input editor.")

                # Type prompt and send
                await input_box.click()
                await input_box.fill(prompt)
                await asyncio.sleep(0.3)

                send_btn = await page.query_selector(
                    "button[aria-label*='Send' i], "
                    "button[aria-label*='Submit' i], "
                    "fieldset button:not([disabled])"
                )
                if send_btn and await send_btn.is_enabled():
                    await send_btn.click()
                else:
                    await input_box.press("Enter")

                logger.info("Prompt sent to Claude; waiting for response...")

                # Wait for reply to stream and complete
                start_time = asyncio.get_event_loop().time()
                last_captured = ""

                while (asyncio.get_event_loop().time() - start_time) < self._timeout_seconds:
                    await asyncio.sleep(1.2)

                    extracted = await page.evaluate(
                        """() => {
                            const stopBtn = document.querySelector("button[aria-label*='Stop' i]");
                            const isGenerating = !!stopBtn;

                            // Select Claude message elements
                            const candidates = [
                                "div.font-claude-message",
                                "[data-testid*='chat-message']:not([data-testid*='user'])",
                                "[data-is-streaming]",
                                ".grid-cols-1 .font-normal"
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
                    is_generating = extracted.get("isGenerating", False)

                    if text and text != prompt:
                        last_captured = text

                    if last_captured and not is_generating:
                        await asyncio.sleep(0.5)
                        logger.info("Claude query completed successfully (%d chars)", len(last_captured))
                        return last_captured

                if last_captured:
                    return last_captured

                raise TimeoutError(f"Claude did not return an answer within {self._timeout_seconds}s.")

            finally:
                await context.close()
