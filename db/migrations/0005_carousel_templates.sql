-- Migration 0005_carousel_templates.sql: seed carousel templates
INSERT OR REPLACE INTO templates (id, format, name, body) VALUES
('classic', 'carousel', 'Classic Carousel', 'Create an educational 5-10 slide carousel deck. Slide 1 must be a strong hook with 0 bullets. Middle slides deliver value with up to 4 concise bullets (<=100 chars each). The final slide must be a Call to Action (CTA).'),
('listicle', 'carousel', 'Numbered List', 'Create a numbered 5-10 slide carousel deck where each slide introduces a specific tip or tactic with punchy bullet points.'),
('story', 'carousel', 'Story Arc', 'Create a narrative 5-10 slide carousel deck highlighting a problem, discovery, solution, and final call to action.');
