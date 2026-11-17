"""Two-pass Reflection & Refinement Loop for iterative improvement of existing content."""

import copy
import json
import re
from typing import Any, Dict, List, Optional, Tuple

from shared.llm import generate

_FORMAT_RUBRICS = {
    "blog": (
        "- Title & subtitle alignment with the primary topic and editorial authority\n"
        "- Executive TL;DR clarity and narrative flow across sections\n"
        "- Technical depth, concrete real-world examples, actionable code snippets, and comparison tables\n"
        "- Tight prose free of filler, repetition, or generic definitions\n"
        "- Infographic diagram relevance and concrete data points"
    ),
    "carousel": (
        "- Scroll-stopping Slide 1 hook headline and subtitle\n"
        "- High-signal scannability: punchy slide headlines and concise bullets without walls of text\n"
        "- Narrative progression across slides (hook -> bottleneck/contrast -> mechanism -> outcomes -> CTA)\n"
        "- Concrete specificity on the target topic rather than generic platitudes"
    ),
    "video": (
        "- Compelling hook in Scene 1 that captures viewer attention immediately\n"
        "- Natural, punchy spoken cadence (STRICTLY <= 120 characters per scene narration)\n"
        "- Smooth 5 to 10 scene progression from hook to insight to clear takeaway\n"
        "- Concrete, memorable phrasing strictly focused on the target topic"
    ),
}


def sanitize_existing_content(format_type: str, existing_data: Dict[str, Any]) -> Dict[str, Any]:
    """Return a clean copy of existing structured content with heavy binary/HTML blobs removed."""
    cleaned = copy.deepcopy(existing_data) if isinstance(existing_data, dict) else {}
    if format_type == "blog":
        # Strip base64 PNG data URIs while preserving structured infographic specs
        cleaned.pop("rendered_infographics", None)
    elif format_type == "carousel":
        cleaned.pop("html", None)
    return cleaned


def _parse_critique_json(raw_text: str) -> Dict[str, Any]:
    """Parse structured reflection output with safe fallback to plain text summary."""
    text = (raw_text or "").strip()
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        text = match.group(1).strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return {
                "summary": str(parsed.get("summary") or "").strip(),
                "keep": parsed.get("keep") if isinstance(parsed.get("keep"), list) else [],
                "improvements": parsed.get("improvements") if isinstance(parsed.get("improvements"), list) else [],
            }
    except Exception:
        pass
    return {
        "summary": text[:500] if text else "Refined structure, clarity, and impact of existing content.",
        "keep": [],
        "improvements": [text[:300]] if text else [],
    }


def critique_existing_content(
    format_type: str,
    existing_data: Dict[str, Any],
    feedback: Optional[str] = None,
    topic: str = "",
    transcript: str = "",
    focus_block: str = "",
) -> Dict[str, Any]:
    """Pass 1: Diagnose existing generated content against user feedback or quality rubric."""
    fmt = format_type.lower().strip()
    rubric = _FORMAT_RUBRICS.get(fmt, _FORMAT_RUBRICS["blog"])
    sanitized = sanitize_existing_content(fmt, existing_data)
    existing_json = json.dumps(sanitized, indent=2, ensure_ascii=False)
    # Cap overly long transcript excerpt to keep context focused on the existing draft
    transcript_excerpt = (transcript or "").strip()[:3000]
    user_comment = (feedback or "").strip()

    system_prompt = (
        f"You are a senior editorial critic reviewing an existing {fmt} draft.\n"
        "Your job is NOT to rewrite from scratch — diagnose the existing content, identify what is already strong to preserve, "
        "and formulate a precise, actionable edit plan to make this exact draft significantly better.\n"
        "Respond with pure valid JSON matching this schema:\n"
        "{\n"
        '  "summary": "1-2 sentence summary of what will be improved in this revision",\n'
        '  "keep": ["Strong element or section/slide/scene to preserve"],\n'
        '  "improvements": ["Specific, targeted edit to apply to section/slide/scene N"]\n'
        "}\n"
        "Do not include markdown code fences around the JSON."
    )

    if user_comment:
        directive = (
            f"USER FEEDBACK / CHANGE REQUEST (TOP PRIORITY):\n"
            f'"{user_comment}"\n\n'
            f"Evaluate the existing {fmt} JSON strictly against the user's request above, "
            f"pinpointing exactly which parts must be updated, rewritten, shortened, expanded, or refocused, "
            f"and which strong parts should be preserved."
        )
    else:
        directive = (
            f"AUTONOMOUS ENHANCEMENT REVIEW (NO USER COMMENT PROVIDED):\n"
            f"Critically audit the existing {fmt} JSON against these editorial standards:\n"
            f"{rubric}\n\n"
            f"Identify weak hooks, vague explanations, thin examples, bloated text, or missed opportunities, "
            f"and specify concrete upgrades while keeping the core structure and strong points intact."
        )

    topic_line = f"PRIMARY TARGET TOPIC: {topic}\n\n" if topic else ""
    focus_section = f"{focus_block.strip()}\n\n" if (focus_block or "").strip() else ""
    context_block = f"SOURCE RESEARCH CONTEXT (EXCERPT):\n{transcript_excerpt}\n\n" if transcript_excerpt else ""

    user_prompt = (
        f"{topic_line}"
        f"{focus_section}"
        f"{directive}\n\n"
        f"EXISTING {fmt.upper()} CONTENT TO CRITIQUE:\n{existing_json}\n\n"
        f"{context_block}"
        f"Return your concise JSON critique and edit plan."
    )

    raw_critique = generate(system_prompt, user_prompt, temperature=0.4, max_tokens=1500)
    critique = _parse_critique_json(raw_critique)
    if not critique.get("summary"):
        if user_comment:
            critique["summary"] = f"Refined {fmt} according to feedback: {user_comment[:160]}"
        else:
            critique["summary"] = f"Enhanced clarity, depth, hook impact, and structure of existing {fmt}."
    return critique


