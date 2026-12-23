"""Gateway routes for job lifecycle management, file uploads, templates, and content."""

import json
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import httpx
from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from shared.config import DATA_DIR, PORTS
from shared.focus_hashtags import parse_focus_hashtags
from shared.queries_jobs import (
    create_job,
    delete_job,
    get_job,
    list_jobs,
)
from shared.queries_content import list_all_content, list_content

router = APIRouter(tags=["jobs"])
UPLOADS_DIR = DATA_DIR / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_BYTES = 200 * 1024 * 1024  # 200 MB


class CreateJobRequest(BaseModel):
    source_kind: str = Field(..., description="text | file | document")
    source_value: str = Field(..., description="Input text or document file path")
    video_path: Optional[str] = Field(default=None, description="Required video recording path serving as proof-of-work evidence")
    human_attested: bool = Field(default=False, description="Explicit human attestation for 0.50-0.79 medium-confidence flags")
    target_channels: Optional[List[str]] = Field(default=None, description="Optional target channels for carousels: instagram, linkedin, x, facebook")
    preset_id: Optional[str] = Field(default=None, description="Optional preset ID used for configuration")
    focus_hashtags: Optional[Union[List[str], str]] = Field(default=None, description="Optional hashtags indicating which aspects of the topic/document to emphasize")
    github_repo_url: Optional[str] = Field(default=None, description="Optional GitHub repository URL for authentic code block extraction")
    options: Optional[Dict[str, Any]] = None


async def _trigger_orchestrator(job_id: str) -> None:
    """Fire-and-forget notification to orchestrator to run the job."""
    url = f"http://127.0.0.1:{PORTS['orchestrator']}/run"
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(2.0, connect=1.0)) as client:
            await client.post(url, json={"job_id": job_id})
    except Exception:
        pass


@router.post("/api/jobs", status_code=status.HTTP_201_CREATED)
async def api_create_job(payload: CreateJobRequest, background_tasks: BackgroundTasks):
    source_value = (payload.source_value or "").strip()
    if not source_value:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="source_value must not be empty",
        )

    if payload.source_kind == "topic":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Topic input mode has been removed. Please provide text/document and video evidence.",
        )

    if payload.source_kind not in ["text", "file", "video", "document"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported source_kind: '{payload.source_kind}'",
        )

    opts = payload.options or {}
    evidence_video = (payload.video_path or opts.get("video_path") or opts.get("evidence_video_path") or "").strip()
    has_transcript_or_doc = payload.source_kind in ["text", "file", "document"] and bool(source_value)
    if not has_transcript_or_doc or not evidence_video:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Proof-of-work guardrail: both a transcript/document and a video are required to generate content.",
        )
    opts["evidence_video_path"] = evidence_video
    opts["evidence_verified"] = True

    from services.ingestion.ai_detector import evaluate_proof_of_work_authenticity
    doc_p = Path(source_value) if payload.source_kind in ["file", "document"] else None
    vid_p = Path(evidence_video)
    report = evaluate_proof_of_work_authenticity(
        text="" if doc_p else source_value,
        doc_path=doc_p,
        video_path=vid_p,
        human_attested=bool(payload.human_attested),
    )
    if report["is_blocked"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": f"AI-generated proof of work detected: {'; '.join(report['reasons']) or 'flagged by authenticity guardrail'}",
                "code": "AI_GENERATED_CONTENT_DETECTED",
                "allow_override": report["allow_override"],
                "authenticity_report": report,
            },
        )
    opts["authenticity_report"] = report

    if payload.github_repo_url:
        opts["github_repo_url"] = payload.github_repo_url.strip()
    elif "github_repo_url" in (payload.options or {}):
        opts["github_repo_url"] = payload.options["github_repo_url"].strip()

    if payload.preset_id:
        from shared.queries_presets import get_preset
        preset = get_preset(payload.preset_id)
        if preset:
            if "formats" not in opts and preset.get("formats"):
                opts["formats"] = preset["formats"]
            if "templates" not in opts and preset.get("templates"):
                opts["templates"] = preset["templates"]
            if "target_channels" not in opts and preset.get("target_channels"):
                opts["target_channels"] = preset["target_channels"]
            if "image_method" not in opts and preset.get("image_method"):
                opts["image_method"] = preset["image_method"]
            if "include_infographics" not in opts and preset.get("include_infographics") is not None:
                opts["include_infographics"] = preset["include_infographics"]
            if "infographic_count" not in opts and preset.get("infographic_count"):
                opts["infographic_count"] = preset["infographic_count"]
            opts["preset_id"] = preset["id"]
            opts["preset_name"] = preset["name"]

    if "formats" not in opts or not opts["formats"]:
        opts["formats"] = ["blog", "carousel", "video"]
    if "templates" not in opts:
        opts["templates"] = {}
    if "image_method" not in opts:
        opts["image_method"] = "code_rendered"
    if "include_infographics" not in opts:
        opts["include_infographics"] = True
    if "infographic_count" not in opts:
        opts["infographic_count"] = "auto"
    if "one_pager_archetype" not in opts:
        opts["one_pager_archetype"] = (payload.options or {}).get("one_pager_archetype") or getattr(payload, "one_pager_archetype", None) or "auto"
    if payload.target_channels:
        opts["target_channels"] = payload.target_channels
    elif "target_channels" not in opts:
        opts["target_channels"] = ["instagram", "linkedin"]

    raw_hashtags = payload.focus_hashtags if payload.focus_hashtags is not None else opts.get("focus_hashtags")
    parsed_hashtags = parse_focus_hashtags(raw_hashtags)
    if parsed_hashtags:
        opts["focus_hashtags"] = parsed_hashtags
    else:
        opts.pop("focus_hashtags", None)

    job = create_job(
        source_kind=payload.source_kind,
        source_value=source_value,
        options=opts,
    )

    background_tasks.add_task(_trigger_orchestrator, job["id"])
    return job


