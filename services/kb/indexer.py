"""Deterministic Obsidian-style Knowledge Base builder, graph indexer, and resilient sync engine."""

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from services.gateway.routes_settings import get_raw_settings
from services.kb.adapters import GITHUB_API_MAX_BYTES, KBStorageAdapter, LocalKBAdapter, get_kb_adapter
from shared.config import DATA_DIR
from shared.queries_content import list_content
from shared.queries_jobs import get_job, list_jobs, update_job_options
from shared.queries_video import get_video_recording, list_video_overlays

logger = logging.getLogger("kb.indexer")

KB_FALLBACK_DIR = DATA_DIR / "kb_fallback"


def _slugify(text: str, max_len: int = 40) -> str:
    clean = re.sub(r"[^A-Za-z0-9]+", "-", (text or "job").strip()).strip("-").lower()
    return (clean[:max_len] or "job").strip("-")


def _extract_concepts(job: Dict[str, Any]) -> List[str]:
    """Deterministically extract concept nodes from executive_summary IR & focus_hashtags (0 LLM tokens)."""
    opts = job.get("options") or {}
    if isinstance(opts, str):
        try:
            opts = json.loads(opts)
        except Exception:
            opts = {}

    concepts: List[str] = []
    summary = opts.get("executive_summary") or opts.get("summary") or {}
    for p in (summary.get("pillars") or [])[:5]:
        label = p.get("title") or p.get("name") or (str(p) if isinstance(p, str) else "")
        if label:
            concepts.append(re.sub(r"[\\/:*?\"<>|\[\]]+", "", str(label)).strip()[:50])

    for tag in (opts.get("focus_hashtags") or []):
        clean = re.sub(r"[^A-Za-z0-9 _-]+", "", str(tag)).strip()
        if clean:
            concepts.append(clean.title()[:40])

    if not concepts:
        thesis = str(summary.get("thesis") or opts.get("topic") or "Technical Architecture")
        concepts.append(re.sub(r"[\\/:*?\"<>|\[\]]+", "", thesis).strip()[:45] or "Technical Architecture")

    seen = set()
    unique: List[str] = []
    for c in concepts:
        key = c.lower()
        if c and key not in seen:
            seen.add(key)
            unique.append(c)
    return unique[:8]


