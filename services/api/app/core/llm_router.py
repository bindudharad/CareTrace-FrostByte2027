"""Provider-agnostic 3-tier LLMRouter with Zero-Trust PII Guard and Automatic Failover.

Tier 1: Google AI Studio (Gemini Flash) if GEMINI_API_KEY is configured
Tier 2: Groq / OpenRouter free open-weights failover if configured
Tier 3: Deterministic Grounded Clinical Synthesizer (always works with $0 / zero keys!)
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional, Tuple

import httpx

from app.core.config import get_settings
from app.core.pii_gate import assert_zero_pii_outbound

logger = logging.getLogger(__name__)


class LLMRouter:
    """Async multi-provider LLM router enforcing zero-PII outbound assertions."""

    def __init__(self) -> None:
        self.settings = get_settings()

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback_payload: Dict[str, Any],
    ) -> Tuple[Dict[str, Any], str]:
        """Try Primary -> Secondary -> Deterministic Grounded Fallback.

        Returns:
            (parsed_dict, provider_label)
        """
        # Zero-trust firewall: block outbound call if ANY PII token survived
        assert_zero_pii_outbound(f"{system_prompt}\n{user_prompt}")

        # Tier 1: Gemini API
        if self.settings.gemini_api_key:
            try:
                result = await self._call_gemini(system_prompt, user_prompt)
                if result is not None:
                    return result, f"gemini:{self.settings.gemini_model}"
            except httpx.HTTPStatusError as exc:
                logger.warning(
                    "Gemini primary failed with HTTP %s, failing over.",
                    exc.response.status_code,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Gemini primary failed (%s), failing over.", type(exc).__name__)

        # Tier 2a: Groq OpenAI-compatible endpoint
        if self.settings.groq_api_key:
            try:
                result = await self._call_openai_compat(
                    url="https://api.groq.com/openai/v1/chat/completions",
                    api_key=self.settings.groq_api_key,
                    model=self.settings.groq_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                )
                if result is not None:
                    return result, f"groq:{self.settings.groq_model}"
            except httpx.HTTPStatusError as exc:
                logger.warning(
                    "Groq failover failed with HTTP %s, continuing failover.",
                    exc.response.status_code,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("Groq failover failed (%s), continuing failover.", type(exc).__name__)

        # Tier 2b: OpenRouter
        if self.settings.openrouter_api_key:
            try:
                result = await self._call_openai_compat(
                    url="https://openrouter.ai/api/v1/chat/completions",
                    api_key=self.settings.openrouter_api_key,
                    model=self.settings.openrouter_model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                )
                if result is not None:
                    return result, f"openrouter:{self.settings.openrouter_model}"
            except httpx.HTTPStatusError as exc:
                logger.warning(
                    "OpenRouter failover failed with HTTP %s, using deterministic grounded engine.",
                    exc.response.status_code,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "OpenRouter failover failed (%s), using deterministic grounded engine.",
                    type(exc).__name__,
                )

        # Tier 3: Deterministic Grounded Clinical Synthesizer (zero-latency, 100% reliable)
        return fallback_payload, "deterministic:grounded-clinical-engine"

    async def _call_gemini(self, system_prompt: str, user_prompt: str) -> Optional[Dict[str, Any]]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent"
        )
        headers = {
            "x-goog-api-key": self.settings.gemini_api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.15,
                "responseMimeType": "application/json",
            },
        }
        async with httpx.AsyncClient(timeout=self.settings.upstream_timeout_seconds + 4.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return self._parse_json_safe(text)

    async def _call_openai_compat(
        self,
        url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
    ) -> Optional[Dict[str, Any]]:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "temperature": 0.15,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=self.settings.upstream_timeout_seconds + 4.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return self._parse_json_safe(text)

    @staticmethod
    def _parse_json_safe(raw_text: str) -> Optional[Dict[str, Any]]:
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
        try:
            parsed = json.loads(cleaned.strip())
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
