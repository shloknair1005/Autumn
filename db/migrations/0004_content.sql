-- Migration 0004_content.sql: content_items and templates tables
CREATE TABLE IF NOT EXISTS content_items (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id),
  format TEXT NOT NULL,
  template TEXT NOT NULL,
  title TEXT DEFAULT '',
  files TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS templates (
  id TEXT NOT NULL,
  format TEXT NOT NULL,
  name TEXT NOT NULL,
  body TEXT NOT NULL,
  PRIMARY KEY (id, format)
);

INSERT OR REPLACE INTO templates (id, format, name, body) VALUES
('classic', 'blog', 'Classic Article', 'Write a comprehensive, professional article with an engaging hook, structured sections with subheadings, and a clear actionable conclusion.'),
('how_to', 'blog', 'How To Guide', 'Write a clear step-by-step tutorial guide with numbered phases and practical instructions.'),
('listicle', 'blog', 'Listicle', 'Write an engaging listicle highlighting top insights, tactics, or takeaways with punchy explanations.');
