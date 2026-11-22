-- Migration 0016_video_overlays.sql: Store uploaded screen recordings and timed infographic overlay cues
CREATE TABLE IF NOT EXISTS video_recordings (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  filename TEXT NOT NULL,
  video_path TEXT NOT NULL,
  audio_path TEXT NOT NULL DEFAULT '',
  duration REAL NOT NULL DEFAULT 0.0,
  width INTEGER NOT NULL DEFAULT 1920,
  height INTEGER NOT NULL DEFAULT 1080,
  fps REAL NOT NULL DEFAULT 30.0,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_video_recordings_job ON video_recordings(job_id);

CREATE TABLE IF NOT EXISTS video_overlays (
  id TEXT PRIMARY KEY,
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
  recording_id TEXT NOT NULL REFERENCES video_recordings(id) ON DELETE CASCADE,
  infographic_id TEXT NOT NULL,
  infographic_path TEXT NOT NULL DEFAULT '',
  start_time REAL NOT NULL,
  duration REAL NOT NULL DEFAULT 5.0,
  placement TEXT NOT NULL DEFAULT 'fullscreen_focus',
  scale REAL NOT NULL DEFAULT 1.0,
  transition TEXT NOT NULL DEFAULT 'fade',
  custom_label TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_video_overlays_job ON video_overlays(job_id);
CREATE INDEX IF NOT EXISTS idx_video_overlays_rec ON video_overlays(recording_id);
