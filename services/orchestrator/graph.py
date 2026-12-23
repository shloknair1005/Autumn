"""LangGraph workflow for orchestrating content generation jobs."""

import json
import logging
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, TypedDict
import httpx
from langgraph.graph import END, StateGraph
from shared.config import DATA_DIR, PORTS
from shared.db import connect
from shared.queries_content import list_content
from shared.queries_jobs import (
    add_log,
    get_job,
    update_format_status,
    update_job_status,
    update_regeneration_event_notes,
)

logger = logging.getLogger("orchestrator.graph")


class JobGraphState(TypedDict, total=False):
    job_id: str
    formats: List[str]
    status: str
    error: str


def delete_format_content(job_id: str, format_name: str) -> None:
    """Delete previous content item and associated files for a format retry."""
    items = list_content(job_id)
    for item in items:
        if item.get("format") == format_name:
            for f in item.get("files", []):
                try:
                    p = Path(f)
                    if p.exists() and p.is_file():
                        p.unlink()
                except Exception:
                    pass
            with connect() as conn:
                conn.execute("DELETE FROM content_items WHERE id = ?;", (item["id"],))
                conn.commit()


def _collect_format_files(job_id: str, format_name: str, items: List[Dict[str, Any]]) -> List[Path]:
    """Collect known files on disk belonging to a format so they can be snapshotted safely."""
    job_dir = DATA_DIR / "jobs" / job_id
    paths: List[Path] = []
    seen = set()

    def _add(p: Path) -> None:
        rp = str(p.resolve())
        if rp not in seen and p.exists() and p.is_file():
            seen.add(rp)
            paths.append(p)

    for item in items:
        if item.get("format") == format_name:
            for f in item.get("files", []):
                _add(Path(f))

    if job_dir.exists():
        if format_name == "blog":
            for name in ["blog.md", "blog.html", "blog.draft.json"]:
                _add(job_dir / name)
            for p in job_dir.glob("infographic_*.png"):
                _add(p)
        elif format_name == "carousel":
            for name in ["carousel.json", "carousel.html"]:
                _add(job_dir / name)
            for ch_dir in job_dir.glob("carousel_*"):
                if ch_dir.is_dir():
                    for p in ch_dir.iterdir():
                        _add(p)
        elif format_name == "video":
            for name in ["video.mp4", "video.script.json"]:
                _add(job_dir / name)
            for p in job_dir.glob("scene_*.*"):
                _add(p)

    return paths


def _snapshot_format_artifacts(job_id: str, format_name: str) -> Dict[str, Any]:
    """Snapshot existing content_items IDs, disk files, and structured draft JSON before refinement."""
    job_dir = DATA_DIR / "jobs" / job_id
    items = [it for it in list_content(job_id) if it.get("format") == format_name]
    old_item_ids = [it["id"] for it in items]

    bak_dir = job_dir / f"_regen_bak_{format_name}"
    if bak_dir.exists():
        shutil.rmtree(bak_dir, ignore_errors=True)
    bak_dir.mkdir(parents=True, exist_ok=True)

    backed_up_files: List[Tuple[Path, Path]] = []
    for idx, src in enumerate(_collect_format_files(job_id, format_name, items)):
        try:
            rel = src.relative_to(job_dir)
            dest = bak_dir / rel
        except Exception:
            dest = bak_dir / f"{idx}_{src.name}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        backed_up_files.append((src, dest))

    existing_data: Dict[str, Any] = {}
    if format_name == "blog":
        draft_path = job_dir / "blog.draft.json"
        if draft_path.exists():
            try:
                existing_data["existing_draft"] = json.loads(draft_path.read_text(encoding="utf-8"))
            except Exception:
                pass
    elif format_name == "carousel":
        decks: Dict[str, Any] = {}
        for ch_dir in job_dir.glob("carousel_*"):
            if ch_dir.is_dir():
                ch_name = ch_dir.name.replace("carousel_", "", 1)
                cj = ch_dir / "carousel.json"
                if cj.exists():
                    try:
                        decks[ch_name] = json.loads(cj.read_text(encoding="utf-8"))
                    except Exception:
                        pass
        if decks:
            existing_data["existing_decks"] = decks
    elif format_name == "video":
        script_path = job_dir / "video.script.json"
        if script_path.exists():
            try:
                existing_data["existing_script"] = json.loads(script_path.read_text(encoding="utf-8"))
            except Exception:
                pass

    return {
        "old_item_ids": old_item_ids,
        "backed_up_files": backed_up_files,
        "bak_dir": bak_dir,
        "existing_data": existing_data,
    }


