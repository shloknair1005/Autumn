"""Optional focus hashtags parsing, proportional thematic clustering, and prompt injection."""

import json
import re
from typing import Any, Dict, List, Optional

from shared.llm import generate


def parse_focus_hashtags(raw: Any) -> List[str]:
    """Normalize focus hashtags from string or list into clean lowercase-deduped tokens without '#'."""
    if not raw:
        return []

    tokens: List[str] = []
    if isinstance(raw, str):
        raw_str = raw.strip()
        if raw_str.startswith("["):
            try:
                loaded = json.loads(raw_str)
                if isinstance(loaded, list):
                    return parse_focus_hashtags(loaded)
            except Exception:
                pass
        # Split on commas, whitespace, or semicolons
        parts = re.split(r"[\s,;]+", raw_str)
        tokens.extend(parts)
    elif isinstance(raw, (list, tuple, set)):
        for item in raw:
            if isinstance(item, str):
                parts = re.split(r"[\s,;]+", item.strip())
                tokens.extend(parts)
    else:
        return []

    cleaned: List[str] = []
    seen = set()
    for tok in tokens:
        t = tok.strip().strip(".,;:!?\"'()[]{}").lstrip("#").strip(".,;:!?\"'()[]{}")
        # Keep readable hyphen/underscore/alphanumeric tags
        t = re.sub(r"[^\w\-]", "", t)
        if not t:
            continue
        key = t.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(t)
    return cleaned


def _rebalance_percentages(clusters: List[Dict[str, Any]], total_tags: int) -> List[Dict[str, Any]]:
    """Compute integer percentages proportional to hashtag count per cluster, summing to 100."""
    if not clusters or total_tags <= 0:
        return clusters

    raw_pcts = [(len(c["hashtags"]) / total_tags) * 100.0 for c in clusters]
    floored = [int(p) for p in raw_pcts]
    remainder = 100 - sum(floored)

    # Distribute remaining percentage points by largest fractional part
    fractions = sorted(
        range(len(clusters)),
        key=lambda i: raw_pcts[i] - floored[i],
        reverse=True,
    )
    for idx in fractions[:max(0, remainder)]:
        floored[idx] += 1

    for i, c in enumerate(clusters):
        c["weight_pct"] = floored[i]

    clusters.sort(key=lambda c: c["weight_pct"], reverse=True)
    return clusters


def compute_proportional_fallback(hashtags: List[str]) -> Dict[str, Any]:
    """Deterministic fallback placing each hashtag in its own balanced weight slice."""
    tags = parse_focus_hashtags(hashtags)
    if not tags:
        return {"hashtags": [], "clusters": []}

    clusters = [
        {
            "theme": f"#{t}",
            "hashtags": [t],
            "weight_pct": 0,
            "guidance": f"Cover '{t}' clearly and substantively in the content.",
        }
        for t in tags
    ]
    _rebalance_percentages(clusters, len(tags))
    return {"hashtags": tags, "clusters": clusters}


def _extract_json_obj(raw_text: str) -> Optional[Dict[str, Any]]:
    text = (raw_text or "").strip()
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        text = match.group(1).strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def analyze_focus_weights(hashtags: Any, topic_or_excerpt: str = "") -> Dict[str, Any]:
    """Group user focus hashtags into thematic clusters and compute proportional weights."""
    tags = parse_focus_hashtags(hashtags)
    if not tags:
        return {"hashtags": [], "clusters": []}

    if len(tags) == 1:
        t = tags[0]
        return {
            "hashtags": tags,
            "clusters": [
                {
                    "theme": f"Primary Focus: #{t}",
                    "hashtags": [t],
                    "weight_pct": 100,
                    "guidance": f"Concentrate deeply on the '{t}' dimension of the subject.",
                }
            ],
        }

    excerpt = (topic_or_excerpt or "").strip()[:1500]
    tags_display = ", ".join(f"#{t}" for t in tags)

    system_prompt = (
        "You analyze user-specified focus hashtags for a topic or document and group semantically related hashtags "
        "into 1 to 4 thematic clusters.\n"
        "Respond with pure valid JSON matching this schema:\n"
        "{\n"
        '  "clusters": [\n'
        "    {\n"
        '      "theme": "Short thematic dimension name (e.g. Artistic Creativity & Abstract Aesthetics)",\n'
        '      "hashtags": ["creativity", "abstract"],\n'
        '      "guidance": "1 concise sentence explaining how to concentrate on this theme"\n'
        "    }\n"
        "  ]\n"
        "}\n"
        "RULES:\n"
        "1. Every input hashtag MUST appear in exactly one cluster (no drops, no duplicates, no invented tags).\n"
        "2. Group closely related hashtags together so the number of hashtags in a cluster reflects the user's emphasis.\n"
        "3. Do not wrap output in markdown fences."
    )
    user_prompt = (
        f"TOPIC / DOCUMENT CONTEXT:\n{excerpt or 'General subject'}\n\n"
        f"USER FOCUS HASHTAGS ({len(tags)} total): {tags_display}\n\n"
        f"Group these {len(tags)} hashtags into thematic clusters now."
    )

    try:
        raw_resp = generate(system_prompt, user_prompt, temperature=0.2, max_tokens=600)
        parsed = _extract_json_obj(raw_resp)
        if not parsed or not isinstance(parsed.get("clusters"), list):
            return compute_proportional_fallback(tags)

        tag_lookup = {t.lower(): t for t in tags}
        assigned = set()
        normalized_clusters: List[Dict[str, Any]] = []

        for raw_c in parsed["clusters"]:
            if not isinstance(raw_c, dict):
                continue
            theme = str(raw_c.get("theme") or "").strip()
            guidance = str(raw_c.get("guidance") or "").strip()
            raw_c_tags = parse_focus_hashtags(raw_c.get("hashtags") or [])

            valid_c_tags = []
            for ct in raw_c_tags:
                key = ct.lower()
                if key in tag_lookup and key not in assigned:
                    assigned.add(key)
                    valid_c_tags.append(tag_lookup[key])

            if valid_c_tags:
                normalized_clusters.append({
                    "theme": theme or ", ".join(f"#{t}" for t in valid_c_tags),
                    "hashtags": valid_c_tags,
                    "weight_pct": 0,
                    "guidance": guidance or f"Concentrate on {', '.join('#' + t for t in valid_c_tags)}.",
                })

        # Ensure any unassigned input tag is never silently lost
        missing = [t for t in tags if t.lower() not in assigned]
        if missing:
            for mt in missing:
                normalized_clusters.append({
                    "theme": f"#{mt}",
                    "hashtags": [mt],
                    "weight_pct": 0,
                    "guidance": f"Ensure #{mt} is clearly represented in the content.",
                })

        if not normalized_clusters:
            return compute_proportional_fallback(tags)

        _rebalance_percentages(normalized_clusters, len(tags))
        return {"hashtags": tags, "clusters": normalized_clusters}
    except Exception:
        return compute_proportional_fallback(tags)


