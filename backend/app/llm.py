import json
import logging
import os
import re
import urllib.request
import urllib.error
from typing import Any, Dict, List, Optional, Tuple

from .config import GEMINI_API_KEY

logger = logging.getLogger("gta_clipper.llm")

def is_gemini_available() -> bool:
    """Check if Gemini API key is configured."""
    key = os.getenv("GEMINI_API_KEY", GEMINI_API_KEY)
    return bool(key and key.strip())

def call_gemini_api(prompt: str, system_instruction: Optional[str] = None) -> Optional[str]:
    """
    Direct HTTPS REST call to Gemini API using Python standard library.
    Zero external dependencies, fast and lightweight.
    """
    api_key = os.getenv("GEMINI_API_KEY", GEMINI_API_KEY)
    if not api_key or not api_key.strip():
        return None

    # Using gemini-1.5-flash (free tier supported)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={api_key.strip()}"
    
    payload: Dict[str, Any] = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 800,
            "responseMimeType": "application/json"
        }
    }
    if system_instruction:
        payload["systemInstruction"] = {
            "parts": [{"text": system_instruction}]
        }

    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=12) as response:
            res_body = response.read().decode("utf-8")
            res_json = json.loads(res_body)
            candidates = res_json.get("candidates", [])
            if candidates:
                content = candidates[0].get("content", {})
                parts = content.get("parts", [])
                if parts:
                    return parts[0].get("text", "")
    except Exception as e:
        logger.warning(f"Gemini API request failed ({e}). Falling back to rule-based.")
        return None

    return None

def evaluate_window_with_llm(transcript_text: str) -> Optional[Dict[str, Any]]:
    """
    Rates Hook, Flow, Value, Trend (0-10) for a transcript window.
    Returns composite score (0-100) and breakdown, or None if unavailable.
    """
    if not is_gemini_available() or not transcript_text or len(transcript_text.strip()) < 10:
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

    raw_response = call_gemini_api(prompt)
    if not raw_response:
        return None

    try:
        cleaned = raw_response.strip()
        # Remove any markdown code block wrappers if present
        cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()
        data = json.loads(cleaned)

        hook = float(data.get("hook", 5.0))
        flow = float(data.get("flow", 5.0))
        val = float(data.get("value", 5.0))
        trend = float(data.get("trend", 5.0))
        reason = str(data.get("reason", "AI Virality Evaluation"))

        # Composite score out of 100
        composite = round(((hook * 0.35 + flow * 0.20 + val * 0.25 + trend * 0.20) / 10.0) * 100.0, 1)

        return {
            "score": min(100.0, max(0.0, composite)),
            "hook": hook,
            "flow": flow,
            "value": val,
            "trend": trend,
            "reason": reason
        }
    except Exception as e:
        logger.warning(f"Failed to parse Gemini response: {e}")
        return None

def generate_action_captions_with_llm(transcript_text: str, duration: float) -> Optional[List[Dict[str, Any]]]:
    """
    Generates 1-3 short meme uppercase action captions (e.g. *TRIES AGAIN*, *WAIT WHAT*) with timestamps.
    Returns list of dicts with text, start, end, or None if unavailable.
    """
    if not is_gemini_available() or not transcript_text or duration <= 3.0:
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

    raw_response = call_gemini_api(prompt)
    if not raw_response:
        return None

    try:
        cleaned = raw_response.strip()
        cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()
        items = json.loads(cleaned)
        
        valid_captions: List[Dict[str, Any]] = []
        for item in items:
            text = str(item.get("text", "")).strip().upper()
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
                    "end": round(c_end, 2)
                })

        return valid_captions if valid_captions else None
    except Exception as e:
        logger.warning(f"Failed to parse LLM action captions: {e}")
        return None