def _build_job_kb_bundle(job_id: str) -> Tuple[str, Dict[str, str], Dict[str, bytes], List[str]]:
    """Assemble Markdown notes and binary assets for a job."""
    job = get_job(job_id)
    if not job:
        raise ValueError(f"Job {job_id} not found")

    opts = job.get("options") or {}
    if isinstance(opts, str):
        try:
            opts = json.loads(opts)
        except Exception:
            opts = {}

    summary = opts.get("executive_summary") or opts.get("summary") or {}
    title = summary.get("thesis") or opts.get("finalized_template") or (job.get("source_value") or "")[:60] or f"Job {job_id[:8]}"
    title_clean = re.sub(r"[\r\n]+", " ", str(title)).strip()
    folder_name = f"jobs/{_slugify(title_clean)}_{job_id[:8]}"

    concepts = _extract_concepts(job)
    concept_links = [f"[[concepts/{c}|{c}]]" for c in concepts]
    tags = [re.sub(r"\s+", "-", c.lower()) for c in concepts]

    text_files: Dict[str, str] = {}
    binary_files: Dict[str, bytes] = {}
    skipped_large_notes: List[str] = []

    job_dir = DATA_DIR / "jobs" / job_id
    content_items = list_content(job_id)
    recording = get_video_recording(job_id)
    overlays = list_video_overlays(job_id)

    # 1. Transcript.md
    transcript_text = (job.get("transcript") or job.get("source_value") or "").strip()
    auth_report = opts.get("authenticity_report") or {}
    text_files[f"{folder_name}/Transcript.md"] = (
        f"---\ntitle: \"Transcript — {title_clean}\"\ntype: transcript\njob_id: {job_id}\ntags: {json.dumps(tags)}\n---\n\n"
        f"# Source Transcript\n\nParent: [[{folder_name}/Index|Job Overview]]\n"
        f"Authenticity Status: `{auth_report.get('status', 'unknown')}`\n\n"
        f"{transcript_text}\n"
    )

    # 2. Blog.md
    blog_md_path = job_dir / "blog.md"
    blog_body = blog_md_path.read_text(encoding="utf-8", errors="ignore") if blog_md_path.exists() else ""
    if not blog_body:
        blog_items = [it for it in content_items if it.get("format") == "blog"]
        if blog_items:
            blog_body = f"Blog generated using template `{blog_items[0].get('template', 'classic')}`."
    if blog_body:
        text_files[f"{folder_name}/Blog.md"] = (
            f"---\ntitle: \"Blog — {title_clean}\"\ntype: blog\njob_id: {job_id}\ntags: {json.dumps(tags)}\n---\n\n"
            f"Parent: [[{folder_name}/Index|Job Overview]] | Source: [[{folder_name}/Transcript|Transcript]]\n"
            f"Concepts: {' • '.join(concept_links)}\n\n"
            f"{blog_body}\n"
        )

    # 3. Carousel.md (+ slide PNGs)
    carousel_json = job_dir / "carousel.json"
    carousel_lines = []
    if carousel_json.exists():
        try:
            c_data = json.loads(carousel_json.read_text(encoding="utf-8"))
            for sl in (c_data.get("slides") or []):
                carousel_lines.append(f"### Slide {sl.get('n', '')}: {sl.get('headline') or sl.get('title', '')}")
                for b in (sl.get("bullets") or []):
                    carousel_lines.append(f"- {b}")
                carousel_lines.append("")
        except Exception:
            pass
    if job_dir.exists():
        for png in sorted(job_dir.rglob("*.png"))[:12]:
            rel_png = f"{folder_name}/assets/{png.name}"
            binary_files[rel_png] = png.read_bytes()
    if carousel_lines or any(it.get("format") == "carousel" for it in content_items):
        text_files[f"{folder_name}/Carousel.md"] = (
            f"---\ntitle: \"Carousel — {title_clean}\"\ntype: carousel\njob_id: {job_id}\ntags: {json.dumps(tags)}\n---\n\n"
            f"# Carousel Deck\n\nParent: [[{folder_name}/Index|Job Overview]] | Source: [[{folder_name}/Transcript|Transcript]]\n"
            f"Concepts: {' • '.join(concept_links)}\n\n" + "\n".join(carousel_lines)
        )

    # 4. Video.md (+ source & rendered MP4)
    video_links_md: List[str] = []
    rendered_dir = DATA_DIR / "rendered_videos"
    candidate_videos: List[Path] = []
    if recording and recording.get("video_path"):
        vp = Path(recording["video_path"])
        if vp.exists():
            candidate_videos.append(vp)
    if rendered_dir.exists():
        candidate_videos.extend(sorted(rendered_dir.glob(f"autumn_{job_id[:8]}_*.mp4")))

    for vp in candidate_videos:
        rel_vid = f"{folder_name}/assets/{vp.name}"
        binary_files[rel_vid] = vp.read_bytes()
        video_links_md.append(f"- `{vp.name}` (`{round(vp.stat().st_size / (1024 * 1024), 2)} MB`) — local ref: `{vp}`")

    cue_lines = [
        f"- `{ov.get('start_time', 0)}s` ({ov.get('duration', 5)}s) [{ov.get('layout_archetype', 'spotlight_pip_left')}]: **{ov.get('title', 'Diagram')}**"
        for ov in overlays
    ]
    text_files[f"{folder_name}/Video.md"] = (
        f"---\ntitle: \"Video — {title_clean}\"\ntype: video\njob_id: {job_id}\ntags: {json.dumps(tags)}\n---\n\n"
        f"# Video & Infographic Overlays\n\nParent: [[{folder_name}/Index|Job Overview]] | Source: [[{folder_name}/Transcript|Transcript]]\n\n"
        f"## Video Files\n" + ("\n".join(video_links_md) or "- None attached") + "\n\n"
        f"## Infographic Overlay Cues\n" + ("\n".join(cue_lines) or "- None") + "\n"
    )

    # 5. Concept Hub Notes
    for c in concepts:
        text_files[f"concepts/{c}.md"] = (
            f"---\ntitle: \"{c}\"\ntype: concept\ntags: [concept]\n---\n\n"
            f"# {c}\n\nRelated Job: [[{folder_name}/Index|{title_clean}]]\n"
        )

    # 6. Job Index.md
    artifact_links = [f"- [[{folder_name}/Transcript|Transcript]]"]
    if f"{folder_name}/Blog.md" in text_files:
        artifact_links.append(f"- [[{folder_name}/Blog|Blog Article]]")
    if f"{folder_name}/Carousel.md" in text_files:
        artifact_links.append(f"- [[{folder_name}/Carousel|Carousel Deck]]")
    artifact_links.append(f"- [[{folder_name}/Video|Video & Overlays]]")

    text_files[f"{folder_name}/Index.md"] = (
        f"---\ntitle: \"{title_clean}\"\ntype: job\njob_id: {job_id}\ntags: {json.dumps(tags)}\n"
        f"created_at: \"{job.get('created_at', datetime.now(timezone.utc).isoformat())}\"\n---\n\n"
        f"# {title_clean}\n\n"
        f"## Artifacts\n" + "\n".join(artifact_links) + "\n\n"
        f"## Key Concepts\n" + "\n".join(f"- {cl}" for cl in concept_links) + "\n"
    )

    return folder_name, text_files, binary_files, skipped_large_notes


