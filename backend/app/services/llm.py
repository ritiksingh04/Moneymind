"""Optional LLM helper (Claude via the Anthropic Messages API).

Everything in MoneyMind works without it; when ANTHROPIC_API_KEY is set it is
used to refine low-confidence expense categories and to write a plain-language
summary of the user's finances.
"""
import logging

import httpx

from ..config import settings

log = logging.getLogger(__name__)
API_URL = "https://api.anthropic.com/v1/messages"


def llm_enabled() -> bool:
    return bool(settings.ANTHROPIC_API_KEY)


def complete(prompt: str, system: str = "", max_tokens: int = 300) -> str | None:
    if not llm_enabled():
        return None
    try:
        resp = httpx.post(
            API_URL,
            headers={
                "x-api-key": settings.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": settings.ANTHROPIC_MODEL,
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=20,
        )
        resp.raise_for_status()
        blocks = resp.json().get("content", [])
        return "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip() or None
    except Exception as exc:  # network errors must never break the app
        log.warning("LLM call failed: %s", exc)
        return None