def _commit_format_snapshot(job_id: str, format_name: str, snapshot: Dict[str, Any]) -> None:
    """Remove superseded content_items rows, orphaned files, and temporary backup folder."""
    old_ids = snapshot.get("old_item_ids") or []
    if old_ids:
        with connect() as conn:
            for cid in old_ids:
                conn.execute("DELETE FROM content_items WHERE id = ?;", (cid,))
            conn.commit()

    # Remove stale files that existed before regeneration and are no longer referenced
    current_items = [it for it in list_content(job_id) if it.get("format") == format_name]
    active_paths = set()
    for it in current_items:
        for f in it.get("files", []):
            active_paths.add(str(Path(f).resolve()))

    # Keep auxiliary JSON files
    job_dir = DATA_DIR / "jobs" / job_id
    for aux in ["blog.draft.json", "video.script.json", "carousel.json", "carousel.html"]:
        active_paths.add(str((job_dir / aux).resolve()))

    for orig_path, _ in snapshot.get("backed_up_files", []):
        try:
            rp = str(orig_path.resolve())
            if rp not in active_paths and orig_path.exists() and orig_path.is_file():
                # Keep per-channel carousel.json/html and slide images written in same dir if active
                if format_name == "carousel" and orig_path.name in ("carousel.json", "carousel.html"):
                    continue
                orig_path.unlink()
        except Exception:
            pass

    bak_dir = snapshot.get("bak_dir")
    if bak_dir and Path(bak_dir).exists():
        shutil.rmtree(bak_dir, ignore_errors=True)


def _rollback_format_snapshot(snapshot: Dict[str, Any]) -> None:
    """Restore backed-up files on failure so the user's previous working output stays intact."""
    for orig_path, bak_path in snapshot.get("backed_up_files", []):
        try:
            if bak_path.exists():
                orig_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(bak_path, orig_path)
        except Exception:
            pass

    bak_dir = snapshot.get("bak_dir")
    if bak_dir and Path(bak_dir).exists():
        shutil.rmtree(bak_dir, ignore_errors=True)