def _write_bundle_to_adapter(
    adapter: KBStorageAdapter,
    folder_name: str,
    text_files: Dict[str, str],
    binary_files: Dict[str, bytes],
) -> Dict[str, Any]:
    written: List[str] = []
    manifest_notes: List[str] = []

    for rel_path, content in text_files.items():
        adapter.write_text(rel_path, content)
        written.append(rel_path)

    for rel_path, data in binary_files.items():
        if adapter.backend_name == "github" and len(data) >= GITHUB_API_MAX_BYTES:
            manifest_notes.append(f"- `{rel_path}` skipped on GitHub (>25MB limit); archived in local fallback.")
            continue
        res = adapter.write_binary(rel_path, data)
        if res.get("skipped_large_file"):
            manifest_notes.append(f"- `{rel_path}` skipped (>25MB limit).")
        else:
            written.append(rel_path)

    if manifest_notes:
        manifest_path = f"{folder_name}/Video_Manifest.md"
        adapter.write_text(manifest_path, "# Large Video Manifest\n\n" + "\n".join(manifest_notes) + "\n")
        written.append(manifest_path)

    return {"written_count": len(written), "files": written}


def sync_job_to_kb(job_id: str, adapter: Optional[KBStorageAdapter] = None) -> Dict[str, Any]:
    """Archive a job's inputs, outputs, and concept links to the configured KB backend."""
    job = get_job(job_id)
    if not job:
        raise ValueError(f"Job {job_id} not found")

    settings = get_raw_settings()
    target_adapter = adapter or get_kb_adapter(settings)
    folder_name, text_files, binary_files, _ = _build_job_kb_bundle(job_id)

    opts = dict(job.get("options") or {})
    now = datetime.now(timezone.utc).isoformat()

    try:
        res = _write_bundle_to_adapter(target_adapter, folder_name, text_files, binary_files)
        # Update graph index in backend
        graph = build_knowledge_graph(target_adapter)
        target_adapter.write_text("kb_graph.json", json.dumps(graph, indent=2))

        opts["kb_sync_status"] = {
            "state": "synced",
            "backend": target_adapter.backend_name,
            "folder": folder_name,
            "synced_at": now,
            "written_count": res["written_count"],
        }
        update_job_options(job_id, opts)
        return {"ok": True, "backend": target_adapter.backend_name, "folder": folder_name, **res}
    except Exception as err:
        logger.warning(f"KB sync failed for job {job_id} ({target_adapter.backend_name}): {err}")
        # Zero-loss fallback cache
        try:
            fallback = LocalKBAdapter(str(KB_FALLBACK_DIR))
            _write_bundle_to_adapter(fallback, folder_name, text_files, binary_files)
        except Exception as fb_err:
            logger.error(f"KB fallback cache failed for {job_id}: {fb_err}")

        opts["kb_sync_status"] = {
            "state": "failed",
            "backend": target_adapter.backend_name,
            "folder": folder_name,
            "error": str(err)[:300],
            "failed_at": now,
            "pending_retry": True,
        }
        update_job_options(job_id, opts)
        return {"ok": False, "backend": target_adapter.backend_name, "error": str(err), "cached_fallback": True}


