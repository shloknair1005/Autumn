"""Tests for Phase 38: Ambient CSS Motion Engine and Safe Freeze-State PNG Export."""

import pytest
from services.svc_carousel.html_generator import (
    generate_carousel_html,
    generate_single_slide_html,
)
from services.svc_carousel.templates.one_pager import (
    SUPPORTED_ONE_PAGER_ARCHETYPES,
    validate_and_normalize_one_pager_deck,
)


def test_motion_engine_css_keyframes_in_carousel_html():
    """Verify that ambient motion keyframes and freeze rules exist in generated deck HTML."""
    deck = {
        "title": "Ambient Motion Test Deck",
        "template": "one_pager",
        "slides": [{"archetype": "system_topology", "title": "System Topology"}],
    }
    validate_and_normalize_one_pager_deck(deck)
    html = generate_carousel_html(deck_data=deck, channel="instagram")

    # Keyframes
    assert "@keyframes dashTravel" in html
    assert "@keyframes pulseDot" in html
    assert "@keyframes subtleGlow" in html
    assert "@keyframes fadeInUp" in html

    # Motion classes
    assert ".motion-flow-path" in html
    assert ".motion-pulse-dot" in html
    assert ".motion-badge-glow" in html
    assert ".motion-stagger" in html

    # Safe freeze-state rule
    assert ".export-freeze" in html
    assert "@media print" in html

    # Download function freeze safety
    assert "element.classList.add('export-freeze')" in html
    assert "element.classList.remove('export-freeze')" in html


def test_motion_elements_in_one_pager_archetypes():
    """Verify motion elements (traveling flow path, pulse dots, staggered delays) in rendered HTML."""
    for arch in SUPPORTED_ONE_PAGER_ARCHETYPES:
        deck = {
            "title": f"Archetype {arch}",
            "template": "one_pager",
            "slides": [{"archetype": arch, "title": f"Test {arch}"}],
        }
        validate_and_normalize_one_pager_deck(deck)
        html = generate_carousel_html(deck_data=deck, channel="instagram")

        # Each archetype uses motion engine elements
        if arch == "system_topology":
            assert "motion-flow-path" in html
            assert "motion-pulse-dot" in html
            assert "motion-stagger" in html
        elif arch == "dual_paradigm":
            assert "motion-flow-path" in html
            assert "motion-stagger" in html
        elif arch == "stack_architecture":
            assert "motion-pulse-dot" in html
            assert "motion-stagger" in html
        elif arch == "anti_pattern_playbook":
            assert "motion-pulse-dot" in html
            assert "motion-stagger" in html


def test_single_slide_html_motion_and_freeze_safety():
    """Verify single slide HTML includes motion engine and default export-freeze class."""
    slide = {
        "archetype": "system_topology",
        "title": "Single Slide Motion Test",
        "topology_steps": [
            {"step": "01", "name": "Ingest Gateway", "tier": "EDGE", "desc": "SSL Termination"},
            {"step": "02", "name": "Event Stream", "tier": "QUEUE", "desc": "Kafka Partition"},
        ],
    }
    slide_html = generate_single_slide_html(
        slide=slide,
        slide_index=1,
        total_slides=1,
        channel="instagram",
    )

    # Motion CSS must be present
    assert "@keyframes dashTravel" in slide_html
    assert ".motion-flow-path" in slide_html
    # Export-freeze must be present and applied to the slide container
    assert ".export-freeze" in slide_html
    assert 'class="editorial-slide export-freeze"' in slide_html
