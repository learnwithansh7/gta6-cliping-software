"""ChatGPT browser session runner.

Supports both persistent browser profiles (default) and legacy session cookies.
Manages single browser instances, temporary chat sessions, prompt submission,
streaming responses, rate limits, popups, and Cloudflare detection.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

import config
from llm.alerts import send_admin_alert
from llm.selectors import (
    ASSISTANT_MESSAGE_SELECTORS,
    CHATGPT_NEW_CHAT_URL,
    CLOUDFLARE_BOT_PATTERNS,
    COOKIE_DOMAINS,
    LOGIN_BUTTON_SELECTORS,
    LOGIN_REQUIRED_PATTERNS,
    LOGIN_URL_PATTERNS,
    POPUP_DISMISS_SELECTORS,
    PROMPT_TEXTAREA_SELECTORS,
    SEND_BUTTON_SELECTORS,
    SESSION_COOKIE_NAME,
    STOP_BUTTON_SELECTORS,
    USAGE_LIMIT_PATTERNS,
)
from llm.token_pool import NoTokenAvailable, TokenEntry, get_token_pool

logger = logging.getLogger("ppt-bot")


class ChatGPTCloudflareError(Exception):
    """Raised when Cloudflare / Bot protection is detected."""


class ChatGPTError(Exception):
    """General ChatGPT session error."""


def prepare_cookies(raw_token: str) -> list[dict]:
    """Prepares Playwright cookies for __Secure-next-auth.session-token.

    Supports both single tokens and split tokens ("part0|part1").
    Injects across standard ChatGPT domains with secure attributes.
    """
    token_str = raw_token.strip()
    cookies: list[dict] = []

    if "|" in token_str:
        parts = [p.strip() for p in token_str.split("|") if p.strip()]
        for domain in COOKIE_DOMAINS:
            for idx, part in enumerate(parts):
                cookies.append({
                    "name": f"{SESSION_COOKIE_NAME}.{idx}",
                    "value": part,
                    "domain": domain,
                    "path": "/",
                    "httpOnly": True,
                    "secure": True,
                    "sameSite": "Lax",
                })
    else:
        for domain in COOKIE_DOMAINS:
            cookies.append({
                "name": SESSION_COOKIE_NAME,
                "value": token_str,
                "domain": domain,
                "path": "/",
                "httpOnly": True,
                "secure": True,
                "sameSite": "Lax",
            })

    return cookies


async def _save_failure_screenshot(page: Optional[Page], entry_label: str, error_tag: str) -> None:
    """Saves a timestamped screenshot to storage/logs/ for debugging."""
    if not page:
        return
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_label = "".join(c if c.isalnum() else "_" for c in entry_label)
        filename = f"error_{safe_label}_{error_tag}_{timestamp}.png"
        dest = config.LOGS_DIR / filename
        await page.screenshot(path=str(dest), full_page=True)
        logger.info("Saved failure screenshot to %s", dest)
    except Exception as exc:
        logger.debug("Failed saving screenshot: %s", exc)


async def _dismiss_popups(page: Page) -> None:
    """Detects and closes onboarding popups, banners, or dialogs."""
    for sel in POPUP_DISMISS_SELECTORS:
        try:
            buttons = await page.query_selector_all(sel)
            for btn in buttons:
                if await btn.is_visible():
                    btn_text = (await btn.inner_text()).strip()
                    logger.info("Dismissing blocking popup/banner: '%s'", btn_text)
                    await btn.click(timeout=2000)
                    await asyncio.sleep(0.3)
                    break
        except Exception:
            pass


async def _check_page_errors(page: Page, token_entry: TokenEntry) -> Optional[str]:
    """Inspects the page for Login screen, Usage limits, or Cloudflare blocks.

    Returns:
        "login_required" | "usage_limit" | "cloudflare" | None
    """
    # 1. URL check: Fast-fail if redirected to login/auth endpoints
    current_url = page.url.lower()
    for pattern in LOGIN_URL_PATTERNS:
        if pattern.lower() in current_url:
            logger.error("%s encountered login URL redirect (%s)", token_entry.label, page.url)
            return "login_required"

    try:
        content = await page.content()
        body_text = await page.inner_text("body")
    except Exception:
        return None

    # 2. Cloudflare verification
    for pattern in CLOUDFLARE_BOT_PATTERNS:
        if pattern.lower() in current_url or pattern.lower() in body_text.lower():
            logger.error("Cloudflare / Bot-check detected while using %s", token_entry.label)
            return "cloudflare"

    # 3. Login required in DOM
    for pattern in LOGIN_REQUIRED_PATTERNS:
        if pattern.lower() in body_text.lower():
            logger.error("%s rejected: found login text %r in page", token_entry.label, pattern)
            return "login_required"

    for sel in LOGIN_BUTTON_SELECTORS:
        try:
            elem = await page.query_selector(sel)
            if elem and await elem.is_visible():
                logger.error("%s rejected: login element %r is visible", token_entry.label, sel)
                return "login_required"
        except Exception:
            pass

    # 4. Usage limit
    for pattern in USAGE_LIMIT_PATTERNS:
        if pattern.lower() in body_text.lower() or pattern.lower() in content.lower():
            logger.warning("Usage limit reached on %s: %r", token_entry.label, pattern)
            return "usage_limit"

    return None


async def _send_prompt_to_chatgpt(page: Page, prompt: str, token_entry: TokenEntry) -> None:
    """Finds prompt input, handles popups, pastes prompt, and clicks send.

    Waits at most 15 seconds for the input element while fast-failing on login/bot pages.
    """
    textarea = None
    start_wait = time.monotonic()
    max_wait_seconds = 15.0

    while time.monotonic() - start_wait < max_wait_seconds:
        # Fast-fail check on blockers
        blocker = await _check_page_errors(page, token_entry)
        if blocker == "cloudflare":
            raise ChatGPTCloudflareError("Cloudflare bot protection encountered on ChatGPT.")
        elif blocker == "login_required":
            raise ChatGPTError(f"login required for {token_entry.label}")
        elif blocker == "usage_limit":
            raise ChatGPTError("usage_limit")

        # Automatically dismiss any overlay dialogs
        await _dismiss_popups(page)

        # Look for candidate input element
        for sel in PROMPT_TEXTAREA_SELECTORS:
            try:
                el = await page.query_selector(sel)
                if el and await el.is_visible():
                    textarea = el
                    break
            except Exception:
                pass

        if textarea:
            break
        await asyncio.sleep(0.5)

    if not textarea:
        # Re-verify blockers before declaring textarea missing
        blocker = await _check_page_errors(page, token_entry)
        if blocker == "login_required":
            raise ChatGPTError(f"login required for {token_entry.label}")
        elif blocker == "cloudflare":
            raise ChatGPTCloudflareError("Cloudflare bot protection encountered on ChatGPT.")
        raise ChatGPTError(f"Prompt textarea not found on ChatGPT page within 15 seconds for {token_entry.label}.")

    # Click the input element first to gain focus
    await textarea.click()
    await asyncio.sleep(0.2)

    # Determine element type: standard textarea vs contenteditable / ProseMirror
    try:
        tag_name = (await textarea.evaluate("el => el.tagName.toLowerCase()")) or ""
        is_contenteditable = await textarea.evaluate(
            "el => el.isContentEditable || el.getAttribute('contenteditable') === 'true'"
        )
    except Exception:
        tag_name = ""
        is_contenteditable = True

    if tag_name == "textarea" and not is_contenteditable:
        try:
            await textarea.fill(prompt)
        except Exception:
            await page.evaluate(
                "([el, val]) => { el.value = val; el.dispatchEvent(new Event('input', { bubbles: true })); }",
                [textarea, prompt],
            )
    else:
        # ProseMirror / contenteditable rich text input
        await page.evaluate(
            """([el, val]) => {
                el.focus();
                let p = el.querySelector('p');
                if (!p && el.classList.contains('ProseMirror')) {
                    p = document.createElement('p');
                    el.appendChild(p);
                }
                const target = p || el;
                target.innerText = val;
                el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: val }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }""",
            [textarea, prompt],
        )

    await asyncio.sleep(0.5)

    # Click send button or press Enter
    send_clicked = False
    for sel in SEND_BUTTON_SELECTORS:
        try:
            btn = await page.query_selector(sel)
            if btn and await btn.is_enabled():
                await btn.click()
                send_clicked = True
                break
        except Exception:
            pass

    if not send_clicked:
        await textarea.press("Enter")


async def _wait_for_reply(page: Page, timeout_seconds: int) -> str:
    """Monitors the generation until the stop button disappears and returns assistant text."""
    start_time = time.monotonic()

    # Wait briefly for response to initiate
    await asyncio.sleep(2)

    # Wait until stop button is gone and response stream finishes
    while time.monotonic() - start_time < timeout_seconds:
        stop_btn = None
        for sel in STOP_BUTTON_SELECTORS:
            try:
                el = await page.query_selector(sel)
                if el and await el.is_visible():
                    stop_btn = el
                    break
            except Exception:
                pass

        if not stop_btn and (time.monotonic() - start_time > 3):
            # Locate last assistant response turn
            for sel in ASSISTANT_MESSAGE_SELECTORS:
                msgs = await page.query_selector_all(sel)
                if msgs:
                    last_msg = msgs[-1]
                    text = (await last_msg.inner_text()).strip()
                    if text:
                        return text

        await asyncio.sleep(0.8)

    raise TimeoutError(f"ChatGPT response timed out after {timeout_seconds} seconds.")


async def _execute_single_attempt(prompt: str, token_entry: TokenEntry) -> str:
    """Opens a single browser context (persistent profile or cookie instance), and gets reply."""
    async with async_playwright() as pw:
        context: Optional[BrowserContext] = None
        browser: Optional[Browser] = None

        if config.CHATGPT_AUTH_MODE == "profile":
            # Persistent Profile Mode (using installed Chrome channel or fallback)
            profile_dir = config.PROFILES_DIR / (token_entry.profile_name or "account1")
            profile_dir.mkdir(parents=True, exist_ok=True)

            profile_browser_args = [
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-first-run",
                "--no-default-browser-check",
            ]
            # When headless is false, place window completely off-screen so it stays invisible to the user
            if not config.CHATGPT_HEADLESS:
                profile_browser_args.extend([
                    "--window-position=-3200,-3200",
                    "--window-size=1280,800",
                ])

            logger.info("Opening ChatGPT using persistent %s (Chrome channel)...", token_entry.label)
            try:
                context = await pw.chromium.launch_persistent_context(
                    user_data_dir=str(profile_dir),
                    channel="chrome",
                    headless=config.CHATGPT_HEADLESS,
                    viewport={"width": 1280, "height": 800},
                    args=profile_browser_args,
                    ignore_default_args=["--enable-automation"],
                )
            except Exception as chrome_err:
                logger.warning(
                    "Channel 'chrome' note for %s (%s); launching standard Chromium binary.",
                    token_entry.label,
                    chrome_err,
                )
                context = await pw.chromium.launch_persistent_context(
                    user_data_dir=str(profile_dir),
                    headless=config.CHATGPT_HEADLESS,
                    viewport={"width": 1280, "height": 800},
                    args=profile_browser_args,
                    ignore_default_args=["--enable-automation"],
                )
            page = context.pages[0] if context.pages else await context.new_page()

        else:
            # Legacy Cookie Token Mode
            cookies = prepare_cookies(token_entry.raw_token)
            browser = await pw.chromium.launch(
                headless=config.CHATGPT_HEADLESS,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-blink-features=AutomationControlled",
                    "--disable-dev-shm-usage",
                ],
            )
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/128.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1280, "height": 800},
            )
            await context.add_cookies(cookies)
            page = await context.new_page()

        try:
            logger.info("Navigating to new chat for %s...", token_entry.label)
            await page.goto(CHATGPT_NEW_CHAT_URL, wait_until="domcontentloaded", timeout=25000)
            await asyncio.sleep(2.0)

            # Check for immediate blockers (login / Cloudflare / limit)
            blocker = await _check_page_errors(page, token_entry)
            if blocker == "cloudflare":
                await _save_failure_screenshot(page, token_entry.label, "cloudflare")
                raise ChatGPTCloudflareError(
                    "Cloudflare bot protection encountered on ChatGPT. Please check your network."
                )
            elif blocker == "login_required":
                await _save_failure_screenshot(page, token_entry.label, "login_required")
                if config.CHATGPT_AUTH_MODE == "profile":
                    send_admin_alert(
                        f"⚠️ ChatGPT profile '{token_entry.profile_name}' needs login again.\n"
                        f"Please run: python -m llm.login_setup {token_entry.profile_name}"
                    )
                    raise ChatGPTError(f"needs_login: profile '{token_entry.profile_name}' needs login")
                else:
                    raise ChatGPTError(f"token rejected: login required for {token_entry.label}")
            elif blocker == "usage_limit":
                await _save_failure_screenshot(page, token_entry.label, "usage_limit")
                raise ChatGPTError("usage_limit")

            # Send prompt (within 15s wait limit)
            logger.info("Submitting prompt using %s...", token_entry.label)
            await _send_prompt_to_chatgpt(page, prompt, token_entry)

            # Wait for response completion
            reply = await _wait_for_reply(page, timeout_seconds=config.CHATGPT_TIMEOUT_SECONDS)

            # Check if reply text indicates usage limit reached
            for pattern in USAGE_LIMIT_PATTERNS:
                if pattern.lower() in reply.lower():
                    await _save_failure_screenshot(page, token_entry.label, "usage_limit_reply")
                    raise ChatGPTError("usage_limit")

            logger.info("Response successfully received from %s", token_entry.label)
            return reply

        except (ChatGPTCloudflareError, ChatGPTError) as err:
            err_tag = "login_required" if "login" in str(err).lower() else "session_error"
            await _save_failure_screenshot(page, token_entry.label, err_tag)
            raise
        except Exception as exc:
            await _save_failure_screenshot(page, token_entry.label, "general_error")
            raise ChatGPTError(f"Session error: {exc}") from exc
        finally:
            if context:
                await context.close()
            if browser:
                await browser.close()


async def ask_chatgpt(prompt: str) -> str:
    """Submits a prompt to ChatGPT using token/profile pool with automatic failover."""
    token_pool = get_token_pool()
    max_retries = 2
    attempts = 0
    hard_cap = max(token_pool.total_count() * 2, 4)

    while attempts < hard_cap:
        attempts += 1
        try:
            token_entry = token_pool.next_token()
        except NoTokenAvailable:
            logger.error("No usable ChatGPT accounts available.")
            send_admin_alert("⚠️ All ChatGPT accounts/profiles are currently cooling down, dead, or need login.")
            raise

        try:
            return await _execute_single_attempt(prompt, token_entry)

        except ChatGPTCloudflareError as cf_err:
            logger.critical("Halting ChatGPT query due to Cloudflare protection: %s", cf_err)
            raise

        except ChatGPTError as err:
            err_msg = str(err).lower()
            if "needs_login" in err_msg:
                logger.warning("%s requires re-authentication. Marked as needs login.", token_entry.label)
                token_pool.mark_needs_login(token_entry)
            elif "token rejected" in err_msg or "login required" in err_msg or "login_required" in err_msg:
                logger.warning("%s rejected by ChatGPT (login required). Marked dead immediately.", token_entry.label)
                token_pool.mark_dead(token_entry)
            elif "usage_limit" in err_msg:
                logger.warning("%s hit usage limit. Cooling down for %d minutes.", token_entry.label, config.CHATGPT_COOLDOWN_MINUTES)
                token_pool.mark_limited(token_entry)
            else:
                logger.warning("Error with %s: %s", token_entry.label, err)

            if token_pool.are_all_unusable():
                send_admin_alert("⚠️ All ChatGPT accounts/profiles became unusable during execution.")
                raise NoTokenAvailable("All ChatGPT accounts are unusable (needs login, dead, or cooling down).")

            if attempts >= max_retries and not token_pool.are_all_unusable():
                logger.warning("Reached max retries (%d); checking next account in pool.", max_retries)

        except Exception as exc:
            logger.warning("Unexpected error on %s: %s", token_entry.label, exc)

    raise ChatGPTError(f"Failed to obtain ChatGPT response after {attempts} attempts.")
