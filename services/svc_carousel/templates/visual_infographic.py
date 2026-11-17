"""Minimalist visual-first infographic carousel template (inspired by Anthropic / @claudeai).

Each slide features a self-explanatory visual diagram (step flow, comparison boxes,
matrix grid, circular loop, or pipeline funnel) with strictly 1-2 lines of high-signal
commentary underneath.
"""

from typing import Any, Dict, List, Tuple
from shared import registry
from services.svc_carousel.templates.classic import HOOK_ENGINE_INSTRUCTION


def validate_and_normalize_visual_deck(deck: Dict[str, Any]) -> List[str]:
    """Validate visual_infographic deck structure and normalize diagrams and summaries."""
    slides = deck.get("slides", [])
    errors = []

    if len(slides) < 5 or len(slides) > 7:
        errors.append(f"Visual infographic slide count must be between 5 and 7, got {len(slides)}")

    if not slides:
        return errors

    total = len(slides)
    for idx, slide in enumerate(slides):
        slide["n"] = idx + 1
        archetype = slide.get("archetype")

        if not archetype:
            if idx == 0:
                archetype = "hook_circuit"
            elif idx == total - 1 and slide.get("metrics"):
                archetype = "metric_grid_cta"
            else:
                archetype = "diagram_card"
            slide["archetype"] = archetype

        # Ensure kicker and title
        if not slide.get("kicker"):
            if idx == 0:
                slide["kicker"] = "PARADIGM SHIFT"
            elif idx == total - 1:
                slide["kicker"] = "CORE TAKEAWAY"
            else:
                slide["kicker"] = "SYSTEM ARCHITECTURE"

        if not slide.get("title"):
            slide["title"] = f"Slide {idx + 1}"

        # Normalize summary (strictly 1-2 lines, max 140 characters)
        summary = (slide.get("summary") or "").strip()
        if not summary:
            bullets = slide.get("bullets", [])
            if bullets:
                summary = " ".join(str(b).strip() for b in bullets[:2])
            elif slide.get("subtitle"):
                summary = str(slide.get("subtitle")).strip()
            elif slide.get("notes"):
                summary = str(slide.get("notes")).strip()
            else:
                summary = "Self-explanatory system diagram showing verified state progression."

        if len(summary) > 140:
            summary = summary[:137] + "..."
        slide["summary"] = summary

        # Normalization per archetype
        if archetype == "hook_circuit":
            slide["bullets"] = []
            if not slide.get("circuit_nodes"):
                slide["circuit_nodes"] = [
                    {"badge": "Step 1", "title": "Input Spec", "sub": "Raw Intent"},
                    {"badge": "✓", "title": "Verification", "sub": "Audit Loop"},
                    {"badge": "10x", "title": "Deployed", "sub": "Zero Friction"},
                ]
            if not slide.get("subtitle"):
                slide["subtitle"] = summary

        elif archetype == "diagram_card":
            diagram = slide.get("diagram")
            if not isinstance(diagram, dict) or not diagram.get("type"):
                # Default diagram type based on index
                if idx % 4 == 1:
                    diagram = {
                        "type": "comparison_boxes",
                        "left": {"label": "Without System", "badge": "High Friction", "points": ["Manual context handoffs", "Review cycles drag out", "Fragile scripts break"]},
                        "right": {"label": "With System", "badge": "Autonomous", "points": ["Deterministic audit gates", "Sub-second execution", "Continuous verification"]},
                    }
                elif idx % 4 == 2:
                    diagram = {
                        "type": "step_flow",
                        "nodes": [
                            {"step": "01", "label": "Extract", "sub": "Intent Parser"},
                            {"step": "02", "label": "Synthesize", "sub": "Multi-Agent Graph"},
                            {"step": "03", "label": "Verify", "sub": "Integrity Gate"},
                            {"step": "04", "label": "Ship", "sub": "Multi-Format"},
                        ],
                    }
                elif idx % 4 == 3:
                    diagram = {
                        "type": "matrix_grid",
                        "quadrants": [
                            {"label": "Short-Term Working Memory", "badge": "RAM", "desc": "Active attention cache window."},
                            {"label": "Long-Term Knowledge Store", "badge": "Disk", "desc": "Indexed vector embeddings + docs."},
                            {"label": "Verification Audit Gate", "badge": "CI/CD", "desc": "Deterministic assertions before deploy."},
                            {"label": "Shippable Deliverables", "badge": "Output", "desc": "Blog, carousel, and video streams."},
                        ],
                    }
                else:
                    diagram = {
                        "type": "loop_cycle",
                        "center_label": "Continuous Loop",
                        "nodes": [
                            {"step": "1", "label": "Act", "sub": "Agent Execution"},
                            {"step": "2", "label": "Observe", "sub": "State Verification"},
                            {"step": "3", "label": "Reflect", "sub": "Error Correction"},
                        ],
                    }
                slide["diagram"] = diagram

            # Slide bullets normalized
            slide["bullets"] = [slide["summary"]] if slide["summary"] else []

        elif archetype == "metric_grid_cta":
            if not slide.get("metrics"):
                slide["metrics"] = [
                    {"val": "10x", "label": "Velocity Gain", "sub": "Autonomous"},
                    {"val": "100%", "label": "First-Party Truth", "sub": "Zero Fluff"},
                    {"val": "< 3m", "label": "Pipeline Run", "sub": "Deterministic"},
                    {"val": "$0", "label": "Extra Overhead", "sub": "Self-Contained"},
                ]
            if not slide.get("cta_box"):
                slide["cta_box"] = {
                    "title": "Build systems, not manual checklists.",
                    "sub": "Save this deck and share with your engineering team.",
                }

    return errors