async def _save_upload_validated(upload: UploadFile, dest_file: Path) -> int:
    bytes_read = 0
    with open(dest_file, "wb") as buffer:
        while chunk := await upload.read(1024 * 1024):
            bytes_read += len(chunk)
            if bytes_read > MAX_UPLOAD_BYTES:
                buffer.close()
                if dest_file.exists():
                    dest_file.unlink()
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Upload exceeds maximum allowed limit of 200 MB",
                )
            buffer.write(chunk)

    if bytes_read == 0:
        if dest_file.exists():
            dest_file.unlink()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Uploaded file '{upload.filename}' is empty",
        )
    return bytes_read


@router.post("/api/jobs/upload", status_code=status.HTTP_201_CREATED)
async def api_upload_job(
    background_tasks: BackgroundTasks,
    video_file: Optional[UploadFile] = File(None),
    document_file: Optional[UploadFile] = File(None),
    file: Optional[UploadFile] = File(None),
    transcript_text: Optional[str] = Form(None),
    formats: Optional[str] = Form(None),
    blog_template: Optional[str] = Form("classic"),
    carousel_template: Optional[str] = Form("classic"),
    target_channels: Optional[str] = Form(None),
    include_infographics: Optional[str] = Form("true"),
    infographic_count: Optional[str] = Form("auto"),
    one_pager_archetype: Optional[str] = Form("auto"),
    preset_id: Optional[str] = Form(None),
    focus_hashtags: Optional[str] = Form(None),
    github_repo_url: Optional[str] = Form(None),
    human_attested: Optional[str] = Form("false"),
):
    """Upload mandatory proof-of-work evidence (transcript/document AND video) and create a job."""
    video_exts = {".mp4", ".mov", ".webm", ".mkv"}
    doc_exts = {".pdf", ".docx", ".doc", ".txt", ".md", ".markdown", ".srt", ".vtt"}

    resolved_video = video_file
    resolved_doc = document_file
    if file is not None:
        f_ext = Path(file.filename or "").suffix.lower()
        if f_ext in video_exts and resolved_video is None:
            resolved_video = file
        elif f_ext in doc_exts and resolved_doc is None:
            resolved_doc = file

    clean_transcript = (transcript_text or "").strip()
    if resolved_video is None or (resolved_doc is None and not clean_transcript):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Proof-of-work guardrail: both a transcript/document and a video are required to generate content.",
        )

    v_ext = Path(resolved_video.filename or "").suffix.lower()
    if v_ext not in video_exts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Video evidence must be a .mp4, .mov, .webm, or .mkv file.",
        )

    job_id = uuid.uuid4().hex
    job_upload_dir = UPLOADS_DIR / job_id
    job_upload_dir.mkdir(parents=True, exist_ok=True)

    video_dest = job_upload_dir / Path(resolved_video.filename or "evidence_video.mp4").name
    await _save_upload_validated(resolved_video, video_dest)

    if resolved_doc is not None:
        doc_dest = job_upload_dir / Path(resolved_doc.filename or "evidence_doc.txt").name
        await _save_upload_validated(resolved_doc, doc_dest)
        source_kind = "document"
        source_value = str(doc_dest.resolve())
        doc_path_for_check = doc_dest
    else:
        source_kind = "text"
        source_value = clean_transcript
        doc_path_for_check = None

    from services.ingestion.ai_detector import evaluate_proof_of_work_authenticity
    is_attested = str(human_attested or "false").lower() in ["true", "1", "yes"]
    report = evaluate_proof_of_work_authenticity(
        text=clean_transcript,
        doc_path=doc_path_for_check,
        video_path=video_dest,
        human_attested=is_attested,
    )
    if report["is_blocked"]:
        shutil.rmtree(job_upload_dir, ignore_errors=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": f"AI-generated proof of work detected: {'; '.join(report['reasons']) or 'flagged by authenticity guardrail'}",
                "code": "AI_GENERATED_CONTENT_DETECTED",
                "allow_override": report["allow_override"],
                "authenticity_report": report,
            },
        )

    parsed_formats = ["blog", "carousel", "video"]
    if formats:
        try:
            parsed_formats = json.loads(formats)
        except Exception:
            parsed_formats = [f.strip() for f in formats.split(",") if f.strip()]

    inc_infog = True
    if include_infographics is not None:
        inc_infog = str(include_infographics).lower() in ["true", "1", "yes"]

    parsed_channels = ["instagram", "linkedin"]
    if target_channels:
        try:
            parsed_channels = json.loads(target_channels)
        except Exception:
            parsed_channels = [c.strip() for c in target_channels.split(",") if c.strip()]

    opts = {
        "formats": parsed_formats,
        "templates": {
            "blog": blog_template or "classic",
            "carousel": carousel_template or "classic",
        },
        "target_channels": parsed_channels,
        "image_method": "code_rendered",
        "include_infographics": inc_infog,
        "infographic_count": (infographic_count or "auto").strip(),
        "one_pager_archetype": (one_pager_archetype or "auto").strip(),
        "evidence_video_path": str(video_dest.resolve()),
        "evidence_verified": True,
        "authenticity_report": report,
    }

    if preset_id:
        from shared.queries_presets import get_preset
        preset = get_preset(preset_id)
        if preset:
            opts["preset_id"] = preset["id"]
            opts["preset_name"] = preset["name"]

    if github_repo_url and github_repo_url.strip():
        opts["github_repo_url"] = github_repo_url.strip()

    parsed_hashtags = parse_focus_hashtags(focus_hashtags)
    if parsed_hashtags:
        opts["focus_hashtags"] = parsed_hashtags

    job = create_job(
        source_kind=source_kind,
        source_value=source_value,
        options=opts,
        job_id=job_id,
    )

    try:
        from shared.queries_video import save_video_recording
        save_video_recording(
            job_id=job_id,
            filename=video_dest.name,
            video_path=str(video_dest.resolve()),
        )
    except Exception:
        pass

    background_tasks.add_task(_trigger_orchestrator, job["id"])
    return job


