-- Migration 0011_custom_templates.sql: support custom URL-extracted templates and theme tokens
ALTER TABLE templates ADD COLUMN is_custom INTEGER NOT NULL DEFAULT 0;
ALTER TABLE templates ADD COLUMN base_template_id TEXT DEFAULT '';
ALTER TABLE templates ADD COLUMN source_url TEXT DEFAULT '';
ALTER TABLE templates ADD COLUMN structure_spec TEXT DEFAULT '{}';
ALTER TABLE templates ADD COLUMN theme_config TEXT DEFAULT '{}';
ALTER TABLE templates ADD COLUMN created_at TEXT DEFAULT '';
