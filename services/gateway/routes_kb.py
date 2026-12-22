"""Gateway routes for Multi-Backend Knowledge Base sync, connection testing, and Obsidian Graph."""

from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from services.gateway.routes_settings import get_raw_settings
from services.kb.adapters import get_kb_adapter
from services.kb.indexer import build_knowledge_graph, read_kb_note, retry_pending_kb_syncs, sync_job_to_kb

router = APIRouter(prefix="/api/kb", tags=["knowledge-base"])


class TestConnectionRequest(BaseModel):
    kb_backend: Optional[str] = None
    kb_local_path: Optional[str] = None
    kb_github_token: Optional[str] = None
    kb_github_repo: Optional[str] = None
    kb_github_branch: Optional[str] = None
    kb_github_folder: Optional[str] = None
    kb_sharepoint_tenant_id: Optional[str] = None
    kb_sharepoint_client_id: Optional[str] = None
    kb_sharepoint_client_secret: Optional[str] = None
    kb_sharepoint_site_url: Optional[str] = None
    kb_sharepoint_folder: Optional[str] = None


@router.post("/test-connection")
def api_test_kb_connection(req: TestConnectionRequest = TestConnectionRequest()):
    """Test connectivity and write permissions for the selected KB backend."""
    settings = get_raw_settings()
    for k, v in req.model_dump(exclude_none=True).items():
        val = str(v).strip()
        if val and not (val.startswith("***") or val == "****"):
            settings[k] = val

    try:
        adapter = get_kb_adapter(settings)
        return adapter.test_connection()
    except Exception as err:
        raise HTTPException(status_code=400, detail=str(err))


@router.post("/sync/{job_id}")
def api_sync_job_to_kb(job_id: str):
    """Manually sync a job's inputs and outputs to the active Knowledge Base."""
    try:
        res = sync_job_to_kb(job_id)
        if not res.get("ok"):
            raise HTTPException(status_code=502, detail=res.get("error") or "KB sync failed")
        return res
    except ValueError as err:
        raise HTTPException(status_code=404, detail=str(err))


@router.post("/retry-pending")
def api_retry_pending_kb_syncs():
    """Retry all failed KB syncs."""
    return retry_pending_kb_syncs()


@router.get("/graph")
def api_get_kb_graph():
    """Return Obsidian-style Knowledge Graph nodes & edges from the active KB backend."""
    try:
        return build_knowledge_graph()
    except Exception as err:
        raise HTTPException(status_code=502, detail=f"Failed to load Knowledge Graph: {err}")


@router.get("/note")
def api_read_kb_note(path: str = Query(..., description="Relative Markdown path inside the KB")):
    """Read a Markdown note from the active KB backend."""
    try:
        return read_kb_note(path)
    except FileNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err))
    except Exception as err:
        raise HTTPException(status_code=502, detail=f"Failed to read KB note: {err}")