def run_format_with_details(
    job_id: str,
    format_name: str,
    extra_options: Optional[Dict[str, Any]] = None,
    preserve_existing: bool = False,
) -> Dict[str, Any]:
    """Execute generation or refinement for a single format, returning ok status and reflection_summary."""
    job = get_job(job_id)
    if not job:
        return {"ok": False, "reflection_summary": ""}

    if not preserve_existing:
        delete_format_content(job_id, format_name)

    transcript = (job.get("transcript") or "").strip()
    if not transcript:
        transcript = (job.get("source_value") or "").strip()

    source_kind = job.get("source_kind", "text")

    job_options = dict(job.get("options", {}))
    if extra_options:
        job_options.update(extra_options)
    job_options["source_kind"] = source_kind

    req_timeout = 180.0 if job_options.get("is_regeneration") else 60.0

    if format_name == "blog":
        blog_template = job_options.get("templates", {}).get("blog", "classic")
        blog_url = f"http://127.0.0.1:{PORTS['svc_blog']}/render"
        try:
            with httpx.Client(timeout=req_timeout) as client:
                resp = client.post(
                    blog_url,
                    json={
                        "job_id": job_id,
                        "transcript": transcript,
                        "template_id": blog_template,
                        "options": job_options,
                    },
                )
                if resp.status_code == 200:
                    resp_data = resp.json() if hasattr(resp, "json") else {}
                    summary = resp_data.get("reflection_summary", "") if isinstance(resp_data, dict) else ""
                    update_format_status(job_id, "blog", "complete")
                    add_log(job_id, "Blog format refined successfully" if job_options.get("is_regeneration") else "Blog format generated successfully")
                    return {"ok": True, "reflection_summary": summary}
                else:
                    update_format_status(job_id, "blog", "error")
                    add_log(job_id, f"Blog generation error: {resp.text}")
                    return {"ok": False, "reflection_summary": ""}
        except Exception as e:
            update_format_status(job_id, "blog", "error")
            add_log(job_id, f"Blog generation service error: {str(e)}")
            return {"ok": False, "reflection_summary": ""}

    elif format_name == "carousel":
        carousel_template = job_options.get("templates", {}).get("carousel", "classic")
        carousel_url = f"http://127.0.0.1:{PORTS['svc_carousel']}/render"
        try:
            target_channels = job_options.get("target_channels")
            with httpx.Client(timeout=req_timeout) as client:
                resp = client.post(
                    carousel_url,
                    json={
                        "job_id": job_id,
                        "transcript": transcript,
                        "template_id": carousel_template,
                        "target_channels": target_channels,
                        "options": job_options,
                    },
                )
                if resp.status_code != 200:
                    update_format_status(job_id, "carousel", "error")
                    add_log(job_id, f"Carousel generation error: {resp.text}")
                    return {"ok": False, "reflection_summary": ""}
                resp_data = resp.json() if hasattr(resp, "json") else {}
                summary = resp_data.get("reflection_summary", "") if isinstance(resp_data, dict) else ""
                new_content_id = resp_data.get("content_id") if isinstance(resp_data, dict) else None

            update_format_status(job_id, "carousel", "complete")
            add_log(job_id, "Carousel format refined successfully" if job_options.get("is_regeneration") else "Carousel format generated successfully")

            # Render images for the newly created carousel item
            items = list_content(job_id)
            carousel_item = None
            if new_content_id:
                carousel_item = next((it for it in items if it["id"] == new_content_id), None)
            if not carousel_item:
                carousel_item = next((it for it in reversed(items) if it["format"] == "carousel"), None)

            if carousel_item:
                opts = job_options
                method = opts.get("image_method") or opts.get("images") or "code_rendered"
                images_url = f"http://127.0.0.1:{PORTS['svc_images']}/render"
                with httpx.Client(timeout=60.0) as img_client:
                    img_resp = img_client.post(
                        images_url,
                        json={
                            "job_id": job_id,
                            "content_id": carousel_item["id"],
                            "method": method,
                        },
                    )
                    if img_resp.status_code == 200:
                        ch_info = f" for channels: {', '.join(target_channels)}" if target_channels else ""
                        add_log(job_id, f"Slide images rendered via {method}{ch_info}")
                    else:
                        add_log(job_id, f"Image rendering warning: {img_resp.text}")
            return {"ok": True, "reflection_summary": summary}
        except Exception as e:
            update_format_status(job_id, "carousel", "error")
            add_log(job_id, f"Carousel generation service error: {str(e)}")
            return {"ok": False, "reflection_summary": ""}

    elif format_name == "video":
        video_template = job_options.get("templates", {}).get("video", "explainer")
        video_url = f"http://127.0.0.1:{PORTS['svc_video']}/render"
        vid_timeout = 180.0 if job_options.get("is_regeneration") else 120.0
        try:
            with httpx.Client(timeout=vid_timeout) as client:
                resp = client.post(
                    video_url,
                    json={
                        "job_id": job_id,
                        "transcript": transcript,
                        "template_id": video_template,
                        "options": job_options,
                    },
                )
                if resp.status_code == 200:
                    resp_data = resp.json() if hasattr(resp, "json") else {}
                    summary = resp_data.get("reflection_summary", "") if isinstance(resp_data, dict) else ""
                    update_format_status(job_id, "video", "complete")
                    add_log(job_id, "Video format refined successfully" if job_options.get("is_regeneration") else "Video format generated successfully")
                    return {"ok": True, "reflection_summary": summary}
                else:
                    update_format_status(job_id, "video", "error")
                    add_log(job_id, f"Video generation error: {resp.text}")
                    return {"ok": False, "reflection_summary": ""}
        except Exception as e:
            update_format_status(job_id, "video", "error")
            add_log(job_id, f"Video generation service error: {str(e)}")
            return {"ok": False, "reflection_summary": ""}

    return {"ok": False, "reflection_summary": ""}