def build_focus_prompt_block(
    focus_plan: Optional[Dict[str, Any]] = None,
    format_type: str = "general",
    fallback_hashtags: Optional[List[str]] = None,
) -> str:
    """Render a proportional thematic concentration instruction block for prompts."""
    plan = focus_plan if (isinstance(focus_plan, dict) and focus_plan.get("clusters")) else None
    if not plan and fallback_hashtags:
        plan = compute_proportional_fallback(fallback_hashtags)

    if not plan or not plan.get("clusters"):
        return ""

    hashtags = plan.get("hashtags") or []
    clusters = plan.get("clusters") or []
    tags_line = ", ".join(f"#{t}" for t in hashtags)

    allocation_lines = []
    for c in clusters:
        c_tags = ", ".join(f"#{t}" for t in c.get("hashtags", []))
        allocation_lines.append(
            f"- {c.get('theme')} ({c_tags}) -> ~{c.get('weight_pct', 0)}% focus: {c.get('guidance', '')}"
        )

    fmt = (format_type or "general").lower().strip()
    if fmt == "blog":
        format_rule = (
            "BLOG ALLOCATION RULE: Structure the article sections and depth proportionally to the weights above "
            "(dedicate more sections and deeper narrative to higher-percentage themes while giving supporting dedicated coverage to lower-percentage themes)."
        )
    elif fmt == "carousel":
        format_rule = (
            "CAROUSEL ALLOCATION RULE: Distribute slides across the deck proportionally to the weights above "
            "(higher-percentage themes should dominate the majority of slides, while lower-percentage themes still receive clear dedicated slide/bullet coverage)."
        )
    elif fmt == "video":
        format_rule = (
            "VIDEO ALLOCATION RULE: Allocate the 5-10 video scenes proportionally to the weights above "
            "(spend more scenes on higher-percentage themes while still including dedicated scene(s) for supporting themes)."
        )
    else:
        format_rule = (
            "PROPORTIONAL FOCUS RULE: Weight depth, examples, and emphasis according to the percentages above, "
            "ensuring EVERY hashtag is genuinely represented without ignoring minor tags."
        )

    return (
        "## USER FOCUS HASHTAGS & PROPORTIONAL CONCENTRATION\n"
        f"Requested Focus Hashtags: {tags_line}\n"
        "Thematic Concentration Breakdown:\n"
        + "\n".join(allocation_lines)
        + f"\n{format_rule}\n"
    )


def apply_focus_to_prompt(
    user_prompt: str,
    opts: Optional[Dict[str, Any]],
    format_type: str,
) -> str:
    """Append focus hashtag concentration instructions to user_prompt when configured in opts."""
    if not opts:
        return user_prompt

    focus_plan = opts.get("focus_plan")
    focus_hashtags = parse_focus_hashtags(opts.get("focus_hashtags"))
    if not focus_plan and focus_hashtags:
        focus_plan = compute_proportional_fallback(focus_hashtags)

    block = build_focus_prompt_block(
        focus_plan=focus_plan,
        format_type=format_type,
        fallback_hashtags=focus_hashtags,
    )
    if not block:
        return user_prompt

    return f"{user_prompt}\n\n{block}"
