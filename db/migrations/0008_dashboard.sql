-- 0008_dashboard.sql: Indexes for list, dashboard stats, and schedule polling performance
CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at);
CREATE INDEX IF NOT EXISTS idx_content_items_job_id ON content_items(job_id);
CREATE INDEX IF NOT EXISTS idx_scheduled_posts_status_next_try ON scheduled_posts(status, next_try_at);
CREATE INDEX IF NOT EXISTS idx_job_logs_job_id_at ON job_logs(job_id, at);
