"""Fetch a reference post URL (or raw text/HTML) and extract a reusable template blueprint & visual theme."""

import ipaddress
import json
import re
import socket
from html.parser import HTMLParser
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
import httpx

from shared.llm import generate

ALLOWED_BASE_TEMPLATES: Dict[str, List[str]] = {
    "blog": ["classic", "how_to", "listicle"],
    "carousel": ["classic", "listicle", "story", "visual_infographic", "one_pager", "bold_editorial"],
    "video": ["explainer", "tips", "story"],
}

DEFAULT_BASE_TEMPLATE: Dict[str, str] = {
    "blog": "classic",
    "carousel": "classic",
    "video": "explainer",
}

DEFAULT_THEME_CONFIG: Dict[str, str] = {
    "bg_color": "#FAF8F5",
    "card_color": "#FFFFFF",
    "accent_color": "#0284C7",
    "text_color": "#1E293B",
    "heading_font": "Plus Jakarta Sans",
    "body_font": "system-ui",
}


class UnsafeURLError(ValueError):
    """Raised when a URL fails scheme or SSRF safety validation."""


class BlockedSourceError(RuntimeError):
    """Raised when a target URL blocks automated fetching or returns insufficient text."""


def _assert_public_ip(ip_str: str) -> None:
    """Raise UnsafeURLError if ip_str is a non-public address."""
    ip_obj = ipaddress.ip_address(ip_str)
    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        raise UnsafeURLError("Private, loopback, or reserved IP addresses are not allowed.")


def validate_public_url(url: str) -> str:
    """Validate HTTP(S) URL and block private, loopback, or link-local IP destinations."""
    clean_url = (url or "").strip()
    if not clean_url:
        raise UnsafeURLError("URL cannot be empty.")

    parsed = urlparse(clean_url)
    if parsed.scheme.lower() not in ("http", "https"):
        raise UnsafeURLError("Only http:// and https:// URLs are supported.")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise UnsafeURLError("URL must contain a valid hostname.")

    if hostname in ("localhost", "localhost.localdomain") or hostname.endswith(".local"):
        raise UnsafeURLError("Local and internal hostnames are not allowed.")

    # Check if hostname is already an IP literal
    is_ip_literal = False
    try:
        ipaddress.ip_address(hostname)
        is_ip_literal = True
    except ValueError:
        pass

    if is_ip_literal:
        _assert_public_ip(hostname)
        return clean_url

    # Resolve DNS and verify every returned IP is public
    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror as e:
        raise BlockedSourceError(f"Could not resolve hostname '{hostname}': {e}")

    for info in addr_info:
        ip_str = info[4][0]
        try:
            ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        _assert_public_ip(ip_str)

    return clean_url


class _PostHTMLParser(HTMLParser):
    """Lightweight stdlib HTML parser extracting structural cues, prose, and CSS tokens."""

    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.meta_description = ""
        self.theme_color = ""
        self.headings: List[Tuple[str, str]] = []
        self.paragraphs: List[str] = []
        self.list_items: List[str] = []
        self.blockquotes: List[str] = []
        self.code_blocks: int = 0
        self.tables: int = 0
        self.style_chunks: List[str] = []
        self._stack: List[str] = []
        self._buf: List[str] = []
        self._capture_tag: Optional[str] = None

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        self._stack.append(t)
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if t == "meta":
            name = attr_map.get("name", "").lower()
            prop = attr_map.get("property", "").lower()
            content = attr_map.get("content", "").strip()
            if prop == "og:title" and content and not self.title:
                self.title = content
            elif name == "description" or prop == "og:description":
                if content and not self.meta_description:
                    self.meta_description = content
            elif name == "theme-color" and content:
                self.theme_color = content
        elif t == "pre":
            self.code_blocks += 1
        elif t == "table":
            self.tables += 1

        if t in ("title", "h1", "h2", "h3", "h4", "p", "li", "blockquote", "style"):
            self._capture_tag = t
            self._buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if self._capture_tag == t:
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            if t == "style" and text:
                self.style_chunks.append(text)
            elif text:
                if t == "title" and not self.title:
                    self.title = text
                elif t in ("h1", "h2", "h3", "h4"):
                    self.headings.append((t.upper(), text))
                elif t == "p" and len(text) > 20:
                    self.paragraphs.append(text)
                elif t == "li":
                    self.list_items.append(text)
                elif t == "blockquote":
                    self.blockquotes.append(text)
            self._capture_tag = None
            self._buf = []

        if self._stack and self._stack[-1] == t:
            self._stack.pop()

    def handle_data(self, data: str) -> None:
        if "script" in self._stack or "noscript" in self._stack:
            return
        if self._capture_tag is not None:
            self._buf.append(data)