def run_format(job_id: str, format_name: str) -> bool:
    """Execute generation for a single format, returning True on success, False on error."""
    result = run_format_with_details(job_id, format_name)
    return bool(result.get("ok"))


def run_formats_regenerate(
    job_id: str,
    formats: List[str],
    feedback: Optional[str] = None,
    event_id: Optional[str] = None,
) -> Dict[str, bool]:
    """Run reflection-loop refinement for one or more formats with snapshot rollback on failure."""
    job = get_job(job_id)
    if not job:
        return {}

    clean_feedback = (feedback or "").strip()
    results: Dict[str, bool] = {}
    reflection_notes: Dict[str, str] = {}

    for fmt in formats:
        update_format_status(job_id, fmt, "running")
        snapshot = _snapshot_format_artifacts(job_id, fmt)
        extra_opts: Dict[str, Any] = {
            "is_regeneration": True,
            "regeneration_feedback": clean_feedback,
            **snapshot.get("existing_data", {}),
        }

        res = run_format_with_details(job_id, fmt, extra_options=extra_opts, preserve_existing=True)
        ok = bool(res.get("ok"))
        results[fmt] = ok

        if ok:
            _commit_format_snapshot(job_id, fmt, snapshot)
            if res.get("reflection_summary"):
                reflection_notes[fmt] = res["reflection_summary"]
        else:
            _rollback_format_snapshot(snapshot)
            if snapshot.get("old_item_ids"):
                update_format_status(job_id, fmt, "complete")
                add_log(job_id, f"Refinement failed for '{fmt}'; previous version preserved on disk.")

    if event_id and reflection_notes:
        try:
            update_regeneration_event_notes(event_id, reflection_notes)
        except Exception:
            pass

    latest_job = get_job(job_id)
    if latest_job:
        fmt_statuses = latest_job.get("format_status", {})
        if any(v == "complete" for v in fmt_statuses.values()):
            update_job_status(job_id, "complete")
        elif all(v == "error" for v in results.values()):
            update_job_status(job_id, "error", error="Refinement failed for selected format(s)")
        else:
            update_job_status(job_id, "complete")

    add_log(job_id, f"Refinement run finished for {formats}: {results}")
    return results


def begin_node(state: JobGraphState) -> Dict[str, Any]:
    job_id = state["job_id"]
    job = get_job(job_id)
    if not job:
        raise ValueError(f"Job {job_id} not found")
    add_log(job_id, "Job orchestration started")
    formats = job.get("options", {}).get("formats", ["blog", "carousel", "video"])
    return {"formats": formats}


def ingest_node(state: JobGraphState) -> Dict[str, Any]:
    job_id = state["job_id"]
    ingest_url = f"http://127.0.0.1:{PORTS['ingestion']}/ingest"

    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(ingest_url, json={"job_id": job_id})
            if resp.status_code != 200:
                err_msg = f"Ingestion service responded with status {resp.status_code}: {resp.text}"
                update_job_status(job_id, "error", error=err_msg)
                add_log(job_id, f"Ingestion failed: {err_msg}")
                return {"status": "error", "error": err_msg}

        add_log(job_id, "Ingestion completed successfully")
        return {"status": "ingested"}
    except Exception as e:
        err_msg = f"Failed to contact ingestion service at {ingest_url}: {e}"
        update_job_status(job_id, "error", error=err_msg)
        add_log(job_id, f"Ingestion service error: {err_msg}")
        return {"status": "error", "error": err_msg}


