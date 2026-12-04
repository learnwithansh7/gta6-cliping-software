"""Zero-cost Web-Cloud AI integration via free-web-ai-pipeline (ModelRouter)."""

import asyncio
import json
import logging
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("gta_clipper.llm")

# Ensure backend/ is on sys.path so `import config` and `from llm...` resolve
_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

try:
    from llm.chatgpt_json import clean_json_text
    from llm.engine.base import get_model_router
    _FREE_ROUTER_READY = True
except Exception as exc:
    logger.warning(f"free-web-ai-pipeline ModelRouter unavailable: {exc}")
    _FREE_ROUTER_READY = False

    def clean_json_text(raw_text: str) -> str:
        return raw_text.strip()


DEFAULT_FREE_MODEL = os.getenv("FREE_AI_MODEL", "duck").strip().lower() or "duck"
_STUDIO_CHAT_URL = os.getenv("PPT_BOT_CHAT_URL", "http://localhost:8090/api/chat")


def is_gemini_available() -> bool:
    """Returns True when the zero-cost Web-Cloud AI pipeline is ready."""
    return _FREE_ROUTER_READY


def _run_async(coro: Any) -> Any:
    """Execute an async coroutine safely from sync worker or FastAPI threadpool."""
    try:
        asyncio.get_running_loop()
        # Running inside an active loop -> offload to a dedicated thread
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result(timeout=95)
    except RuntimeError:
        return asyncio.run(coro)


