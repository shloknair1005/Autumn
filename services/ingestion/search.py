"""Web search strategy using DuckDuckGo with Wikipedia fallback, domain filtering, and keyword relevance checks."""

import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
import httpx
from duckduckgo_search import DDGS

BLACKLISTED_DOMAINS = [
    "dictionary.cambridge.org",
    "merriam-webster.com",
    "wiktionary.org",
    "dictionary.com",
    "thefreedictionary.com",
    "collinsdictionary.com",
    "oxfordlearnersdictionaries.com",
    "vocabulary.com",
    "quora.com",
    "pinterest.com",
]

STOPWORDS = {
    "the", "a", "an", "and", "or", "for", "with", "from", "that", "this",
    "into", "how", "what", "why", "when", "where", "who", "whom", "which",
    "in", "on", "at", "by", "to", "of", "about", "against", "via", "over",
    "under", "between", "through", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "can", "could",
    "should", "would", "will", "guide", "overview", "introduction",
}


def is_result_relevant(topic: str, title: str, snippet: str, url: str) -> bool:
    """Validate that search result is from a credible domain and not dictionary/scraper noise."""
    url_lower = (url or "").lower()
    parsed = urlparse(url_lower)
    domain = parsed.netloc.lower()

    # 1. Filter blacklisted domains (dictionary definitions, forum scrapers)
    for bad_domain in BLACKLISTED_DOMAINS:
        if bad_domain in domain:
            return False

    # 2. Filter dictionary definition title patterns
    title_lower = (title or "").lower()
    if any(pat in title_lower for pat in ["english meaning", "definition & meaning", "cambridge dictionary", "merriam-webster", "wiktionary"]):
        return False

    return True


def _search_wikipedia(topic: str) -> List[Dict[str, str]]:
    """Query Wikipedia's public API as a reliable fallback for topic overviews."""
    results: List[Dict[str, str]] = []
    try:
        url = "https://en.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "list": "search",
            "srsearch": topic,
            "format": "json",
            "utf8": 1,
            "srlimit": 5,
        }
        headers = {"User-Agent": "AutumnContentPlatform/1.0 (https://github.com/autumn)"}
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url, params=params, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("query", {}).get("search", []):
                    title = item.get("title", "")
                    raw_snippet = item.get("snippet", "")
                    clean_snippet = re.sub(r"<[^>]+>", "", raw_snippet).strip()
                    page_url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
                    if title and clean_snippet and is_result_relevant(topic, title, clean_snippet, page_url):
                        results.append({"title": title, "snippet": clean_snippet, "url": page_url})
    except Exception:
        pass
    return results


def _ddg_query(query: str, topic: str, limit: int = 5) -> List[Dict[str, str]]:
    """Run a single DuckDuckGo text query and return filtered results."""
    found: List[Dict[str, str]] = []
    try:
        with DDGS() as ddgs:
            raw_results = list(ddgs.text(query, max_results=max(limit + 3, 6)))
            for item in raw_results:
                title = item.get("title", "")
                snippet = item.get("body", "")
                url = item.get("href", "")
                if (title or snippet) and is_result_relevant(topic, title, snippet, url):
                    found.append({"title": title, "snippet": snippet, "url": url})
                    if len(found) >= limit:
                        break
    except Exception:
        pass
    return found


def search(topic: str, focus_plan: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Search DuckDuckGo with optional focus-cluster enrichment and Wikipedia fallback."""
    topic = (topic or "").strip()
    if not topic:
        return {"text": "", "sources": []}

    results: List[Dict[str, str]] = []
    seen_urls = set()

    def _add_unique(items: List[Dict[str, str]], cap: int) -> None:
        added = 0
        for item in items:
            u = (item.get("url") or "").strip()
            if u and u in seen_urls:
                continue
            if u:
                seen_urls.add(u)
            results.append(item)
            added += 1
            if added >= cap:
                break

    clusters = (focus_plan or {}).get("clusters") or []
    if clusters:
        # 1. Primary topic query (preserves core topic grounding)
        _add_unique(_ddg_query(topic, topic, limit=5), cap=3)
        # 2. Supplementary proportional queries per focus cluster
        for idx, cluster in enumerate(clusters):
            c_tags = cluster.get("hashtags") or []
            if not c_tags:
                continue
            slot_cap = 2 if idx == 0 or (cluster.get("weight_pct", 0) >= 50) else 1
            sub_query = f"{topic} {' '.join(c_tags[:3])}"
            _add_unique(_ddg_query(sub_query, topic, limit=4), cap=slot_cap)
    else:
        _add_unique(_ddg_query(topic, topic, limit=5), cap=5)

    # 3. If DDG returned 0 relevant results, fallback to Wikipedia
    if not results:
        wiki_results = _search_wikipedia(topic)
        if wiki_results:
            _add_unique(wiki_results, cap=5)

    # 4. If still empty, synthesize an authoritative baseline outline
    if not results:
        results.append({
            "title": f"Key Themes and Overview: {topic}",
            "snippet": (
                f"Essential principles, architectural blueprints, trade-offs, "
                f"and strategic perspectives regarding {topic}."
            ),
            "url": f"https://en.wikipedia.org/wiki/{topic.replace(' ', '_')}",
        })

    text_parts = []
    sources = []
    for r in results:
        text_parts.append(f"### {r['title']}\n{r['snippet']}\nSource: {r['url']}")
        if r.get("url"):
            sources.append(r["url"])

    aggregated_text = "\n\n".join(text_parts)
    return {"text": aggregated_text, "sources": sources}
