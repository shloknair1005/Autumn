"""Blog generation service entrypoint and routes."""

from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from services.svc_blog.pipeline import (
    run_blog_pipeline,
    update_blog_content,
    revert_blog_content,
    trim_text_ai,
)

app = FastAPI(title="svc-blog")


class RenderRequest(BaseModel):
    job_id: str
    transcript: str
    template_id: Optional[str] = Field(default="classic")
    options: Optional[Dict[str, Any]] = None


class BlogUpdateRequest(BaseModel):
    title: Optional[str] = None
    subtitle: Optional[str] = None
    tldr: Optional[str] = None
    reading_time: Optional[str] = None
    sections: Optional[List[Dict[str, Any]]] = None
    tags: Optional[List[str]] = None
    template_id: Optional[str] = None
    rendered_infographics: Optional[List[Dict[str, Any]]] = None
    draft: Optional[Dict[str, Any]] = None


class TrimRequest(BaseModel):
    text: str
    target_reduction_pct: Optional[int] = Field(default=20)
    context: Optional[str] = Field(default="general")


@app.get("/health")
def health():
    return {"service": "svc-blog", "ok": True}


@app.post("/render")
def render(req: RenderRequest):
    try:
        result = run_blog_pipeline(
            job_id=req.job_id,
            transcript=req.transcript,
            template_id=req.template_id or "classic",
            opts=req.options or {},
        )
        return result
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(ve),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Blog generation model error: {str(e)}",
        )


class BatchRenderRequest(BaseModel):
    job_id: str
    transcript: str
    template_ids: Optional[List[str]] = Field(default=None)
    options: Optional[Dict[str, Any]] = None


@app.post("/render-draft")
def render_draft(req: RenderRequest):
    """Render a single candidate blog draft with preview HTML."""
    from services.svc_blog.pipeline import synthesize_blog_draft

    try:
        return synthesize_blog_draft(
            job_id=req.job_id,
            transcript=req.transcript,
            template_id=req.template_id or "classic",
            opts=req.options or {},
        )
    except ValueError as ve:
        raise HTTPException(status_code=422, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Draft generation failed: {e}")


@app.post("/generate-all-templates")
def generate_all_templates(req: BatchRenderRequest):
    """Pre-compute candidate drafts for all specified blog templates."""
    from services.svc_blog.pipeline import synthesize_all_blog_drafts

    try:
        drafts = synthesize_all_blog_drafts(
            job_id=req.job_id,
            transcript=req.transcript,
            template_ids=req.template_ids,
            opts=req.options or {},
        )
        return {"job_id": req.job_id, "format": "blog", "drafts": drafts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Batch template synthesis failed: {e}")


@app.patch("/blog/content/{job_id}")
def update_content(job_id: str, req: BlogUpdateRequest):
    try:
        payload = req.model_dump(exclude_unset=True)
        return update_blog_content(job_id=job_id, payload=payload)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND if "not found" in str(ve).lower() else status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(ve),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update blog content: {str(e)}",
        )


@app.post("/blog/content/{job_id}/revert")
def revert_content(job_id: str):
    try:
        return revert_blog_content(job_id=job_id)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(ve),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to revert blog content: {str(e)}",
        )


@app.post("/blog/trim-ai")
def trim_ai(req: TrimRequest):
    try:
        return trim_text_ai(
            text=req.text,
            target_reduction_pct=req.target_reduction_pct or 20,
            context=req.context or "general",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to condense text with AI: {str(e)}",
        )