def refine_existing_content(
    format_type: str,
    existing_data: Dict[str, Any],
    critique: Dict[str, Any],
    system_schema_prompt: str,
    feedback: Optional[str] = None,
    topic: str = "",
    transcript: str = "",
    focus_block: str = "",
) -> str:
    """Pass 2: Produce an upgraded version of the existing structured JSON guided by critique & feedback."""
    fmt = format_type.lower().strip()
    sanitized = sanitize_existing_content(fmt, existing_data)
    existing_json = json.dumps(sanitized, indent=2, ensure_ascii=False)
    critique_json = json.dumps(critique, indent=2, ensure_ascii=False)
    transcript_excerpt = (transcript or "").strip()[:4500]
    user_comment = (feedback or "").strip()

    topic_block = (
        f"PRIMARY TARGET TOPIC: {topic}\n"
        f"Stay strictly focused on '{topic}'.\n\n"
        if topic
        else ""
    )
    feedback_block = (
        f'USER REVISION COMMENT (MUST SATISFY):\n"{user_comment}"\n\n'
        if user_comment
        else "REVISION MODE: Autonomous enhancement (no specific user comment; elevate hook, depth, clarity, and polish).\n\n"
    )
    focus_section = f"{focus_block.strip()}\n\n" if (focus_block or "").strip() else ""
    context_block = f"SOURCE RESEARCH CONTEXT:\n{transcript_excerpt}\n\n" if transcript_excerpt else ""

    user_prompt = (
        f"REFLECTION & REFINEMENT TASK FOR {fmt.upper()}:\n"
        f"You are refining EXISTING generated content rather than starting from scratch. "
        f"Take the existing {fmt} JSON below, preserve its strong elements, and execute every edit in the Reflection Critique "
        f"to deliver a noticeably stronger final version.\n\n"
        f"{topic_block}"
        f"{focus_section}"
        f"{feedback_block}"
        f"PASS-1 REFLECTION CRITIQUE & EDIT PLAN:\n{critique_json}\n\n"
        f"EXISTING {fmt.upper()} JSON TO REFINE:\n{existing_json}\n\n"
        f"{context_block}"
        f"CRITICAL REQUIREMENTS:\n"
        f"1. Output ONLY pure valid JSON matching the exact schema required in your system instructions.\n"
        f"2. Improve and refine the existing content directly — do NOT discard working structure unnecessarily.\n"
        f"3. Ensure all field limits and validation rules are respected (e.g. video narrations <= 120 chars, 5-10 carousel slides)."
    )

    temp = 0.65 if user_comment else 0.72
    return generate(system_schema_prompt, user_prompt, temperature=temp)


def reflect_and_refine(
    format_type: str,
    existing_data: Dict[str, Any],
    system_schema_prompt: str,
    feedback: Optional[str] = None,
    topic: str = "",
    transcript: str = "",
    focus_block: str = "",
) -> Tuple[str, str]:
    """Execute 2-pass Reflection Loop (Critique -> Refine) and return (refined_raw_json, reflection_summary)."""
    critique = critique_existing_content(
        format_type=format_type,
        existing_data=existing_data,
        feedback=feedback,
        topic=topic,
        transcript=transcript,
        focus_block=focus_block,
    )
    refined_raw = refine_existing_content(
        format_type=format_type,
        existing_data=existing_data,
        critique=critique,
        system_schema_prompt=system_schema_prompt,
        feedback=feedback,
        topic=topic,
        transcript=transcript,
        focus_block=focus_block,
    )
    return refined_raw, critique.get("summary", "")
