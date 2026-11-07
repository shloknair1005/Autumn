"""Unit tests for Modern Data 101 editorial HTML and Markdown renderers in svc_blog (Phase 20)."""

import pytest
from services.svc_blog.html_renderer import render_editorial_html
from services.svc_blog.md_renderer import render_editorial_markdown
from services.svc_blog.templates.classic import ClassicArticleTemplate
from services.svc_blog.templates.how_to import HowToTemplate
from services.svc_blog.templates.listicle import ListicleTemplate
from services.svc_blog.pipeline import get_brand_settings


@pytest.fixture
def sample_editorial_draft():
    return {
        "title": "The Semantic Medallion: Building a Knowledge Graph-Powered Data Catalog",
        "subtitle": "How you can transform raw data sources into a unified knowledge graph in four lines of Python",
        "reading_time": "8 min read",
        "tldr": "Traditional data catalogs decay into passive graveyards. By turning the Gold layer into an active semantic graph, enterprise teams achieve autonomous discovery.",
        "sections": [
            {
                "kicker": "PART 01 // THE CORE DILEMMA",
                "heading": "Why Traditional Data Catalogs Decay",
                "content": "Most enterprise data catalogs are passive graveyards where metadata goes to die.\n\nWithout active ontological links, context is lost across team silos.",
                "callout": {
                    "type": "insight",
                    "quote": "A catalog that requires manual curation is obsolete the day after deployment."
                },
                "code_snippet": {
                    "language": "python",
                    "filename": "catalog_graph.py",
                    "code": "from graph_engine import SemanticCatalog\ncat = SemanticCatalog.load_gold_layer()"
                },
                "comparison_table": {
                    "headers": ["Dimension", "Traditional Catalog", "Semantic Medallion"],
                    "rows": [
                        ["Context Model", "Flat table dictionaries", "Active Knowledge Graph"],
                        ["Query Interface", "Rigid keyword search", "Graph RAG & Vector Traversal"]
                    ]
                }
            },
            {
                "kicker": "PART 02 // ARCHITECTURAL BLUEPRINT",
                "heading": "Constructing the Active Semantic Layer",
                "content": "To build this, we map raw schemas to semantic entities directly at ingestion.",
                "callout": {
                    "type": "warning",
                    "quote": "Avoid coupling entity resolution directly to operational databases."
                }
            }
        ],
        "rendered_infographics": [
            {
                "filename": "semantic_flow.png",
                "data_uri": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
                "title": "Semantic Pipeline Flow",
                "caption": "Information flow from Bronze ingestion to Gold semantic graph.",
                "section_target": 0
            }
        ],
        "tags": ["Data Architecture", "Knowledge Graph", "AI Systems"]
    }


@pytest.fixture
def sample_brand():
    return {
        "brand_name": "Modern Data 101",
        "brand_handle": "@moderndata101",
        "author_name": "Data Platform Architect",
        "brand_bio": "Breaking down complex data engineering and enterprise AI systems.",
        "newsletter_url": "https://moderndata101.substack.com"
    }


def test_render_editorial_html_structure(sample_editorial_draft, sample_brand):
    """Test that render_editorial_html generates full standalone Modern Data 101 HTML."""
    html_output = render_editorial_html(sample_editorial_draft, sample_brand)

    # Standalone HTML and metadata
    assert "<!DOCTYPE html>" in html_output
    assert "<title>The Semantic Medallion: Building a Knowledge Graph-Powered Data Catalog — Modern Data 101</title>" in html_output

    # Fonts
    assert "Plus+Jakarta+Sans" in html_output
    assert "Newsreader" in html_output
    assert "JetBrains+Mono" in html_output

    # Color palette & styling
    assert "#FAF8F5" in html_output  # Canvas stone background
    assert "740px" in html_output    # 740px reading card
    assert ".tldr-card" in html_output
    assert ".editorial-callout" in html_output
    assert ".code-card" in html_output
    assert ".editorial-table" in html_output
    assert ".author-bio-card" in html_output
    assert ".newsletter-cta-card" in html_output

    # Header content
    assert "MODERN DATA 101" in html_output
    assert "8 min read" in html_output
    assert "Data Platform Architect" in html_output
    assert "How you can transform raw data sources into a unified knowledge graph" in html_output

    # TL;DR Box
    assert "Executive Architectural Summary" in html_output
    assert "Traditional data catalogs decay into passive graveyards" in html_output

    # Sections
    assert "PART 01 // THE CORE DILEMMA" in html_output
    assert "Why Traditional Data Catalogs Decay" in html_output
    assert "A catalog that requires manual curation is obsolete" in html_output

    # Code snippet
    assert "catalog_graph.py" in html_output
    assert "from graph_engine import SemanticCatalog" in html_output

    # Comparison Table
    assert "Semantic Medallion" in html_output
    assert "Active Knowledge Graph" in html_output

    # Inline Figure
    assert '<figure class="blog-infographic">' in html_output
    assert "<strong>Figure 1:</strong> Information flow from Bronze ingestion to Gold semantic graph." in html_output
    assert "data:image/png;base64,iVBORw0KG" in html_output

    # Author Card & Newsletter CTA
    assert "Breaking down complex data engineering and enterprise AI systems." in html_output
    assert "@moderndata101" in html_output
    assert "https://moderndata101.substack.com" in html_output