@router.get("/api/jobs")
def api_list_jobs():
    jobs = list_jobs()
    return {"jobs": jobs}


@router.get("/api/jobs/{job_id}")
def api_get_job(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")
    return job


@router.delete("/api/jobs/{job_id}")
def api_delete_job(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    job_upload_dir = UPLOADS_DIR / job_id
    if job_upload_dir.exists():
        shutil.rmtree(job_upload_dir, ignore_errors=True)

    job_artifacts_dir = DATA_DIR / "jobs" / job_id
    if job_artifacts_dir.exists():
        shutil.rmtree(job_artifacts_dir, ignore_errors=True)

    delete_job(job_id)
    return {"ok": True}


@router.get("/api/content")
def api_list_all_content():
    return {"items": list_all_content()}


@router.get("/api/content/{job_id}")
def api_list_content(job_id: str):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")
    items = list_content(job_id)
    return {"items": items}


@router.get("/api/files/view")
def api_view_file(path: str):
    p = Path(path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(p)



@router.get("/api/jobs/{job_id}/drafts")
def api_get_job_drafts(job_id: str):
    """Retrieve all pre-computed candidate drafts and preview HTML for a job."""
    from shared.queries_content import list_template_drafts

    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    drafts = list_template_drafts(job_id)
    return {"job_id": job_id, "drafts": drafts}


@router.post("/api/jobs/{job_id}/precompute")
def api_precompute_job_templates(job_id: str, background_tasks: BackgroundTasks):
    """Trigger parallel pre-computation of drafts across all templates for a job."""
    from services.orchestrator.graph import synthesize_all_templates_parallel

    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    background_tasks.add_task(synthesize_all_templates_parallel, job_id)
    return {"job_id": job_id, "status": "precomputing"}



class FinalizeJobRequest(BaseModel):
    format: str = Field(..., description="'blog' or 'carousel'")
    template_id: str = Field(..., description="template identifier")
    expand_with_ai: bool = Field(True, description="Whether to expand concise summary into rich publication copy via single targeted LLM call")
    custom_draft: Optional[Dict[str, Any]] = Field(None, description="Optional custom edited draft payload from Template Studio")


@router.post("/api/jobs/{job_id}/finalize")
def api_finalize_job_template(job_id: str, req: FinalizeJobRequest, background_tasks: BackgroundTasks):
    """Finalize a chosen template draft, promote to primary deliverables, and generate asset bundle."""
    from services.orchestrator.graph import execute_finalization_render

    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    try:
        result = execute_finalization_render(
            job_id=job_id,
            format_type=req.format,
            template_id=req.template_id,
            expand_with_ai=req.expand_with_ai,
            custom_draft=req.custom_draft,
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))
    return {
        "job_id": job_id,
        "format": req.format,
        "template_id": req.template_id,
        "bundle": result.get("bundle"),
        "files": result.get("files", []),
        "status": "completed",
    }


@router.get("/api/jobs/{job_id}/bundle")
def api_download_job_bundle(job_id: str):
    """Download 1-click master asset bundle (.zip) for a finalized job."""
    import zipfile
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    job_dir = DATA_DIR / "jobs" / job_id
    opts = job.get("options") or {}
    bundle_path = opts.get("asset_bundle_path")
    zip_path = Path(bundle_path) if bundle_path else (job_dir / f"autumn_asset_bundle_{job_id[:8]}.zip")

    rendered_video_dir = DATA_DIR / "rendered_videos"
    video_files = list(rendered_video_dir.glob(f"autumn_{job_id[:8]}_*.mp4")) if rendered_video_dir.exists() else []

    if not zip_path.exists():
        # Dynamically package available job files and videos if not pre-built
        if job_dir.exists():
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
                for fp in job_dir.rglob("*"):
                    if fp.is_file() and fp.suffix != ".zip":
                        try:
                            arcname = fp.relative_to(job_dir)
                        except Exception:
                            arcname = fp.name
                        zipf.write(fp, arcname=str(arcname))
                for vid in video_files:
                    zipf.write(vid, arcname=f"videos/{vid.name}")
        else:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset bundle has not been generated yet.")
    elif video_files:
        # Ensure any newly rendered videos are synced into the existing bundle
        with zipfile.ZipFile(zip_path, "a", zipfile.ZIP_DEFLATED) as zipf:
            existing_names = set(zipf.namelist())
            for vid in video_files:
                arcname = f"videos/{vid.name}"
                if arcname not in existing_names:
                    zipf.write(vid, arcname=arcname)

    return FileResponse(
        path=str(zip_path),
        media_type="application/zip",
        filename=f"autumn_bundle_{job_id[:8]}.zip",
    )


class MatchGitHubCodeRequest(BaseModel):
    github_repo_url: str = Field(..., description="GitHub repository URL")
    template_id: Optional[str] = Field(default="classic", description="Blog template ID")
    token: Optional[str] = None


@router.post("/api/jobs/{job_id}/github-code/match")
def api_match_job_github_code(job_id: str, req: MatchGitHubCodeRequest):
    """Scan GitHub repo and match authentic code blocks against the job's active blog draft."""
    from shared.queries_content import get_template_draft, list_template_drafts, save_template_draft
    from shared.queries_jobs import update_job_options
    from shared.github_indexer import index_repository
    from services.svc_blog.code_matcher import match_code_blocks_to_sections
    from services.svc_blog.html_renderer import render_editorial_html
    from services.svc_blog.pipeline import get_brand_settings

    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Job {job_id} not found")

    tid = req.template_id or "classic"
    draft_record = get_template_draft(job_id, "blog", tid)

    if not draft_record:
        all_drafts = list_template_drafts(job_id)
        for d in all_drafts:
            if d.get("format") == "blog":
                draft_record = d
                tid = d.get("template_id", tid)
                break

    if not draft_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No blog draft found for this job yet. Please run draft generation first.")

    draft_data = dict(draft_record.get("draft_data") or {})
    sections = draft_data.get("sections") or []
    if not sections:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Blog draft contains no sections to match code against.")

    clean_url = req.github_repo_url.strip()
    try:
        indexed = index_repository(clean_url, token=req.token)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Failed to index repository: {exc}")

    blocks = indexed.get("blocks") or []
    if not blocks:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No suitable code blocks (.py, .ts, .js, .go, .rs, .java) found in the repository.")

    topic = draft_data.get("title") or job.get("source_value") or ""
    updated_sections = match_code_blocks_to_sections(
        sections=sections,
        indexed_blocks=blocks,
        repo_url=indexed["repo_url"],
        branch=indexed.get("branch", "main"),
        topic=topic,
    )

    draft_data["sections"] = updated_sections
    draft_data["github_repo_url"] = indexed["repo_url"]

    brand = get_brand_settings()
    preview_html = render_editorial_html(draft_data, brand)

    save_template_draft(
        job_id=job_id,
        format_type="blog",
        template_id=tid,
        draft_data=draft_data,
        preview_html=preview_html,
    )

    # Persist in job options
    opts = dict(job.get("options") or {})
    opts["github_repo_url"] = indexed["repo_url"]
    update_job_options(job_id, opts)

    return {
        "status": "success",
        "job_id": job_id,
        "template_id": tid,
        "github_repo_url": indexed["repo_url"],
        "matched_blocks_count": sum(1 for s in updated_sections if not s.get("code_snippet", {}).get("is_synthetic", True)),
        "draft_data": draft_data,
        "preview_html": preview_html,
    }
