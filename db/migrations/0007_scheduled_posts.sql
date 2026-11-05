-- 0007_scheduled_posts.sql: Create scheduled_posts table for queue and dispatch
CREATE TABLE IF NOT EXISTS scheduled_posts (
  id TEXT PRIMARY KEY,
  content_id TEXT NOT NULL REFERENCES content_items(id),
  platform TEXT NOT NULL,
  scheduled_at TEXT NOT NULL,
  status TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0,
  next_try_at TEXT NOT NULL,
  post_url TEXT DEFAULT '',
  error TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
