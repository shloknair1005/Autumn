"""Story carousel template strategy in Modern Data 101 editorial aesthetic."""

from typing import Any, Dict, List, Tuple
from shared import registry
from services.svc_carousel.templates.classic import HOOK_ENGINE_INSTRUCTION, validate_and_normalize_deck


@registry.register("carousel_template", "story")
class StoryCarouselTemplate:
    """Narrative story carousel deck template in Modern Data 101 editorial aesthetic."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        channel = (opts.get("channel") or "instagram").lower()

        system = (
            "You are a narrative tech editor. You turn case studies and ideas into a 5-slide Modern Data 101 editorial story carousel.\n"
            f"TARGET CHANNEL: {channel.upper()}.\n\n"
            f"{HOOK_ENGINE_INSTRUCTION}"
            "Slide 1 is the hook with a 3-tier arc circuit.\n"
            "Slide 2 is the before-and-after conflict.\n"
            "Slide 3 is the turning-point engine.\n"
            "Slide 4 is the multiple shippable transformations.\n"
            "Slide 5 is the mathematical moral and call to action.\n\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Story Title",\n'
            '  "channel": "' + channel + '",\n'
            '  "template": "story",\n'
            '  "slides": [\n'
            '    {"n": 1, "archetype": "hook_circuit", "kicker": "CASE STUDY", "title": "Hook", "subtitle": "Story", "circuit_nodes": [{"badge": "01", "title": "Conflict", "sub": "Start"}], "bullets": [], "notes": ""},\n'
            '    {"n": 2, "archetype": "comparison", "kicker": "THE FRICTION", "title": "The Old Reality", "old_way": {"label": "THE FAILURE", "badge": "Stalled", "points": ["P1"]}, "new_way": {"label": "THE SHIFT", "badge": "Resolved", "points": ["P2"]}, "bullets": ["P1"], "notes": ""},\n'
            '    {"n": 3, "archetype": "pipeline_steps", "kicker": "THE BREAKTHROUGH", "title": "How It Was Built", "steps": [{"num": 1, "title": "Phase 1", "badge": "Build", "desc": "Desc"}], "bullets": ["P1"], "notes": ""},\n'
            '    {"n": 4, "archetype": "multiplier_streams", "kicker": "THE PAYOFF", "title": "The Multiplier", "streams": [{"color": "teal", "title": "Asset 1", "badge": "Shipped", "desc": "Desc"}], "bullets": ["P1"], "notes": ""},\n'
            '    {"n": 5, "archetype": "metric_grid_cta", "kicker": "THE BOTTOM LINE", "title": "The Real Numbers", "metrics": [{"val": "100%", "label": "Impact", "sub": "Proven"}], "cta_box": {"title": "Takeaway", "sub": "CTA"}, "bullets": ["Save"], "notes": "CTA"}\n'
            '  ]\n'
            "}\n"
            "Do not include markdown code block formatting."
        )
        instructions = template_body or f"Create a 5-slide Modern Data 101 editorial story carousel for {channel.upper()}."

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
                f"Every slide, narrative conflict, breakthrough engine, and ROI takeaway must directly analyze '{topic_target}'.\n\n"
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
