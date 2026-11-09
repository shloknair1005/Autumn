"""Story narrative video template strategy."""

from typing import Any, Dict, List, Tuple
from shared import registry
from services.svc_video.templates.explainer import validate_video_scenes


@registry.register("video_template", "story")
class StoryVideoTemplate:
    """Narrative story video template."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        system = (
            "You are a narrative video creator. Break the content into 5 to 10 story arc video scenes. "
            "CRITICAL REQUIREMENT: Each scene MUST have a narration of AT MOST 120 characters.\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Story Video",\n'
            '  "scenes": [\n'
            '    {"n": 1, "title": "The Hook", "narration": "What if everything you knew changed?"},\n'
            '    {"n": 2, "title": "The Struggle", "narration": "Most creators hit a bottleneck here."}\n'
            "  ]\n"
            "}\n"
            "Do not include markdown code block formatting."
        )
        instructions = template_body or "Create a story arc video script."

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
                f"MANDATORY REQUIREMENT: The video script MUST be strictly and directly focused on telling the story of '{topic_target}'. "
                f"Every scene and narration must directly center on '{topic_target}'.\n\n"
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
