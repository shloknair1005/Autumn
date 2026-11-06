"""Listicle carousel template strategy."""

from typing import Any, Dict, List, Tuple
from shared import registry
from services.svc_carousel.templates.classic import validate_and_normalize_deck


@registry.register("carousel_template", "listicle")
class ListicleCarouselTemplate:
    """Numbered list carousel deck template."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        system = (
            "You are a growth marketer. You turn ideas into a numbered 5-10 slide carousel deck. "
            "Slide 1 is the hook with 0 bullets. Middle slides are numbered tips with up to 4 concise bullets (max 100 chars each). "
            "The last slide is a Call to Action.\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "N Tips to ...",\n'
            '  "template": "listicle",\n'
            '  "slides": [\n'
            '    {"n": 1, "title": "Hook", "bullets": [], "notes": ""},\n'
            '    {"n": 2, "title": "1. First Tip", "bullets": ["Action 1", "Action 2"], "notes": ""},\n'
            '    {"n": 5, "title": "Summary & Next Steps", "bullets": ["Save this post"], "notes": "CTA"}\n'
            "  ]\n"
            "}\n"
            "Do not include markdown code block formatting."
        )
        instructions = template_body or "Create a numbered list carousel."
        user = (
            f"{instructions}\n\n"
            f"SOURCE MATERIAL / TOPIC:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and design a compelling carousel deck about this subject. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested slides on this topic."
        )
        return system, user

    def validate(self, deck: Dict[str, Any]) -> List[str]:
        return validate_and_normalize_deck(deck)
