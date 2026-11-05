# Phase 11 Contract

## Existing schema this phase uses
Read-only: `jobs`, `job_logs`, `content_items`, `scheduled_posts` (from phases 2, 5, 9).

## New schema
Indexes only:
```sql
CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at);
CREATE INDEX IF NOT EXISTS idx_content_items_job_id ON content_items(job_id);
CREATE INDEX IF NOT EXISTS idx_scheduled_posts_status_next_try ON scheduled_posts(status, next_try_at);
CREATE INDEX IF NOT EXISTS idx_job_logs_job_id_at ON job_logs(job_id, at);
```

## Endpoints
| Method and path | Owner | Request | Response | Status codes |
|---|---|---|---|---|
| GET /api/stats | gateway | — | stats JSON | 200 |
| POST /api/jobs/{id}/retry | gateway | `{"format":"blog"}` | Job | 200, 404, 409, 422 |
| POST /rerun | orchestrator | `{"job_id","format"}` | `{"status"}` | 200, 404, 409 |

`GET /api/stats` response:
```json
{
  "jobs": {"total": 0, "queued": 0, "running": 0, "complete": 0, "error": 0},
  "formats": {
    "blog": {"complete": 0, "error": 0},
    "carousel": {"complete": 0, "error": 0},
    "video": {"complete": 0, "error": 0}
  },
  "posts": {"posted": 0, "failed": 0, "pending": 0},
  "recent_errors": [{"at": "...", "job_id": "...", "message": "..."}]
}
```
`recent_errors` is at most 10 rows, newest first.
