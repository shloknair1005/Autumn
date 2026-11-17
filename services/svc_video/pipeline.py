"""Video generation pipeline."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

from shared.config import DATA_DIR, PORTS
from shared import registry
from shared.llm import generate
from shared.focus_hashtags import apply_focus_to_prompt, build_focus_prompt_block, parse_focus_hashtags
from shared.reflection import reflect_and_refine
from shared.queries_content import (
    create_content,
    format_effective_template_body,
    get_template,
    resolve_strategy_key,
)
from services.svc_video.assemble import assemble_scene_clip, concatenate_scenes
from services.svc_video.tts import speak

# Ensure all video templates are registered
import services.svc_video.templates.explainer  # noqa: F401
import services.svc_video.templates.tips  # noqa: F401
import services.svc_video.templates.story  # noqa: F401


def _extract_json(text: str) -> Dict[str, Any]:
    text_clean = text.strip()
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text_clean, re.DOTALL)
    if match:
        text_clean = match.group(1).strip()
    return json.loads(text_clean)


def run_video_pipeline(
    job_id: str,
    transcript: str,
    template_id: str = "explainer",
    opts: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """Execute complete video generation pipeline."""
    opts = opts or {}
    if not (transcript or "").strip():
        from shared.queries_jobs import get_job
        job = get_job(job_id)
        if job and job.get("source_value"):
            transcript = job["source_value"].strip()

    template_row = get_template(template_id, format_type="video")
    if not template_row:
        raise ValueError(f"Unknown video template: '{template_id}'")

    strategy_key = resolve_strategy_key(registry.list_registered("video_template"), template_row, "explainer")
    strategy = registry.create("video_template", strategy_key)
    template_body = format_effective_template_body(template_row)

    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    system_prompt, user_prompt = strategy.build_prompt(transcript, opts, template_body)
    user_prompt = apply_focus_to_prompt(user_prompt, opts, "video")
    focus_block = build_focus_prompt_block(
        opts.get("focus_plan"),
        "video",
        parse_focus_hashtags(opts.get("focus_hashtags")),
    )
    reflection_summary = ""
    if opts.get("is_regeneration"):
        existing_script: Optional[Dict[str, Any]] = opts.get("existing_script")
        if not existing_script:
            script_file = job_dir / "video.script.json"
            if script_file.exists():
                try:
                    existing_script = json.loads(script_file.read_text(encoding="utf-8"))
                except Exception:
                    existing_script = None

        feedback = (opts.get("regeneration_feedback") or "").strip()
        if existing_script:
            raw_response, reflection_summary = reflect_and_refine(
                format_type="video",
                existing_data=existing_script,
                system_schema_prompt=system_prompt,
                feedback=feedback,
                topic=opts.get("topic", ""),
                transcript=transcript,
                focus_block=focus_block,
            )
        else:
            if feedback:
                user_prompt = f"{user_prompt}\n\nUSER REVISION COMMENT:\n{feedback}"
            raw_response = generate(system_prompt, user_prompt)
            reflection_summary = f"Generated video applying feedback: {feedback[:140]}" if feedback else "Generated fresh video script."
    else:
        raw_response = generate(system_prompt, user_prompt)

    try:
        script_data = _extract_json(raw_response)
    except Exception as e:
        raise ValueError(f"Failed to parse video script JSON from model: {e}")

    scenes = script_data.get("scenes", [])
    errors = strategy.validate(scenes)
    if errors:
        raise ValueError(f"Video scene validation failed: {'; '.join(errors)}")

    title = script_data.get("title", "Video Presentation")
    (job_dir / "video.script.json").write_text(
        json.dumps({"title": title, "scenes": scenes}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    images_url = f"http://127.0.0.1:{PORTS['svc_images']}/frame"
    scene_clips: List[str] = []

    for idx, scene in enumerate(scenes, start=1):
        scene_num = scene.get("n", idx)
        scene_title = scene.get("title", f"Scene {scene_num}")
        narration = scene.get("narration", "")

        wav_path = job_dir / f"scene_{scene_num:02d}.wav"
        speak(narration, str(wav_path))

        # Request frame from images service
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                images_url,
                json={
                    "job_id": job_id,
                    "n": scene_num,
                    "title": scene_title,
                    "narration": narration,
                },
            )
            if resp.status_code != 200:
                raise RuntimeError(f"Images service failed to render frame {scene_num}: {resp.text}")
            frame_png = resp.json().get("frame_path")

        scene_mp4 = job_dir / f"scene_{scene_num:02d}.mp4"
        assemble_scene_clip(frame_png, str(wav_path), str(scene_mp4))
        scene_clips.append(str(scene_mp4))

    final_video_path = job_dir / "video.mp4"
    concatenate_scenes(scene_clips, str(final_video_path))

    files = [str(final_video_path.resolve())]
    content_item = create_content(
        job_id=job_id,
        format_type="video",
        template=template_id,
        title=title,
        files=files,
    )

    return {
        "content_id": content_item["id"],
        "title": title,
        "files": files,
        "scene_count": len(scenes),
        "reflection_summary": reflection_summary,
    }
