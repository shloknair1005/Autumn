"""Classic carousel template strategy supporting Modern Data 101 editorial archetypes."""

from typing import Any, Dict, List, Tuple
from shared import registry


HOOK_ENGINE_INSTRUCTION = (
    "PROVOCATIVE HOOK ENGINE & PATTERN-INTERRUPT RULES (SLIDE 1):\n"
    "Banned Bland Cliches (NEVER use these): 'Understanding X', 'A Guide to X', 'An Introduction to X', '5 Tips for X', 'Overview of X', 'Deep Dive into X'.\n"
    "Slide 1 MUST employ a high-contrast pattern-interrupt formula:\n"
    "  1. Contrarian Thesis: 'Why [Common Practice] Fails at Scale', 'Why 90% of Teams Get [X] Wrong', 'Stop Doing [X]'\n"
    "  2. High-Stakes Friction: 'The Invisible Tax Costing Your Team 20h/Week', 'The Silent Latency Killer in Your Stack'\n"
    "  3. Mental Model Metaphor: '[X] is Not [Y]—It is [Z]', 'Treating [System] Like an OS, Not a Script'\n"
    "  4. Paradigm Shift: 'From Manual [Old Way] to Autonomous [New Way]', 'The Shift Nobody Saw Coming'\n"
    "Mandatory Slide 1 Requirements:\n"
    "- 'kicker': High-tension, uppercase problem tag (e.g. 'THE INVISIBLE TAX', 'ENGINEERING BOTTLENECK', 'PARADIGM SHIFT', 'THE FATAL FLAW').\n"
    "- 'title': Punchy, bold pattern-interrupt hook (max 8-10 words, 2 lines max).\n"
    "- 'subtitle': 1 clear, high-signal sentence establishing why this matters right now.\n\n"
)


def validate_and_normalize_deck(deck: Dict[str, Any]) -> List[str]:
    """Validate slide deck structure and enforce archetype limits and normalizations.
    Returns list of validation error strings (empty if valid).
    Mutates/normalizes missing archetype fields and bullets exceeding 100 characters.
    """
    slides = deck.get("slides", [])
    errors = []

    if len(slides) < 5 or len(slides) > 10:
        errors.append(f"Slide count must be between 5 and 10, got {len(slides)}")

    if not slides:
        return errors

    # Slide 1 must have no bullets (hook)
    slides[0]["bullets"] = []
    if "archetype" not in slides[0]:
        slides[0]["archetype"] = "hook_circuit"

    total = len(slides)
    for idx, slide in enumerate(slides):
        slide["n"] = idx + 1
        archetype = slide.get("archetype")

        # Set default archetype by position if unspecified
        if not archetype:
            if idx == 0:
                archetype = "hook_circuit"
            elif idx == 1:
                archetype = "comparison"
            elif idx == 2:
                archetype = "pipeline_steps"
            elif idx == 3:
                archetype = "multiplier_streams"
            elif idx == total - 1:
                archetype = "metric_grid_cta"
            else:
                archetype = "content_card"
            slide["archetype"] = archetype

        # Normalization per archetype
        if archetype == "hook_circuit":
            if not slide.get("circuit_nodes"):
                slide["circuit_nodes"] = [
                    {"badge": "Step 1", "title": "Raw Intake", "sub": "Raw Source"},
                    {"badge": "✓", "title": "Audit Gate", "sub": "Integrity Check"},
                    {"badge": "3x", "title": "Shipped", "sub": "Verified Output"},
                ]
            if not slide.get("kicker"):
                slide["kicker"] = "ENGINEERING BOTTLENECK SOLVED"
            if not slide.get("subtitle") and slide.get("notes"):
                slide["subtitle"] = slide["notes"]

        elif archetype == "comparison":
            if not slide.get("old_way"):
                bullets = slide.get("bullets", [])
                slide["old_way"] = {
                    "label": "THE OLD WAY",
                    "badge": "High Friction",
                    "points": bullets[:3] or ["Manual synthesis causes context tax", "Marketers lack technical depth", "Review cycles drag out"],
                }
            if not slide.get("new_way"):
                slide["new_way"] = {
                    "label": "THE OPTIMIZED MODEL",
                    "badge": "15 Mins Total",
                    "points": ["Record a 10m raw screen demo", "Deterministic parsing + audit", "Automated multichannel delivery"],
                }
            if not slide.get("kicker"):
                slide["kicker"] = "THE BOTTLENECK"

        elif archetype == "pipeline_steps":
            if not slide.get("steps"):
                bullets = slide.get("bullets", [])
                slide["steps"] = [
                    {"num": 1, "title": "Deterministic Extraction", "badge": "$0 Compute", "desc": bullets[0] if bullets else "Millisecond timestamped extraction.", "code": "whisper"},
                    {"num": 2, "title": "Guardrail Audit Gate", "badge": "Audit Check", "desc": bullets[1] if len(bullets) > 1 else "Evaluates integrity before content ships."},
                ]
            if not slide.get("warning_box"):
                slide["warning_box"] = {
                    "title": "The Safety Detour",
                    "desc": "If low quality is detected, the run blocks and opens an issue. Bad code never ships.",
                }
            if not slide.get("kicker"):
                slide["kicker"] = "AUTOMATED INTEGRITY"

        elif archetype == "multiplier_streams":
            if not slide.get("streams"):
                slide["streams"] = [
                    {"color": "teal", "title": "Social Carousel Deck", "badge": "1080x1350 PDF/PNG", "desc": "Structured 5-slide visual breakdown for LinkedIn & Instagram."},
                    {"color": "sky", "title": "Technical Blog Post", "badge": "Markdown + HTML", "desc": "Deep technical article with embedded vector diagrams and figures."},
                    {"color": "pink", "title": "Short-Form Video", "badge": "9:16 Video MP4", "desc": "Fast audio narration + synchronized scene frames + captions."},
                ]
            if not slide.get("kicker"):
                slide["kicker"] = "CREATE ONCE, PUBLISH EVERYWHERE"

        elif archetype == "metric_grid_cta":
            if not slide.get("metrics"):
                slide["metrics"] = [
                    {"val": "15m", "label": "Dev Screen Time", "sub": "90% Time Saved", "color": "stone-900"},
                    {"val": "< 3m", "label": "Pipeline Run", "sub": "Fully Autonomous", "color": "sky-600"},
                    {"val": "$0", "label": "Compute Spend", "sub": "Open Source", "color": "purple-600"},
                    {"val": "100%", "label": "First-Party Truth", "sub": "Zero Fluff", "color": "emerald-600"},
                ]
            if not slide.get("cta_box"):
                slide["cta_box"] = {
                    "title": "Don't ask engineers to become copywriters.",
                    "sub": "Automate the extraction. Guardrail the output.",
                }
            if not slide.get("kicker"):
                slide["kicker"] = "THE HARD NUMBERS"
            if not slide.get("notes"):
                slide["notes"] = "CTA"

        # Normalize any bullet strings for backward compatibility
        bullets = slide.get("bullets", [])
        if len(bullets) > 4:
            slide["bullets"] = bullets[:4]
        normalized_bullets = []
        for b in slide.get("bullets", []):
            b_str = str(b).strip()
            if len(b_str) > 100:
                b_str = b_str[:97] + "..."
            normalized_bullets.append(b_str)
        slide["bullets"] = normalized_bullets

    return errors