@registry.register("carousel_template", "visual_infographic")
class VisualInfographicCarouselTemplate:
    """Minimalist visual-first carousel template with self-explanatory diagrams and 1-2 line commentary."""

    def build_prompt(self, transcript: str, opts: Dict[str, Any], template_body: str = "") -> Tuple[str, str]:
        channel = (opts.get("channel") or "instagram").lower()

        system = (
            "You are a principal technical visual designer and editorial architect.\n"
            "You turn technical concepts and transcripts into a high-impact, minimalist 5 to 7 slide VISUAL INFOGRAPHIC carousel deck.\n"
            f"TARGET CHANNEL: {channel.upper()}.\n\n"
            f"{HOOK_ENGINE_INSTRUCTION}"
            "CORE VISUAL PHILOSOPHY (Anthropic / @claudeai minimalist style):\n"
            "- Each slide is visually dominated (~60% of card height) by a clean, self-explanatory technical infographic diagram.\n"
            "- Underneath the diagram, provide strictly 1 to 2 lines of commentary (field 'summary', max 140 characters). NO walls of text.\n"
            "- Slide 1 is a bold pattern-interrupt hook with connected circuit nodes.\n"
            "- Slides 2 to N-1 use archetype 'diagram_card' with a structured 'diagram' object.\n"
            "- Supported diagram types for 'diagram_card':\n"
            "    * 'step_flow': Sequential flow nodes (3-4 nodes with 'step', 'label', 'sub').\n"
            "    * 'comparison_boxes': Left vs Right contrast ('left' and 'right' objects with 'label', 'badge', 'points').\n"
            "    * 'matrix_grid': 2x2 grid ('quadrants' list of 4 items with 'label', 'badge', 'desc').\n"
            "    * 'loop_cycle': Compounding feedback loop ('center_label' and 'nodes' list of 3-4 loop steps).\n"
            "    * 'pipeline_funnel': Tiers of progressive refinement ('stages' list of 3-4 stages with 'tier', 'title', 'sub').\n"
            "- Slide N is either an authoritative metric grid CTA or a summarizing synthesis diagram with CTA.\n\n"
            "CRITICAL JSON FORMATTING: Do NOT include trailing commas before '}' or ']'. Do NOT add comments or markdown explanations. Always respond with pure valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Deck Title",\n'
            '  "channel": "' + channel + '",\n'
            '  "template": "visual_infographic",\n'
            '  "slides": [\n'
            '    {\n'
            '      "n": 1,\n'
            '      "archetype": "hook_circuit",\n'
            '      "kicker": "PARADIGM SHIFT",\n'
            '      "title": "Why 90% of Teams Waste LLM Context",\n'
            '      "subtitle": "Treating context windows like hard drives is the fastest way to pollute inference.",\n'
            '      "circuit_nodes": [\n'
            '        {"badge": "01", "title": "Token Intake", "sub": "Raw Context"},\n'
            '        {"badge": "✓", "title": "Pruning Gate", "sub": "Signal Filter"},\n'
            '        {"badge": "10x", "title": "Precision", "sub": "Low Latency"}\n'
            '      ],\n'
            '      "summary": "Treating context windows like hard drives is the fastest way to pollute inference.",\n'
            '      "bullets": []\n'
            '    },\n'
            '    {\n'
            '      "n": 2,\n'
            '      "archetype": "diagram_card",\n'
            '      "kicker": "COGNITIVE ARCHITECTURE",\n'
            '      "title": "Context is Working Memory, Not Disk Storage",\n'
            '      "diagram": {\n'
            '        "type": "comparison_boxes",\n'
            '        "left": {\n'
            '          "label": "The Storage Mindset (Broken)",\n'
            '          "badge": "High Noise",\n'
            '          "points": ["Stuffing entire docs into prompt", "Attention heads dilute over irrelevant tokens", "Latency and cost scale linearly"]\n'
            '        },\n'
            '        "right": {\n'
            '          "label": "The Processor Mindset (Optimized)",\n'
            '          "badge": "Zero Fluff",\n'
            '          "points": ["Context acts as ephemeral CPU cache", "RAG retrieves only active working set", "Sub-second deterministic responses"]\n'
            '        }\n'
            '      },\n'
            '      "summary": "Context windows behave like CPU RAM. Every superfluous token slows attention and degrades output fidelity.",\n'
            '      "bullets": []\n'
            '    },\n'
            '    {\n'
            '      "n": 3,\n'
            '      "archetype": "diagram_card",\n'
            '      "kicker": "PIPELINE MECHANISM",\n'
            '      "title": "The 4-Stage Context Distillation Loop",\n'
            '      "diagram": {\n'
            '        "type": "step_flow",\n'
            '        "nodes": [\n'
            '          {"step": "01", "label": "Ingest Intent", "sub": "Raw query"},\n'
            '          {"step": "02", "label": "Deterministic Filter", "sub": "Strip boilerplate"},\n'
            '          {"step": "03", "label": "Rank Working Set", "sub": "Semantic score"},\n'
            '          {"step": "04", "label": "Synthesize Output", "sub": "Precise execution"}\n'
            '        ]\n'
            '      },\n'
            '      "summary": "Filter aggressively at the gate before feeding tokens to the model attention heads.",\n'
            '      "bullets": []\n'
            '    },\n'
            '    {\n'
            '      "n": 4,\n'
            '      "archetype": "diagram_card",\n'
            '      "kicker": "MEMORY TOPOLOGY",\n'
            '      "title": "Working Memory vs Long-Term Knowledge",\n'
            '      "diagram": {\n'
            '        "type": "matrix_grid",\n'
            '        "quadrants": [\n'
            '          {"label": "Prompt Scratchpad", "badge": "Active RAM", "desc": "Immediate reasoning trace and current conversation state."},\n'
            '          {"label": "Vector Embedding Index", "badge": "Disk Storage", "desc": "Searchable archive of historical chunks and documentation."},\n'
            '          {"label": "Assertion Guardrails", "badge": "CI/CD Gate", "desc": "Deterministic validators blocking hallucinated schema fields."},\n'
            '          {"label": "Shippable Deliverables", "badge": "Outputs", "desc": "Deterministic code, validated posts, and production PRs."}\n'
            '        ]\n'
            '      },\n'
            '      "summary": "Keep reasoning traces ephemeral while persisting durable knowledge into indexed vector stores.",\n'
            '      "bullets": []\n'
            '    },\n'
            '    {\n'
            '      "n": 5,\n'
            '      "archetype": "diagram_card",\n'
            '      "kicker": "CONTINUOUS VERIFICATION",\n'
            '      "title": "The Self-Correcting Execution Cycle",\n'
            '      "diagram": {\n'
            '        "type": "loop_cycle",\n'
            '        "center_label": "Feedback Loop",\n'
            '        "nodes": [\n'
            '          {"step": "01", "label": "Agent Act", "sub": "Generate diff"},\n'
            '          {"step": "02", "label": "Test Observe", "sub": "Run pytest"},\n'
            '          {"step": "03", "label": "Reflect", "sub": "Fix failures"}\n'
            '        ]\n'
            '      },\n'
            '      "summary": "Never trust raw generation without a closed observation and auto-correction feedback loop.",\n'
            '      "bullets": []\n'
            '    },\n'
            '    {\n'
            '      "n": 6,\n'
            '      "archetype": "metric_grid_cta",\n'
            '      "kicker": "MEASURABLE IMPACT",\n'
            '      "title": "The Math of High-Signal Context",\n'
            '      "metrics": [\n'
            '        {"val": "85%", "label": "Token Reduction", "sub": "Filtered at gate"},\n'
            '        {"val": "3.4x", "label": "Inference Speed", "sub": "Sub-second TTFT"},\n'
            '        {"val": "$0", "label": "Wasted Tokens", "sub": "Zero Fluff"},\n'
            '        {"val": "99.2%", "label": "Output Accuracy", "sub": "Verified Gate"}\n'
            '      ],\n'
            '      "cta_box": {\n'
            '        "title": "Treat context like cache lines, not storage drives.",\n'
            '        "sub": "Save this deck and share with your engineering team."\n'
            '      },\n'
            '      "summary": "Optimize for token signal density over raw context length to maximize reasoning accuracy.",\n'
            '      "bullets": []\n'
            '    }\n'
            '  ]\n'
            "}\n"
            "Do not include markdown code block formatting around the JSON."
        )

        instructions = template_body or f"Create a 5 to 7 slide Visual Infographic carousel tailored for {channel.upper()}."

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
                f"MANDATORY REQUIREMENT: The entire visual infographic carousel MUST be strictly and directly focused on '{topic_target}'. "
                f"Every diagram (step_flow, comparison_boxes, matrix_grid, loop_cycle) and 1-2 line summary must directly illustrate '{topic_target}'.\n\n"
            )

        user = (
            f"{instructions}\n\n"
            f"{topic_instruction}"
            f"SOURCE MATERIAL / RESEARCH CONTEXT:\n{transcript}\n\n"
            f"IMPORTANT: Deeply explore and design a compelling visual-first infographic carousel deck about this subject for {channel.upper()}. "
            f"Do NOT meta-comment on the source material or mention transcripts; directly produce the requested visual diagrams on this topic."
        )
        return system, user

    def validate(self, deck: Dict[str, Any]) -> List[str]:
        return validate_and_normalize_visual_deck(deck)
