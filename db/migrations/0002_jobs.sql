-- Migration 0002_jobs.sql: create jobs and job_logs tables
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,            -- uuid hex
  created_at TEXT NOT NULL,       -- ISO 8601 UTC
  source_kind TEXT NOT NULL,      -- text | file | video | topic
  source_value TEXT NOT NULL,     -- text body, file path, or topic
  options TEXT NOT NULL,          -- JSON: {"formats":["blog","carousel","video"], "templates":{}, "image_method":"code_rendered"}
  status TEXT NOT NULL,           -- queued | running | complete | error
  format_status TEXT NOT NULL,    -- JSON: {"blog":"pending","carousel":"pending","video":"pending"}
  error TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS job_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id TEXT NOT NULL REFERENCES jobs(id),
  at TEXT NOT NULL,
  message TEXT NOT NULL
);
