"""LangGraph workflow for orchestrating content generation jobs."""

from pathlib import Path
from typing import Any, Dict, List, TypedDict
import httpx
from langgraph.graph import END, StateGraph
from shared.config import PORTS
from shared.db import connect
from shared.queries_content import list_content
from shared.queries_jobs import (
    add_log,
    get_job,
    update_format_status,
    update_job_status,
)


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


def run_format(job_id: str, format_name: str) -> bool:
    """Execute generation for a single format, returning True on success, False on error."""
    job = get_job(job_id)
    if not job:
        return False

    delete_format_content(job_id, format_name)

    transcript = (job.get("transcript") or "").strip()
    if not transcript:
        transcript = (job.get("source_value") or "").strip()

    source_kind = job.get("source_kind", "text")
    source_val = (job.get("source_value") or "").strip()
    topic = source_val if source_kind == "topic" else ""

    job_options = dict(job.get("options", {}))
    if topic:
        job_options["topic"] = topic
    job_options["source_kind"] = source_kind

    if format_name == "blog":
        blog_template = job_options.get("templates", {}).get("blog", "classic")
        blog_url = f"http://127.0.0.1:{PORTS['svc_blog']}/render"
        try:
            with httpx.Client(timeout=60.0) as client:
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
                    update_format_status(job_id, "blog", "complete")
                    add_log(job_id, "Blog format generated successfully")
                    return True
                else:
                    update_format_status(job_id, "blog", "error")
                    add_log(job_id, f"Blog generation error: {resp.text}")
                    return False
        except Exception as e:
            update_format_status(job_id, "blog", "error")
            add_log(job_id, f"Blog generation service error: {str(e)}")
            return False

    elif format_name == "carousel":
        carousel_template = job_options.get("templates", {}).get("carousel", "classic")
        carousel_url = f"http://127.0.0.1:{PORTS['svc_carousel']}/render"
        try:
            target_channels = job_options.get("target_channels")
            with httpx.Client(timeout=60.0) as client:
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
                    return False

            update_format_status(job_id, "carousel", "complete")
            add_log(job_id, "Carousel format generated successfully")

            # Render images
            items = list_content(job_id)
            carousel_item = next((it for it in items if it["format"] == "carousel"), None)
            if carousel_item:
                opts = job_options
                method = opts.get("image_method") or opts.get("images") or "code_rendered"
                images_url = f"http://127.0.0.1:{PORTS['svc_images']}/render"
                with httpx.Client(timeout=60.0) as client:
                    img_resp = client.post(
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
            return True
        except Exception as e:
            update_format_status(job_id, "carousel", "error")
            add_log(job_id, f"Carousel generation service error: {str(e)}")
            return False

    elif format_name == "video":
        video_template = job_options.get("templates", {}).get("video", "explainer")
        video_url = f"http://127.0.0.1:{PORTS['svc_video']}/render"
        try:
            with httpx.Client(timeout=120.0) as client:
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
                    update_format_status(job_id, "video", "complete")
                    add_log(job_id, "Video format generated successfully")
                    return True
                else:
                    update_format_status(job_id, "video", "error")
                    add_log(job_id, f"Video generation error: {resp.text}")
                    return False
        except Exception as e:
            update_format_status(job_id, "video", "error")
            add_log(job_id, f"Video generation service error: {str(e)}")
            return False

    return False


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
