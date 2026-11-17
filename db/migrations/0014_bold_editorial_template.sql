-- Migration 0014_bold_editorial_template.sql: seed bold_editorial carousel template
INSERT OR IGNORE INTO templates (id, format, name, body) VALUES
('bold_editorial', 'carousel', 'Bold Editorial Playbook (Neel Sikdar style)', 'Create a high-impact, visual-editorial 5-7 slide carousel deck using ultra-condensed typography, solid crimson red highlight boxes, vertical journey roadmaps with alternating red/black milestone pills, two-column proof matrices (Skill -> What to show with red arrows), and authoritative punchline footers on an ivory editorial background.');
