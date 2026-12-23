"""LLM client interface using Groq's OpenAI-compatible REST API."""

import os
import re
import time
from typing import Any, Dict, List, Optional
import httpx

from shared.config import load_env

load_env()

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

# Primary & resilient fallback models available on Groq
FALLBACK_MODELS = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "llama-3.1-8b-instant",
]


def generate(
    system_prompt: str,
    user_prompt: str,
    model: Optional[str] = None,
    temperature: float = 0.7,
    max_tokens: int = 8192,
    max_retries: int = 5,
) -> str:
    """Send chat completion request to Groq API with model fallback and automatic retry on rate limit."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Missing environment variable: GROQ_API_KEY")

    default_model = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile").strip() or "llama-3.3-70b-versatile"
    initial_model = model or default_model

    # Candidate models to try in sequence
    candidate_models = [initial_model]
    for fb in FALLBACK_MODELS:
        if fb not in candidate_models:
            candidate_models.append(fb)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    last_error: Optional[Exception] = None
    backoff_seconds = 2.0
    current_model_idx = 0
    effective_max_tokens = int(max_tokens)
    effective_user_prompt = user_prompt

    for attempt in range(max_retries):
        current_model = candidate_models[min(current_model_idx, len(candidate_models) - 1)]
        payload = {
            "model": current_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": effective_user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": effective_max_tokens,
        }

        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(GROQ_API_URL, headers=headers, json=payload)

                if response.status_code == 200:
                    data = response.json()
                    choices = data.get("choices", [])
                    if choices and "message" in choices[0]:
                        return choices[0]["message"].get("content", "").strip()
                    return ""

                # Handle 404 (model not found / deprecated): fallback to next model immediately
                if response.status_code == 404 or "model_not_found" in response.text:
                    last_error = RuntimeError(f"Groq model '{current_model}' not found: {response.text}")
                    if current_model_idx < len(candidate_models) - 1:
                        current_model_idx += 1
                        continue

                # Handle 413 (request/TPM limit too large): clamp max_tokens, trim prompt if needed, and rotate model
                if response.status_code == 413:
                    last_error = RuntimeError(f"Groq payload/TPM limit (413): {response.text}")
                    m_lim = re.search(r"Limit\s+(\d+),\s*Requested\s+(\d+)", response.text)
                    if m_lim:
                        limit_tok = int(m_lim.group(1))
                        req_tok = int(m_lim.group(2))
                        overage = max(500, req_tok - limit_tok + 400)
                        new_max = effective_max_tokens - overage
                        if new_max >= 1200:
                            effective_max_tokens = new_max
                        else:
                            effective_max_tokens = min(effective_max_tokens, 2500)
                            # Trim user prompt proportionally (~4 chars/token)
                            keep_chars = max(2000, len(effective_user_prompt) - overage * 4)
                            effective_user_prompt = effective_user_prompt[:keep_chars]
                    else:
                        effective_max_tokens = min(effective_max_tokens, 3500)

                    if current_model_idx < len(candidate_models) - 1:
                        current_model_idx += 1
                    continue

                # Handle 429 (rate limit): check retry-after, switch candidate, and back off
                if response.status_code == 429:
                    last_error = RuntimeError(f"Groq rate limit (429): {response.text}")
                    wait_time = backoff_seconds
                    if "retry-after" in response.headers:
                        try:
                            wait_time = max(float(response.headers["retry-after"]), wait_time)
                        except Exception:
                            pass
                    else:
                        m = re.search(r"try again in ([\d\.]+)s", response.text)
                        if m:
                            try:
                                wait_time = max(float(m.group(1)) + 1.0, wait_time)
                            except Exception:
                                pass

                    # If other models are available, rotate candidate
                    if current_model_idx < len(candidate_models) - 1:
                        current_model_idx += 1

                    # Back off for the full required time from server headers/body
                    time.sleep(wait_time)
                    backoff_seconds *= 1.5
                    continue

                raise RuntimeError(
                    f"Groq API error {response.status_code}: {response.text}"
                )
        except Exception as e:
            last_error = e
            if attempt < max_retries - 1:
                time.sleep(backoff_seconds)
                backoff_seconds *= 1.5
            else:
                break

    raise RuntimeError(f"Groq generation failed after {max_retries} attempts: {last_error}")
