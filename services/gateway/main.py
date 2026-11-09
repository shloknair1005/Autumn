"""Gateway service entrypoint."""

from pathlib import Path
from fastapi import FastAPI, Response
from fastapi.staticfiles import StaticFiles

from services.gateway.routes_jobs import router as jobs_router
from services.gateway.routes_schedule import router as schedule_router
from services.gateway.routes_stats import router as stats_router
from services.gateway.routes_retry import router as retry_router
from services.gateway.routes_settings import router as settings_router
from services.gateway.routes_content import router as content_router

app = FastAPI(title="gateway")


@app.get("/health")
def health():
    return {"service": "gateway", "ok": True}


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


app.include_router(jobs_router)
app.include_router(schedule_router)
app.include_router(stats_router)
app.include_router(retry_router)
app.include_router(settings_router)
app.include_router(content_router)

static_dir = Path(__file__).resolve().parent / "static"
if static_dir.exists():
    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