def _parse_frontmatter(md_text: str) -> Dict[str, Any]:
    meta: Dict[str, Any] = {}
    m = re.match(r"^---\s*\n(.*?)\n---", md_text, re.DOTALL)
    if not m:
        return meta
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta


def build_knowledge_graph(adapter: Optional[KBStorageAdapter] = None) -> Dict[str, Any]:
    """Scan Markdown notes from the active KB backend and build an Obsidian-style node/edge graph."""
    settings = get_raw_settings()
    target_adapter = adapter or get_kb_adapter(settings)
    files = target_adapter.list_files()
    md_files = [f for f in files if f.lower().endswith(".md") and not f.endswith("Video_Manifest.md")]

    nodes_map: Dict[str, Dict[str, Any]] = {}
    edges: List[Dict[str, str]] = []
    seen_edges = set()

    def _note_id(rel: str) -> str:
        return rel[:-3] if rel.lower().endswith(".md") else rel

    for rel in md_files:
        nid = _note_id(rel)
        try:
            content = target_adapter.read_text(rel)
        except Exception:
            continue
        meta = _parse_frontmatter(content)
        title = meta.get("title") or Path(nid).name
        ntype = meta.get("type") or ("concept" if rel.startswith("concepts/") else "note")

        nodes_map[nid] = {
            "id": nid,
            "path": rel,
            "label": title,
            "type": ntype,
        }

        # Extract [[wikilinks]]
        for link_match in re.findall(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]", content):
            target_id = _note_id(link_match.strip())
            edge_key = (nid, target_id)
            if target_id and target_id != nid and edge_key not in seen_edges:
                seen_edges.add(edge_key)
                edges.append({"source": nid, "target": target_id})

    # Ensure any referenced target exists as a node
    for edge in list(edges):
        tgt = edge["target"]
        if tgt not in nodes_map:
            nodes_map[tgt] = {
                "id": tgt,
                "path": f"{tgt}.md",
                "label": Path(tgt).name,
                "type": "concept" if tgt.startswith("concepts/") else "note",
            }

    return {
        "backend": target_adapter.backend_name,
        "note_count": len(md_files),
        "nodes": list(nodes_map.values()),
        "edges": edges,
    }


def read_kb_note(rel_path: str, adapter: Optional[KBStorageAdapter] = None) -> Dict[str, Any]:
    """Read a Markdown note from the active KB backend."""
    settings = get_raw_settings()
    target_adapter = adapter or get_kb_adapter(settings)
    content = target_adapter.read_text(rel_path)
    return {
        "path": rel_path,
        "backend": target_adapter.backend_name,
        "content": content,
        "meta": _parse_frontmatter(content),
    }


def retry_pending_kb_syncs(adapter: Optional[KBStorageAdapter] = None) -> Dict[str, Any]:
    """Retry KB sync for all jobs marked with kb_sync_status.state == 'failed'."""
    jobs = list_jobs()
    retried = 0
    succeeded = 0
    failed = 0
    for j in jobs:
        opts = j.get("options") or {}
        kb_st = opts.get("kb_sync_status") or {}
        if kb_st.get("state") == "failed":
            retried += 1
            res = sync_job_to_kb(j["id"], adapter=adapter)
            if res.get("ok"):
                succeeded += 1
            else:
                failed += 1
    return {"retried": retried, "succeeded": succeeded, "failed": failed}
