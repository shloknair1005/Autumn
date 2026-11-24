"""Semantic AST-to-Section Code Matcher for Blog Pipeline.
Matches authentic repository code blocks to blog section headings and topics.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger("svc_blog.code_matcher")

STOPWORDS = {
    "a", "an", "the", "and", "or", "in", "on", "at", "to", "for", "with", "by", "from",
    "of", "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "how", "what", "why", "when", "where", "step", "part", "section",
    "using", "into", "through", "across", "about", "your", "our", "their", "its", "building",
    "implementing", "creating", "designing", "guide", "tutorial", "overview", "introduction",
}


def _tokenize(text: str) -> Set[str]:
    """Tokenize text into lowercase words, splitting CamelCase and snake_case."""
    if not text:
        return set()
    # Insert space before capital letters in CamelCase
    s1 = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(text))
    # Replace non-alphanumeric with spaces
    words = re.findall(r"[a-zA-Z0-9_]+", s1.lower())
    tokens = set()
    for w in words:
        parts = w.split("_")
        for p in parts:
            p_clean = p.strip()
            if len(p_clean) >= 2 and p_clean not in STOPWORDS:
                tokens.add(p_clean)
    return tokens


def score_code_block_relevance(
    block: Dict[str, Any],
    heading: str,
    topic: str = "",
    body: str = "",
) -> float:
    """Calculate relevance score between a code block and a blog section."""
    score = 0.0

    heading_tokens = _tokenize(heading)
    topic_tokens = _tokenize(topic)
    body_tokens = _tokenize(body[:1000])

    combined_context = heading_tokens | topic_tokens

    # Block tokens
    name_tokens = _tokenize(block.get("name", ""))
    path_tokens = _tokenize(block.get("relative_path", ""))
    doc_tokens = _tokenize(block.get("docstring", ""))
    code_tokens = _tokenize(block.get("code", "")[:800])

    # 1. Direct name match in heading (highest signal)
    name_heading_overlap = name_tokens & heading_tokens
    score += len(name_heading_overlap) * 25.0

    # 2. Name overlap with topic
    name_topic_overlap = name_tokens & topic_tokens
    score += len(name_topic_overlap) * 15.0

    # 3. Path / filename overlap with heading
    path_heading_overlap = path_tokens & heading_tokens
    score += len(path_heading_overlap) * 12.0

    # 4. Docstring overlap with heading & topic
    doc_overlap = doc_tokens & combined_context
    score += len(doc_overlap) * 8.0

    # 5. Code body token overlap with section body
    body_overlap = code_tokens & body_tokens
    score += min(len(body_overlap) * 1.5, 20.0)

    # 6. Quality heuristics
    line_count = block.get("line_count", 0)
    if 15 <= line_count <= 45:
        score += 8.0
    elif line_count < 8 or line_count > 75:
        score -= 6.0

    # Prefer classes and methods with docstrings
    if block.get("docstring"):
        score += 6.0

    # High-signal architectural identifiers bonus
    name_lower = block.get("name", "").lower()
    if any(k in name_lower for k in ["worker", "pipeline", "service", "handler", "manager", "router", "client", "controller"]):
        score += 8.0

    # Penalize overly generic names if no other strong overlap
    if name_lower in ["main", "init", "run", "setup", "helper", "utils", "config"] and not name_heading_overlap:
        score -= 10.0

    return max(0.0, score)


def match_code_blocks_to_sections(
    sections: List[Dict[str, Any]],
    indexed_blocks: List[Dict[str, Any]],
    repo_url: str,
    branch: str = "main",
    topic: str = "",
    min_score_threshold: float = 12.0,
) -> List[Dict[str, Any]]:
    """Assign authentic repository code blocks to blog sections where relevant.
    Falls back to synthetic blocks if no strong match is found.
    """
    if not indexed_blocks:
        return sections

    used_block_indices: Set[int] = set()

    for sec in sections:
        heading = sec.get("heading") or sec.get("title") or ""
        body = sec.get("content") or sec.get("body") or ""

        best_idx: Optional[int] = None
        best_score = -1.0

        for idx, block in enumerate(indexed_blocks):
            if idx in used_block_indices:
                continue
            s = score_code_block_relevance(block, heading=heading, topic=topic, body=body)
            if s > best_score:
                best_score = s
                best_idx = idx

        # If we have a good match, assign authentic code block
        if best_idx is not None and best_score >= min_score_threshold:
            b = indexed_blocks[best_idx]
            used_block_indices.add(best_idx)

            clean_repo = repo_url.rstrip("/")
            gh_url = f"{clean_repo}/blob/{branch}/{b['relative_path']}#L{b['line_start']}-L{b['line_end']}"

            sec["code_snippet"] = {
                "language": b.get("language") or "python",
                "filename": b.get("relative_path") or "source_code.py",
                "line_start": b.get("line_start", 1),
                "line_end": b.get("line_end", b.get("line_start", 1) + 10),
                "code": b.get("code") or "",
                "github_url": gh_url,
                "is_synthetic": False,
                "symbol_name": b.get("name") or "",
                "match_score": round(best_score, 1),
            }
            logger.info(
                f"Assigned authentic code block '{b['name']}' ({b['relative_path']}:L{b['line_start']}) "
                f"to section '{heading}' (score: {best_score:.1f})"
            )
        else:
            # Mark existing code snippet as synthetic if present
            if sec.get("code_snippet"):
                sec["code_snippet"]["is_synthetic"] = True
                if "github_url" in sec["code_snippet"]:
                    del sec["code_snippet"]["github_url"]

    return sections
