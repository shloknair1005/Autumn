"""Classic carousel template strategy."""

from typing import Any, Dict, List, Tuple
from shared import registry


def validate_and_normalize_deck(deck: Dict[str, Any]) -> List[str]:
    """Validate slide deck structure and enforce slide & bullet limits.
    Returns list of validation error strings (empty if valid).
    Mutates/normalizes bullets exceeding 100 characters or extra bullets.
    """
    slides = deck.get("slides", [])
    errors = []

    if len(slides) < 5 or len(slides) > 10:
        errors.append(f"Slide count must be between 5 and 10, got {len(slides)}")

    if not slides:
        return errors

    # Slide 1 must have no bullets (hook)
    slides[0]["bullets"] = []

    # Final slide is call to action
    if len(slides) >= 5 and "cta" not in slides[-1].get("title", "").lower() and "action" not in slides[-1].get("title", "").lower():
        # Tag or ensure it has a CTA
        if not slides[-1].get("notes"):
            slides[-1]["notes"] = "Call to Action"

    for idx, slide in enumerate(slides):
        slide["n"] = idx + 1
        bullets = slide.get("bullets", [])
        if len(bullets) > 4:
            slide["bullets"] = bullets[:4]

        # Truncate any bullet exceeding 100 characters
        normalized_bullets = []
        for b in slide.get("bullets", []):
            b_str = str(b).strip()
            if len(b_str) > 100:
                b_str = b_str[:97] + "..."
            normalized_bullets.append(b_str)
        slide["bullets"] = normalized_bullets

    return errors


@registry.register("carousel_template", "classic")
class ClassicCarouselTemplate:
    """Classic educational carousel deck template."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        system = (
            "You are an expert social media carousel designer. You extract core lessons into a "
            "5 to 10 slide visual deck. Slide 1 must be a high-converting hook with NO bullets. "
            "The final slide must be a Call to Action (CTA). Every slide has title, bullets (max 4, max 100 chars), and notes.\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Deck Title",\n'
            '  "template": "classic",\n'
            '  "slides": [\n'
            '    {"n": 1, "title": "Hook Title", "bullets": [], "notes": "Hook"},\n'
            '    {"n": 2, "title": "Key Concept", "bullets": ["Point 1", "Point 2"], "notes": ""},\n'
            '    {"n": 5, "title": "Take Action", "bullets": ["Follow for more"], "notes": "CTA"}\n'
            "  ]\n"
            "}\n"
            "Do not include markdown code block formatting around the JSON."
        )
        instructions = template_body or "Create a 5-8 slide educational carousel."
        user = (
            f"{instructions}\n\n"
            f"SOURCE MATERIAL / TOPIC:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and design a compelling carousel deck about this subject. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested slides on this topic."
        )
        return system, user

    def validate(self, deck: Dict[str, Any]) -> List[str]:
        return validate_and_normalize_deck(deck)