def parse_html_post(html_or_text: str) -> Dict[str, Any]:
    """Extract structural profile, readable text, and visual CSS clues from HTML or plain text."""
    raw = (html_or_text or "").strip()
    is_html = bool(re.search(r"<(?:html|body|article|main|h1|h2|p|div)\b", raw, re.IGNORECASE))

    if not is_html:
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        headings = [("H2", ln.lstrip("# ").strip()) for ln in lines if ln.startswith("#")]
        return {
            "title": lines[0][:120] if lines else "",
            "meta_description": "",
            "headings": headings[:20],
            "paragraphs": lines[:40],
            "list_item_count": sum(1 for ln in lines if re.match(r"^[-*•\d+\.]\s+", ln)),
            "blockquote_count": sum(1 for ln in lines if ln.startswith(">")),
            "code_block_count": raw.count("```"),
            "table_count": 1 if "\n|---" in raw or "\n| ---" in raw else 0,
            "css_colors": [],
            "css_fonts": [],
            "readable_text": raw[:6000],
        }

    parser = _PostHTMLParser()
    parser.feed(raw)

    style_blob = "\n".join(parser.style_chunks)
    hex_colors = []
    seen_c = set()
    if parser.theme_color and re.match(r"^#[0-9a-fA-F]{6}$", parser.theme_color):
        seen_c.add(parser.theme_color.upper())
        hex_colors.append(parser.theme_color.upper())
    for c in re.findall(r"#[0-9a-fA-F]{6}\b", style_blob):
        cu = c.upper()
        if cu not in seen_c:
            seen_c.add(cu)
            hex_colors.append(cu)
        if len(hex_colors) >= 12:
            break

    font_matches = re.findall(r"font-family\s*:\s*([^;}{]+)", style_blob, re.IGNORECASE)
    fonts = []
    for fm in font_matches[:6]:
        first_font = fm.split(",")[0].strip().strip("\"'")
        if first_font and first_font not in fonts:
            fonts.append(first_font)

    text_blocks = []
    if parser.title:
        text_blocks.append(f"TITLE: {parser.title}")
    if parser.meta_description:
        text_blocks.append(f"SUBTITLE/DESC: {parser.meta_description}")
    for tag, h_txt in parser.headings[:15]:
        text_blocks.append(f"[{tag}] {h_txt}")
    for p_txt in parser.paragraphs[:25]:
        text_blocks.append(p_txt)
    for li_txt in parser.list_items[:15]:
        text_blocks.append(f"- {li_txt}")

    readable = "\n".join(text_blocks).strip()
    return {
        "title": parser.title,
        "meta_description": parser.meta_description,
        "headings": parser.headings[:20],
        "paragraphs": parser.paragraphs[:30],
        "list_item_count": len(parser.list_items),
        "blockquote_count": len(parser.blockquotes),
        "code_block_count": parser.code_blocks,
        "table_count": parser.tables,
        "css_colors": hex_colors,
        "css_fonts": fonts,
        "readable_text": readable[:6000],
    }


def fetch_post_content(url: str) -> Dict[str, Any]:
    """Fetch a public post URL safely and parse structural and visual cues."""
    safe_url = validate_public_url(url)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.get(safe_url, headers=headers)
    except httpx.RequestError as e:
        raise BlockedSourceError(f"Could not fetch URL ({e}). Try pasting the post text directly instead.")

    if resp.status_code in (401, 403, 429):
        raise BlockedSourceError(
            f"This link blocked automated access (HTTP {resp.status_code}). "
            "Paste the post text or HTML in the fallback box below to extract its template."
        )
    if resp.status_code >= 400:
        raise BlockedSourceError(f"Failed to load URL (HTTP {resp.status_code}).")

    parsed = parse_html_post(resp.text)
    if len(parsed.get("readable_text", "")) < 120:
        raise BlockedSourceError(
            "Not enough readable post text could be extracted from this link (it may require login or JavaScript). "
            "Paste the post text in the fallback box below to extract its template."
        )
    parsed["source_url"] = safe_url
    return parsed


