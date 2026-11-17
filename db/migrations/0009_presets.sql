-- Migration 0009_presets.sql: saved configuration presets table
CREATE TABLE IF NOT EXISTS config_presets (
    id TEXT PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    description TEXT DEFAULT '',
    is_default INTEGER NOT NULL DEFAULT 0,
    formats TEXT NOT NULL DEFAULT '["blog","carousel","video"]',
    templates TEXT NOT NULL DEFAULT '{"blog":"how_to","carousel":"classic","video":"explainer"}',
    target_channels TEXT NOT NULL DEFAULT '["instagram","linkedin"]',
    image_method TEXT NOT NULL DEFAULT 'code_rendered',
    include_infographics INTEGER NOT NULL DEFAULT 1,
    brand_name TEXT DEFAULT '',
    brand_handle TEXT DEFAULT '',
    brand_hashtags TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'utc')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'utc'))
);

-- Seed Initial Built-In Presets
INSERT OR IGNORE INTO config_presets (id, name, description, is_default, formats, templates, target_channels, image_method, include_infographics)
VALUES
  ('preset_full_repurpose', 'Full Omnichannel Repurpose', 'Complete generation: How-To Blog with Infographics, 5-Slide Carousel for IG/LinkedIn, Explainer Video Reel', 1, '["blog","carousel","video"]', '{"blog":"how_to","carousel":"classic","video":"explainer"}', '["instagram","linkedin"]', 'code_rendered', 1),
  ('preset_b2b_thought_leadership', 'B2B Thought Leadership', 'Deep Architectural Essay for Blog and LinkedIn Carousel', 0, '["blog","carousel"]', '{"blog":"classic","carousel":"classic"}', '["linkedin"]', 'code_rendered', 1),
  ('preset_visual_social_story', 'Instagram Visual Story', 'Story-driven visual carousel with custom slide graphics', 0, '["carousel"]', '{"carousel":"story"}', '["instagram"]', 'code_rendered', 0);
