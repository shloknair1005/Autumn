"""Story arc carousel template strategy."""

from typing import Any, Dict, List, Tuple
from shared import registry
from services.svc_carousel.templates.classic import validate_and_normalize_deck


@registry.register("carousel_template", "story")
class StoryCarouselTemplate:
    """Story arc narrative carousel deck template."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        system = (
            "You are a narrative copywriter. You create a story-driven 5-10 slide carousel deck: "
            "Context/Problem -> Turning Point -> Framework -> Results -> Call to Action. "
            "Slide 1 is the hook with NO bullets. The last slide is a CTA.\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Story Title",\n'
            '  "template": "story",\n'
            '  "slides": [\n'
            '    {"n": 1, "title": "The Big Challenge", "bullets": [], "notes": "Hook"},\n'
            '    {"n": 2, "title": "The Reality", "bullets": ["Point A", "Point B"], "notes": ""},\n'
            '    {"n": 5, "title": "Your Next Step", "bullets": ["Drop a comment"], "notes": "CTA"}\n'
            "  ]\n"
            "}\n"
            "Do not include markdown code block formatting."
        )
        instructions = template_body or "Create a story arc carousel."
        user = (
            f"{instructions}\n\n"
            f"SOURCE MATERIAL / TOPIC:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and design a compelling carousel deck about this subject. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested slides on this topic."
        )
        return system, user

    def validate(self, deck: Dict[str, Any]) -> List[str]:
        return validate_and_normalize_deck(deck)
