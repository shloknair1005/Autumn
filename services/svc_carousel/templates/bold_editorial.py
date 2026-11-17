"""Bold Editorial Playbook carousel template (Neel Sikdar / High-Impact Executive Editorial style).

Produces high-contrast, publication-grade carousel decks (1080x1350 / 4:5 ratio) using:
- Ultra-condensed bold uppercase typography
- Signature solid crimson red highlight boxes with white text
- Warm editorial ivory/newsprint background (#FAF7F2)
- Distinct slide archetypes:
  1. editorial_hook: Multi-tier headline with red boxed keyword, brand badge, anchor KPI, and hero graphic.
  2. vertical_journey: Continuous vertical spine with alternating red/black milestone badges ending in a green checkmark.
  3. proof_matrix: Two-column "Show This, Not That" (Skill/Concept -> Red Arrow -> Concrete Evidence) with a bottom punchline banner.
  4. playbook_framework: 3-4 structured pillar cards with red highlight tags and execution principles.
  5. editorial_cta: Save/bookmark callout, key thesis takeaways, and author signature.
"""

from typing import Any, Dict, List, Optional, Tuple
from shared import registry
from services.svc_carousel.templates.classic import HOOK_ENGINE_INSTRUCTION


SUPPORTED_EDITORIAL_ARCHETYPES = [
    "editorial_hook",
    "vertical_journey",
    "proof_matrix",
    "playbook_framework",
    "editorial_cta",
]


def validate_and_normalize_bold_editorial_deck(deck: Dict[str, Any]) -> List[str]:
    """Validate and normalize a Bold Editorial deck, ensuring robust schemas and defensive fallbacks."""
    slides = deck.get("slides", [])
    errors = []

    if not slides:
        slides = [{}]
        deck["slides"] = slides

    total = len(slides)
    title = (deck.get("title") or "Executive Strategy Playbook").strip()

    for idx, slide in enumerate(slides):
        slide["n"] = idx + 1
        archetype = slide.get("archetype")

        # Assign default archetype by slide position if missing or unsupported
        if archetype not in SUPPORTED_EDITORIAL_ARCHETYPES:
            if idx == 0:
                archetype = "editorial_hook"
            elif idx == 1:
                archetype = "vertical_journey"
            elif idx == 2:
                archetype = "proof_matrix"
            elif idx == total - 1:
                archetype = "editorial_cta"
            else:
                archetype = "playbook_framework"
        slide["archetype"] = archetype

        # 1. EDITORIAL HOOK (Cover)
        if archetype == "editorial_hook":
            if not slide.get("headline_pre"):
                slide["headline_pre"] = "HOW TO"
            if not slide.get("headline_accent"):
                slide["headline_accent"] = "MASTER"
            if not slide.get("boxed_keyword"):
                slide["boxed_keyword"] = "SYSTEM DESIGN"
            if not slide.get("kicker"):
                slide["kicker"] = "EXECUTIVE PLAYBOOK"
            if not slide.get("anchor_stat"):
                slide["anchor_stat"] = {"label": "IMPACT MULTIPLIER:", "value": "10X VELOCITY"}

        # 2. VERTICAL JOURNEY (Roadmap / Process)
        elif archetype == "vertical_journey":
            if not slide.get("headline_pre"):
                slide["headline_pre"] = title.split(":")[0].upper() if ":" in title else "EXECUTION"
            if not slide.get("boxed_keyword"):
                slide["boxed_keyword"] = "ROADMAP"
            milestones = slide.get("milestones", [])
            if not milestones or not isinstance(milestones, list):
                slide["milestones"] = [
                    {"num": "01", "title": "Diagnostic & Alignment", "desc": "Audit bottlenecks and isolate the core constraint."},
                    {"num": "02", "title": "Architecture Contract", "desc": "Define explicit schema contracts and boundary protocols."},
                    {"num": "03", "title": "Automated Guardrails", "desc": "Establish deterministic testing gates before rollout."},
                    {"num": "04", "title": "Production Deployment", "desc": "Phased rollout with real-time observability telemetry."},
                ]
            if not slide.get("final_milestone"):
                slide["final_milestone"] = {"title": "Autonomous Operation", "badge": "check"}

        # 3. PROOF MATRIX (Show Proof, Not Traits / 2-Column)
        elif archetype == "proof_matrix":
            if not slide.get("headline_pre"):
                slide["headline_pre"] = "SHOW"
            if not slide.get("boxed_keyword"):
                slide["boxed_keyword"] = "PROOF,"
            if not slide.get("headline_post"):
                slide["headline_post"] = "NOT TRAITS."
            if not slide.get("left_col_title"):
                slide["left_col_title"] = "SKILL"
            if not slide.get("right_col_title"):
                slide["right_col_title"] = "WHAT TO SHOW"
            rows = slide.get("rows", [])
            if not rows or not isinstance(rows, list):
                slide["rows"] = [
                    {"left": "Strategic Clarity", "right": "A deliberate trade-off where you rejected an easy win"},
                    {"left": "Technical Depth", "right": "A system bottleneck you diagnosed and resolved under load"},
                    {"left": "Execution Rigor", "right": "A rollout delivered on time with zero production incidents"},
                    {"left": "Ownership & Impact", "right": "A metric that moved permanently because of your intervention"},
                ]
            if not slide.get("bottom_punchline"):
                slide["bottom_punchline"] = "BRING ONE CONCRETE ARTIFACT FOR EACH."

        # 4. PLAYBOOK FRAMEWORK (Pillar Deep-Dive)
        elif archetype == "playbook_framework":
            if not slide.get("kicker"):
                slide["kicker"] = "CORE PILLARS"
            if not slide.get("title"):
                slide["title"] = "The Architecture Principles"
            pillars = slide.get("pillars", [])
            if not pillars or not isinstance(pillars, list):
                slide["pillars"] = [
                    {"num": "01", "title": "Decoupled Boundaries", "desc": "Isolate failure domains so one crash cannot cascade."},
                    {"num": "02", "title": "Asynchronous Buffers", "desc": "Absorb spikes with durable queues rather than synchronous threads."},
                    {"num": "03", "title": "Deterministic Telemetry", "desc": "Instrument every boundary with latency and error metrics."},
                ]

        # 5. EDITORIAL CTA (Summary / Outro)
        elif archetype == "editorial_cta":
            if not slide.get("headline_pre"):
                slide["headline_pre"] = "SAVE THIS"
            if not slide.get("boxed_keyword"):
                slide["boxed_keyword"] = "PLAYBOOK"
            if not slide.get("summary_points"):
                slide["summary_points"] = [
                    "Focus on proof and artifacts, never vague assertions.",
                    "Build structured processes with clear terminal gates.",
                    "Document trade-offs clearly before executing changes.",
                ]
            if not slide.get("call_to_action"):
                slide["call_to_action"] = "Follow for weekly high-signal architecture breakdowns."

    return errors


