-- Migration 0015_template_drafts.sql: Candidate template drafts for pre-computation and live studio previews
CREATE TABLE IF NOT EXISTS template_drafts (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  format TEXT NOT NULL,          -- 'blog' or 'carousel'
  template_id TEXT NOT NULL,     -- e.g. 'bold_editorial', 'one_pager', 'classic', etc.
  draft_data TEXT NOT NULL,      -- JSON representation of generated content/slides
  preview_html TEXT NOT NULL DEFAULT '', -- Pre-rendered HTML preview
  is_selected INTEGER NOT NULL DEFAULT 0, -- 1 if user finalized this template
  created_at TEXT NOT NULL,
  UNIQUE (job_id, format, template_id)
);

CREATE INDEX IF NOT EXISTS idx_template_drafts_job ON template_drafts(job_id);