def route_after_ingest(state: JobGraphState) -> str:
    if state.get("status") == "error":
        return END
    return "select_formats"


def select_formats_node(state: JobGraphState) -> Dict[str, Any]:
    job_id = state["job_id"]
    update_job_status(job_id, "running")
    add_log(job_id, "Job status changed to running")
    formats = state.get("formats", [])
    for fmt in formats:
        add_log(job_id, f"Format queued: {fmt}")
    return {"status": "running"}


def blog_node(state: JobGraphState) -> Dict[str, Any]:
    job_id = state["job_id"]
    job = get_job(job_id)
    formats = job.get("options", {}).get("formats", [])
    if "blog" in formats:
        run_format(job_id, "blog")
    return {}


def carousel_node(state: JobGraphState) -> Dict[str, Any]:
    job_id = state["job_id"]
    job = get_job(job_id)
    formats = job.get("options", {}).get("formats", [])
    if "carousel" in formats:
        run_format(job_id, "carousel")
    return {}


def images_node(state: JobGraphState) -> Dict[str, Any]:
    return {}


def video_node(state: JobGraphState) -> Dict[str, Any]:
    job_id = state["job_id"]
    job = get_job(job_id)
    formats = job.get("options", {}).get("formats", [])
    if "video" in formats:
        run_format(job_id, "video")
    return {}


def finish_node(state: JobGraphState) -> Dict[str, Any]:
    job_id = state["job_id"]
    update_job_status(job_id, "complete")
    add_log(job_id, "Job orchestration complete")

    try:
        from services.kb.indexer import sync_job_to_kb
        sync_job_to_kb(job_id)
    except Exception as kb_err:
        logger.warning(f"Non-blocking KB auto-sync warning for {job_id}: {kb_err}")

    # Eagerly synthesize candidate drafts across all templates in the background
    try:
        import threading
        threading.Thread(
            target=synthesize_all_templates_parallel,
            args=(job_id,),
            daemon=True,
            name=f"precompute-{job_id[:8]}",
        ).start()
    except Exception as e:
        logger.warning(f"Failed to auto-trigger precompute for job {job_id}: {e}")

    return {"status": "complete"}


def build_job_graph():
    builder = StateGraph(JobGraphState)
    builder.add_node("begin", begin_node)
    builder.add_node("ingest", ingest_node)
    builder.add_node("select_formats", select_formats_node)
    builder.add_node("blog", blog_node)
    builder.add_node("carousel", carousel_node)
    builder.add_node("images", images_node)
    builder.add_node("video", video_node)
    builder.add_node("finish", finish_node)

    builder.set_entry_point("begin")
    builder.add_edge("begin", "ingest")
    builder.add_conditional_edges(
        "ingest",
        route_after_ingest,
        {"select_formats": "select_formats", END: END},
    )
    builder.add_edge("select_formats", "blog")
    builder.add_edge("blog", "carousel")
    builder.add_edge("carousel", "images")
    builder.add_edge("images", "video")
    builder.add_edge("video", "finish")
    builder.add_edge("finish", END)
    return builder.compile()


job_graph = build_job_graph()


def run_job(job_id: str) -> Dict[str, Any]:
    """Execute the job graph synchronously for a given job_id."""
    return job_graph.invoke({"job_id": job_id})