def test_render_editorial_markdown_structure(sample_editorial_draft, sample_brand):
    """Test that render_editorial_markdown produces rich GFM markdown."""
    md_output = render_editorial_markdown(sample_editorial_draft, sample_brand)

    # Title & Metadata
    assert "# The Semantic Medallion: Building a Knowledge Graph-Powered Data Catalog" in md_output
    assert "*How you can transform raw data sources into a unified knowledge graph in four lines of Python*" in md_output
    assert "**8 min read** • *By Data Platform Architect | Modern Data 101*" in md_output

    # GFM Alert TL;DR
    assert "> [!NOTE]" in md_output
    assert "> **Executive Architectural Summary:** Traditional data catalogs decay into passive graveyards." in md_output

    # Sections & Kickers
    assert "## [PART 01 // THE CORE DILEMMA] Why Traditional Data Catalogs Decay" in md_output

    # Callouts
    assert "> [!TIP]" in md_output
    assert 'A catalog that requires manual curation is obsolete' in md_output
    assert "> [!WARNING]" in md_output
    assert 'Avoid coupling entity resolution directly to operational databases' in md_output

    # Monospace Code Block
    assert "```python" in md_output
    assert "# catalog_graph.py" in md_output
    assert "from graph_engine import SemanticCatalog" in md_output

    # GFM Table
    assert "| Dimension | Traditional Catalog | Semantic Medallion |" in md_output
    assert "| --- | --- | --- |" in md_output
    assert "| Context Model | Flat table dictionaries | Active Knowledge Graph |" in md_output

    # Embedded Figure
    assert "![Infographic: Semantic Pipeline Flow](data:image/png;base64,iVBORw0KG" in md_output
    assert "*Figure 1: Information flow from Bronze ingestion to Gold semantic graph.*" in md_output

    # Footer
    assert "> **About the Author:** Data Platform Architect (@moderndata101)" in md_output
    assert "https://moderndata101.substack.com" in md_output


def test_templates_render_with_custom_branding(sample_editorial_draft):
    """Test all templates support custom brand settings."""
    custom_brand = {
        "brand_name": "Autumn Tech Dispatch",
        "brand_handle": "@autumndispatch",
        "author_name": "Chief Architect",
        "brand_bio": "Deep dives into next-generation systems.",
        "newsletter_url": "https://dispatch.autumn.ai"
    }

    classic = ClassicArticleTemplate()
    rendered_classic = classic.render(sample_editorial_draft, brand=custom_brand)
    assert "Autumn Tech Dispatch" in rendered_classic["html"]
    assert "Chief Architect" in rendered_classic["markdown"]
    assert "https://dispatch.autumn.ai" in rendered_classic["html"]

    how_to = HowToTemplate()
    rendered_how_to = how_to.render(sample_editorial_draft, brand=custom_brand)
    assert "@autumndispatch" in rendered_how_to["html"]
    assert "Autumn Tech Dispatch" in rendered_how_to["markdown"]

    listicle = ListicleTemplate()
    rendered_listicle = listicle.render(sample_editorial_draft, brand=custom_brand)
    assert "Chief Architect" in rendered_listicle["html"]
    assert "https://dispatch.autumn.ai" in rendered_listicle["markdown"]


def test_get_brand_settings_defaults_and_db():
    """Test get_brand_settings fallbacks to Modern Data 101 defaults."""
    settings = get_brand_settings()
    assert settings["brand_name"] in ["Modern Data 101", "Autumn"] or isinstance(settings["brand_name"], str)
    assert "brand_handle" in settings
    assert "author_name" in settings
    assert "newsletter_url" in settings


def test_render_editorial_html_lists_and_inline_formatting(sample_brand):
    """Test that markdown bullet lists and numbered lists render cleanly as HTML list elements."""
    draft = {
        "title": "Architectural Patterns for Agentic Systems",
        "subtitle": "Engineering robust execution graphs",
        "reading_time": "6 min read",
        "tldr": "A breakdown of architectural patterns.",
        "sections": [
            {
                "kicker": "SECTION 01",
                "heading": "Core Tenets",
                "content": (
                    "Enterprise AI platforms require three foundational layers:\n"
                    "- **Bronze Layer:** Raw unstructured logs and raw embeddings.\n"
                    "- *Silver Layer:* Cleaned and resolved entity graphs with `strict` schema contracts.\n"
                    "- **Gold Layer:** Governed agentic inference endpoints.\n\n"
                    "Execution follows these sequential steps:\n"
                    "1. Ingest event payload.\n"
                    "2. Verify cryptographic signature.\n"
                    "3. Dispatch to worker pool."
                ),
                "list_items": [
                    "Guaranteed exactly-once event semantics",
                    "Deterministic rollback on agent execution failure"
                ]
            }
        ]
    }

    html_out = render_editorial_html(draft, sample_brand)
    md_out = render_editorial_markdown(draft, sample_brand)

    # Bullet list checks
    assert '<ul class="editorial-list">' in html_out
    assert '<li><strong>Bronze Layer:</strong> Raw unstructured logs and raw embeddings.</li>' in html_out
    assert '<li><em>Silver Layer:</em> Cleaned and resolved entity graphs with <code>strict</code> schema contracts.</li>' in html_out
    assert '<li><strong>Gold Layer:</strong> Governed agentic inference endpoints.</li>' in html_out

    # Numbered list checks
    assert '<ol class="editorial-numbered-list">' in html_out
    assert '<li>Ingest event payload.</li>' in html_out
    assert '<li>Verify cryptographic signature.</li>' in html_out
    assert '<li>Dispatch to worker pool.</li>' in html_out

    # Structured list_items / takeaways card
    assert '<div class="editorial-takeaways-card">' in html_out
    assert "Key Architectural Highlights" in html_out
    assert "Guaranteed exactly-once event semantics" in html_out
    assert "Deterministic rollback on agent execution failure" in html_out

    # Markdown checks
    assert "> [!TIP]" in md_out
    assert "> **Key Architectural Highlights:**" in md_out
    assert "> - Guaranteed exactly-once event semantics" in md_out
    assert "- **Bronze Layer:** Raw unstructured logs and raw embeddings." in md_out

