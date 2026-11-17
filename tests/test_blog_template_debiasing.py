"""Unit tests for Phase 33: De-Biased Multi-Category Prompts across Built-in and Custom Blog Templates."""

from shared import registry
from shared.db import apply_migrations, connect
from shared.queries_content import create_custom_template, get_template
import services.svc_blog.templates.classic  # noqa: F401
import services.svc_blog.templates.how_to  # noqa: F401
import services.svc_blog.templates.listicle  # noqa: F401
import pytest


EXPECTED_12_ARCHETYPES = [
    "flowchart",
    "narrative_story",
    "layered_architecture",
    "hub_and_spoke",
    "primitives_grid",
    "flywheel_loop",
    "anti_pattern_vs_solution",
    "decision_matrix",
    "quadrant_matrix",
    "metrics_callout",
    "evolution_roadmap",
    "pipeline",
]


@pytest.fixture(autouse=True)
def setup_db():
    apply_migrations()
    conn = connect()
    conn.execute("DELETE FROM templates WHERE id LIKE 'test_custom_%';")
    conn.commit()
    conn.close()
    yield


@pytest.mark.parametrize("template_id", ["classic", "how_to", "listicle"])
def test_template_prompts_contain_all_12_archetypes(template_id):
    """Verify that every built-in blog template prompt exposes all 12 visual archetypes."""
    strategy = registry.create("blog_template", template_id)
    system_prompt, _ = strategy.build_prompt("Context", {})

    for arch in EXPECTED_12_ARCHETYPES:
        assert arch in system_prompt, f"Archetype '{arch}' missing from system prompt of template '{template_id}'"


@pytest.mark.parametrize("template_id", ["classic", "how_to", "listicle"])
def test_template_prompts_contain_topic_guidelines(template_id):
    """Verify that templates include semantic topic-to-archetype matching guidelines."""
    strategy = registry.create("blog_template", template_id)
    system_prompt, _ = strategy.build_prompt("Context", {})

    assert "TOPIC-TO-ARCHETYPE GUIDELINES" in system_prompt, f"Template '{template_id}' missing topic guidelines"


def test_custom_template_inherits_debiased_prompts():
    """Verify that custom templates built on any base template automatically inherit the 12-archetype guidelines."""
    tmpl = create_custom_template(
        format_type="blog",
        name="Modern Data 101 Inspired Template",
        body="Focus on decoupled data contracts and autonomous agent loops.",
        base_template_id="classic",
        template_id="test_custom_modern_data",
        structure_spec={"tone": "Technical systems architect", "hook_style": "Contrarian paradigm shift"},
    )

    strategy = registry.create("blog_template", tmpl["base_template_id"])
    system_prompt, user_prompt = strategy.build_prompt("Transcript context", {}, template_body=tmpl["body"])

    for arch in EXPECTED_12_ARCHETYPES:
        assert arch in system_prompt, f"Archetype '{arch}' missing in custom template system prompt"

    assert "TOPIC-TO-ARCHETYPE GUIDELINES" in system_prompt
    assert "Focus on decoupled data contracts and autonomous agent loops." in user_prompt
