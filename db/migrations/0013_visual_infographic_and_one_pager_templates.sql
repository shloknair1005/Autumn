-- Migration 0013_visual_infographic_and_one_pager_templates.sql: seed visual_infographic and one_pager carousel templates
INSERT OR IGNORE INTO templates (id, format, name, body) VALUES
('visual_infographic', 'carousel', 'Visual Infographic (Minimalist)', 'Create a minimalist, visual-first 5-7 slide carousel deck where each slide features a self-explanatory infographic diagram with strictly 1-2 lines of commentary.'),
('one_pager', 'carousel', 'Architectural One-Pager (Cheat Sheet)', 'Create an authoritative single-slide architectural cheat sheet (1080x1350) summarizing an entire concept using system flows, dual-paradigm loops, or annotated blueprints with high-signal takeaways.');
