"""Structured JSON extraction and Pydantic validation for ChatGPT responses."""

from __future__ import annotations

import json
import logging
import re
from typing import Type, TypeVar
from pydantic import BaseModel, ValidationError

from llm.chatgpt_session import ask_chatgpt

logger = logging.getLogger("ppt-bot")

T = TypeVar("T", bound=BaseModel)


def clean_json_text(raw_text: str) -> str:
    """Strips Markdown code fences and extracts raw JSON object or array."""
    text = raw_text.strip()

    # Strip ```json ... ``` or ``` ... ```
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
    if match:
        text = match.group(1).strip()

    # Find boundaries of JSON object or array
    start_bracket = text.find("{")
    start_square = text.find("[")

    if start_bracket != -1 and (start_square == -1 or start_bracket < start_square):
        end_bracket = text.rfind("}")
        if end_bracket != -1:
            text = text[start_bracket : end_bracket + 1]
    elif start_square != -1:
        end_square = text.rfind("]")
        if end_square != -1:
            text = text[start_square : end_square + 1]

    return text.strip()


async def ask_chatgpt_json(prompt: str, model_class: Type[T]) -> T:
    """Submits a prompt requesting strict JSON and validates against a Pydantic model.

    Retries once with corrective feedback if validation or JSON decoding fails.
    """
    json_instruction = (
        "\n\nIMPORTANT: Return ONLY a valid JSON object matching the requested schema. "
        "Do NOT include markdown explanations, conversation, or text before/after the JSON."
    )
    full_prompt = prompt.strip() + json_instruction

    # Attempt 1
    raw_response = await ask_chatgpt(full_prompt)
    cleaned = clean_json_text(raw_response)

    last_error: str = ""
    try:
        data = json.loads(cleaned)
        return model_class.model_validate(data)
    except (json.JSONDecodeError, ValidationError) as err:
        last_error = str(err)
        logger.warning("Initial JSON response validation failed: %s. Re-asking once...", err)

    # Attempt 2 (Correction re-prompt)
    corrective_prompt = (
        f"Your previous response was not valid JSON or did not match the expected schema.\n"
        f"Error details: {last_error}\n\n"
        f"Original Request:\n{prompt}\n\n"
        f"Please reply with ONLY the corrected, strictly valid JSON object."
    )
    raw_retry = await ask_chatgpt(corrective_prompt)
    cleaned_retry = clean_json_text(raw_retry)

    try:
        data_retry = json.loads(cleaned_retry)
        return model_class.model_validate(data_retry)
    except Exception as final_err:
        logger.error("Final JSON validation attempt failed: %s", final_err)
        raise ValueError(f"Failed to obtain valid JSON from ChatGPT: {final_err}") from final_err