def _sanitize_hex(color: Any, default: str) -> str:
    val = str(color or "").strip()
    if re.match(r"^#[0-9a-fA-F]{6}$", val):
        return val.upper()
    return default


def _fallback_template_blueprint(parsed: Dict[str, Any], target_format: str) -> Dict[str, Any]:
    """Heuristic template blueprint fallback if LLM extraction fails."""
    fmt = target_format.lower().strip()
    base_id = DEFAULT_BASE_TEMPLATE.get(fmt, "classic")
    headings = parsed.get("headings") or []
    h_texts = [h[1] for h in headings]

    if fmt == "blog":
        if any(re.match(r"^(?:step|part|\d+[\.:])", ht, re.IGNORECASE) for ht in h_texts):
            base_id = "how_to"
        elif parsed.get("list_item_count", 0) >= 6:
            base_id = "listicle"

    colors = parsed.get("css_colors") or []
    fonts = parsed.get("css_fonts") or []
    theme = dict(DEFAULT_THEME_CONFIG)
    if colors:
        theme["accent_color"] = _sanitize_hex(colors[0], theme["accent_color"])
    if fonts:
        theme["heading_font"] = fonts[0][:40]

    heading_pattern = " -> ".join(h_texts[:4]) if h_texts else "Hook -> Problem -> Solution -> Takeaway"
    return {
        "suggested_name": f"Inspired {fmt.title()} Template",
        "base_template_id": base_id,
        "body": (
            f"Follow the structure and editorial cadence observed in the reference post ({heading_pattern}). "
            f"Include clear transitions, concrete examples, and a decisive closing takeaway."
        ),
        "structure_spec": {
            "tone": "Clear, engaging, and authoritative",
            "hook_style": "Direct problem or insight hook",
            "section_count": max(3, min(6, len(headings) or 4)),
            "uses_tldr": True,
            "uses_code": parsed.get("code_block_count", 0) > 0,
            "uses_tables": parsed.get("table_count", 0) > 0,
            "uses_callouts": parsed.get("blockquote_count", 0) > 0,
            "cta_style": "Actionable closing takeaway",
        },
        "theme_config": theme,
    }


