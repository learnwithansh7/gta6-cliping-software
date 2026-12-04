"""ChatGPT DOM selectors, URLs, and pattern definitions.

All chatgpt.com selectors and patterns are kept in this single file
for easy updates when OpenAI changes their markup.
"""

from __future__ import annotations

# Target URLs
CHATGPT_BASE_URL = "https://chatgpt.com/"
CHATGPT_NEW_CHAT_URL = "https://chatgpt.com/?temporary-chat=true"
COOKIE_DOMAIN = ".chatgpt.com"
COOKIE_DOMAINS = [".chatgpt.com", "chatgpt.com"]
SESSION_COOKIE_NAME = "__Secure-next-auth.session-token"

# UI Element Selectors
PROMPT_TEXTAREA_SELECTORS = [
    "#prompt-textarea",
    "div#prompt-textarea",
    "textarea#prompt-textarea",
    "div[contenteditable='true']",
    "div.ProseMirror",
    "div[role='textbox']",
    "[data-placeholder]",
]

SEND_BUTTON_SELECTORS = [
    "button[data-testid='send-button']",
    "button[aria-label*='Send' i]",
    "button[data-testid='fruitjuice-send-button']",
]

STOP_BUTTON_SELECTORS = [
    "button[data-testid='stop-button']",
    "button[aria-label*='Stop' i]",
]

ASSISTANT_MESSAGE_SELECTORS = [
    "[data-message-author-role='assistant']",
    "[data-dil-message-id]",
    "[data-dil-source-message-id]",
    "div[data-markdown-copy='contents']",
    "article[data-testid*='conversation-turn-']",
    "div.markdown",
]

LOGIN_URL_PATTERNS = [
    "/auth/login",
    "auth.openai.com",
    "login.openai.com",
]

LOGIN_BUTTON_SELECTORS = [
    "button[data-testid='login-button']",
    "a[href*='/auth/login']",
    "button:has-text('Log in')",
    "a:has-text('Log in')",
    "button:has-text('Sign up')",
    "a:has-text('Sign up')",
    "input[type='email']",
    "input[placeholder*='Email' i]",
]

POPUP_DISMISS_SELECTORS = [
    "button:has-text('Stay logged out')",
    "button:has-text('Dismiss')",
    "button:has-text('Accept all')",
    "button:has-text('Accept')",
    "button:has-text('Close')",
    "button:has-text('Got it')",
    "button:has-text('Next')",
    "button:has-text('Done')",
    "button:has-text('Okay')",
    "button[aria-label='Close' i]",
    "[data-testid='close-button']",
]

# Text Patterns Indicating Error States
LOGIN_REQUIRED_PATTERNS = [
    "Log in to continue",
    "Welcome back",
    "Sign up or log in",
    "Create an account",
]

USAGE_LIMIT_PATTERNS = [
    "You've reached your usage limit",
    "You have reached your limit",
    "Too many requests in 1 hour",
    "rate limit reached",
    "Please try again after",
    "You've hit the limit for",
]

CLOUDFLARE_BOT_PATTERNS = [
    "Verify you are human",
    "Checking your browser before accessing",
    "Attention Required! | Cloudflare",
]
