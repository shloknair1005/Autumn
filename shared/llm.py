"""LLM client interface using Groq's OpenAI-compatible REST API."""

import os
import time
from typing import Any, Dict, List, Optional
import httpx

from shared.config import load_env

load_env()

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"


def generate(
    system_prompt: str,
    user_prompt: str,
    model: Optional[str] = None,
    temperature: float = 0.7,
    max_retries: int = 3,
) -> str:
    """Send chat completion request to Groq API with automatic retry on rate limit."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing environment variable: GROQ_API_KEY")

    selected_model = model or os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": selected_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
    }

    last_error: Optional[Exception] = None
    backoff_seconds = 2.0

    for attempt in range(max_retries):
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(GROQ_API_URL, headers=headers, json=payload)

                if response.status_code == 200:
                    data = response.json()
                    choices = data.get("choices", [])
                    if choices and "message" in choices[0]:
                        return choices[0]["message"].get("content", "").strip()
                    return ""

                if response.status_code == 429:
                    # Rate limit hit: backoff and retry
                    time.sleep(backoff_seconds)
                    backoff_seconds *= 2
                    continue

                raise RuntimeError(
                    f"Groq API error {response.status_code}: {response.text}"
                )
        except Exception as e:
            last_error = e
            if attempt < max_retries - 1:
                time.sleep(backoff_seconds)
                backoff_seconds *= 2
            else:
                break

    raise RuntimeError(f"Groq generation failed after {max_retries} attempts: {last_error}")
