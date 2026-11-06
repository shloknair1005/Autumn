"""Numbered tips video template strategy."""

from typing import Any, Dict, List, Tuple
from shared import registry
from services.svc_video.templates.explainer import validate_video_scenes


@registry.register("video_template", "tips")
class TipsVideoTemplate:
    """Numbered tips video template."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        system = (
            "You are a video scriptwriter. Break the content into 5 to 10 numbered tip video scenes. "
            "CRITICAL REQUIREMENT: Each scene MUST have a narration of AT MOST 120 characters.\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "N Tips Video",\n'
            '  "scenes": [\n'
            '    {"n": 1, "title": "Hook", "narration": "Quick hook under 120 chars."},\n'
            '    {"n": 2, "title": "Tip 1", "narration": "First actionable tip line."}\n'
            "  ]\n"
            "}\n"
            "Do not include markdown code block formatting."
        )
        instructions = template_body or "Create a numbered tips video script."
        user = (
            f"{instructions}\n\n"
            f"SOURCE MATERIAL / TOPIC:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and write video scenes strictly about this subject. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested video scenes on this topic."
        )
        return system, user

    def validate(self, scenes: List[Dict[str, Any]]) -> List[str]:
        return validate_video_scenes(scenes)