@registry.register("carousel_template", "bold_editorial")
class BoldEditorialCarouselTemplate:
    """Bold Editorial Playbook carousel template (Neel Sikdar style)."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        channel = (opts.get("channel") or "linkedin").lower()
        topic_target = (opts.get("topic") or "").strip()

        system = (
            "You are a premier executive content strategist and visual editorial director.\n"
            "You turn technical transcripts and business topics into a high-impact, visual-editorial 5 to 7 slide carousel deck (1080x1350 / 4:5 ratio).\n"
            f"TARGET CHANNEL: {channel.upper()}.\n\n"
            f"{HOOK_ENGINE_INSTRUCTION}"
            "EDITORIAL DESIGN DNA (NEEL SIKDAR STYLE):\n"
            "1. Ultra-condensed bold uppercase headlines with tight impact.\n"
            "2. Signature solid crimson red highlight boxes with white text for key high-signal phrases (e.g. [PROOF], [INTERVIEW PROCESS], [PRODUCT MANAGER]).\n"
            "3. Warm editorial ivory/newsprint background with dark charcoal text.\n"
            "4. Highly structured visual models:\n"
            "   - 'editorial_hook': Cover slide with multi-tier title, red boxed keyword, optional company/brand badge, and huge anchor stat (e.g. AVERAGE SALARY: ₹29-45 LPA or 10X VELOCITY).\n"
            "   - 'vertical_journey': Vertical timeline roadmap with 5-7 numbered milestone badges (01, 02...) leading to a terminal checkmark badge ('Final offer' or 'Production Success').\n"
            "   - 'proof_matrix': High-contrast 2-column table ('Show Proof, Not Traits') mapping concepts/skills -> red arrow -> concrete proof actions, finishing with an authoritative bottom punchline.\n"
            "   - 'playbook_framework': 3-4 numbered pillar cards diving into core evaluation or architectural principles.\n"
            "   - 'editorial_cta': Outro summary slide with save prompt and core takeaways.\n\n"
            "CRITICAL JSON FORMATTING: Do NOT include trailing commas. Respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Topic Strategy Playbook",\n'
            '  "channel": "' + channel + '",\n'
            '  "template": "bold_editorial",\n'
            '  "slides": [\n'
            '    {\n'
            '      "n": 1,\n'
            '      "archetype": "editorial_hook",\n'
            '      "headline_pre": "HOW TO",\n'
            '      "headline_accent": "GET HIRED",\n'
            '      "brand_badge": {"name": "Razorpay", "color": "navy"},\n'
            '      "headline_post": "AS A",\n'
            '      "boxed_keyword": "PRODUCT MANAGER",\n'
            '      "kicker": "INTERVIEW CHEAT SHEET",\n'
            '      "anchor_stat": {"label": "AVERAGE SALARY:", "value": "₹29-45 LPA"},\n'
            '      "hero_badge": "POS Terminal"\n'
            '    },\n'
            '    {\n'
            '      "n": 2,\n'
            '      "archetype": "vertical_journey",\n'
            '      "headline_pre": "RAZORPAY",\n'
            '      "boxed_keyword": "INTERVIEW PROCESS",\n'
            '      "milestones": [\n'
            '        {"num": "01", "title": "Exploratory HR call", "desc": "Your background, motivation and role fit."},\n'
            '        {"num": "02", "title": "Problem solving / Product thinking", "desc": "Structure an ambiguous problem under time pressure."},\n'
            '        {"num": "03", "title": "Take-home assignment", "desc": "Turn high-level thinking into a concrete recommendation doc."},\n'
            '        {"num": "04", "title": "Technical round", "desc": "Explain systems, constraints, APIs, and trade-offs."},\n'
            '        {"num": "05", "title": "Hiring manager & leadership", "desc": "Discuss past decisions, ownership, and measurable impact."},\n'
            '        {"num": "06", "title": "Culture fit", "desc": "Cross-functional collaboration and conflict resolution."}\n'
            '      ],\n'
            '      "final_milestone": {"title": "Final offer", "badge": "check"}\n'
            '    },\n'
            '    {\n'
            '      "n": 3,\n'
            '      "archetype": "proof_matrix",\n'
            '      "headline_pre": "SHOW",\n'
            '      "boxed_keyword": "PROOF,",\n'
            '      "headline_post": "NOT TRAITS.",\n'
            '      "left_col_title": "SKILL",\n'
            '      "right_col_title": "WHAT TO SHOW",\n'
            '      "rows": [\n'
            '        {"left": "Product sense", "right": "A user problem you prioritised with trade-offs"},\n'
            '        {"left": "Product strategy", "right": "A bet you chose and what you deliberately left out"},\n'
            '        {"left": "Business acumen", "right": "A decision balancing customer value and cost"},\n'
            '        {"left": "Technical grounding", "right": "A system and its constraints you deeply understand"},\n'
            '        {"left": "AI proficiency", "right": "A real model use case you tested and evaluated"}\n'
            '      ],\n'
            '      "bottom_punchline": "BRING ONE REAL EXAMPLE FOR EACH."\n'
            '    },\n'
            '    {\n'
            '      "n": 4,\n'
            '      "archetype": "playbook_framework",\n'
            '      "kicker": "EVALUATION GATES",\n'
            '      "title": "The 3 Non-Negotiable Filters",\n'
            '      "pillars": [\n'
            '        {"num": "01", "title": "Ambiguity Structuring", "desc": "Deconstruct fuzzy requirements into verifiable hypotheses before writing code."},\n'
            '        {"num": "02", "title": "Trade-off Ownership", "desc": "Every architectural choice has a cost; articulate what you are sacrificing."},\n'
            '        {"num": "03", "title": "Pragmatic Velocity", "desc": "Bias toward production-ready incremental drops over theoretical grand redesigns."}\n'
            '      ]\n'
            '    },\n'
            '    {\n'
            '      "n": 5,\n'
            '      "archetype": "editorial_cta",\n'
            '      "headline_pre": "SAVE THIS",\n'
            '      "boxed_keyword": "CHEAT SHEET",\n'
            '      "summary_points": [\n'
            '        "Ground every claim in concrete past artifacts, not buzzwords.",\n'
            '        "Master the 6-stage evaluation loop from HR call to final offer.",\n'
            '        "Prioritize user problem clarity before proposing technology solutions."\n'
            '      ],\n'
            '      "call_to_action": "Follow for weekly practical blueprints and product interview tear-sheets."\n'
            '    }\n'
            '  ]\n'
            "}\n"
            "Do NOT include markdown formatting tags around the JSON."
        )

        instructions = template_body or f"Create a comprehensive 5-7 slide Bold Editorial Playbook carousel deck for {channel.upper()}."
        topic_clause = f"TARGET TOPIC: {topic_target}\n" if topic_target else ""

        user = (
            f"{instructions}\n\n"
            f"{topic_clause}"
            f"SOURCE MATERIAL / RESEARCH CONTEXT:\n{transcript}\n\n"
            f"Produce an authentic 5-7 slide Bold Editorial Playbook for {channel.upper()} strictly adhering to the schema."
        )
        return system, user

    def validate(self, deck: Dict[str, Any]) -> List[str]:
        return validate_and_normalize_bold_editorial_deck(deck)