def synthesize_all_templates_parallel(job_id: str) -> Dict[str, Any]:
    """Eagerly synthesize candidate drafts across all blog and carousel templates in parallel."""
    import concurrent.futures
    from shared.queries_content import save_template_draft
    from shared.queries_jobs import update_job_options

    job = get_job(job_id)
    if not job:
        raise ValueError(f"Job {job_id} not found")

    transcript = (job.get("transcript") or "").strip()
    if not transcript:
        transcript = (job.get("source_value") or "").strip()

    job_options = dict(job.get("options", {}))
    blog_drafts = []
    carousel_drafts = []

    def _generate_blogs():
        blog_url = f"http://127.0.0.1:{PORTS['svc_blog']}/generate-all-templates"
        try:
            with httpx.Client(timeout=180.0) as client:
                resp = client.post(
                    blog_url,
                    json={
                        "job_id": job_id,
                        "transcript": transcript,
                        "options": job_options,
                    },
                )
                if resp.status_code == 200:
                    return resp.json().get("drafts", [])
        except Exception:
            pass
        # Fallback to in-process call
        from services.svc_blog.pipeline import synthesize_all_blog_drafts
        return synthesize_all_blog_drafts(job_id=job_id, transcript=transcript, opts=job_options)

    def _generate_carousels():
        carousel_url = f"http://127.0.0.1:{PORTS['svc_carousel']}/generate-all-templates"
        try:
            with httpx.Client(timeout=180.0) as client:
                resp = client.post(
                    carousel_url,
                    json={
                        "job_id": job_id,
                        "transcript": transcript,
                        "options": job_options,
                    },
                )
                if resp.status_code == 200:
                    return resp.json().get("drafts", [])
        except Exception:
            pass
        # Fallback to in-process call
        from services.svc_carousel.pipeline import synthesize_all_carousel_drafts
        return synthesize_all_carousel_drafts(job_id=job_id, transcript=transcript, opts=job_options)

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        f_blog = executor.submit(_generate_blogs)
        f_carousel = executor.submit(_generate_carousels)
        blog_drafts = f_blog.result() or []
        carousel_drafts = f_carousel.result() or []

    saved_count = 0
    for d in blog_drafts:
        save_template_draft(
            job_id=job_id,
            format_type="blog",
            template_id=d["template_id"],
            draft_data=d.get("draft_data") or {},
            preview_html=d.get("preview_html") or "",
            is_selected=False,
        )
        saved_count += 1

    for d in carousel_drafts:
        save_template_draft(
            job_id=job_id,
            format_type="carousel",
            template_id=d["template_id"],
            draft_data=d.get("draft_data") or {},
            preview_html=d.get("preview_html") or "",
            is_selected=False,
        )
        saved_count += 1

    job_options["drafts_ready"] = True
    update_job_options(job_id, job_options)
    add_log(job_id, f"Parallel synthesis completed: {saved_count} candidate template drafts saved")

    return {
        "job_id": job_id,
        "saved_count": saved_count,
        "blog_count": len(blog_drafts),
        "carousel_count": len(carousel_drafts),
    }



