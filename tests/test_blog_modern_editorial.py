"""Unit tests for Modern Data 101 blog editorial prompts and schema extraction."""

from shared import registry
from services.svc_blog.pipeline import _extract_json, _normalize_editorial_draft


def test_classic_template_build_prompt_contains_modern_data_101_schema():
    strategy = registry.create("blog_template", "classic")
    system, user = strategy.build_prompt("Topic on AI Operating Systems", {})

    assert "Modern Data 101" in system
    assert '"subtitle"' in system
    assert '"reading_time"' in system
    assert '"tldr"' in system
    assert '"kicker"' in system
    assert '"callout"' in system
    assert '"code_snippet"' in system
    assert '"comparison_table"' in system
    assert "Topic on AI Operating Systems" in user


def test_how_to_template_build_prompt_contains_step_blueprint_schema():
    strategy = registry.create("blog_template", "how_to")
    system, user = strategy.build_prompt("Building a Knowledge Graph", {})

    assert "Modern Data 101" in system
    assert '"subtitle"' in system
    assert '"tldr"' in system
    assert '"kicker"' in system
    assert '"code_snippet"' in system
    assert '"comparison_table"' in system
    assert "Building a Knowledge Graph" in user


def test_listicle_template_build_prompt_contains_pillars_schema():
    strategy = registry.create("blog_template", "listicle")
    system, user = strategy.build_prompt("Core Pillars of Semantic Layers", {})

    assert "Modern Data 101" in system
    assert '"subtitle"' in system
    assert '"tldr"' in system
    assert '"kicker"' in system
    assert "Core Pillars of Semantic Layers" in user


def test_extract_json_complete_editorial_schema():
    sample_json = """
    ```json
    {
        "title": "The Semantic Medallion",
        "subtitle": "How to transform lakehouse gold into a knowledge graph",
        "reading_time": "8 min read",
        "tldr": "Replacing Lakehouse Gold with a knowledge graph unblocks autonomous agents.",
        "sections": [
            {
                "kicker": "PART 01 // FOUNDATIONS",
                "heading": "The Lakehouse Dilemma",
                "content": "Modern lakehouses store petabytes of data, but lack context.",
                "callout": {
                    "type": "insight",
                    "quote": "Context is the missing link between storage and reasoning."
                },
                "code_snippet": {
                    "language": "python",
                    "filename": "graph_init.py",
                    "code": "import rdflib\\ng = rdflib.Graph()"
                },
                "comparison_table": {
                    "headers": ["Feature", "Lakehouse", "Semantic Medallion"],
                    "rows": [
                        ["Context", "Relational schemas", "Knowledge graph"]
                    ]
                }
            }
        ],
        "tags": ["Data Engineering", "Graphs"]
    }
    ```
    """
    draft = _extract_json(sample_json)

    assert draft["title"] == "The Semantic Medallion"
    assert draft["subtitle"] == "How to transform lakehouse gold into a knowledge graph"
    assert draft["reading_time"] == "8 min read"
    assert "Replacing Lakehouse Gold" in draft["tldr"]
    assert len(draft["sections"]) == 1

    sec = draft["sections"][0]
    assert sec["kicker"] == "PART 01 // FOUNDATIONS"
    assert sec["heading"] == "The Lakehouse Dilemma"
    assert sec["callout"]["quote"] == "Context is the missing link between storage and reasoning."
    assert sec["code_snippet"]["filename"] == "graph_init.py"
    assert sec["comparison_table"]["headers"] == ["Feature", "Lakehouse", "Semantic Medallion"]


def test_extract_json_fallbacks_for_missing_fields():
    minimal_json = """
    {
        "title": "Autonomous Data Systems",
        "sections": [
            {
                "heading": "Context Engines",
                "content": "This is a detailed paragraph explaining autonomous systems across five hundred words of content."
            }
        ]
    }
    """
    draft = _extract_json(minimal_json)

    assert draft["title"] == "Autonomous Data Systems"
    assert "reading_time" in draft and "min read" in draft["reading_time"]
    assert "subtitle" in draft and len(draft["subtitle"]) > 0
    assert "tldr" in draft and len(draft["tldr"]) > 0
    assert draft["sections"][0]["kicker"].startswith("PART 01 //")


def test_template_render_incorporates_modern_editorial_elements():
    strategy = registry.create("blog_template", "classic")
    draft = {
        "title": "What is an AI Operating System?",
        "subtitle": "A data platform architect's guide to enterprise intelligence",
        "reading_time": "7 min read",
        "tldr": "An AI OS abstracts business logic and live data into a unified execution substrate.",
        "sections": [
            {
                "kicker": "PART 01 // CORE ARCHITECTURE",
                "heading": "The Five Architectural Pillars",
                "content": "Detailed breakdown of autonomous agents operating on live context.",
                "callout": {
                    "type": "insight",
                    "quote": "An AI tool answers questions; an AI OS runs business behavior."
                },
                "code_snippet": {
                    "language": "python",
                    "filename": "ai_os.py",
                    "code": "os = AIOS(context_layer=graph)"
                },
                "comparison_table": {
                    "headers": ["Type", "Tool", "AI OS"],
                    "rows": [["Autonomy", "Single prompt", "Governed state machine"]]
                }
            }
        ],
        "tags": ["AI", "Architecture"],
        "rendered_infographics": []
    }

    result = strategy.render(draft)
    md = result["markdown"]
    html_content = result["html"]

    # Markdown assertions
    assert "# What is an AI Operating System?" in md
    assert "*A data platform architect's guide to enterprise intelligence*" in md
    assert "**7 min read**" in md
    assert "Executive Architectural Summary:" in md
    assert "An AI OS abstracts business logic" in md
    assert "## [PART 01 // CORE ARCHITECTURE] The Five Architectural Pillars" in md
    assert "An AI tool answers questions; an AI OS runs business behavior." in md
    assert "```python" in md
    assert "| Type | Tool | AI OS |" in md

    # HTML assertions
    assert "What is an AI Operating System?" in html_content
    assert "7 min read" in html_content
    assert "Executive Architectural Summary" in html_content
    assert "PART 01 // CORE ARCHITECTURE" in html_content
    assert "editorial-callout" in html_content
    assert "editorial-table" in html_content