@registry.register("carousel_template", "classic")
class ClassicCarouselTemplate:
    """Classic educational carousel deck template in Modern Data 101 editorial aesthetic."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        channel = (opts.get("channel") or "instagram").lower()

        channel_tone_map = {
            "instagram": "Punchy, curiosity-driven hook. Use visual swipe cues (SWIPE ->, NEXT ->) and a shareable CTA (SHARE DECK).",
            "linkedin": "Strategic, executive-focused thought leadership hook. Use business ROI framing, professional terminology, and a discussion-sparking CTA.",
            "x": "High-density technical insight. Fast and concise takeaways, code references, and a bookmark/repost CTA.",
            "facebook": "Relatable problem framing. Highlight practical takeaways for teams and a community sharing CTA.",
        }
        tone_instruction = channel_tone_map.get(channel, channel_tone_map["instagram"])

        system = (
            "You are a principal tech editor and social content designer following the Modern Data 101 editorial standard.\n"
            "You turn technical ideas and transcripts into an authoritative 5-slide visual carousel deck.\n"
            f"TARGET CHANNEL: {channel.upper()}.\n"
            f"CHANNEL TONE GUIDELINE: {tone_instruction}\n\n"
            f"{HOOK_ENGINE_INSTRUCTION}"
            "SLIDE ARCHETYPES REQUIREMENT:\n"
            "Slide 1: 'hook_circuit' - A bold hook headline, kicker badge, sub-explainer, and 3-step connected circuit nodes.\n"
            "Slide 2: 'comparison' - The bottleneck contrast with an 'old_way' (failure points) vs 'new_way' (streamlined model).\n"
            "Slide 3: 'pipeline_steps' - Automated integrity steps with code pills and a safety detour alert.\n"
            "Slide 4: 'multiplier_streams' - 3 shippable asset stream cards (e.g. Carousel, Blog, Video).\n"
            "Slide 5: 'metric_grid_cta' - 4 quantitative metrics (2x2 grid) and a memorable takeaway CTA box.\n\n"
            "Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Deck Title",\n'
            '  "channel": "' + channel + '",\n'
            '  "template": "classic",\n'
            '  "slides": [\n'
            '    {\n'
            '      "n": 1,\n'
            '      "archetype": "hook_circuit",\n'
            '      "kicker": "KICKER TEXT",\n'
            '      "title": "Hook Headline",\n'
            '      "subtitle": "Clear explanatory subtitle",\n'
            '      "circuit_nodes": [\n'
            '        {"badge": "15m", "title": "Node 1", "sub": "Detail 1"},\n'
            '        {"badge": "✓", "title": "Node 2", "sub": "Detail 2"},\n'
            '        {"badge": "3x", "title": "Node 3", "sub": "Detail 3"}\n'
            '      ],\n'
            '      "bullets": [],\n'
            '      "notes": "Hook"\n'
            '    },\n'
            '    {\n'
            '      "n": 2,\n'
            '      "archetype": "comparison",\n'
            '      "kicker": "THE BOTTLENECK",\n'
            '      "title": "Why the Old Way Breaks",\n'
            '      "old_way": {"label": "THE OLD MODEL", "badge": "High Friction", "points": ["Point 1", "Point 2", "Point 3"]},\n'
            '      "new_way": {"label": "THE NEW MODEL", "badge": "15 Mins Total", "points": ["Point 1", "Point 2", "Point 3"]},\n'
            '      "bullets": ["Point 1", "Point 2"],\n'
            '      "notes": "Comparison"\n'
            '    },\n'
            '    {\n'
            '      "n": 3,\n'
            '      "archetype": "pipeline_steps",\n'
            '      "kicker": "AUTOMATED INTEGRITY",\n'
            '      "title": "The Step-by-Step Architecture",\n'
            '      "steps": [\n'
            '        {"num": 1, "title": "Step 1", "badge": "Tag 1", "desc": "Step 1 description", "code": "lib"},\n'
            '        {"num": 2, "title": "Step 2", "badge": "Tag 2", "desc": "Step 2 description", "code": ""}\n'
            '      ],\n'
            '      "warning_box": {"title": "Safety Detour", "desc": "Warning detail"},\n'
            '      "bullets": ["Step 1", "Step 2"],\n'
            '      "notes": "Process"\n'
            '    },\n'
            '    {\n'
            '      "n": 4,\n'
            '      "archetype": "multiplier_streams",\n'
            '      "kicker": "MULTIPLIER EFFECT",\n'
            '      "title": "1 Input -> 3 Shipped Assets",\n'
            '      "streams": [\n'
            '        {"color": "teal", "title": "Stream 1", "badge": "Format 1", "desc": "Desc 1"},\n'
            '        {"color": "sky", "title": "Stream 2", "badge": "Format 2", "desc": "Desc 2"},\n'
            '        {"color": "pink", "title": "Stream 3", "badge": "Format 3", "desc": "Desc 3"}\n'
            '      ],\n'
            '      "bullets": ["Stream 1", "Stream 2"],\n'
            '      "notes": "Outcomes"\n'
            '    },\n'
            '    {\n'
            '      "n": 5,\n'
            '      "archetype": "metric_grid_cta",\n'
            '      "kicker": "THE HARD NUMBERS",\n'
            '      "title": "The Measurable ROI",\n'
            '      "metrics": [\n'
            '        {"val": "15m", "label": "Time Spent", "sub": "Saved 90%"},\n'
            '        {"val": "< 3m", "label": "Pipeline", "sub": "Automated"},\n'
            '        {"val": "$0", "label": "Cost", "sub": "Open Source"},\n'
            '        {"val": "100%", "label": "Truth", "sub": "Zero Fluff"}\n'
            '      ],\n'
            '      "cta_box": {"title": "Takeaway headline", "sub": "Actionable rule"},\n'
            '      "bullets": ["Save and follow"],\n'
            '      "notes": "CTA"\n'
            '    }\n'
            '  ]\n'
            "}\n"
            "Do not include markdown code block formatting around the JSON."
        )
        instructions = template_body or f"Create a 5-slide Modern Data 101 editorial carousel tailored for {channel.upper()}."

        import re
        topic_target = (opts.get("topic") or "").strip()
        if not topic_target:
            m_top = re.search(r"#\s*PRIMARY TARGET TOPIC:\s*([^\n]+)", transcript)
            if m_top:
                topic_target = m_top.group(1).strip()

        topic_instruction = ""
        if topic_target:
            topic_instruction = (
                f"TARGET TOPIC: {topic_target}\n"
                f"MANDATORY REQUIREMENT: The entire 5-slide carousel MUST be strictly and directly focused on '{topic_target}'. "
                f"Slide 1 must be a compelling hook for '{topic_target}', Slide 2 the core dilemma/friction of '{topic_target}', "
                f"Slide 3 the technical mechanism, Slide 4 the architecture, and Slide 5 key takeaways/CTA for '{topic_target}'.\n\n"
            )

        user = (
            f"{instructions}\n\n"
            f"{topic_instruction}"
            f"SOURCE MATERIAL / RESEARCH CONTEXT:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and design a compelling editorial carousel deck about this subject for {channel.upper()}. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested archetype slides on this topic."
        )
        return system, user

    def validate(self, deck: Dict[str, Any]) -> List[str]:
        return validate_and_normalize_deck(deck)
