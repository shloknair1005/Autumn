"""Dashboard statistics route for jobs, formats, dispatches, and recent errors."""

import json
from typing import Any, Dict
from fastapi import APIRouter
from shared.db import connect

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("")
def get_stats() -> Dict[str, Any]:
    stats: Dict[str, Any] = {
        "jobs": {"total": 0, "queued": 0, "running": 0, "complete": 0, "error": 0},
        "formats": {
            "blog": {"complete": 0, "error": 0},
            "carousel": {"complete": 0, "error": 0},
            "video": {"complete": 0, "error": 0},
        },
        "posts": {"posted": 0, "failed": 0, "pending": 0},
        "recent_errors": [],
    }

    with connect() as conn:
        # 1. Job counts
        job_rows = conn.execute("SELECT status, format_status FROM jobs;").fetchall()
        for r in job_rows:
            st = r["status"]
            stats["jobs"]["total"] += 1
            if st in stats["jobs"]:
                stats["jobs"][st] += 1

            # Format status counts
            raw_fmt = r["format_status"]
            if raw_fmt:
                try:
                    f_dict = json.loads(raw_fmt)
                    for fmt_name in ["blog", "carousel", "video"]:
                        f_status = f_dict.get(fmt_name)
                        if f_status in ["complete", "error"]:
                            stats["formats"][fmt_name][f_status] += 1
                except Exception:
                    pass

        # 2. Scheduled posts counts
        post_rows = conn.execute("SELECT status, count(*) as cnt FROM scheduled_posts GROUP BY status;").fetchall()
        for r in post_rows:
            pst = r["status"]
            if pst in stats["posts"]:
                stats["posts"][pst] = r["cnt"]

        # 3. Recent 10 errors
        err_rows = conn.execute(
            """
            SELECT at, job_id, message
            FROM job_logs
            WHERE message LIKE '%error%' OR message LIKE '%fail%' OR message LIKE '%failed%'
            ORDER BY at DESC
            LIMIT 10;
            """
        ).fetchall()
        stats["recent_errors"] = [
            {"at": r["at"], "job_id": r["job_id"], "message": r["message"]}
            for r in err_rows
        ]

    return stats