def execute_finalization_render(
    job_id: str,
    format_type: str,
    template_id: str,
    expand_with_ai: bool = True,
    custom_draft: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Finalize candidate draft into primary content items, optionally expand copy via targeted LLM pass, generate high-res deliverables, and package zip bundle."""
    import zipfile
    from shared.config import DATA_DIR
    from shared.queries_content import (
        create_content,
        get_template_draft,
        save_template_draft,
        select_template_draft,
    )
    from shared.queries_jobs import (
        add_log,
        get_job,
        update_format_status,
        update_job_options,
        update_job_status,
    )

    job = get_job(job_id)
    if not job:
        raise ValueError(f"Job {job_id} not found")

    job_opts = job.get("options") or {}
    if isinstance(job_opts, str):
        try:
            job_opts = json.loads(job_opts)
        except Exception:
            job_opts = {}

    # Validate draft exists before mutating job status to running
    if not custom_draft:
        draft_record = get_template_draft(job_id, format_type, template_id)
        if not draft_record:
            raise ValueError(f"No draft found for job {job_id}, format {format_type}, template {template_id}")

    update_job_status(job_id, "running")

    # If user provided a custom draft from Template Studio, save it and skip AI expansion
    if custom_draft:
        save_template_draft(
            job_id=job_id,
            format_type=format_type,
            template_id=template_id,
            draft_data=custom_draft.get("draft_data", {}),
            preview_html=custom_draft.get("preview_html", ""),
            is_selected=True,
        )
        expand_with_ai = False

    select_template_draft(job_id, format_type, template_id)
    draft_record = get_template_draft(job_id, format_type, template_id)
    if not draft_record:
        raise ValueError(f"No draft found for job {job_id}, format {format_type}, template {template_id}")

    job_dir = DATA_DIR / "jobs" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    all_files = []

    # 1. Single Targeted LLM Copy Expansion (Phase 47 / C-65)
    if expand_with_ai:
        source_text = (job.get("source_value") or "").strip()
        if not source_text:
            opts_summary = job_opts.get("summary") or {}
            if opts_summary:
                source_text = (
                    f"Title: {opts_summary.get('thesis', '')}\n"
                    f"Takeaways: {', '.join(opts_summary.get('takeaways', []))}\n"
                    f"Pillars: {json.dumps(opts_summary.get('pillars', []))}\n"
                    f"Metrics: {json.dumps(opts_summary.get('metrics', []))}"
                )

        add_log(job_id, f"Running targeted AI narrative expansion for finalized template '{template_id}' ({format_type})")
        if format_type == "carousel":
            from services.svc_carousel.pipeline import synthesize_carousel_draft
            target_channels = job_opts.get("target_channels") or ["linkedin"]
            primary_ch = target_channels[0] if isinstance(target_channels, list) and target_channels else "linkedin"
            expanded = synthesize_carousel_draft(job_id=job_id, transcript=source_text, template_id=template_id, channel=primary_ch)
            save_template_draft(
                job_id=job_id,
                format_type="carousel",
                template_id=template_id,
                draft_data=expanded.get("draft_data", {}),
                preview_html=expanded.get("preview_html", ""),
                is_selected=True,
            )
            draft_record = get_template_draft(job_id, format_type, template_id) or draft_record

        elif format_type == "blog":
            from services.svc_blog.pipeline import synthesize_blog_draft
            expanded = synthesize_blog_draft(job_id=job_id, transcript=source_text, template_id=template_id)
            save_template_draft(
                job_id=job_id,
                format_type="blog",
                template_id=template_id,
                draft_data=expanded.get("draft_data", {}),
                preview_html=expanded.get("preview_html", ""),
                is_selected=True,
            )
            draft_record = get_template_draft(job_id, format_type, template_id) or draft_record

    # 2. Render High-Resolution Deliverables
    if format_type == "carousel":
        deck = draft_record.get("draft_data") or {}
        html = draft_record.get("preview_html") or ""
        title = deck.get("title", f"Finalized Carousel ({template_id})")

        json_path = job_dir / "carousel.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(deck, f, indent=2)
        all_files.append(str(json_path.resolve()))

        html_path = job_dir / "carousel.html"
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        all_files.append(str(html_path.resolve()))

        # Save to primary channel directory
        target_channels = job_opts.get("target_channels") or ["linkedin"]
        primary_ch = target_channels[0] if isinstance(target_channels, list) and target_channels else "linkedin"
        ch_dir = job_dir / f"carousel_{primary_ch}"
        ch_dir.mkdir(parents=True, exist_ok=True)
        ch_json = ch_dir / "carousel.json"
        with open(ch_json, "w", encoding="utf-8") as f:
            json.dump(deck, f, indent=2)
        all_files.append(str(ch_json.resolve()))

        ch_html = ch_dir / "carousel.html"
        with open(ch_html, "w", encoding="utf-8") as f:
            f.write(html)
        all_files.append(str(ch_html.resolve()))

        # Render 1080x1350 PNG slides
        try:
            from services.svc_images.render import render_deck_code
            png_paths = render_deck_code(job_id=job_id, deck_data=deck, template=template_id, channel=primary_ch, target_dir=ch_dir)
            all_files.extend(png_paths)
            # Ensure root slide_01.png exists for previews
            if png_paths:
                import shutil
                root_slide1 = job_dir / "slide_01.png"
                if not root_slide1.exists():
                    shutil.copy2(png_paths[0], root_slide1)
                    all_files.append(str(root_slide1.resolve()))
        except Exception as e:
            logger.warning(f"Slide PNG rendering error: {e}")
            add_log(job_id, f"PNG rendering warning: {e}")

        # Render 6-second animated MP4 video reel
        try:
            from services.svc_carousel.export_video import export_one_pager_video_loop
            vid_res = export_one_pager_video_loop(job_id=job_id, channel=primary_ch, duration=6.0, fps=30)
            if vid_res and vid_res.get("video_path") and Path(vid_res["video_path"]).exists():
                all_files.append(vid_res["video_path"])
        except Exception as e:
            logger.warning(f"Video reel export skipped or failed: {e}")
            add_log(job_id, f"Video reel warning: {e}")

        create_content(
            job_id=job_id,
            format_type="carousel",
            template=template_id,
            title=title,
            files=all_files,
        )
        update_format_status(job_id, "carousel", "complete")

    elif format_type == "blog":
        draft_data = draft_record.get("draft_data") or {}
        html = draft_record.get("preview_html") or ""
        title = draft_data.get("title", f"Finalized Blog ({template_id})")

        json_path = job_dir / "blog.draft.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(draft_data, f, indent=2)
        all_files.append(str(json_path.resolve()))

        html_path = job_dir / "blog.html"
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)
        all_files.append(str(html_path.resolve()))

        from services.svc_blog.md_renderer import render_editorial_markdown
        from services.svc_blog.pipeline import get_brand_settings

        brand = get_brand_settings()
        md_text = render_editorial_markdown(draft_data, brand)
        md_path = job_dir / "blog.md"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(md_text)
        all_files.append(str(md_path.resolve()))

        create_content(
            job_id=job_id,
            format_type="blog",
            template=template_id,
            title=title,
            files=all_files,
        )
        update_format_status(job_id, "blog", "complete")

    # Also include any rendered videos generated for this job
    rendered_video_dir = DATA_DIR / "rendered_videos"
    if rendered_video_dir.exists():
        for vid in rendered_video_dir.glob(f"autumn_{job_id[:8]}_*.mp4"):
            all_files.append(str(vid.resolve()))

    # 3. Package deliverables into a 1-click ZIP bundle (deduplicated)
    unique_files = list(dict.fromkeys(all_files))
    zip_name = f"autumn_asset_bundle_{job_id[:8]}.zip"
    zip_path = job_dir / zip_name
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for file_str in unique_files:
            fp = Path(file_str)
            if fp.exists():
                try:
                    arcname = fp.relative_to(job_dir)
                except Exception:
                    arcname = fp.name
                zipf.write(fp, arcname=str(arcname))

    job_options = dict(job_opts)
    job_options["finalized_format"] = format_type
    job_options["finalized_template"] = template_id
    job_options["asset_bundle_path"] = str(zip_path.resolve())
    update_job_options(job_id, job_options)

    update_job_status(job_id, "complete")
    add_log(job_id, f"Asset finalization complete for {format_type} ({template_id}). Bundle ready: {zip_name}")

    try:
        from services.kb.indexer import sync_job_to_kb
        sync_job_to_kb(job_id)
    except Exception as kb_err:
        logger.warning(f"Non-blocking KB auto-sync warning after finalize for {job_id}: {kb_err}")

    return {
        "job_id": job_id,
        "format": format_type,
        "template_id": template_id,
        "files": unique_files,
        "bundle": str(zip_path.resolve()),
    }
