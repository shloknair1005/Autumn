-- Migration 0012_infographic_density.sql: Add infographic_count to config_presets
ALTER TABLE config_presets ADD COLUMN infographic_count TEXT DEFAULT 'auto';
