-- Migration 0010_regeneration_history.sql: track reflection and refinement runs
CREATE TABLE IF NOT EXISTS regeneration_events (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    formats TEXT NOT NULL,
    feedback TEXT DEFAULT '',
    reflection_notes TEXT DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'utc')),
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_regen_job_id ON regeneration_events(job_id);
