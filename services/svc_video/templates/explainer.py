"""Explainer video template strategy."""

from typing import Any, Dict, List, Tuple
from shared import registry


def validate_video_scenes(scenes: List[Dict[str, Any]]) -> List[str]:
    """Validate that scenes count is 5 to 10 and each narration is at most 120 chars."""
    errors = []
    if len(scenes) < 5 or len(scenes) > 10:
        errors.append(f"Scene count must be between 5 and 10, got {len(scenes)}")

    for idx, s in enumerate(scenes, start=1):
        narration = s.get("narration", "")
        if len(narration) > 120:
            errors.append(f"Scene {idx} narration exceeds 120 characters ({len(narration)} chars): '{narration}'")

    return errors


@registry.register("video_template", "explainer")
class ExplainerVideoTemplate:
    """Explainer video template."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        system = (
            "You are a video scriptwriter. Break the content into 5 to 10 sequential video scenes. "
            "CRITICAL REQUIREMENT: Each scene MUST have a narration of AT MOST 120 characters.\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Video Title",\n'
            '  "scenes": [\n'
            '    {"n": 1, "title": "Hook Scene", "narration": "Short punchy line under 120 chars."},\n'
            '    {"n": 2, "title": "Main Concept", "narration": "Explaining the key problem simply."}\n'
            "  ]\n"
            "}\n"
            "Do not include markdown code block formatting."
        )
        instructions = template_body or "Create a 5-8 scene explainer video script."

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
                f"MANDATORY REQUIREMENT: The video script MUST be strictly and directly focused on explaining '{topic_target}'. "
                f"Every scene title and narration must directly discuss '{topic_target}'.\n\n"
            )

        user = (
            f"{instructions}\n\n"
            f"{topic_instruction}"
            f"SOURCE MATERIAL / RESEARCH CONTEXT:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and write video scenes strictly about this subject. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested video scenes on this topic."
        )
        return system, user

    def validate(self, scenes: List[Dict[str, Any]]) -> List[str]:
        return validate_video_scenes(scenes)
