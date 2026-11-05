"""Gateway proxy routes for post scheduling."""

from typing import Any, Dict
from fastapi import APIRouter, HTTPException, Request, Response, status
import httpx

from shared.config import PORTS

router = APIRouter(prefix="/api/schedule", tags=["schedule"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_schedule(req: Request):
    payload = await req.json()
    scheduler_url = f"http://127.0.0.1:{PORTS['scheduler']}/posts"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(scheduler_url, json=payload)
            if resp.status_code != 201:
                detail = resp.json().get("detail", resp.text) if resp.headers.get("content-type") == "application/json" else resp.text
                raise HTTPException(status_code=resp.status_code, detail=detail)
            return resp.json()
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Scheduler service unavailable: {str(e)}",
        )


@router.get("")
async def list_schedules():
    scheduler_url = f"http://127.0.0.1:{PORTS['scheduler']}/posts"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(scheduler_url)
            if resp.status_code != 200:
                raise HTTPException(status_code=resp.status_code, detail=resp.text)
            return resp.json()
    except httpx.RequestError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Scheduler service unavailable: {str(e)}",
        )