def extract_template_from_post(
    target_format: str,
    url: Optional[str] = None,
    raw_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Analyze a reference post URL or raw text and distill a reusable template preview."""
    fmt = (target_format or "blog").lower().strip()
    if fmt not in ALLOWED_BASE_TEMPLATES:
        raise ValueError(f"Unsupported template format '{target_format}'. Allowed: {list(ALLOWED_BASE_TEMPLATES.keys())}")

    clean_url = (url or "").strip()
    clean_raw = (raw_text or "").strip()

    if clean_raw:
        parsed = parse_html_post(clean_raw)
        if clean_url:
            validate_public_url(clean_url)
        source_url = clean_url
    elif clean_url:
        parsed = fetch_post_content(clean_url)
        source_url = parsed.get("source_url", clean_url)
    else:
        raise ValueError("Provide either a post URL or pasted post text.")

    allowed_bases = ALLOWED_BASE_TEMPLATES[fmt]
    structural_stats = {
        "heading_count": len(parsed.get("headings", [])),
        "sample_headings": [f"{tag}: {txt}" for tag, txt in parsed.get("headings", [])[:10]],
        "paragraph_count": len(parsed.get("paragraphs", [])),
        "list_item_count": parsed.get("list_item_count", 0),
        "blockquote_count": parsed.get("blockquote_count", 0),
        "code_block_count": parsed.get("code_block_count", 0),
        "table_count": parsed.get("table_count", 0),
        "detected_css_colors": parsed.get("css_colors", []),
        "detected_fonts": parsed.get("css_fonts", []),
    }

    system_prompt = (
        f"You are a Content Architecture Analyst. Analyze a reference post and extract a REUSABLE {fmt.upper()} TEMPLATE "
        "capturing its writing voice, structural blueprint, formatting patterns, and visual palette.\n"
        "CRITICAL RULE: NEVER copy the reference post's specific topic, facts, examples, or brand names into the template. "
        "Abstract ONLY the reusable style, structure, pacing, and visual feel so the template can be applied to ANY future topic.\n\n"
        "Respond with pure valid JSON matching this schema:\n"
        "{\n"
        '  "suggested_name": "Short descriptive template name (3-6 words)",\n'
        f'  "base_template_id": "One of {allowed_bases}",\n'
        '  "body": "Detailed, reusable prompt instructions (3-5 sentences) describing tone, hook style, section/slide/scene cadence, formatting rules, and CTA style.",\n'
        '  "structure_spec": {\n'
        '    "tone": "e.g. Conversational technical storytelling",\n'
        '    "hook_style": "e.g. Contrarian thesis + real-world tension",\n'
        '    "section_count": 4,\n'
        '    "uses_tldr": true,\n'
        '    "uses_code": false,\n'
        '    "uses_tables": true,\n'
        '    "uses_callouts": true,\n'
        '    "cta_style": "Actionable reflection question"\n'
        "  },\n"
        '  "theme_config": {\n'
        '    "bg_color": "#FAF8F5",\n'
        '    "card_color": "#FFFFFF",\n'
        '    "accent_color": "#0284C7",\n'
        '    "text_color": "#1E293B",\n'
        '    "heading_font": "Plus Jakarta Sans",\n'
        '    "body_font": "system-ui"\n'
        "  }\n"
        "}\n"
        "Do not wrap output in markdown fences."
    )

    user_prompt = (
        f"TARGET AUTUMN FORMAT: {fmt}\n"
        f"STRUCTURAL & VISUAL CLUES:\n{json.dumps(structural_stats, indent=2)}\n\n"
        f"REFERENCE POST EXCERPT:\n{parsed.get('readable_text', '')[:4500]}\n\n"
        f"Extract the reusable {fmt} template blueprint and visual theme JSON now."
    )

    try:
        raw_llm = generate(system_prompt, user_prompt, temperature=0.35, max_tokens=1400)
        text = raw_llm.strip()
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if m:
            text = m.group(1).strip()
        extracted = json.loads(text)
        if not isinstance(extracted, dict):
            raise ValueError("Non-dict JSON")
    except Exception:
        extracted = _fallback_template_blueprint(parsed, fmt)

    base_id = str(extracted.get("base_template_id") or "").strip().lower()
    if base_id not in allowed_bases:
        base_id = DEFAULT_BASE_TEMPLATE[fmt]

    raw_theme = extracted.get("theme_config") if isinstance(extracted.get("theme_config"), dict) else {}
    theme_config = {
        "bg_color": _sanitize_hex(raw_theme.get("bg_color"), DEFAULT_THEME_CONFIG["bg_color"]),
        "card_color": _sanitize_hex(raw_theme.get("card_color"), DEFAULT_THEME_CONFIG["card_color"]),
        "accent_color": _sanitize_hex(raw_theme.get("accent_color"), DEFAULT_THEME_CONFIG["accent_color"]),
        "text_color": _sanitize_hex(raw_theme.get("text_color"), DEFAULT_THEME_CONFIG["text_color"]),
        "heading_font": str(raw_theme.get("heading_font") or DEFAULT_THEME_CONFIG["heading_font"]).strip()[:60],
        "body_font": str(raw_theme.get("body_font") or DEFAULT_THEME_CONFIG["body_font"]).strip()[:60],
    }

    raw_spec = extracted.get("structure_spec") if isinstance(extracted.get("structure_spec"), dict) else {}
    structure_spec = {
        "tone": str(raw_spec.get("tone") or "Clear and engaging"),
        "hook_style": str(raw_spec.get("hook_style") or "Insight-driven hook"),
        "section_count": int(raw_spec.get("section_count") or 4) if str(raw_spec.get("section_count", "")).isdigit() else 4,
        "uses_tldr": bool(raw_spec.get("uses_tldr", True)),
        "uses_code": bool(raw_spec.get("uses_code", parsed.get("code_block_count", 0) > 0)),
        "uses_tables": bool(raw_spec.get("uses_tables", parsed.get("table_count", 0) > 0)),
        "uses_callouts": bool(raw_spec.get("uses_callouts", parsed.get("blockquote_count", 0) > 0)),
        "cta_style": str(raw_spec.get("cta_style") or "Clear takeaway CTA"),
    }

    suggested_name = str(extracted.get("suggested_name") or f"Custom {fmt.title()} Style").strip()[:60]
    body = str(extracted.get("body") or "").strip()
    if not body:
        body = _fallback_template_blueprint(parsed, fmt)["body"]

    return {
        "format": fmt,
        "suggested_name": suggested_name,
        "base_template_id": base_id,
        "source_url": source_url,
        "body": body,
        "structure_spec": structure_spec,
        "theme_config": theme_config,
        "source_title": parsed.get("title", ""),
    }