def _try_studio_microservice(prompt: str, model: str) -> Optional[str]:
    """Option 2 from free-web-ai-pipeline: reuse port 8090 if Studio Server is already up."""
    payload = json.dumps({"message": prompt, "model": model, "history": []}).encode("utf-8")
    req = urllib.request.Request(
        _STUDIO_CHAT_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            reply = data.get("reply")
            if reply and str(reply).strip():
                return str(reply).strip()
    except Exception:
        return None
    return None


def call_free_web_ai(prompt: str, model: Optional[str] = None) -> Optional[str]:
    """
    Call the user's zero-cost Web-Cloud AI pipeline (duck / gemini / chatgpt / claude).
    Never uses paid API keys.
    """
    chosen_model = (model or DEFAULT_FREE_MODEL).strip().lower()

    # Fast path: if ppt-bot Studio Server is running on 8090, reuse it (no profile lock conflict)
    studio_reply = _try_studio_microservice(prompt, chosen_model)
    if studio_reply:
        return studio_reply

    if not _FREE_ROUTER_READY:
        return None

    try:
        router = get_model_router()
        provider = router.get_provider(chosen_model)
        reply = _run_async(provider.ask(prompt))
        if reply and str(reply).strip():
            return str(reply).strip()
    except Exception as exc:
        logger.warning(f"Free Web AI ({chosen_model}) failed: {exc}")

        # Fallback to zero-login duck if another provider failed or wasn't logged in
        if chosen_model != "duck":
            try:
                router = get_model_router()
                duck_provider = router.get_provider("duck")
                reply = _run_async(duck_provider.ask(prompt))
                if reply and str(reply).strip():
                    return str(reply).strip()
            except Exception as duck_exc:
                logger.warning(f"Fallback Duck AI also failed: {duck_exc}")

    return None


def evaluate_window_with_llm(transcript_text: str, model: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    Rates Hook, Flow, Value, Trend (0-10) for a transcript window using free Web-Cloud AI.
    Returns composite score (0-100) and breakdown, or None if unavailable.
    """
    if not transcript_text or len(transcript_text.strip()) < 10:
        return None

    prompt = f"""You are a viral shorts editor analyzing video gameplay speech.
Rate this spoken transcript segment on a 0-10 scale for short-form virality (TikTok / Reels / Shorts):
Transcript: "{transcript_text}"

Return JSON ONLY with this exact schema:
{{
  "hook": 8.5,
  "flow": 7.0,
  "value": 8.0,
  "trend": 7.5,
  "reason": "Strong initial question with high emotional reaction."
}}"""

    raw_response = call_free_web_ai(prompt, model=model)
    if not raw_response:
        return None

    try:
        cleaned = clean_json_text(raw_response)
        data = json.loads(cleaned)

        hook = float(data.get("hook", 5.0))
        flow = float(data.get("flow", 5.0))
        val = float(data.get("value", 5.0))
        trend = float(data.get("trend", 5.0))
        reason = str(data.get("reason", "Free AI Virality Evaluation"))

        composite = round(((hook * 0.35 + flow * 0.20 + val * 0.25 + trend * 0.20) / 10.0) * 100.0, 1)

        return {
            "score": min(100.0, max(0.0, composite)),
            "hook": hook,
            "flow": flow,
            "value": val,
            "trend": trend,
            "reason": reason,
        }
    except Exception as exc:
        logger.warning(f"Failed to parse free AI virality response: {exc}")
        return None


def generate_action_captions_with_llm(
    transcript_text: str,
    duration: float,
    model: Optional[str] = None,
) -> Optional[List[Dict[str, Any]]]:
    """
    Generates 1-3 short meme uppercase action captions with timestamps using free Web-Cloud AI.
    """
    if not transcript_text or duration <= 3.0:
        return None

    prompt = f"""You are a meme video editor. Given this video transcript lasting {duration:.1f} seconds:
"{transcript_text}"

Suggest 1 to 3 viral uppercase meme action captions wrapped in asterisks (e.g. *WAIT WHAT*, *NO WAY*, *TRIES AGAIN*, *CRASHES*, *HE DID IT*).
Max 3 words per caption.
Provide start and end offsets in seconds relative to the clip (0.0 to {duration:.1f}). Each caption should show for 1.5 to 2.5 seconds at peak moments.

Return JSON ONLY as an array:
[
  {{"text": "*WAIT WHAT*", "start": 2.5, "end": 4.5}},
  {{"text": "*NO WAY*", "start": 8.0, "end": 10.0}}
]"""

    raw_response = call_free_web_ai(prompt, model=model)
    if not raw_response:
        return None

    try:
        cleaned = clean_json_text(raw_response)
        items = json.loads(cleaned)

        valid_captions: List[Dict[str, Any]] = []
        for item in items:
            text = str(item.get("text", "")).strip().upper()
            if not text:
                continue
            if not text.startswith("*"):
                text = f"*{text}"
            if not text.endswith("*"):
                text = f"{text}*"

            c_start = float(item.get("start", 0.0))
            c_end = float(item.get("end", c_start + 2.0))
            if 0.0 <= c_start < duration:
                c_end = min(duration, max(c_start + 1.0, c_end))
                valid_captions.append({
                    "text": text,
                    "start": round(c_start, 2),
                    "end": round(c_end, 2),
                })

        return valid_captions if valid_captions else None
    except Exception as exc:
        logger.warning(f"Failed to parse free AI action captions: {exc}")
        return None


def _fallback_short_metadata(
    transcript_text: str,
    source_title: str,
    meme_hooks: List[str],
) -> Dict[str, Any]:
    """Instant rule-based fallback if browser AI is unavailable."""
    clean_source = (source_title or "Gaming Stream Highlight").strip()
    hook_phrase = ""
    if meme_hooks:
        hook_phrase = meme_hooks[0].replace("*", "").strip().title()
    elif transcript_text:
        words = transcript_text.strip().split()
        hook_phrase = " ".join(words[:7]).rstrip(".,!?")

    if hook_phrase:
        title = f"{hook_phrase} | {clean_source[:35]} #shorts"
    else:
        title = f"{clean_source[:60]} #shorts"

    title = title[:95]
    snippet = (transcript_text or "").strip()[:250]
    description = (
        f"{snippet}\n\n"
        f"Watch this viral moment from {clean_source}! Don't miss the craziest reaction, highlight, and ending. "
        f"Subscribe for daily viral shorts, gaming highlights, funny moments, and trending clips!\n\n"
        f"Keywords: {clean_source}, viral short, trending reel, gaming highlight, best moments, funny clip, YouTube Shorts\n\n"
        f"#shorts #youtubeshorts #viral #trending #viralshorts #trendingshorts #fyp #explore #gaming #gameplay "
        f"#gta5 #gamingclips #funnymoments #epicmoments #reels #shortsfeed #shortsvideo #short #subscribe #gamingcommunity"
    ).strip()

    tags = [
        "shorts", "youtube shorts", "viral", "viral shorts", "trending", "trending shorts",
        "fyp", "gaming", "gameplay", "gaming clips", "funny moments", "epic moments",
        "gta 5", "gta v", "gta5", "stream highlights", "best clips", "short video",
        "viral video", "reels", "viralshorts", "trendingshorts", "gaming community",
        "daily shorts", "must watch", "reaction"
    ]
    return {
        "title": title,
        "description": description,
        "tags": tags,
        "ai_provider": "rule-based",
    }


def generate_short_metadata(
    transcript_text: str,
    source_title: str,
    meme_hooks: Optional[List[str]] = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generate viral YouTube Short Title, Description, and Tags using free Web-Cloud AI
    (duck / gemini / chatgpt / claude), with automatic rule-based fallback.
    """
    hooks = meme_hooks or []
    chosen_model = (model or DEFAULT_FREE_MODEL).strip().lower()

    prompt = f"""You are an expert YouTube Shorts SEO & viral growth strategist.
Write a short viral Title with hashtags, a detailed keyword-rich Description with lots of hashtags, and AT LEAST 25 short viral Tags for this reel.

Original Video Title: "{source_title or 'Viral Video Highlight'}"
Meme Hooks Detected: {", ".join(hooks) if hooks else "None"}
Clip Spoken Transcript: "{(transcript_text or '')[:700]}"

Rules:
- Title: Short, punchy, viral hook under 85 characters, MUST include #shorts and 1-2 viral hashtags (e.g. #shorts #viral).
- Description: Write a detailed, engaging 2-3 paragraph SEO description using lots of searchable keywords from the clip topic and original video, followed by 15-20 viral hashtags (e.g. #shorts #youtubeshorts #viral #trending ...).
- Tags: Array of AT LEAST 25 to 30 short, high-search viral SEO tags (1-3 words each, no # symbol).

Return JSON ONLY with this exact schema:
{{
  "title": "He Actually Survived THAT?! 😱 #shorts #viral",
  "description": "Detailed keyword-rich description here explaining the clip and hook...\\n\\nMore keywords and context...\\n\\n#shorts #youtubeshorts #viral #trending #viralshorts #fyp #explore ...",
  "tags": ["shorts", "youtube shorts", "viral", "viral shorts", "trending", "... (at least 25 tags total)"]
}}"""

    _BASE_VIRAL_TAGS = [
        "shorts", "youtube shorts", "viral", "viral shorts", "trending", "trending shorts",
        "fyp", "explore", "viral video", "short video", "must watch", "clips",
        "highlights", "best moments", "funny moments", "epic moments", "reaction",
        "reels", "shortsfeed", "shortsvideo", "viralshorts", "trendingshorts",
        "daily shorts", "subscribe", "entertainment", "gaming"
    ]

    raw_response = call_free_web_ai(prompt, model=chosen_model)
    if raw_response:
        try:
            cleaned = clean_json_text(raw_response)
            data = json.loads(cleaned)
            title = str(data.get("title", "")).strip()
            description = str(data.get("description", "")).strip()
            raw_tags = data.get("tags", [])
            tags = []
            seen_lower = set()
            for t in raw_tags:
                clean_t = str(t).strip().lstrip("#")
                if clean_t and clean_t.lower() not in seen_lower:
                    seen_lower.add(clean_t.lower())
                    tags.append(clean_t)
            # Guarantee at least 25 short viral tags
            for pad_t in _BASE_VIRAL_TAGS:
                if len(tags) >= 25:
                    break
                if pad_t.lower() not in seen_lower:
                    seen_lower.add(pad_t.lower())
                    tags.append(pad_t)
            tags = tags[:30]

            if title:
                if "#shorts" not in title.lower():
                    title = f"{title[:88]} #shorts"
                return {
                    "title": title[:100],
                    "description": description or f"{title}\n\n#shorts #youtubeshorts #viral #trending",
                    "tags": tags,
                    "ai_provider": chosen_model,
                }
        except Exception as exc:
            logger.warning(f"Failed to parse free AI YouTube metadata JSON: {exc}")

    return _fallback_short_metadata(transcript_text or "", source_title or "", hooks)
