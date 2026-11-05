-- Migration 0006_video_templates.sql: seed video templates
INSERT OR REPLACE INTO templates (id, format, name, body) VALUES
('explainer', 'video', 'Explainer Video', 'Create a 5-10 scene visual explainer video. Each scene must have a concise title and a single punchy narration sentence (strictly <=120 characters).'),
('tips', 'video', 'Numbered Tips Video', 'Create a 5-10 scene video breaking down top actionable tips. Each scene has a numbered tip title and a brief narration sentence (strictly <=120 characters).'),
('story', 'video', 'Story Video', 'Create a 5-10 scene narrative video taking the viewer through a hook, insight, and call to action. Narration strictly <=120 characters per scene.');
