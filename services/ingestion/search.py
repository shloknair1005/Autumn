"""Web search strategy using DuckDuckGo (no API key required)."""

from typing import Any, Dict, List
from duckduckgo_search import DDGS


def search(topic: str) -> Dict[str, Any]:
    """Search DuckDuckGo for a topic and return aggregated text snippets and source URLs."""
    topic = (topic or "").strip()
    if not topic:
        return {"text": "", "sources": []}

    results: List[Dict[str, str]] = []
    try:
        with DDGS() as ddgs:
            # Fetch up to 5 results
            raw_results = list(ddgs.text(topic, max_results=5))
            for item in raw_results:
                title = item.get("title", "")
                snippet = item.get("body", "")
                url = item.get("href", "")
                if title or snippet:
                    results.append({"title": title, "snippet": snippet, "url": url})
    except Exception as e:
        # Fallback or stub for network issues / rate limiting
        return {"text": f"Search error for topic '{topic}': {e}", "sources": []}

    text_parts = []
    sources = []
    for r in results:
        text_parts.append(f"### {r['title']}\n{r['snippet']}\nSource: {r['url']}")
        if r.get("url"):
            sources.append(r["url"])

    aggregated_text = "\n\n".join(text_parts)
    return {"text": aggregated_text, "sources": sources}
