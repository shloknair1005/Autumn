"""Unit tests for GitHub code card rendering in HTML and Markdown."""

from services.svc_blog.html_renderer import render_editorial_html
from services.svc_blog.md_renderer import render_editorial_markdown


def test_render_editorial_html_with_github_code():
    draft = {
        "title": "Architecting Event-Driven Workflows",
        "subtitle": "A deep dive into distributed event loops.",
        "reading_time": "6 min read",
        "sections": [
            {
                "heading": "1. Pipeline Worker Implementation",
                "content": "This component coordinates state transitions.",
                "code_snippet": {
                    "language": "python",
                    "filename": "services/worker.py",
                    "line_start": 45,
                    "line_end": 78,
                    "code": "def process_event():\n    return True",
                    "github_url": "https://github.com/my-org/core-platform/blob/main/services/worker.py#L45-L78",
                    "is_synthetic": False,
                },
            }
        ],
    }

    brand = {"brand_name": "Autumn Tech", "brand_handle": "@autumn"}
    html_out = render_editorial_html(draft, brand)

    # Verifications
    assert "https://github.com/my-org/core-platform/blob/main/services/worker.py#L45-L78" in html_out
    assert "View on GitHub ↗" in html_out
    assert "L45-L78" in html_out
    assert "services/worker.py" in html_out
    assert "Authentic Repository Code" in html_out
    assert "btn-copy-code" in html_out


def test_render_editorial_html_with_synthetic_fallback():
    draft = {
        "title": "Decoupled Systems",
        "sections": [
            {
                "heading": "1. Synthetic Pattern",
                "content": "Illustrative concept.",
                "code_snippet": {
                    "language": "python",
                    "filename": "concept.py",
                    "code": "# synthetic mock\npass",
                    "is_synthetic": True,
                },
            }
        ],
    }

    brand = {"brand_name": "Autumn Tech", "brand_handle": "@autumn"}
    html_out = render_editorial_html(draft, brand)
    assert "Synthetic Example" in html_out
    assert 'class="btn-github-link"' not in html_out
    assert "concept.py" in html_out


def test_render_editorial_markdown_with_github_code():
    draft = {
        "title": "Event Architecture",
        "sections": [
            {
                "heading": "1. Worker Node",
                "content": "Dispatches queue messages.",
                "code_snippet": {
                    "language": "python",
                    "filename": "src/node.py",
                    "line_start": 10,
                    "line_end": 30,
                    "code": "class Node: pass",
                    "github_url": "https://github.com/org/repo/blob/main/src/node.py#L10-L30",
                    "is_synthetic": False,
                },
            }
        ],
    }

    brand = {"brand_name": "Autumn Tech", "brand_handle": "@autumn"}
    md_out = render_editorial_markdown(draft, brand)
    assert "# Source: src/node.py (Lines 10-30)" in md_out
    assert "> 🔗 **GitHub Repository:** [src/node.py (Lines 10-30)](https://github.com/org/repo/blob/main/src/node.py#L10-L30)" in md_out