def test_extract_json_truncated_json_repair():
    """Test that truncated JSON from LLM is safely repaired without leaking syntax."""
    truncated = """{
  "title": "What is an AI Operating System?",
  "subtitle": "Why enterprise AI requires a unified execution substrate",
  "reading_time": "7 min read",
  "tldr": "An AI OS abstracts business logic and tools into a governed runtime.",
  "sections": [
    {
      "kicker": "PART 01 // FOUNDATIONS",
      "heading": "The Agentic Substrate",
      "content": "Autonomous agents require state management and memory fabrics.",
      "list_items": ["Unified memory fabric", "Transaction rollback"],
      "callout": {
        "type": "insight",
        "quote": "State without governance is chaos."
      }
    },
    {
      "kicker": "PART 02 // CODE EXECUTION",
      "heading": "Deterministic Sandboxing",
      "content": "To prevent rogue actions, runtime environments must isolate execution.",
      "code_snippet": {
        "language": "python",
        "filename": "sandbox.py",
        "code": "def run_in_sandbox(cmd):\\n    return isolate(cmd"
"""  # Cut off mid-code snippet without closing quotes or braces

    draft = _extract_json(truncated)
    assert draft["title"] == "What is an AI Operating System?"
    assert draft["subtitle"] == "Why enterprise AI requires a unified execution substrate"
    assert "governed runtime" in draft["tldr"]
    assert len(draft["sections"]) >= 1

    sec1 = draft["sections"][0]
    assert sec1["heading"] == "The Agentic Substrate"
    assert sec1["list_items"] == ["Unified memory fabric", "Transaction rollback"]
    # Ensure raw JSON syntax did not leak into content
    assert '{\n  "title":' not in sec1["content"]
    assert '":' not in sec1["content"]


def test_extract_json_from_user_mesh_truncated_sample():
    """Test with the exact truncated sample from user's conversational AI mesh run."""
    user_truncated = """{
  "title": "How to Build a Multi-Agent Conversational AI Mesh",
  "subtitle": "An engineering blueprint for sub-thought communication and enterprise-grade conversational infrastructure",
  "reading_time": "9 min read",
  "tldr": "This guide moves beyond single-node chatbots to architect a distributed 'Conversational AI Mesh.' By leveraging sub-thought acoustic transmission (Gibberlink) and governed enterprise frameworks (Haptik/Yellow.ai patterns), we create a system where LLM agents operate autonomously at machine speeds, communicating in non-human formats to reduce latency and token costs, while maintaining strict human-in-the-loop governance for external interactions.",
  "sections": [
    {
      "kicker": "STEP 01 // ARCHITECTURAL FOUNDATION",
      "heading": "Step 1: Decoupling the Turing Layer from the Execution Mesh",
      "content": "Traditional chatbot architectures treat the user interface and the reasoning engine as a monolith. To build a resilient system, you must decouple the 'Turing Layer' from the 'Execution Mesh'.",
      "callout": {
        "type": "warning",
        "quote": "Do not force internal agent communications to adhere to human-readable JSON or natural language standards if it introduces latency."
      }
    },
    {
      "kicker": "STEP 04 // MODEL SELECTION",
      "heading": "Step 4: Leveraging Legacy Model Insights for Modern Stacks",
      "content": "Historical models like Microsoft's DialoGPT provided crucial lessons in dialogue management. This dual-model approach ensures that we are not paying for 'human-like' capabilities when we only need"""

    draft = _extract_json(user_truncated)
    assert draft["title"] == "How to Build a Multi-Agent Conversational AI Mesh"
    assert "sub-thought communication" in draft["subtitle"]
    assert "Conversational AI Mesh" in draft["tldr"]
    assert len(draft["sections"]) >= 2
    assert draft["sections"][0]["heading"] == "Step 1: Decoupling the Turing Layer from the Execution Mesh"
    assert "Traditional chatbot architectures" in draft["sections"][0]["content"]
    assert "{" not in draft["sections"][0]["content"]


def test_extract_json_from_pure_markdown():
    """Test that pure markdown generation parses into title, subtitle, and sections."""
    md_text = """# Building Resilient Autonomous Systems
*A practical guide to distributed state engines*

> [!NOTE]
> Executive Architectural Summary: Modern architectures require decoupled execution state.

## STEP 01 // INGESTION
Step 1: Establishing the Unified Metadata Fabric
In this step, we index all schema definitions across catalogs.

## STEP 02 // EXECUTION
Step 2: Activating the Sandboxed Agent Loop
Here, we isolate every tool call into an ephemeral container.
"""
    draft = _extract_json(md_text)
    assert draft["title"] == "Building Resilient Autonomous Systems"
    assert "practical guide" in draft["subtitle"]
    assert len(draft["sections"]) == 2
    assert draft["sections"][0]["heading"] == "Step 1: Establishing the Unified Metadata Fabric"
    assert "STEP 01" in draft["sections"][0]["kicker"]
    assert "index all schema definitions" in draft["sections"][0]["content"]


