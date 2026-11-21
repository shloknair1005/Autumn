"""Multi-tier executive structured summarizer for documents and raw text."""

import json
import re
from typing import Any, Dict, List, Optional

from shared.llm import generate


def _extract_json(text: str) -> Dict[str, Any]:
    """Resiliently extract JSON object from LLM response."""
    text_clean = text.strip()
    match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text_clean, re.DOTALL)
    if match:
        text_clean = match.group(1).strip()
    else:
        s = text_clean.find("{")
        e = text_clean.rfind("}")
        if s != -1 and e != -1 and e > s:
            text_clean = text_clean[s : e + 1].strip()

    try:
        return json.loads(text_clean)
    except Exception:
        pass

    cleaned = re.sub(r",\s*([\}\]])", r"\1", text_clean)
    try:
        return json.loads(cleaned)
    except Exception:
        pass

    return json.loads(text_clean)


def _heuristic_summary(raw_text: str, topic: Optional[str] = None) -> Dict[str, Any]:
    """Deterministic fallback summarizer when LLM is unavailable or offline."""
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    first_paragraph = lines[0] if lines else (topic or "Document Overview")

    # Extract bullet points or sentences
    bullets = [line.lstrip("*-#123456789. ") for line in lines if line.startswith(("-", "*", "•", "1.", "2.", "3.", "4."))]
    if not bullets:
        # Fall back to sentence splitting
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", raw_text) if len(s.strip()) > 10]
        bullets = sentences[:5]

    # Extract metrics (numbers, percentages, currencies)
    metric_matches = re.findall(r"(\b\d+(?:\.\d+)?%|\$\d+(?:\.\d+)?(?:B|M|k)?|\b\d+x\b|\b\d+\s+(?:users|nodes|ms|seconds|minutes|hours)\b)", raw_text, re.IGNORECASE)
    unique_metrics = list(dict.fromkeys(metric_matches))[:6]
    if not unique_metrics:
        unique_metrics = ["N/A"]

    pillars = [
        {"title": "Core Architecture", "description": "Key structural foundation and setup."},
        {"title": "Implementation Flow", "description": "Operational patterns and execution steps."},
        {"title": "Impact & Scalability", "description": "Observed outcomes and efficiency gains."},
    ]

    flow = [
        "1. Ingestion & Analysis",
        "2. Core Processing",
        "3. Verification & Metrics",
        "4. Final Presentation",
    ]

    return {
        "thesis": first_paragraph[:300],
        "takeaways": [b[:160] for b in bullets[:5]] if bullets else ["Comprehensive technical analysis provided."],
        "pillars": pillars,
        "metrics": unique_metrics,
        "flow": flow,
    }


def generate_executive_summary(raw_text: str, topic: Optional[str] = None) -> Dict[str, Any]:
    """Generate multi-tier executive structured summary (IR) from raw text."""
    clean_text = (raw_text or "").strip()
    if not clean_text:
        return _heuristic_summary("Empty input provided.", topic=topic)

    # Truncate overly long text to 25,000 chars for LLM prompt context safety
    sample_text = clean_text[:25000]

    system_prompt = (
        "You are Autumn's Executive Intelligence & Content Strategist.\n"
        "Analyze the provided document or text and synthesize a high-signal, multi-tier executive structured summary (IR).\n"
        "Your output must be strictly valid JSON with no markdown wrapping or preamble, matching this exact schema:\n"
        "{\n"
        '  "thesis": "2-3 crisp sentences summarizing the core thesis, problem, and primary takeaway.",\n'
        '  "takeaways": ["4-6 high-impact bulleted takeaways."],\n'
        '  "pillars": [\n'
        '    {"title": "Pillar Name", "description": "1-2 sentence architectural or strategic explanation."}\n'
        "  ],\n"
        '  "metrics": ["Key quantitative statistics, percentages, or figures mentioned in the text."],\n'
        '  "flow": ["3-6 sequential phases or steps capturing the execution path or chronological logic."]\n'
        "}"
    )

    user_prompt = f"Topic / Context: {topic or 'Document Analysis'}\n\nInput Content:\n{sample_text}\n\nReturn strictly valid JSON:"

    try:
        response = generate(system_prompt=system_prompt, user_prompt=user_prompt, temperature=0.3)
        summary = _extract_json(response)
        # Validate expected keys
        if (
            isinstance(summary, dict)
            and "thesis" in summary
            and "takeaways" in summary
            and "pillars" in summary
            and "metrics" in summary
            and "flow" in summary
        ):
            return summary
    except Exception:
        pass

    return _heuristic_summary(clean_text, topic=topic)
