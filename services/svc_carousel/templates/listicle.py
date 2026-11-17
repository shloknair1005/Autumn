"""Listicle carousel template strategy in Modern Data 101 editorial aesthetic."""

from typing import Any, Dict, List, Tuple
from shared import registry
from services.svc_carousel.templates.classic import HOOK_ENGINE_INSTRUCTION, validate_and_normalize_deck


@registry.register("carousel_template", "listicle")
class ListicleCarouselTemplate:
    """Numbered list carousel deck template in Modern Data 101 editorial aesthetic."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        channel = (opts.get("channel") or "instagram").lower()

        system = (
            "You are a technical growth editor. You turn ideas into a 5-slide Modern Data 101 editorial listicle carousel.\n"
            f"TARGET CHANNEL: {channel.upper()}.\n\n"
            f"{HOOK_ENGINE_INSTRUCTION}"
            "Slide 1 is the hook with 0 bullets and a 3-tier node circuit.\n"
            "Slide 2 is a Before vs After bottleneck contrast.\n"
            "Slide 3 is a step-by-step process architecture.\n"
            "Slide 4 is a multi-asset multiplier breakdown.\n"
            "Slide 5 is an ROI metric grid and actionable CTA.\n\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "N Ways to ...",\n'
            '  "channel": "' + channel + '",\n'
            '  "template": "listicle",\n'
            '  "slides": [\n'
            '    {"n": 1, "archetype": "hook_circuit", "kicker": "TACTICAL PLAYBOOK", "title": "Hook", "subtitle": "Summary", "circuit_nodes": [{"badge": "1", "title": "Step 1", "sub": "Raw"}], "bullets": [], "notes": ""},\n'
            '    {"n": 2, "archetype": "comparison", "kicker": "THE CONTRAST", "title": "Old vs New", "old_way": {"label": "THE OLD WAY", "badge": "Slow", "points": ["P1"]}, "new_way": {"label": "THE NEW WAY", "badge": "Fast", "points": ["P2"]}, "bullets": ["P1"], "notes": ""},\n'
            '    {"n": 3, "archetype": "pipeline_steps", "kicker": "THE WORKFLOW", "title": "The Core Pipeline", "steps": [{"num": 1, "title": "Step 1", "badge": "Fast", "desc": "Desc"}], "bullets": ["Step 1"], "notes": ""},\n'
            '    {"n": 4, "archetype": "multiplier_streams", "kicker": "THE OUTPUTS", "title": "Deliverables", "streams": [{"color": "teal", "title": "Output 1", "badge": "File", "desc": "Desc"}], "bullets": ["Out 1"], "notes": ""},\n'
            '    {"n": 5, "archetype": "metric_grid_cta", "kicker": "THE RESULTS", "title": "Key Numbers", "metrics": [{"val": "10x", "label": "Speed", "sub": "Gain"}], "cta_box": {"title": "Summary", "sub": "CTA"}, "bullets": ["Save"], "notes": "CTA"}\n'
            '  ]\n'
            "}\n"
            "Do not include markdown code block formatting."
        )
        instructions = template_body or f"Create a 5-slide Modern Data 101 editorial listicle carousel for {channel.upper()}."

        import re
        topic_target = (opts.get("topic") or "").strip()
        if not topic_target:
            m_top = re.search(r"#\s*PRIMARY TARGET TOPIC:\s*([^\n]+)", transcript)
            if m_top:
                topic_target = m_top.group(1).strip()

        topic_instruction = ""
        if topic_target:
            topic_instruction = (
                f"TARGET TOPIC: {topic_target}\n"
                f"MANDATORY REQUIREMENT: The entire 5-slide carousel MUST be strictly and directly focused on '{topic_target}'. "
                f"Every slide, process step, and metric must directly analyze '{topic_target}'.\n\n"
            )

        user = (
            f"{instructions}\n\n"
            f"{topic_instruction}"
            f"SOURCE MATERIAL / RESEARCH CONTEXT:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and design a compelling editorial carousel deck about this subject for {channel.upper()}."
        )
        return system, user

    def validate(self, deck: Dict[str, Any]) -> List[str]:
        return validate_and_normalize_deck(deck)
