"""HTML generator for Modern Data 101 editorial social media carousels."""

import html
import re
from typing import Any, Dict, List, Optional


def _escape(val: Any) -> str:
    """Escape HTML characters."""
    return html.escape(str(val or ""))


def apply_element_positions_to_slide_html(
    content_html: str,
    element_positions: Optional[Dict[str, Any]],
) -> str:
    """Inject custom drag-and-drop position coordinates into slide element tags."""
    if not element_positions or not isinstance(element_positions, dict):
        return content_html

    result = content_html
    for field_id, pos in element_positions.items():
        if not isinstance(pos, dict) or "x" not in pos or "y" not in pos:
            continue
        try:
            x = float(pos["x"])
            y = float(pos["y"])
        except (ValueError, TypeError):
            continue

        matched = False
        # 1. Check sub-indexed fields: e.g. bullets_0, bullet_0, milestone_0
        sub_m = re.match(r'^([a-zA-Z0-9_\-]+)[_\-:](\d+)$', str(field_id))
        if sub_m:
            base_f = sub_m.group(1)
            sub_i = sub_m.group(2)
            pattern_sub = re.compile(rf'(<[a-zA-Z0-9]+[^>]*data-field=["\']{re.escape(base_f)}["\'][^>]*data-sub-idx=["\']{sub_i}["\'][^>]*)>', re.IGNORECASE)
            m_sub = pattern_sub.search(result)
            if not m_sub and base_f.endswith("s"):
                pattern_sub2 = re.compile(rf'(<[a-zA-Z0-9]+[^>]*data-field=["\']{re.escape(base_f[:-1])}["\'][^>]*data-sub-idx=["\']{sub_i}["\'][^>]*)>', re.IGNORECASE)
                m_sub = pattern_sub2.search(result)
            if m_sub:
                tag_open = m_sub.group(1)
                new_tag = re.sub(r'class=["\']([^"\']*)["\']', rf'class="custom-drag-positioned \1"', tag_open)
                if 'class=' not in new_tag:
                    new_tag += ' class="custom-drag-positioned"'
                new_tag = re.sub(r'style=["\']([^"\']*)["\']', rf'style="position: absolute !important; left: {x:.2f}% !important; top: {y:.2f}% !important; margin: 0 !important; z-index: 25 !important; max-width: 90% !important; \1"', new_tag)
                if 'style=' not in new_tag:
                    new_tag += f' style="position: absolute !important; left: {x:.2f}% !important; top: {y:.2f}% !important; margin: 0 !important; z-index: 25 !important; max-width: 90% !important;"'
                new_tag += f' data-pos-x="{x:.2f}" data-pos-y="{y:.2f}"'
                result = result[:m_sub.start()] + new_tag + ">" + result[m_sub.end():]
                matched = True

        if not matched:
            # 2. Look for exact data-field
            pattern_df = re.compile(rf'(<[a-zA-Z0-9]+[^>]*data-field=["\']{re.escape(str(field_id))}["\'][^>]*)>', re.IGNORECASE)
            match = pattern_df.search(result)
            if match:
                tag_open = match.group(1)
                new_tag = re.sub(r'class=["\']([^"\']*)["\']', rf'class="custom-drag-positioned \1"', tag_open)
                if 'class=' not in new_tag:
                    new_tag += ' class="custom-drag-positioned"'
                new_tag = re.sub(r'style=["\']([^"\']*)["\']', rf'style="position: absolute !important; left: {x:.2f}% !important; top: {y:.2f}% !important; margin: 0 !important; z-index: 25 !important; max-width: 90% !important; \1"', new_tag)
                if 'style=' not in new_tag:
                    new_tag += f' style="position: absolute !important; left: {x:.2f}% !important; top: {y:.2f}% !important; margin: 0 !important; z-index: 25 !important; max-width: 90% !important;"'
                new_tag += f' data-pos-x="{x:.2f}" data-pos-y="{y:.2f}"'
                result = result[:match.start()] + new_tag + ">" + result[match.end():]
            else:
                # 3. Look for id="{field_id}"
                pattern_id = re.compile(rf'(<[a-zA-Z0-9]+[^>]*id=["\']{re.escape(str(field_id))}["\'][^>]*)>', re.IGNORECASE)
                match_id = pattern_id.search(result)
                if match_id:
                    tag_open = match_id.group(1)
                    new_tag = re.sub(r'class=["\']([^"\']*)["\']', rf'class="custom-drag-positioned \1"', tag_open)
                    if 'class=' not in new_tag:
                        new_tag += ' class="custom-drag-positioned"'
                    new_tag = re.sub(r'style=["\']([^"\']*)["\']', rf'style="position: absolute !important; left: {x:.2f}% !important; top: {y:.2f}% !important; margin: 0 !important; z-index: 25 !important; max-width: 90% !important; \1"', new_tag)
                    if 'style=' not in new_tag:
                        new_tag += f' style="position: absolute !important; left: {x:.2f}% !important; top: {y:.2f}% !important; margin: 0 !important; z-index: 25 !important; max-width: 90% !important;"'
                    new_tag += f' data-pos-x="{x:.2f}" data-pos-y="{y:.2f}"'
                    result = result[:match_id.start()] + new_tag + ">" + result[match_id.end():]

    return result


def get_channel_specs(channel: str) -> Dict[str, Any]:
    """Return aspect ratio, pixel dimensions, and CSS dimensions for a channel."""
    ch = (channel or "instagram").lower()
    specs = {
        "instagram": {
            "name": "Instagram",
            "ratio": "4:5",
            "pixels": "1080x1350",
            "css_w": "432px",
            "css_h": "540px",
            "scale": 2.5,
            "cta_action": "♥ SHARE DECK",
            "swipe_cue": "SWIPE &rarr;",
        },
        "linkedin": {
            "name": "LinkedIn",
            "ratio": "4:5",
            "pixels": "1080x1350",
            "css_w": "432px",
            "css_h": "540px",
            "scale": 2.5,
            "cta_action": "DISCUSS &rarr;",
            "swipe_cue": "NEXT &rarr;",
        },
        "x": {
            "name": "X / Twitter",
            "ratio": "16:9",
            "pixels": "1200x675",
            "css_w": "600px",
            "css_h": "338px",
            "scale": 2.0,
            "cta_action": "BOOKMARK POST",
            "swipe_cue": "NEXT &rarr;",
        },
        "facebook": {
            "name": "Facebook",
            "ratio": "1:1",
            "pixels": "1080x1080",
            "css_w": "450px",
            "css_h": "450px",
            "scale": 2.4,
            "cta_action": "SHARE WITH TEAM",
            "swipe_cue": "NEXT &rarr;",
        },
    }
    return specs.get(ch, specs["instagram"])


def _render_hook_circuit(slide: Dict[str, Any], brand_cat: str, brand_series: str, counter: str, swipe_cue: str) -> str:
    kicker = _escape(slide.get("kicker") or "EXECUTIVE BLUEPRINT")
    title = _escape(slide.get("title") or slide.get("headline") or "The Architecture of Modern Systems")
    subtitle = _escape(slide.get("subtitle") or slide.get("notes") or "A breakdown of scalable engineering principles and zero-friction execution.")
    nodes = slide.get("circuit_nodes") or [
        {"badge": "Step 1", "title": "Raw Intake", "sub": "Raw Source"},
        {"badge": "✓", "title": "Audit Gate", "sub": "Integrity Check"},
        {"badge": "3x", "title": "Shipped", "sub": "Verified Output"},
    ]

    nodes_html = []
    for idx, node in enumerate(nodes[:3]):
        badge = _escape(node.get("badge") or f"0{idx+1}")
        n_title = _escape(node.get("title") or f"Phase {idx+1}")
        n_sub = _escape(node.get("sub") or "")
        color_class = "sky" if idx == 0 else ("emerald" if idx == 1 else "purple")
        nodes_html.append(f"""
          <div class="text-center z-10 flex-1">
            <div class="w-10 h-10 rounded-lg bg-{color_class}-100 border border-{color_class}-300 flex items-center justify-center text-{color_class}-700 font-bold text-sm mx-auto shadow-sm" data-field="circuit_node_badge" data-sub-idx="{idx}">{badge}</div>
            <div class="text-[10px] font-bold text-stone-800 mt-1.5" data-field="circuit_node_title" data-sub-idx="{idx}">{n_title}</div>
            <div class="text-[8.5px] text-stone-500" data-field="circuit_node_sub" data-sub-idx="{idx}">{n_sub}</div>
          </div>
        """)
        if idx < min(len(nodes), 3) - 1:
            line_color = "sky-300" if idx == 0 else "emerald-300"
            nodes_html.append(f'<div class="flex-1 h-0.5 bg-{line_color} mx-1 -mt-4"></div>')

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-4">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-rose-600 mb-2" data-field="kicker">{kicker}</div>
        <h2 class="text-[25px] font-extrabold text-stone-900 leading-[1.2] tracking-tight" data-field="headline">{title}</h2>
        <p class="text-[13px] text-stone-600 font-normal mt-2.5 leading-relaxed" data-field="subtitle">{subtitle}</p>
      </div>

      <div class="my-auto py-2">
        <div class="bg-white border border-[#E7E4DD] rounded-xl p-3.5 shadow-sm">
          <div class="text-[10px] font-bold text-stone-400 uppercase tracking-widest mb-2.5">CORE WORKFLOW</div>
          <div class="flex items-center justify-between relative">
            {"".join(nodes_html)}
          </div>
        </div>
      </div>

      <div class="border-t border-[#E7E4DD] pt-3 flex items-center justify-between text-stone-500 text-[11px] font-semibold">
        <span>{brand_series}</span>
        <span class="text-sky-700 font-bold flex items-center gap-1">{swipe_cue}</span>
      </div>
    """


def _render_comparison(slide: Dict[str, Any], brand_cat: str, counter: str, swipe_cue: str) -> str:
    kicker = _escape(slide.get("kicker") or "THE BOTTLENECK")
    title = _escape(slide.get("title") or slide.get("headline") or "Solving The Engineering Bottleneck")
    old_way = slide.get("old_way") or {
        "label": "THE OLD WAY",
        "badge": "High Friction",
        "points": ["Engineers suffer from blank-page syndrome", "Marketers lack technical depth", "Context switching burns time"],
    }
    new_way = slide.get("new_way") or {
        "label": "THE NEW COPE MODEL",
        "badge": "15 Mins Total",
        "points": ["Record a 10m raw demo or outline", "Automated extraction and audit", "Git push: developer involvement done"],
    }

    old_bullets = "".join([f'<li data-field="old_way_point" data-sub-idx="{p_idx}">&bull; {_escape(p)}</li>' for p_idx, p in enumerate(old_way.get("points", [])[:3])])
    new_bullets = "".join([f'<li data-field="new_way_point" data-sub-idx="{p_idx}">&bull; {_escape(p)}</li>' for p_idx, p in enumerate(new_way.get("points", [])[:3])])

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-3">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-stone-500 mb-1" data-field="kicker">{kicker}</div>
        <h2 class="text-[22px] font-extrabold text-stone-900 leading-tight tracking-tight" data-field="headline">{title}</h2>
      </div>

      <div class="space-y-2.5 my-auto">
        <div class="bg-rose-50/70 border border-rose-200 rounded-xl p-3">
          <div class="flex items-center justify-between mb-1.5">
            <span class="text-[11px] font-extrabold text-rose-700 uppercase tracking-wide" data-field="old_way_label">&#10007; {_escape(old_way.get('label'))}</span>
            <span class="text-[10px] font-bold text-rose-600 bg-rose-100 px-2 py-0.5 rounded" data-field="old_way_badge">{_escape(old_way.get('badge'))}</span>
          </div>
          <ul class="text-[11px] text-rose-950 space-y-1">
            {old_bullets}
          </ul>
        </div>

        <div class="bg-emerald-50/80 border border-emerald-200 rounded-xl p-3">
          <div class="flex items-center justify-between mb-1.5">
            <span class="text-[11px] font-extrabold text-emerald-800 uppercase tracking-wide" data-field="new_way_label">&#10003; {_escape(new_way.get('label'))}</span>
            <span class="text-[10px] font-bold text-emerald-700 bg-emerald-100 px-2 py-0.5 rounded" data-field="new_way_badge">{_escape(new_way.get('badge'))}</span>
          </div>
          <ul class="text-[11px] text-emerald-950 space-y-1">
            {new_bullets}
          </ul>
        </div>
      </div>

      <div class="border-t border-[#E7E4DD] pt-3 flex items-center justify-between text-stone-500 text-[11px] font-semibold">
        <span>Strategic Efficiency</span>
        <span class="text-sky-700 font-bold flex items-center gap-1">{swipe_cue}</span>
      </div>
    """


def _render_pipeline_steps(slide: Dict[str, Any], brand_cat: str, counter: str, swipe_cue: str) -> str:
    kicker = _escape(slide.get("kicker") or "AUTOMATED INTEGRITY")
    title = _escape(slide.get("title") or slide.get("headline") or "The Guardrail Gate: Zero AI Fluff")
    steps = slide.get("steps") or [
        {"num": 1, "title": "Deterministic Extraction", "badge": "$0 Compute", "desc": "Local speech transcription and timestamped high-res frame capture.", "code": "faster-whisper"},
        {"num": 2, "title": "Guardrail Audit Gate", "badge": "AI Reviewer", "desc": "Audits logic against company standards before marketing copy is synthesized."},
    ]
    warning_box = slide.get("warning_box") or {
        "title": "The Safety Detour",
        "desc": "If low quality is detected, the run blocks and opens an issue. Bad code never ships.",
    }

    steps_html = []
    for stp_idx, stp in enumerate(steps[:2]):
        s_num = stp.get("num", 1)
        s_title = _escape(stp.get("title", f"Step {s_num}"))
        s_badge = _escape(stp.get("badge", "Verified"))
        s_desc = _escape(stp.get("desc", ""))
        code_tag = f'<code class="font-mono-code text-stone-800 bg-stone-100 px-1 rounded">{_escape(stp["code"])}</code> ' if stp.get("code") else ""
        card_class = "bg-white border-[#E7E4DD]" if s_num == 1 else "bg-emerald-50/70 border-emerald-300"
        badge_class = "text-sky-700 bg-sky-50 border border-sky-200" if s_num == 1 else "text-emerald-700 bg-emerald-100"
        steps_html.append(f"""
          <div class="{card_class} border rounded-xl p-3 shadow-sm">
            <div class="flex items-center justify-between text-[11.5px] font-bold text-stone-900">
              <span data-field="step_title" data-sub-idx="{stp_idx}">{s_num}. {s_title}</span>
              <span class="text-[9.5px] font-mono {badge_class} px-1.5 py-0.5 rounded" data-field="step_badge" data-sub-idx="{stp_idx}">{s_badge}</span>
            </div>
            <p class="text-[10.5px] text-stone-600 mt-1" data-field="step_desc" data-sub-idx="{stp_idx}">{code_tag}{s_desc}</p>
          </div>
        """)

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-3">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-emerald-600 mb-1" data-field="kicker">{kicker}</div>
        <h2 class="text-[22px] font-extrabold text-stone-900 leading-tight tracking-tight" data-field="headline">{title}</h2>
      </div>

      <div class="space-y-2 my-auto">
        {"".join(steps_html)}
        <div class="bg-rose-50/80 border border-rose-200 rounded-xl p-2.5">
          <div class="text-[10.5px] font-bold text-rose-800" data-field="warning_title">&#9888; {_escape(warning_box.get('title'))}:</div>
          <p class="text-[10px] text-rose-900 mt-0.5" data-field="warning_desc">{_escape(warning_box.get('desc'))}</p>
        </div>
      </div>

      <div class="border-t border-[#E7E4DD] pt-3 flex items-center justify-between text-stone-500 text-[11px] font-semibold">
        <span>Deterministic Architecture</span>
        <span class="text-sky-700 font-bold flex items-center gap-1">{swipe_cue}</span>
      </div>
    """


def _render_multiplier_streams(slide: Dict[str, Any], brand_cat: str, counter: str, swipe_cue: str) -> str:
    kicker = _escape(slide.get("kicker") or "MULTIPLIER EFFECT")
    title = _escape(slide.get("title") or slide.get("headline") or "1 Input Drop &rarr; 3 Verified Asset Streams")
    streams = slide.get("streams") or [
        {"color": "teal", "title": "Social Carousel Deck", "badge": "PDF / PNG", "desc": "Structured 5-slide breakdown: Problem &rarr; Fix &rarr; Real metrics &rarr; Takeaways."},
        {"color": "sky", "title": "Long-Form Tech Blog", "badge": "Markdown + HTML", "desc": "Deep technical article with embedded high-res infographics and diagrams."},
        {"color": "pink", "title": "60-Second Video Reel", "badge": "9:16 Video MP4", "desc": "TTS narration + high-contrast visual scene cards + burnt captions."},
    ]

    boxes_html = []
    for st_idx, st in enumerate(streams[:3]):
        color = st.get("color", "teal")
        b_title = _escape(st.get("title", "Asset Stream"))
        b_badge = _escape(st.get("badge", "Deliverable"))
        b_desc = _escape(st.get("desc", ""))
        boxes_html.append(f"""
          <div class="bg-{color}-50/80 border border-{color}-200 rounded-xl p-3">
            <div class="flex items-center justify-between text-[11.5px] font-bold text-{color}-900">
              <span data-field="stream_title" data-sub-idx="{st_idx}">&#9642; {b_title}</span>
              <span class="text-[9.5px] font-semibold text-{color}-700" data-field="stream_badge" data-sub-idx="{st_idx}">{b_badge}</span>
            </div>
            <p class="text-[10.5px] text-{color}-950 mt-1" data-field="stream_desc" data-sub-idx="{st_idx}">{b_desc}</p>
          </div>
        """)

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-3">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-purple-600 mb-1" data-field="kicker">{kicker}</div>
        <h2 class="text-[22px] font-extrabold text-stone-900 leading-tight tracking-tight" data-field="headline">{title}</h2>
      </div>

      <div class="space-y-2 my-auto">
        {"".join(boxes_html)}
      </div>

      <div class="border-t border-[#E7E4DD] pt-3 flex items-center justify-between text-stone-500 text-[11px] font-semibold">
        <span>High-Cadence Repurposing</span>
        <span class="text-sky-700 font-bold flex items-center gap-1">{swipe_cue}</span>
      </div>
    """


def _render_metric_grid_cta(slide: Dict[str, Any], brand_cat: str, brand_handle: str, counter: str, cta_action: str) -> str:
    kicker = _escape(slide.get("kicker") or "ENGINEERING ROI")
    title = _escape(slide.get("title") or slide.get("headline") or "The Math of Zero-Friction Content Engine")
    metrics = slide.get("metrics") or [
        {"val": "15m", "label": "Dev Time", "sub": "90% Time Saved", "color": "stone-900"},
        {"val": "< 3m", "label": "Pipeline Run", "sub": "Fully Autonomous", "color": "sky-600"},
        {"val": "$0", "label": "Compute Spend", "sub": "Open Source", "color": "purple-600"},
        {"val": "100%", "label": "Authentic Tone", "sub": "Zero Hallucination", "color": "emerald-600"},
    ]
    cta_box = slide.get("cta_box") or {
        "title": "Don't ask engineers to become copywriters.",
        "sub": "Automate the extraction. Guardrail the output.",
    }

    grid_items = []
    for m_idx, m in enumerate(metrics[:4]):
        val = _escape(m.get("val", "100%"))
        label = _escape(m.get("label", "Metric"))
        sub = _escape(m.get("sub", ""))
        color = m.get("color", "stone-900")
        grid_items.append(f"""
          <div class="bg-white border border-[#E7E4DD] rounded-xl p-2.5 text-center shadow-sm">
            <div class="text-2xl font-extrabold text-{color}" data-field="metric_val" data-sub-idx="{m_idx}">{val}</div>
            <div class="text-[10px] font-bold text-stone-500 uppercase mt-0.5" data-field="metric_label" data-sub-idx="{m_idx}">{label}</div>
            <div class="text-[9px] text-emerald-600 mt-0.5 font-semibold" data-field="metric_sub" data-sub-idx="{m_idx}">{sub}</div>
          </div>
        """)

    footer_handle = f"Follow {brand_handle}" if brand_handle else "Autumn Repurpose"

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-3">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-amber-600 mb-1" data-field="kicker">{kicker}</div>
        <h2 class="text-[22px] font-extrabold text-stone-900 leading-tight tracking-tight" data-field="headline">{title}</h2>
      </div>

      <div class="space-y-2.5 my-auto">
        <div class="grid grid-cols-2 gap-2">
          {"".join(grid_items)}
        </div>
        <div class="bg-stone-900 text-white rounded-xl p-2.5 text-center shadow-sm">
          <div class="text-[11.5px] font-bold" data-field="cta_title">{_escape(cta_box.get('title'))}</div>
          <div class="text-[10px] text-stone-400 mt-0.5" data-field="cta_sub">{_escape(cta_box.get('sub'))}</div>
        </div>
      </div>

      <div class="border-t border-[#E7E4DD] pt-3 flex items-center justify-between text-stone-500 text-[11px] font-semibold">
        <span>{_escape(footer_handle)}</span>
        <span class="text-sky-700 font-bold flex items-center gap-1">{cta_action}</span>
      </div>
    """


def _render_fallback_card(slide: Dict[str, Any], brand_cat: str, counter: str, swipe_cue: str) -> str:
    title = _escape(slide.get("title") or slide.get("headline") or f"Slide {counter}")
    bullets = slide.get("bullets", [])
    bullets_html = "".join([
        f'<div class="bg-white border border-[#E7E4DD] rounded-xl p-3 shadow-sm flex items-start gap-2.5">'
        f'<span class="w-5 h-5 rounded-full bg-sky-100 text-sky-700 font-bold text-xs flex items-center justify-center shrink-0">{idx+1}</span>'
        f'<span class="text-xs text-stone-800 leading-relaxed" data-field="bullet" data-sub-idx="{idx}">{_escape(b)}</span></div>'
        for idx, b in enumerate(bullets[:4])
    ])

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-3">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-sky-600 mb-1" data-field="kicker">KEY INSIGHT</div>
        <h2 class="text-[22px] font-extrabold text-stone-900 leading-tight tracking-tight" data-field="headline">{title}</h2>
      </div>

      <div class="space-y-2 my-auto">
        {bullets_html}
      </div>

      <div class="border-t border-[#E7E4DD] pt-3 flex items-center justify-between text-stone-500 text-[11px] font-semibold">
        <span>Autumn Editorial Series</span>
        <span class="text-sky-700 font-bold flex items-center gap-1">{swipe_cue}</span>
      </div>
    """





def _render_diagram_card(slide: Dict[str, Any], brand_cat: str, counter: str, swipe_cue: str) -> str:
    """Minimalist visual-first infographic card: self-explanatory diagram + strictly 1-2 line summary."""
    kicker = _escape(slide.get("kicker") or "SYSTEM ARCHITECTURE")
    title = _escape(slide.get("title") or "Architectural Mechanism")
    summary = _escape(slide.get("summary") or (slide.get("bullets", [""])[0] if slide.get("bullets") else ""))
    diagram = slide.get("diagram") or {}
    d_type = diagram.get("type", "step_flow")

    if d_type == "comparison_boxes":
        left = diagram.get("left", {})
        right = diagram.get("right", {})
        l_label = _escape(left.get("label") or "Old Pattern")
        l_badge = _escape(left.get("badge") or "Friction")
        r_label = _escape(right.get("label") or "AI-Native Pattern")
        r_badge = _escape(right.get("badge") or "Zero Fluff")
        l_pts = "".join([f'<li class="flex items-start gap-1"><span class="text-rose-500 font-bold shrink-0">&times;</span><span>{_escape(p)}</span></li>' for p in left.get("points", [])[:3]])
        r_pts = "".join([f'<li class="flex items-start gap-1"><span class="text-emerald-600 font-bold shrink-0">&check;</span><span>{_escape(p)}</span></li>' for p in right.get("points", [])[:3]])

        diagram_html = f"""
          <div class="grid grid-cols-2 gap-2.5 my-auto">
            <div class="bg-rose-50/70 border border-rose-200 rounded-xl p-3 shadow-xs">
              <div class="flex items-center justify-between mb-2">
                <span class="text-[9.5px] font-bold text-rose-900 uppercase tracking-wider">{l_label}</span>
                <span class="text-[8px] font-bold px-1.5 py-0.5 rounded bg-rose-200/80 text-rose-800">{l_badge}</span>
              </div>
              <ul class="space-y-1.5 text-[9.5px] text-stone-700 leading-snug">{l_pts}</ul>
            </div>
            <div class="bg-emerald-50/70 border border-emerald-200 rounded-xl p-3 shadow-xs">
              <div class="flex items-center justify-between mb-2">
                <span class="text-[9.5px] font-bold text-emerald-900 uppercase tracking-wider">{r_label}</span>
                <span class="text-[8px] font-bold px-1.5 py-0.5 rounded bg-emerald-200/80 text-emerald-800">{r_badge}</span>
              </div>
              <ul class="space-y-1.5 text-[9.5px] text-stone-700 leading-snug">{r_pts}</ul>
            </div>
          </div>
        """
    elif d_type == "matrix_grid":
        quads = diagram.get("quadrants", [])
        q_cards = []
        for q in quads[:4]:
            q_lbl = _escape(q.get("label") or "Component")
            q_bdg = _escape(q.get("badge") or "Active")
            q_dsc = _escape(q.get("desc") or "")
            q_cards.append(f"""
              <div class="bg-white border border-[#E7E4DD] rounded-xl p-2.5 shadow-xs flex flex-col justify-between">
                <div class="flex items-center justify-between mb-1">
                  <span class="text-[10px] font-bold text-stone-900 leading-tight">{q_lbl}</span>
                  <span class="text-[8px] font-bold px-1.5 py-0.5 rounded bg-sky-100 text-sky-800 shrink-0">{q_bdg}</span>
                </div>
                <div class="text-[8.5px] text-stone-600 leading-snug mt-1">{q_dsc}</div>
              </div>
            """)
        diagram_html = f'<div class="grid grid-cols-2 gap-2 my-auto">{"".join(q_cards)}</div>'
    elif d_type == "loop_cycle":
        center_lbl = _escape(diagram.get("center_label") or "Closed Loop")
        nodes = diagram.get("nodes", [])
        node_items = []
        for idx, n in enumerate(nodes[:4]):
            step = _escape(n.get("step") or f"0{idx+1}")
            lbl = _escape(n.get("label") or f"Stage {idx+1}")
            sub = _escape(n.get("sub") or "")
            node_items.append(f"""
              <div class="flex-1 text-center bg-white border border-[#E7E4DD] rounded-xl p-2 shadow-xs z-10">
                <div class="w-6 h-6 mx-auto rounded-full bg-sky-100 border border-sky-300 text-sky-700 font-bold text-[9px] flex items-center justify-center mb-1">{step}</div>
                <div class="text-[9.5px] font-bold text-stone-800">{lbl}</div>
                <div class="text-[8px] text-stone-500 mt-0.5">{sub}</div>
              </div>
            """)
        diagram_html = f"""
          <div class="my-auto bg-[#F4F1EA] border border-[#E7E4DD] rounded-2xl p-3.5 text-center">
            <div class="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-white border border-sky-200 text-sky-800 text-[9.5px] font-extrabold uppercase tracking-wider mb-3 shadow-xs">
              <span class="w-1.5 h-1.5 rounded-full bg-sky-500 animate-pulse"></span> {center_lbl}
            </div>
            <div class="flex items-center justify-between gap-1.5">{"".join(node_items)}</div>
          </div>
        """
    elif d_type == "pipeline_funnel":
        stages = diagram.get("stages", [])
        stg_html = []
        for s in stages[:4]:
            tier = _escape(s.get("tier") or "STAGE")
            s_title = _escape(s.get("title") or "")
            s_sub = _escape(s.get("sub") or "")
            stg_html.append(f"""
              <div class="bg-white border border-[#E7E4DD] rounded-xl px-3 py-2 shadow-xs flex items-center justify-between">
                <div class="flex items-center gap-2">
                  <span class="text-[8px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded bg-sky-100 text-sky-700">{tier}</span>
                  <span class="text-[10px] font-bold text-stone-800">{s_title}</span>
                </div>
                <span class="text-[8.5px] text-stone-500">{s_sub}</span>
              </div>
            """)
        diagram_html = f'<div class="space-y-1.5 my-auto">{"".join(stg_html)}</div>'
    else:  # step_flow
        nodes = diagram.get("nodes", [])
        node_html = []
        for idx, n in enumerate(nodes[:4]):
            step = _escape(n.get("step") or f"0{idx+1}")
            lbl = _escape(n.get("label") or f"Step {idx+1}")
            sub = _escape(n.get("sub") or "")
            node_html.append(f"""
              <div class="bg-white border border-[#E7E4DD] rounded-xl p-2.5 shadow-xs flex items-center gap-2.5">
                <div class="w-8 h-8 rounded-lg bg-sky-100 border border-sky-300 text-sky-800 font-bold text-[11px] flex items-center justify-center shrink-0">{step}</div>
                <div class="min-w-0">
                  <div class="text-[10.5px] font-bold text-stone-900 leading-tight">{lbl}</div>
                  <div class="text-[8.5px] text-stone-500 leading-snug mt-0.5 truncate">{sub}</div>
                </div>
              </div>
            """)
        diagram_html = f'<div class="grid grid-cols-2 gap-2 my-auto">{"".join(node_html)}</div>'

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-2 mb-2.5">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-rose-600 mb-1">{kicker}</div>
        <h2 class="text-[20px] font-extrabold text-stone-900 leading-[1.25] tracking-tight">{title}</h2>
      </div>

      <div class="my-auto py-1">
        {diagram_html}
      </div>

      <div>
        <div class="bg-amber-50/70 border-l-2 border-amber-600 rounded-r-xl px-3 py-2 text-stone-800 text-[10.5px] font-medium leading-snug shadow-xs mb-3">
          {summary}
        </div>

        <div class="border-t border-[#E7E4DD] pt-2 flex items-center justify-between text-stone-500 text-[11px] font-semibold">
          <span>Autumn Architecture Series</span>
          <span class="text-sky-700 font-bold flex items-center gap-1">{swipe_cue}</span>
        </div>
      </div>
    """



def _render_one_pager_dual(slide: Dict[str, Any], brand_cat: str, brand_series: str, specs: Dict[str, Any]) -> str:
    """Architectural One-Pager: Dual-Paradigm Loops (SDLC vs ADLC style)."""
    kicker = _escape(slide.get("kicker") or "PARADIGM SHIFT").replace("\u202f", " ").replace("\u2011", "-")
    title = _escape(slide.get("title") or "From SDLC to ADLC: The AI-Native Evolution").replace("\u202f", " ").replace("\u2011", "-")
    subtitle = _escape(slide.get("subtitle") or "How autonomous agent loops replace sequential human handoffs in modern engineering.").replace("\u202f", " ").replace("\u2011", "-")
    takeaway = _escape(slide.get("footer_takeaway") or "Replacing linear human handoffs with continuous autonomous verification.").replace("\u202f", " ").replace("\u2011", "-")

    # Multiplier banner: support either string or dict {"badge": ..., "desc": ...}
    multiplier_raw = slide.get("impact_multiplier")
    if isinstance(multiplier_raw, dict):
        m_bdg = _escape(multiplier_raw.get("badge") or multiplier_raw.get("metric") or "IMPACT").replace("\u202f", " ").replace("\u2011", "-")
        m_dsc = _escape(multiplier_raw.get("desc") or multiplier_raw.get("text") or multiplier_raw.get("label") or "").replace("\u202f", " ").replace("\u2011", "-")
        if m_bdg and m_dsc:
            multiplier_html = f'<span class="px-1.5 py-0.2 rounded bg-sky-200 text-sky-900 font-black text-[7px] uppercase tracking-wider mr-1.5">{m_bdg}</span><span class="text-sky-950 font-bold text-[7.5px]">{m_dsc}</span>'
        else:
            multiplier_html = f'<span class="text-sky-950 font-bold text-[7.5px]">{m_bdg or m_dsc}</span>'
    elif multiplier_raw:
        m_str = _escape(str(multiplier_raw)).replace("\u202f", " ").replace("\u2011", "-")
        multiplier_html = f'<span class="text-sky-950 font-bold text-[7.5px]">{m_str}</span>'
    else:
        multiplier_html = '<span class="text-sky-950 font-bold text-[7.5px]">+10x Delivery Velocity &bull; -85% Manual Bottlenecks</span>'

    left = slide.get("left_paradigm", {})
    right = slide.get("right_paradigm", {})
    l_name = _escape(left.get("name") or "Traditional SDLC").replace("\u202f", " ").replace("\u2011", "-")
    l_tag = _escape(left.get("tag") or "Sequential Handoffs").replace("\u202f", " ").replace("\u2011", "-")
    l_center = _escape(left.get("center_label") or "Linear Gates").replace("\u202f", " ").replace("\u2011", "-")
    r_name = _escape(right.get("name") or "Agentic ADLC").replace("\u202f", " ").replace("\u2011", "-")
    r_tag = _escape(right.get("tag") or "Autonomous Loop").replace("\u202f", " ").replace("\u2011", "-")
    r_center = _escape(right.get("center_label") or "Agent Loop").replace("\u202f", " ").replace("\u2011", "-")

    l_nodes = left.get("nodes", [])[:5]
    r_nodes = right.get("nodes", [])[:5]

    l_nodes_html = []
    for n in l_nodes:
        lbl = (n.get("label") or n.get("name") or "") if isinstance(n, dict) else str(n)
        lbl = _escape(lbl).replace("\u202f", " ").replace("\u2011", "-")
        l_nodes_html.append(f'<span class="px-1.5 py-0.5 rounded bg-stone-100 text-stone-700 text-[6.5px] font-bold border border-stone-200 truncate max-w-[85px]" title="{lbl}">{lbl}</span>')

    r_nodes_html = []
    for n in r_nodes:
        lbl = (n.get("label") or n.get("name") or "") if isinstance(n, dict) else str(n)
        lbl = _escape(lbl).replace("\u202f", " ").replace("\u2011", "-")
        r_nodes_html.append(f'<span class="px-1.5 py-0.5 rounded bg-sky-100 text-sky-800 text-[6.5px] font-bold border border-sky-200 truncate max-w-[85px]" title="{lbl}">{lbl}</span>')

    # Artifact chain (support stage, desc, label, badge)
    art_nodes = slide.get("artifact_chain", [])[:4]
    art_html = []
    for idx, a in enumerate(art_nodes):
        if isinstance(a, dict):
            a_stage = a.get("stage") or a.get("badge") or f"0{idx+1}"
            a_lbl = a.get("label") or a.get("name") or a.get("title") or a.get("desc") or a.get("sub") or a_stage
            if a.get("stage") and a.get("desc"):
                a_stage = a.get("stage")
                a_lbl = a.get("desc")
            elif a.get("label") and a.get("badge"):
                a_stage = a.get("badge")
                a_lbl = a.get("label")
        else:
            a_stage = f"0{idx+1}"
            a_lbl = str(a)

        a_stage_esc = _escape(a_stage).replace("\u202f", " ").replace("\u2011", "-")
        a_lbl_esc = _escape(a_lbl).replace("\u202f", " ").replace("\u2011", "-")

        art_html.append(f"""
          <div class="flex items-center gap-1 min-w-0 max-w-[85px]">
            <span class="w-3.5 h-3.5 rounded-full bg-stone-900 text-white font-black text-[6.5px] flex items-center justify-center shrink-0">{idx+1}</span>
            <div class="min-w-0 leading-none">
              <span class="text-[5.5px] font-extrabold uppercase tracking-wider px-1 py-0.2 rounded bg-sky-100 text-sky-800 shrink-0 inline-block mb-0.5">{a_stage_esc}</span>
              <div class="text-[7px] font-bold text-stone-800 truncate" title="{a_lbl_esc}">{a_lbl_esc}</div>
            </div>
          </div>
        """)
        if idx < len(art_nodes) - 1:
            art_html.append('''
              <div class="shrink-0 self-center flex items-center px-0.5">
                <svg width="12" height="8" viewBox="0 0 12 8" fill="none">
                  <path d="M 0 4 L 8 4" stroke="#0284c7" stroke-width="1.5" stroke-linecap="round" class="motion-flow-path"/>
                  <path d="M 6 1 L 10 4 L 6 7" fill="none" stroke="#0284c7" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
              </div>
            ''')

    # Breakdown cards (6 items)
    cards = slide.get("breakdown_cards", [])[:6]
    cards_html = []
    for idx, c in enumerate(cards):
        c_kicker = _escape(c.get("kicker") or "PILLAR").replace("\u202f", " ").replace("\u2011", "-")
        c_title = _escape(c.get("title") or "").replace("\u202f", " ").replace("\u2011", "-")
        c_desc = _escape(c.get("desc") or "").replace("\u202f", " ").replace("\u2011", "-")
        delay = idx * 0.05
        cards_html.append(f"""
          <div class="bg-white border border-[#E7E4DD] rounded-lg p-1.5 shadow-xs min-w-0 overflow-hidden motion-stagger" style="animation-delay: {delay:.2f}s;">
            <div class="text-[6.5px] font-extrabold uppercase tracking-wider text-rose-600 truncate">{c_kicker}</div>
            <div class="text-[8px] font-bold text-stone-900 leading-tight mt-0.5 truncate">{c_title}</div>
            <div class="text-[6.5px] text-stone-600 leading-tight mt-0.5 line-clamp-2">{c_desc}</div>
          </div>
        """)

    return f"""
      <div class="flex flex-col justify-between h-full space-y-1.5">
        <!-- Header -->
        <div class="border-b border-[#E7E4DD] pb-1.5">
          <div class="flex items-center justify-between text-[8px] font-bold text-stone-400 uppercase tracking-widest mb-0.5">
            <span class="text-sky-700">{brand_cat}</span>
            <span>4:5 ONE-PAGER CHEAT SHEET</span>
          </div>
          <div class="text-[8.5px] font-bold uppercase tracking-wider text-rose-600 mb-0.5">{kicker}</div>
          <h1 class="text-[15px] font-black text-stone-900 leading-tight tracking-tight mt-0.5">{title}</h1>
          <p class="text-[8px] text-stone-600 mt-0.5 leading-snug line-clamp-2">{subtitle}</p>
        </div>

        <!-- Top Dual Paradigm Visual Loops -->
        <div class="grid grid-cols-2 gap-1.5 bg-[#F6F4EF] border border-[#E7E4DD] rounded-xl p-2">
          <div class="bg-white border border-stone-200 rounded-lg p-1.5 text-center shadow-xs min-w-0">
            <div class="flex items-center justify-between mb-1">
              <span class="text-[8px] font-bold text-stone-800 truncate">{l_name}</span>
              <span class="text-[6.5px] font-bold px-1 rounded bg-stone-100 text-stone-600 shrink-0">{l_tag}</span>
            </div>
            <div class="flex flex-wrap gap-1 justify-center my-1">{"".join(l_nodes_html)}</div>
            <div class="inline-block px-1.5 py-0.2 rounded-full bg-stone-100 text-stone-700 text-[6.5px] font-bold">{l_center}</div>
          </div>

          <div class="bg-white border border-sky-300 rounded-lg p-1.5 text-center shadow-xs min-w-0">
            <div class="flex items-center justify-between mb-1">
              <span class="text-[8px] font-bold text-sky-900 truncate">{r_name}</span>
              <span class="text-[6.5px] font-bold px-1 rounded bg-sky-100 text-sky-800 shrink-0">{r_tag}</span>
            </div>
            <div class="flex flex-wrap gap-1 justify-center my-1">{"".join(r_nodes_html)}</div>
            <div class="inline-block px-1.5 py-0.2 rounded-full bg-sky-100 text-sky-800 text-[6.5px] font-bold">{r_center}</div>
          </div>
        </div>

        <!-- Impact Multiplier Banner -->
        <div class="bg-sky-50 border border-sky-200 rounded-lg py-1 px-2 text-center shadow-2xs">
          {multiplier_html}
        </div>

        <!-- Horizontal Artifact Pipeline Chain -->
        <div class="bg-white border border-[#E7E4DD] rounded-lg px-2 py-1 shadow-xs flex items-center justify-between">
          {"".join(art_html)}
        </div>

        <!-- 6 Comparative Breakdown Cards Grid -->
        <div class="grid grid-cols-3 gap-1">
          {"".join(cards_html)}
        </div>

        <!-- Footer Executive Takeaway Banner -->
        <div class="border-t border-[#E7E4DD] pt-1.5">
          <div class="bg-stone-900 text-stone-100 rounded-lg px-2 py-1.5 text-[7.5px] leading-tight font-medium flex items-center justify-between gap-1.5 shadow-xs">
            <span class="font-extrabold text-amber-400 uppercase tracking-wider shrink-0">TAKEAWAY:</span>
            <span class="truncate">{takeaway}</span>
            <span class="text-[7px] text-stone-400 shrink-0 font-bold uppercase">{brand_series}</span>
          </div>
        </div>
      </div>
    """

def _render_one_pager_system_topology(slide: Dict[str, Any], brand_cat: str, brand_series: str, specs: Dict[str, Any]) -> str:
    """Architectural One-Pager: System Topology Blueprint (ByteByteGo / Alex Xu style)."""
    kicker = _escape(slide.get("kicker") or "SYSTEM TOPOLOGY BLUEPRINT")
    title = _escape(slide.get("title") or "High-Scale Ingest & Fanout Architecture")
    subtitle = _escape(slide.get("subtitle") or "How modern systems handle billions of operations with decoupled asynchronous queues.")
    takeaway = _escape(slide.get("footer_takeaway") or "Decouple write ingest from timeline read generation with asynchronous fanout queues.")

    # 1. Scale KPIs (4 items)
    kpis = slide.get("scale_kpis", [])[:4]
    kpis_html = []
    for k in kpis:
        m = _escape(k.get("metric") or "")
        lbl = _escape(k.get("label") or "")
        bdg = _escape(k.get("badge") or "SCALE")
        kpis_html.append(f"""
          <div class="bg-stone-900 border border-stone-800 rounded-lg p-1.5 text-center shadow-xs flex-1 min-w-0">
            <div class="text-[6.5px] text-amber-400 font-extrabold uppercase tracking-wider truncate">{bdg}</div>
            <div class="text-[12px] font-black text-white leading-tight my-0.5 truncate">{m}</div>
            <div class="text-[6.5px] text-stone-400 font-medium truncate">{lbl}</div>
          </div>
        """)

    # 2. Topology Steps (4 items)
    steps = slide.get("topology_steps", [])[:4]
    steps_html = []
    for idx, s in enumerate(steps):
        st = _escape(s.get("step") or f"0{idx+1}")
        tier = _escape(s.get("tier") or "TIER")
        name = _escape(s.get("name") or "")
        desc = _escape(s.get("desc") or "")
        proto = _escape(s.get("protocol") or "TCP")
        delay = idx * 0.08
        steps_html.append(f"""
          <div class="bg-white border border-[#E7E4DD] rounded-lg p-1.5 shadow-xs flex-1 min-w-0 overflow-hidden motion-stagger" style="animation-delay: {delay:.2f}s;">
            <div class="flex items-center justify-between mb-0.5 gap-1">
              <span class="w-4 h-4 rounded-full bg-sky-100 border border-sky-300 text-sky-800 font-extrabold text-[7px] flex items-center justify-center relative shrink-0">
                {st}
                <span class="absolute -top-0.5 -right-0.5 w-1.5 h-1.5 rounded-full bg-emerald-500 motion-pulse-dot"></span>
              </span>
              <span class="font-mono text-[5.5px] font-bold px-1 py-0.2 rounded bg-stone-100 text-stone-600 border border-stone-200 truncate max-w-[42px] shrink-0" title="{proto}">{proto}</span>
            </div>
            <div class="text-[6px] font-extrabold uppercase tracking-wider text-rose-600 truncate leading-snug">{tier}</div>
            <div class="text-[7.5px] font-bold text-stone-900 leading-tight mt-0.5 line-clamp-2 min-h-[18px]">{name}</div>
            <div class="text-[6px] text-stone-600 leading-tight mt-0.5 line-clamp-2">{desc}</div>
          </div>
        """)
        if idx < len(steps) - 1:
            steps_html.append('''
              <div class="shrink-0 self-center flex items-center px-0.2">
                <svg width="14" height="10" viewBox="0 0 14 10" fill="none">
                  <path d="M 0 5 L 9 5" stroke="#0284c7" stroke-width="1.5" stroke-linecap="round" class="motion-flow-path"/>
                  <path d="M 7 2 L 12 5 L 7 8" fill="none" stroke="#0284c7" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
              </div>
            ''')

    # 3. Bottlenecks & Fixes (3 items)
    bf_items = slide.get("bottlenecks_and_fixes", [])[:3]
    bf_html = []
    for bf in bf_items:
        b = _escape(bf.get("bottleneck") or "")
        fx = _escape(bf.get("fix") or "")
        bf_html.append(f"""
          <div class="flex items-start gap-1.5 bg-[#FBF9F5] border border-[#E7E4DD] rounded-lg p-1.5 shadow-2xs">
            <div class="w-1/2 min-w-0">
              <div class="flex items-center gap-1 mb-0.5">
                <span class="px-1 py-0.2 rounded bg-rose-100 text-rose-800 text-[6px] font-extrabold tracking-wider uppercase shrink-0">BOTTLENECK</span>
              </div>
              <div class="text-[7.5px] font-bold text-stone-900 leading-tight line-clamp-2">{b}</div>
            </div>
            <div class="w-1/2 min-w-0 border-l border-[#E7E4DD] pl-1.5">
              <div class="flex items-center gap-1 mb-0.5">
                <span class="px-1 py-0.2 rounded bg-emerald-100 text-emerald-800 text-[6px] font-extrabold tracking-wider uppercase shrink-0">GOVERNED FIX</span>
              </div>
              <div class="text-[7px] text-stone-700 leading-tight line-clamp-2">{fx}</div>
            </div>
          </div>
        """)

    return f"""
      <div class="flex flex-col justify-between h-full space-y-1.5">
        <!-- Header -->
        <div class="border-b border-[#E7E4DD] pb-1.5">
          <div class="flex items-center justify-between text-[8px] font-bold text-stone-400 uppercase tracking-widest mb-0.5">
            <span class="text-sky-700">{brand_cat}</span>
            <span>4:5 SYSTEM TOPOLOGY CHEAT SHEET</span>
          </div>
          <div class="text-[8.5px] font-bold uppercase tracking-wider text-rose-600 mb-0.5">{kicker}</div>
          <h1 class="text-[15px] font-black text-stone-900 leading-tight tracking-tight mt-0.5">{title}</h1>
          <p class="text-[8px] text-stone-600 mt-0.5 leading-snug line-clamp-2">{subtitle}</p>
        </div>

        <!-- Scale KPIs Strip -->
        <div class="flex gap-1">
          {"".join(kpis_html)}
        </div>

        <!-- Component Topology Flow -->
        <div class="flex items-center gap-1 bg-[#F6F4EF] border border-[#E7E4DD] rounded-xl p-1.5">
          {"".join(steps_html)}
        </div>

        <!-- Scale Bottlenecks & Governed Solutions Table -->
        <div class="bg-white border border-[#E7E4DD] rounded-xl p-2 shadow-xs space-y-1">
          <div class="text-[7px] font-extrabold uppercase tracking-wider text-stone-400 border-b border-stone-100 pb-0.5 flex justify-between">
            <span>ARCHITECTURAL TRADE-OFFS & BOTTLENECK MITIGATION</span>
            <span class="text-sky-700">HIGH-SCALE PATTERNS</span>
          </div>
          {"".join(bf_html)}
        </div>

        <!-- Footer Executive Takeaway Banner -->
        <div class="border-t border-[#E7E4DD] pt-1.5">
          <div class="bg-stone-900 text-stone-100 rounded-lg px-2 py-1.5 text-[7.5px] leading-tight font-medium flex items-center justify-between gap-1.5 shadow-xs">
            <span class="font-extrabold text-amber-400 uppercase tracking-wider shrink-0">TAKEAWAY:</span>
            <span class="truncate">{takeaway}</span>
            <span class="text-[7px] text-stone-400 shrink-0 font-bold uppercase">{brand_series}</span>
          </div>
        </div>
      </div>
    """

def _render_one_pager_stack_architecture(slide: Dict[str, Any], brand_cat: str, brand_series: str, specs: Dict[str, Any]) -> str:
    """Architectural One-Pager: 4-Tier Stack Architecture."""
    kicker = _escape(slide.get("kicker") or "4-TIER STACK ARCHITECTURE")
    title = _escape(slide.get("title") or "Decoupled Platform Stack Reference Architecture")
    subtitle = _escape(slide.get("subtitle") or "A four-tier decoupled blueprint from edge interface to deterministic storage.")
    takeaway = _escape(slide.get("footer_takeaway") or "Architectural decoupling ensures individual tier failures cannot cascade across the entire system.")

    tiers = slide.get("tiers", [])[:4]
    tiers_html = []
    tier_colors = ["sky", "purple", "emerald", "amber"]

    for idx, t in enumerate(tiers):
        t_num = _escape(t.get("tier_num") or f"0{idx+1}")
        t_name = _escape(t.get("name") or f"Tier {idx+1}")
        t_role = _escape(t.get("role") or "")
        t_lat = _escape(t.get("latency") or "< 20ms")
        t_proto = _escape(t.get("protocol") or "TCP")
        comps = t.get("components", [])[:3]
        comps_html = "".join([f'<span class="px-1.5 py-0.2 rounded bg-white border border-[#E7E4DD] text-stone-800 text-[6.5px] font-semibold truncate max-w-[70px]">{_escape(c)}</span>' for c in comps])
        t_c = tier_colors[idx % len(tier_colors)]
        delay = idx * 0.06

        tiers_html.append(f"""
          <div class="bg-white border border-[#E7E4DD] rounded-lg p-1.5 shadow-xs flex items-center justify-between gap-1.5 min-w-0 overflow-hidden motion-stagger" style="animation-delay: {delay:.2f}s;">
            <div class="flex items-center gap-1.5 min-w-0">
              <span class="w-5 h-5 rounded-lg bg-{t_c}-100 border border-{t_c}-300 text-{t_c}-800 font-black text-[8px] flex items-center justify-center shrink-0 relative">
                {t_num}
                <span class="absolute -top-0.5 -right-0.5 w-1.5 h-1.5 rounded-full bg-{t_c}-500 motion-pulse-dot"></span>
              </span>
              <div class="min-w-0">
                <div class="text-[8.5px] font-extrabold text-stone-900 leading-tight truncate">{t_name}</div>
                <div class="text-[7px] text-stone-500 leading-tight mt-0.5 truncate">{t_role}</div>
                <div class="flex items-center gap-1 mt-1 truncate">{comps_html}</div>
              </div>
            </div>
            <div class="text-right shrink-0">
              <span class="font-mono text-[6px] font-bold px-1 py-0.2 rounded bg-stone-100 text-stone-700 border border-stone-200 block mb-0.5 truncate max-w-[42px]">{t_proto}</span>
              <span class="text-[6.5px] font-extrabold text-emerald-700 bg-emerald-50 px-1 py-0.2 rounded shrink-0">{t_lat}</span>
            </div>
          </div>
        """)

    summary = slide.get("side_summary") or {}
    s_head = _escape(summary.get("headline") or "Decoupled Modern Stack Principles")
    bullets = summary.get("bullets", [])[:3]
    bullets_html = "".join([f'<li class="flex items-start gap-1"><span class="text-sky-600 font-bold">&bull;</span><span class="truncate">{_escape(b)}</span></li>' for b in bullets])

    return f"""
      <div class="flex flex-col justify-between h-full space-y-1.5">
        <!-- Header -->
        <div class="border-b border-[#E7E4DD] pb-1.5">
          <div class="flex items-center justify-between text-[8px] font-bold text-stone-400 uppercase tracking-widest mb-0.5">
            <span class="text-sky-700">{brand_cat}</span>
            <span>4:5 STACK REFERENCE BLUEPRINT</span>
          </div>
          <div class="text-[8.5px] font-bold uppercase tracking-wider text-rose-600 mb-0.5">{kicker}</div>
          <h1 class="text-[15px] font-black text-stone-900 leading-tight tracking-tight mt-0.5">{title}</h1>
          <p class="text-[8px] text-stone-600 mt-0.5 leading-snug line-clamp-2">{subtitle}</p>
        </div>

        <!-- 4 Tiers Stack -->
        <div class="space-y-1">
          {"".join(tiers_html)}
        </div>

        <!-- Principles Card -->
        <div class="bg-amber-50/80 border border-amber-200 rounded-lg p-2 shadow-2xs">
          <div class="text-[7px] font-extrabold uppercase tracking-wider text-amber-900 mb-0.5">{s_head}</div>
          <ul class="space-y-0.5 text-[7.5px] text-stone-700 leading-snug">{bullets_html}</ul>
        </div>

        <!-- Footer Executive Takeaway Banner -->
        <div class="border-t border-[#E7E4DD] pt-1.5">
          <div class="bg-stone-900 text-stone-100 rounded-lg px-2 py-1.5 text-[7.5px] leading-tight font-medium flex items-center justify-between gap-1.5 shadow-xs">
            <span class="font-extrabold text-amber-400 uppercase tracking-wider shrink-0">TAKEAWAY:</span>
            <span class="truncate">{takeaway}</span>
            <span class="text-[7px] text-stone-400 shrink-0 font-bold uppercase">{brand_series}</span>
          </div>
        </div>
      </div>
    """


def _render_one_pager_decision_matrix(slide: Dict[str, Any], brand_cat: str, brand_series: str, specs: Dict[str, Any]) -> str:
    """Architectural One-Pager: 2x2 Decision Matrix & Trade-off Guide."""
    kicker = _escape(slide.get("kicker") or "TECHNOLOGY TRADE-OFF MATRIX")
    title = _escape(slide.get("title") or "Technology Selection Decision Matrix")
    subtitle = _escape(slide.get("subtitle") or "Evaluating latency, schema flexibility, and transactional consistency.")
    takeaway = _escape(slide.get("footer_takeaway") or "There are no best solutions in software architecture—only trade-offs aligned to specific access patterns.")

    quad = slide.get("quadrant") or {}
    x_axis = _escape(quad.get("x_axis") or "Latency Sensitivity (Low → High)")
    y_axis = _escape(quad.get("y_axis") or "Schema Flexibility (Rigid → Dynamic)")
    q_items = quad.get("items", [])[:4]
    q_html = []
    for itm in q_items:
        nm = _escape(itm.get("name") or "")
        tag = _escape(itm.get("tag") or "")
        q_html.append(f"""
          <div class="bg-white border border-[#E7E4DD] rounded-lg p-1.5 text-center shadow-xs min-w-0">
            <span class="px-1 py-0.2 rounded bg-sky-100 text-sky-800 text-[6px] font-extrabold uppercase shrink-0">{tag}</span>
            <div class="text-[8.5px] font-bold text-stone-900 mt-0.5 truncate">{nm}</div>
          </div>
        """)

    table_rows = slide.get("comparison_table", [])[:3]
    rows_html = []
    for r in table_rows:
        crit = _escape(r.get("criterion") or "")
        oa = _escape(r.get("option_a") or "")
        ob = _escape(r.get("option_b") or "")
        rows_html.append(f"""
          <tr class="border-b border-stone-100 text-[7px]">
            <td class="py-0.5 px-1.5 font-bold text-stone-800 bg-[#FAF8F5] truncate max-w-[80px]">{crit}</td>
            <td class="py-0.5 px-1.5 text-stone-600 truncate max-w-[100px]">{oa}</td>
            <td class="py-0.5 px-1.5 text-stone-600 border-l border-stone-100 truncate max-w-[100px]">{ob}</td>
          </tr>
        """)

    rule = slide.get("rule_box") or {}
    r_title = _escape(rule.get("title") or "DECISION HEURISTIC")
    r_text = _escape(rule.get("rule") or "")

    return f"""
      <div class="flex flex-col justify-between h-full space-y-1.5">
        <!-- Header -->
        <div class="border-b border-[#E7E4DD] pb-1.5">
          <div class="flex items-center justify-between text-[8px] font-bold text-stone-400 uppercase tracking-widest mb-0.5">
            <span class="text-sky-700">{brand_cat}</span>
            <span>4:5 DECISION & TRADE-OFF GUIDE</span>
          </div>
          <div class="text-[8.5px] font-bold uppercase tracking-wider text-rose-600 mb-0.5">{kicker}</div>
          <h1 class="text-[15px] font-black text-stone-900 leading-tight tracking-tight mt-0.5">{title}</h1>
          <p class="text-[8px] text-stone-600 mt-0.5 leading-snug line-clamp-2">{subtitle}</p>
        </div>

        <!-- 2x2 Quadrant Grid -->
        <div class="bg-[#F6F4EF] border border-[#E7E4DD] rounded-xl p-2">
          <div class="flex items-center justify-between text-[6.5px] font-extrabold text-stone-400 uppercase tracking-wider mb-1">
            <span>&uarr; {y_axis}</span>
            <span>{x_axis} &rarr;</span>
          </div>
          <div class="grid grid-cols-2 gap-1.5">
            {"".join(q_html)}
          </div>
        </div>

        <!-- Comparative Feature Table -->
        <div class="bg-white border border-[#E7E4DD] rounded-lg overflow-hidden shadow-xs">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="bg-stone-900 text-white text-[6.5px] font-extrabold uppercase tracking-wider">
                <th class="py-1 px-1.5">CRITERION</th>
                <th class="py-1 px-1.5">OPTION A</th>
                <th class="py-1 px-1.5">OPTION B</th>
              </tr>
            </thead>
            <tbody>
              {"".join(rows_html)}
            </tbody>
          </table>
        </div>

        <!-- Decision Heuristic Callout -->
        <div class="bg-amber-50 border border-amber-300 rounded-lg p-2 shadow-2xs">
          <div class="text-[7px] font-extrabold text-amber-900 uppercase tracking-wider mb-0.5">{r_title}</div>
          <p class="text-[7.5px] font-medium text-stone-900 leading-tight line-clamp-2">{r_text}</p>
        </div>

        <!-- Footer Executive Takeaway Banner -->
        <div class="border-t border-[#E7E4DD] pt-1.5">
          <div class="bg-stone-900 text-stone-100 rounded-lg px-2 py-1.5 text-[7.5px] leading-tight font-medium flex items-center justify-between gap-1.5 shadow-xs">
            <span class="font-extrabold text-amber-400 uppercase tracking-wider shrink-0">TAKEAWAY:</span>
            <span class="truncate">{takeaway}</span>
            <span class="text-[7px] text-stone-400 shrink-0 font-bold uppercase">{brand_series}</span>
          </div>
        </div>
      </div>
    """


def _render_one_pager_anti_pattern_playbook(slide: Dict[str, Any], brand_cat: str, brand_series: str, specs: Dict[str, Any]) -> str:
    """Architectural One-Pager: Anti-Pattern vs Best Practice Playbook."""
    kicker = _escape(slide.get("kicker") or "PRODUCTION RELIABILITY PLAYBOOK")
    title = _escape(slide.get("title") or "Distributed Systems Failure Modes & Governed Rules")
    subtitle = _escape(slide.get("subtitle") or "Battle-tested architectural guardrails to prevent cascading outages under load.")
    takeaway = _escape(slide.get("footer_takeaway") or "Reliable systems are designed around failure modes: treat networks as unreliable and processes as ephemeral.")

    anti_items = slide.get("anti_patterns", [])[:3]
    anti_html = []
    for idx, a in enumerate(anti_items):
        t = _escape(a.get("title") or "")
        d = _escape(a.get("danger") or "")
        delay = idx * 0.06
        anti_html.append(f"""
          <div class="bg-rose-50/70 border border-rose-200 rounded-lg p-1.5 shadow-2xs motion-stagger min-w-0" style="animation-delay: {delay:.2f}s;">
            <div class="flex items-center gap-1 mb-0.5 min-w-0">
              <span class="px-1 py-0.2 rounded bg-rose-200 text-rose-800 text-[6px] font-extrabold tracking-wider flex items-center gap-0.5 shrink-0">
                <span class="w-1 h-1 rounded-full bg-rose-600 motion-pulse-dot"></span>
                TRAP
              </span>
              <span class="text-[7.5px] font-bold text-rose-950 truncate">{t}</span>
            </div>
            <p class="text-[6.5px] text-stone-600 leading-tight line-clamp-2">{d}</p>
          </div>
        """)

    best_items = slide.get("best_practices", [])[:3]
    best_html = []
    for idx, b in enumerate(best_items):
        t = _escape(b.get("title") or "")
        s = _escape(b.get("solution") or "")
        delay = idx * 0.06
        best_html.append(f"""
          <div class="bg-emerald-50/70 border border-emerald-200 rounded-lg p-1.5 shadow-2xs motion-stagger min-w-0" style="animation-delay: {delay:.2f}s;">
            <div class="flex items-center gap-1 mb-0.5 min-w-0">
              <span class="px-1 py-0.2 rounded bg-emerald-200 text-emerald-800 text-[6px] font-extrabold tracking-wider flex items-center gap-0.5 shrink-0">
                <span class="w-1 h-1 rounded-full bg-emerald-600 motion-pulse-dot"></span>
                RULE
              </span>
              <span class="text-[7.5px] font-bold text-emerald-950 truncate">{t}</span>
            </div>
            <p class="text-[6.5px] text-stone-600 leading-tight line-clamp-2">{s}</p>
          </div>
        """)

    code = slide.get("code_snippet") or {}
    c_title = _escape(code.get("title") or "Implementation Guardrail")
    c_lang = _escape(code.get("language") or "python")
    c_code = _escape(code.get("code") or "")

    return f"""
      <div class="flex flex-col justify-between h-full space-y-1.5">
        <!-- Header -->
        <div class="border-b border-[#E7E4DD] pb-1.5">
          <div class="flex items-center justify-between text-[8px] font-bold text-stone-400 uppercase tracking-widest mb-0.5">
            <span class="text-sky-700">{brand_cat}</span>
            <span>4:5 PRODUCTION RELIABILITY PLAYBOOK</span>
          </div>
          <div class="text-[8.5px] font-bold uppercase tracking-wider text-rose-600 mb-0.5">{kicker}</div>
          <h1 class="text-[15px] font-black text-stone-900 leading-tight tracking-tight mt-0.5">{title}</h1>
          <p class="text-[8px] text-stone-600 mt-0.5 leading-snug line-clamp-2">{subtitle}</p>
        </div>

        <!-- 2 Column: Traps vs Rules -->
        <div class="grid grid-cols-2 gap-1.5">
          <div class="space-y-1">
            <div class="text-[6.5px] font-extrabold uppercase tracking-wider text-rose-700 mb-0.5">3 CRITICAL ANTI-PATTERNS</div>
            {"".join(anti_html)}
          </div>
          <div class="space-y-1">
            <div class="text-[6.5px] font-extrabold uppercase tracking-wider text-emerald-700 mb-0.5">3 GOVERNED RULES</div>
            {"".join(best_html)}
          </div>
        </div>

        <!-- Architecture Guardrail Code Snippet -->
        <div class="bg-stone-950 rounded-lg p-2 text-stone-200 shadow-xs border border-stone-800">
          <div class="flex items-center justify-between text-[6.5px] font-bold text-stone-400 mb-1">
            <span class="uppercase tracking-wider">{c_title}</span>
            <span class="font-mono text-[6px] text-amber-400">{c_lang}</span>
          </div>
          <pre class="font-mono text-[7px] text-emerald-400 bg-stone-900/80 rounded p-1.5 overflow-x-auto leading-relaxed"><code>{c_code or "# Defensive timeout pattern\ntimeout = httpx.Timeout(2.0, connect=0.5)"}</code></pre>
        </div>

        <!-- Footer Executive Takeaway Banner -->
        <div class="border-t border-[#E7E4DD] pt-1.5">
          <div class="bg-stone-900 text-stone-100 rounded-lg px-2 py-1.5 text-[7.5px] leading-tight font-medium flex items-center justify-between gap-1.5 shadow-xs">
            <span class="font-extrabold text-amber-400 uppercase tracking-wider shrink-0">TAKEAWAY:</span>
            <span class="truncate">{takeaway}</span>
            <span class="text-[7px] text-stone-400 shrink-0 font-bold uppercase">{brand_series}</span>
          </div>
        </div>
      </div>
    """


# ==============================================================================
# BOLD EDITORIAL PLAYBOOK RENDERERS (Neel Sikdar Style)
# ==============================================================================

def _render_bold_editorial_footer(slide: Dict[str, Any], brand_handle: str, counter: str) -> str:
    handle = _escape(slide.get("brand_handle") or brand_handle or "@neelsikdar.ai")
    avatar_url = slide.get("avatar_url") or "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=120&q=80"
    return f"""
    <!-- Editorial Bottom Attribution Bar -->
    <div class="border-t border-stone-300/80 pt-2 flex items-center justify-between mt-auto w-full">
      <div class="flex items-center gap-1.5">
        <div class="w-5 h-5 rounded-full overflow-hidden bg-stone-300 border border-stone-400 shrink-0">
          <img src="{avatar_url}" alt="Author" class="w-full h-full object-cover" onerror="this.style.display='none'" />
        </div>
        <span class="text-[9.5px] font-bold text-stone-900 tracking-tight">{handle}</span>
        <svg class="w-3 h-3 text-sky-500 fill-current shrink-0" viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z"/></svg>
      </div>
      <div class="flex items-center gap-1.5">
        <span class="w-4.5 h-4.5 rounded-full bg-stone-800 text-stone-300 flex items-center justify-center text-[7.5px] font-bold">&#128266;</span>
      </div>
    </div>
    """


def _render_bold_editorial_hook(slide: Dict[str, Any], brand_cat: str, brand_series: str, brand_handle: str, counter: str, specs: Dict[str, Any]) -> str:
    pre_h = _escape(slide.get("headline_pre") or "HOW TO")
    accent_h = _escape(slide.get("headline_accent") or "GET HIRED")
    brand_obj = slide.get("brand_badge") or {}
    brand_name = _escape(brand_obj.get("name") if isinstance(brand_obj, dict) else str(brand_obj) or "Razorpay")
    boxed_kw = _escape(slide.get("boxed_keyword") or "PRODUCT MANAGER")
    kicker = _escape(slide.get("kicker") or "INTERVIEW CHEAT SHEET")
    
    stat = slide.get("anchor_stat") or {}
    stat_label = _escape(stat.get("label") if isinstance(stat, dict) else "AVERAGE SALARY:")
    stat_val = _escape(stat.get("value") if isinstance(stat, dict) else str(stat) or "₹29–45 LPA")
    footer = _render_bold_editorial_footer(slide, brand_handle, counter)

    return f"""
      <div class="absolute top-4 right-4 bg-stone-900 text-white font-mono text-[9px] font-extrabold px-2 py-0.5 rounded-full shadow-xs tracking-wider z-20">{counter}</div>

      <div class="flex-1 flex flex-col justify-between py-1">
        <div>
          <div class="font-editorial-condensed text-[48px] font-black text-stone-950 leading-[0.88] tracking-tight" data-field="headline_pre">{pre_h}</div>
          <div class="font-editorial-condensed text-[48px] font-black text-rose-600 leading-[0.88] tracking-tight" data-field="headline_accent">{accent_h}</div>
          
          <div class="flex items-center gap-2.5 my-1.5" data-field="brand_row">
            <span class="font-editorial-condensed text-[42px] font-black text-stone-950 leading-none" data-field="label_at">AT</span>
            <div class="bg-[#0A2540] text-white px-3.5 py-1 rounded-sm flex items-center gap-2 shadow-sm" data-field="brand_badge">
              <svg class="w-4 h-4 text-sky-400 fill-current" viewBox="0 0 24 24"><path d="M14 2L4 22h6l4-8 6-12h-6z"/></svg>
              <span class="font-black tracking-tight text-[15px] font-editorial-body" data-field="brand_name">{brand_name}</span>
            </div>
          </div>

          <div class="font-editorial-condensed text-[42px] font-black text-stone-950 leading-[0.88]" data-field="label_as_a">AS A</div>
          <div class="mt-1">
            <span class="editorial-red-box inline-block bg-rose-600 text-white font-editorial-condensed text-[38px] font-black px-3 py-0.5 rounded-xs tracking-tight shadow-xs leading-none" data-field="boxed_keyword">{boxed_kw}</span>
          </div>

          <div class="tracking-[0.25em] text-[10.5px] font-black text-stone-900 uppercase mt-4 mb-3 border-b-2 border-stone-950 pb-1 inline-block" data-field="kicker">
            {kicker}
          </div>
        </div>

        <!-- Anchor Stat & Hero Product Graphic -->
        <div class="flex items-end justify-between gap-3 mt-auto mb-3">
          <div data-field="anchor_stat_box">
            <div class="text-[12px] font-black text-stone-950 uppercase tracking-tight" data-field="anchor_stat_label">{stat_label}</div>
            <div class="font-editorial-condensed text-[38px] font-black text-rose-600 leading-none tracking-tight mt-0.5" data-field="anchor_stat_value">
              {stat_val}
            </div>
          </div>

          <!-- POS Device Mockup Illustration -->
          <div class="w-24 h-32 bg-white border-2 border-stone-900 rounded-2xl p-2 flex flex-col justify-between shadow-md shrink-0" data-field="hero_graphic">
            <div class="bg-[#0A2540] text-white rounded px-1.5 py-0.5 text-[7px] font-black flex items-center gap-1 justify-center">
              <svg class="w-2.5 h-2.5 text-sky-400 fill-current" viewBox="0 0 24 24"><path d="M14 2L4 22h6l4-8 6-12h-6z"/></svg>
              <span>{brand_name}</span>
            </div>
            <div class="grid grid-cols-3 gap-1 py-1">
              <div class="h-2 rounded-xs bg-stone-200"></div><div class="h-2 rounded-xs bg-stone-200"></div><div class="h-2 rounded-xs bg-stone-200"></div>
              <div class="h-2 rounded-xs bg-stone-200"></div><div class="h-2 rounded-xs bg-stone-200"></div><div class="h-2 rounded-xs bg-stone-200"></div>
              <div class="h-2 rounded-xs bg-stone-200"></div><div class="h-2 rounded-xs bg-stone-200"></div><div class="h-2 rounded-xs bg-rose-600"></div>
            </div>
            <div class="h-1.5 w-10 mx-auto rounded-full bg-stone-300"></div>
          </div>
        </div>

        {footer}
      </div>
    """


def _render_bold_editorial_journey(slide: Dict[str, Any], brand_cat: str, brand_series: str, brand_handle: str, counter: str, specs: Dict[str, Any]) -> str:
    h_black = _escape(slide.get("headline_black") or slide.get("headline_pre") or "RAZORPAY")
    boxed_kw = _escape(slide.get("headline_boxed_red") or slide.get("boxed_keyword") or "INTERVIEW PROCESS")
    milestones = slide.get("milestones") or []
    final_milestone = slide.get("final_milestone") or {"title": "Final offer", "badge": "check"}

    items_html = []
    for idx, m in enumerate(milestones):
        num = _escape(str(m.get("num") or f"{idx+1:02d}"))
        t = _escape(m.get("title") or "")
        d = _escape(m.get("desc") or m.get("sub") or "")
        circle_bg = "bg-rose-600" if (idx % 2 == 0) else "bg-stone-950"
        items_html.append(f"""
          <div class="relative z-10 flex items-start gap-3">
            <div class="w-6 h-6 rounded-full {circle_bg} text-white flex items-center justify-center font-black text-[9px] shrink-0 shadow-xs -ml-3" data-field="milestone_num" data-sub-idx="{idx}">
              {num}
            </div>
            <div class="min-w-0 flex-1 pt-0.5">
              <div class="text-[12px] font-black text-stone-950 leading-tight" data-field="milestone_title" data-sub-idx="{idx}">{t}</div>
              <div class="text-[9.5px] font-medium text-stone-700 leading-snug mt-0.5" data-field="milestone_desc" data-sub-idx="{idx}">{d}</div>
            </div>
          </div>
        """)

    final_title = _escape(final_milestone.get("title") if isinstance(final_milestone, dict) else str(final_milestone) or "Final offer")
    final_desc = _escape(final_milestone.get("desc") if isinstance(final_milestone, dict) else "")
    final_html = f"""
      <div class="relative z-10 flex items-start gap-3">
        <div class="w-6 h-6 rounded-full bg-[#4A6B53] text-white flex items-center justify-center font-black text-[10px] shrink-0 shadow-xs -ml-3">
          <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="3" d="M5 13l4 4L19 7"/></svg>
        </div>
        <div class="min-w-0 flex-1 pt-0.5">
          <div class="text-[12px] font-black text-stone-950 leading-tight" data-field="final_milestone_title">{final_title}</div>
          {f'<div class="text-[9.5px] font-medium text-stone-700 leading-snug mt-0.5" data-field="final_milestone_desc">{final_desc}</div>' if final_desc else ''}
        </div>
      </div>
    """

    footer = _render_bold_editorial_footer(slide, brand_handle, counter)

    return f"""
      <div class="absolute top-4 right-4 bg-stone-900 text-white font-mono text-[9px] font-extrabold px-2 py-0.5 rounded-full shadow-xs tracking-wider z-20">{counter}</div>

      <div class="flex-1 flex flex-col justify-between py-1">
        <div>
          <div class="font-editorial-condensed text-[44px] font-black text-stone-950 leading-[0.9] tracking-tight" data-field="headline_pre">{h_black}</div>
          <div class="mt-1">
            <span class="editorial-red-box inline-block bg-rose-600 text-white font-editorial-condensed text-[34px] font-black px-2.5 py-0.5 rounded-xs tracking-tight shadow-xs leading-none" data-field="boxed_keyword">{boxed_kw}</span>
          </div>
        </div>

        <div class="relative pl-7 my-auto space-y-3.5 py-2">
          <div class="absolute left-[11px] top-2 bottom-3 w-[2px] bg-stone-900 z-0"></div>
          {"".join(items_html)}
          {final_html}
        </div>

        {footer}
      </div>
    """


def _render_bold_editorial_proof_matrix(slide: Dict[str, Any], brand_cat: str, brand_series: str, brand_handle: str, counter: str, specs: Dict[str, Any]) -> str:
    h1 = _escape(slide.get("headline_black_1") or slide.get("headline_pre") or "SHOW")
    boxed_kw = _escape(slide.get("headline_boxed_red") or slide.get("boxed_keyword") or "PROOF,")
    h2 = _escape(slide.get("headline_black_2") or slide.get("headline_post") or "NOT TRAITS.")
    left_title = _escape(slide.get("left_col_title") or "SKILL")
    right_title = _escape(slide.get("right_col_title") or "WHAT TO SHOW")
    rows = slide.get("rows") or []
    punchline = _escape(slide.get("bottom_punchline") or "BRING ONE REAL EXAMPLE FOR EACH.")

    rows_html = []
    for r_idx, r in enumerate(rows):
        if isinstance(r, dict):
            left_val = _escape(r.get("left") or r.get("skill") or r.get("trait") or "")
            right_val = _escape(r.get("right") or r.get("proof") or r.get("show") or "")
        else:
            left_val = _escape(str(r))
            right_val = ""
        rows_html.append(f"""
          <div class="flex items-center justify-between gap-1 py-1.5 border-b border-stone-200/80 last:border-0">
            <div class="w-[36%] text-[11px] font-extrabold text-stone-950 leading-tight shrink-0" data-field="row_left" data-sub-idx="{r_idx}">{left_val}</div>
            <div class="text-rose-600 font-black text-[13px] px-1 shrink-0">&rarr;</div>
            <div class="flex-1 text-[10.5px] font-medium text-stone-800 leading-snug pl-1" data-field="row_right" data-sub-idx="{r_idx}">{right_val}</div>
          </div>
        """)

    footer = _render_bold_editorial_footer(slide, brand_handle, counter)

    return f"""
      <div class="absolute top-4 right-4 bg-stone-900 text-white font-mono text-[9px] font-extrabold px-2 py-0.5 rounded-full shadow-xs tracking-wider z-20">{counter}</div>

      <div class="flex-1 flex flex-col justify-between py-1">
        <div>
          <div class="flex items-center gap-2">
            <span class="font-editorial-condensed text-[44px] font-black text-stone-950 leading-none tracking-tight" data-field="headline_pre">{h1}</span>
            <span class="editorial-red-box inline-block bg-rose-600 text-white font-editorial-condensed text-[38px] font-black px-2.5 py-0.5 rounded-xs tracking-tight shadow-xs leading-none" data-field="boxed_keyword">{boxed_kw}</span>
          </div>
          <div class="font-editorial-condensed text-[44px] font-black text-stone-950 leading-none tracking-tight mt-0.5" data-field="headline_accent">{h2}</div>
        </div>

        <div class="my-auto py-2">
          <div class="flex items-center justify-between text-[10px] font-black tracking-widest uppercase text-stone-900 pb-1.5 border-b-2 border-stone-950 mb-1">
            <span class="w-[36%]" data-field="left_col_title">{left_title}</span>
            <span class="w-4 shrink-0"></span>
            <span class="flex-1 pl-1" data-field="right_col_title">{right_title}</span>
          </div>

          <div class="space-y-0.5">
            {"".join(rows_html)}
          </div>

          <div class="font-editorial-condensed text-[24px] font-black text-stone-950 leading-tight uppercase tracking-tight mt-3" data-field="bottom_punchline">
            {punchline}
          </div>
        </div>

        {footer}
      </div>
    """


def _render_bold_editorial_framework(slide: Dict[str, Any], brand_cat: str, brand_series: str, brand_handle: str, counter: str, specs: Dict[str, Any]) -> str:
    kicker = _escape(slide.get("kicker") or "EXECUTION BLUEPRINT")
    title = _escape(slide.get("title") or "The Architecture Evaluation Gates")
    boxed_kw = _escape(slide.get("boxed_keyword") or "")
    pillars = slide.get("pillars") or []

    cards_html = []
    for idx, p in enumerate(pillars):
        if isinstance(p, dict):
            num = _escape(str(p.get("num") or f"{idx+1:02d}"))
            t = _escape(p.get("title") or "")
            d = _escape(p.get("desc") or "")
        else:
            num = f"{idx+1:02d}"
            t = _escape(str(p))
            d = ""
        cards_html.append(f"""
          <div class="bg-white/90 border border-stone-300 rounded-lg p-2.5 shadow-2xs">
            <div class="flex items-center gap-2 mb-1">
              <span class="px-1.5 py-0.5 rounded-xs bg-rose-600 text-white font-black text-[8px] tracking-wider uppercase" data-field="pillar_num" data-sub-idx="{idx}">{num}</span>
              <span class="text-[11.5px] font-extrabold text-stone-950 leading-tight" data-field="pillar_title" data-sub-idx="{idx}">{t}</span>
            </div>
            <p class="text-[9.5px] text-stone-700 font-medium leading-snug" data-field="pillar_desc" data-sub-idx="{idx}">{d}</p>
          </div>
        """)

    footer = _render_bold_editorial_footer(slide, brand_handle, counter)

    return f"""
      <div class="absolute top-4 right-4 bg-stone-900 text-white font-mono text-[9px] font-extrabold px-2 py-0.5 rounded-full shadow-xs tracking-wider z-20">{counter}</div>

      <div class="flex-1 flex flex-col justify-between py-1">
        <div>
          <div class="text-[10px] font-black tracking-widest uppercase text-rose-600 mb-1" data-field="kicker">{kicker}</div>
          <div class="font-editorial-condensed text-[32px] font-black text-stone-950 leading-tight tracking-tight">
            <span data-field="headline">{title}</span>
            {f'<span class="editorial-red-box inline-block bg-rose-600 text-white px-2 py-0.5 rounded-xs ml-1" data-field="boxed_keyword">{boxed_kw}</span>' if boxed_kw else ''}
          </div>
        </div>

        <div class="space-y-2.5 my-auto py-2">
          {"".join(cards_html)}
        </div>

        {footer}
      </div>
    """


def _render_bold_editorial_cta(slide: Dict[str, Any], brand_cat: str, brand_series: str, brand_handle: str, counter: str, specs: Dict[str, Any]) -> str:
    h_pre = _escape(slide.get("headline_pre") or "SAVE THIS")
    boxed_kw = _escape(slide.get("boxed_keyword") or "CHEAT SHEET")
    points = slide.get("summary_points") or [
        "Focus on proof and artifacts, never vague assertions.",
        "Build structured processes with clear terminal gates.",
        "Document trade-offs clearly before executing changes.",
    ]
    cta_text = _escape(slide.get("call_to_action") or f"Follow {brand_handle or '@neelsikdar.ai'} for weekly high-signal frameworks.")

    pts_html = []
    for p_idx, p in enumerate(points):
        pts_html.append(f"""
          <div class="bg-stone-950 text-white rounded-lg p-2.5 flex items-start gap-2 shadow-xs">
            <span class="text-rose-500 font-black text-[12px] shrink-0">&bull;</span>
            <span class="text-[10px] font-semibold text-stone-100 leading-snug" data-field="summary_point" data-sub-idx="{p_idx}">{_escape(p)}</span>
          </div>
        """)

    footer = _render_bold_editorial_footer(slide, brand_handle, counter)

    return f"""
      <div class="absolute top-4 right-4 bg-stone-900 text-white font-mono text-[9px] font-extrabold px-2 py-0.5 rounded-full shadow-xs tracking-wider z-20">{counter}</div>

      <div class="flex-1 flex flex-col justify-between py-1">
        <div>
          <div class="font-editorial-condensed text-[40px] font-black text-stone-950 leading-tight tracking-tight">
            <span data-field="headline_pre">{h_pre}</span>
            <span class="editorial-red-box inline-block bg-rose-600 text-white px-2.5 py-0.5 rounded-xs ml-1 shadow-xs" data-field="boxed_keyword">{boxed_kw}</span>
          </div>
        </div>

        <div class="space-y-2.5 my-auto py-2">
          {"".join(pts_html)}
        </div>

        <div class="bg-stone-200/70 border border-stone-300 rounded-lg p-2.5 text-center my-1">
          <div class="text-[10.5px] font-extrabold text-stone-900" data-field="call_to_action">{cta_text}</div>
          <div class="text-[8.5px] font-medium text-stone-600 mt-0.5">Save this post &bull; Repost with your network</div>
        </div>

        {footer}
      </div>
    """



def generate_carousel_html(
    deck_data: Dict[str, Any],
    channel: str = "linkedin",
    brand: Optional[Dict[str, str]] = None,
    theme: Optional[Dict[str, Any]] = None,
) -> str:
    """Generate responsive HTML preview for an entire carousel deck."""
    brand = brand or {}
    brand_name = brand.get("name") or "AUTUMN"
    brand_handle = brand.get("handle") or "@AutumnRepurpose"
    brand_cat = f"{brand_name.upper()} &bull; STRATEGY"
    brand_series = f"{brand_name} Architecture Series"

    specs = get_channel_specs(channel)
    slides = deck_data.get("slides") or []
    total_slides = len(slides)
    deck_title = _escape(deck_data.get("title") or "Technical Playbook")
    deck_template = (deck_data.get("template") or "").lower()

    theme = theme or {}
    default_bg = "#FAF7F2" if deck_template == "bold_editorial" else "#FAF8F5"
    slide_bg = _escape(theme.get("card_color") or default_bg)
    slide_text = _escape(theme.get("text_color") or "#1E293B")
    slide_accent = _escape(theme.get("accent_color") or "")
    heading_font = _escape(theme.get("heading_font") or "Plus Jakarta Sans")
    theme_override_css = ""
    if theme:
        accent_css = f".editorial-slide .text-sky-700, .editorial-slide .text-rose-600 {{ color: {slide_accent} !important; }}" if slide_accent else ""
        theme_override_css = f"""
    .editorial-slide {{
      background-color: {slide_bg} !important;
      color: {slide_text} !important;
      font-family: '{heading_font}', 'Plus Jakarta Sans', sans-serif;
    }}
    {accent_css}
        """

    slides_rendered = []
    for idx, slide in enumerate(slides, start=1):
        counter = f"{idx:02d} / {total_slides:02d}"
        archetype = slide.get("archetype")
        is_last = (idx == total_slides)

        if archetype in ("system_topology", "one_pager_blueprint"):
            content = _render_one_pager_system_topology(slide, brand_cat, brand_series, specs)
        elif archetype in ("dual_paradigm", "one_pager_dual"):
            content = _render_one_pager_dual(slide, brand_cat, brand_series, specs)
        elif archetype == "stack_architecture":
            content = _render_one_pager_stack_architecture(slide, brand_cat, brand_series, specs)
        elif archetype == "decision_matrix":
            content = _render_one_pager_decision_matrix(slide, brand_cat, brand_series, specs)
        elif archetype == "anti_pattern_playbook":
            content = _render_one_pager_anti_pattern_playbook(slide, brand_cat, brand_series, specs)
        elif archetype == "diagram_card":
            content = _render_diagram_card(slide, brand_cat, counter, specs["swipe_cue"])
        elif archetype == "editorial_hook":
            content = _render_bold_editorial_hook(slide, brand_cat, brand_series, brand_handle, counter, specs)
        elif archetype == "vertical_journey":
            content = _render_bold_editorial_journey(slide, brand_cat, brand_series, brand_handle, counter, specs)
        elif archetype == "proof_matrix":
            content = _render_bold_editorial_proof_matrix(slide, brand_cat, brand_series, brand_handle, counter, specs)
        elif archetype == "playbook_framework":
            content = _render_bold_editorial_framework(slide, brand_cat, brand_series, brand_handle, counter, specs)
        elif archetype == "editorial_cta":
            content = _render_bold_editorial_cta(slide, brand_cat, brand_series, brand_handle, counter, specs)
        elif archetype == "hook_circuit" or (idx == 1 and not slide.get("bullets")):
            content = _render_hook_circuit(slide, brand_cat, brand_series, counter, specs["swipe_cue"])
        elif archetype == "comparison" or (not archetype and idx == 2):
            content = _render_comparison(slide, brand_cat, counter, specs["swipe_cue"])
        elif archetype == "pipeline_steps" or (not archetype and idx == 3):
            content = _render_pipeline_steps(slide, brand_cat, counter, specs["swipe_cue"])
        elif archetype == "multiplier_streams" or (not archetype and idx == 4):
            content = _render_multiplier_streams(slide, brand_cat, counter, specs["swipe_cue"])
        elif archetype == "metric_grid_cta" or (not archetype and is_last):
            content = _render_metric_grid_cta(slide, brand_cat, brand_handle, counter, specs["cta_action"])
        else:
            content = _render_fallback_card(slide, brand_cat, counter, specs["swipe_cue"])

        # Apply custom drag-and-drop element positions if present
        content = apply_element_positions_to_slide_html(content, slide.get("element_positions"))

        is_compact_layout = archetype in (
            "system_topology", "one_pager_blueprint",
            "dual_paradigm", "one_pager_dual",
            "stack_architecture",
            "decision_matrix",
            "anti_pattern_playbook",
            "editorial_hook",
            "vertical_journey",
            "proof_matrix",
            "playbook_framework",
            "editorial_cta",
        )
        pad_style = "padding: 18px 16px;" if is_compact_layout else ""
        bg_style = f"background-color: {slide_bg};"

        slides_rendered.append(f"""
          <div id="slide-{idx}" class="editorial-slide" data-slide-idx="{idx-1}" style="width: {specs['css_w']}; height: {specs['css_h']}; {pad_style} {bg_style}">
            <button type="button" class="slide-download-btn no-export" onclick="downloadSlide('slide-{idx}', {idx})" title="Download Slide {idx} as high-res PNG">
              <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
              <span>PNG</span>
            </button>
            {content}
          </div>
        """)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{deck_title} - {specs['name']} Carousel</title>
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Anton&family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@500;600;700&display=swap');

    body {{
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background-color: #0F172A;
      color: #1E293B;
    }}

    .font-editorial-condensed {{
      font-family: 'Anton', 'Impact', 'Plus Jakarta Sans', sans-serif;
      text-transform: uppercase;
      letter-spacing: -0.01em;
    }}

    .font-editorial-body {{
      font-family: 'Inter', 'Plus Jakarta Sans', sans-serif;
    }}

    .editorial-slide {{
      background-color: {slide_bg};
      border: 1px solid #E7E4DD;
      border-radius: 16px;
      box-shadow: 0 10px 30px -5px rgba(0, 0, 0, 0.3);
      position: relative;
      overflow: hidden;
      flex-shrink: 0;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      padding: 26px 22px;
      box-sizing: border-box;
      text-rendering: geometricPrecision;
      -webkit-font-smoothing: antialiased;
      -moz-osx-font-smoothing: grayscale;
    }}

    .editorial-slide * {{
      box-sizing: border-box;
      overflow-wrap: break-word;
      word-break: break-word;
    }}

    [contenteditable="true"] {{
      overflow-wrap: break-word;
      word-break: break-word;
      hyphens: auto;
    }}

    .font-mono-code {{
      font-family: 'JetBrains Mono', monospace;
    }}

    .slide-download-btn {{
      position: absolute;
      top: 10px;
      right: 10px;
      opacity: 0;
      transition: opacity 0.2s ease, transform 0.2s ease;
      background: rgba(15, 23, 42, 0.85);
      color: #ffffff;
      border: 1px solid rgba(255, 255, 255, 0.25);
      border-radius: 6px;
      padding: 3px 8px;
      font-size: 10px;
      font-weight: 700;
      cursor: pointer;
      backdrop-filter: blur(4px);
      z-index: 50;
      display: flex;
      align-items: center;
      gap: 4px;
    }}

    .editorial-slide:hover .slide-download-btn {{
      opacity: 1;
    }}

    .slide-download-btn:hover {{
      background: #0284c7;
      transform: scale(1.04);
    }}

    /* Ambient CSS/SVG Motion Engine */
    @keyframes dashTravel {{
      to {{
        stroke-dashoffset: -20;
      }}
    }}

    .motion-flow-path {{
      stroke-dasharray: 6 4;
      animation: dashTravel 1.5s linear infinite;
    }}

    @keyframes pulseDot {{
      0%, 100% {{
        opacity: 0.4;
        transform: scale(0.9);
      }}
      50% {{
        opacity: 1;
        transform: scale(1.2);
      }}
    }}

    .motion-pulse-dot {{
      animation: pulseDot 2s ease-in-out infinite;
      transform-origin: center;
    }}

    @keyframes subtleGlow {{
      0%, 100% {{
        box-shadow: 0 0 0 0 rgba(14, 165, 233, 0.4);
      }}
      50% {{
        box-shadow: 0 0 0 4px rgba(14, 165, 233, 0);
      }}
    }}

    .motion-badge-glow {{
      animation: subtleGlow 2.5s infinite;
    }}

    @keyframes fadeInUp {{
      from {{
        opacity: 0;
        transform: translateY(6px);
      }}
      to {{
        opacity: 1;
        transform: translateY(0);
      }}
    }}

    .motion-stagger {{
      animation: fadeInUp 0.4s ease-out forwards;
    }}

    /* Safe Freeze-State for crisp, zero-blur rasterization & printing */
    .export-freeze,
    .export-freeze * {{
      animation: none !important;
      transition: none !important;
      opacity: 1 !important;
    }}

    @media print {{
      * {{
        animation: none !important;
        transition: none !important;
        opacity: 1 !important;
      }}
    }}

    {theme_override_css}
  </style>
</head>
<body class="min-h-screen py-8 px-4 md:px-8 flex flex-col items-center">

  <div class="w-full max-w-6xl flex flex-wrap items-center justify-between gap-4 mb-6 text-white">
    <div>
      <div class="text-xs font-bold tracking-widest uppercase text-sky-400">{specs['name']} Carousel Deck &bull; {specs['ratio']} Ratio ({specs['pixels']})</div>
      <h1 class="text-xl md:text-2xl font-extrabold tracking-tight">{deck_title}</h1>
    </div>

    <div class="flex items-center gap-3">
      <span class="text-xs text-slate-400 font-medium">Rendered in Modern High-Impact Editorial Style</span>
      <button id="btn-download-all-main" onclick="downloadAll()" class="px-4 py-2 rounded-lg bg-sky-500 hover:bg-sky-600 text-white font-semibold text-xs transition shadow flex items-center gap-2">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
        Download All Slides (PNG)
      </button>
    </div>
  </div>

  <div class="w-full max-w-6xl flex gap-6 overflow-x-auto pb-8 pt-2 scrollbar-thin">
    {"".join(slides_rendered)}
  </div>

  <script src="https://cdnjs.cloudflare.com/ajax/libs/html-to-image/1.11.11/html-to-image.min.js"></script>
  <script>
    async function ensureFontsReady() {{
      if (document.fonts && document.fonts.ready) {{
        try {{
          await document.fonts.ready;
        }} catch (e) {{
          console.warn("Font readiness check warning:", e);
        }}
      }}
    }}

    async function downloadSlide(slideId, slideNumber) {{
      const element = document.getElementById(slideId);
      if (!element) return;
      
      if (typeof htmlToImage === 'undefined') {{
        alert("Slide export engine is loading. Please check your connection or wait a moment.");
        return;
      }}

      await ensureFontsReady();

      const btn = element.querySelector('.slide-download-btn');
      const origBtnDisplay = btn ? btn.style.display : '';
      if (btn) btn.style.display = 'none';

      // Safe freeze-state: disable all animations, enforce 100% opacity for crisp static rasterization
      element.classList.add('export-freeze');

      try {{
        const dataUrl = await htmlToImage.toPng(element, {{
          pixelRatio: {specs['scale']},
          backgroundColor: '{slide_bg}',
          cacheBust: true,
          fontEmbedCSS: true,
          filter: (node) => !node.classList || !node.classList.contains('no-export')
        }});

        const link = document.createElement('a');
        link.download = `Slide_${{String(slideNumber).padStart(2, '0')}}_{channel}.png`;
        link.href = dataUrl;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
      }} catch (err) {{
        console.error(`Error downloading slide ${{slideNumber}}:`, err);
      }} finally {{
        element.classList.remove('export-freeze');
        if (btn) btn.style.display = origBtnDisplay;
      }}
    }}

    async function downloadAll() {{
      if (typeof htmlToImage === 'undefined') {{
        alert("Slide export engine is loading. Please check your connection or wait a moment.");
        return;
      }}

      await ensureFontsReady();
      const total = {total_slides};
      const dlBtn = document.getElementById('btn-download-all-main');
      const origHtml = dlBtn ? dlBtn.innerHTML : '';
      if (dlBtn) {{
        dlBtn.disabled = true;
        dlBtn.innerHTML = '⏳ Exporting High-Res PNGs...';
      }}

      try {{
        for (let i = 1; i <= total; i++) {{
          await downloadSlide(`slide-${{i}}`, i);
          await new Promise(r => setTimeout(r, 300));
        }}
      }} finally {{
        if (dlBtn) {{
          dlBtn.disabled = false;
          dlBtn.innerHTML = origHtml;
        }}
      }}
    }}

    // Expose functions globally for Gateway iframe bridge
    window.downloadAll = downloadAll;
    window.downloadSlide = downloadSlide;
  </script>
</body>
</html>
"""


def generate_single_slide_html(
    slide: Dict[str, Any],
    slide_index: int,
    total_slides: int,
    channel: str = "instagram",
    brand: Optional[Dict[str, str]] = None,
    theme: Optional[Dict[str, Any]] = None,
) -> str:
    """Generate a self-contained HTML page for a single slide rendered at full target resolution."""
    brand = brand or {}
    brand_name = brand.get("name") or "AUTUMN"
    brand_handle = brand.get("handle") or "@AutumnRepurpose"
    brand_cat = f"{brand_name.upper()} &bull; STRATEGY"
    brand_series = f"{brand_name} Architecture Series"

    specs = get_channel_specs(channel)
    counter = f"{slide_index:02d} / {total_slides:02d}"
    archetype = slide.get("archetype")
    is_last = (slide_index == total_slides)

    if archetype in ("system_topology", "one_pager_blueprint"):
        content = _render_one_pager_system_topology(slide, brand_cat, brand_series, specs)
    elif archetype in ("dual_paradigm", "one_pager_dual"):
        content = _render_one_pager_dual(slide, brand_cat, brand_series, specs)
    elif archetype == "stack_architecture":
        content = _render_one_pager_stack_architecture(slide, brand_cat, brand_series, specs)
    elif archetype == "decision_matrix":
        content = _render_one_pager_decision_matrix(slide, brand_cat, brand_series, specs)
    elif archetype == "anti_pattern_playbook":
        content = _render_one_pager_anti_pattern_playbook(slide, brand_cat, brand_series, specs)
    elif archetype == "diagram_card":
        content = _render_diagram_card(slide, brand_cat, counter, specs["swipe_cue"])
    elif archetype == "editorial_hook":
        content = _render_bold_editorial_hook(slide, brand_cat, brand_series, brand_handle, counter, specs)
    elif archetype == "vertical_journey":
        content = _render_bold_editorial_journey(slide, brand_cat, brand_series, brand_handle, counter, specs)
    elif archetype == "proof_matrix":
        content = _render_bold_editorial_proof_matrix(slide, brand_cat, brand_series, brand_handle, counter, specs)
    elif archetype == "playbook_framework":
        content = _render_bold_editorial_framework(slide, brand_cat, brand_series, brand_handle, counter, specs)
    elif archetype == "editorial_cta":
        content = _render_bold_editorial_cta(slide, brand_cat, brand_series, brand_handle, counter, specs)
    elif archetype == "hook_circuit" or (slide_index == 1 and not slide.get("bullets")):
        content = _render_hook_circuit(slide, brand_cat, brand_series, counter, specs["swipe_cue"])
    elif archetype == "comparison" or (not archetype and slide_index == 2):
        content = _render_comparison(slide, brand_cat, counter, specs["swipe_cue"])
    elif archetype == "pipeline_steps" or (not archetype and slide_index == 3):
        content = _render_pipeline_steps(slide, brand_cat, counter, specs["swipe_cue"])
    elif archetype == "multiplier_streams" or (not archetype and slide_index == 4):
        content = _render_multiplier_streams(slide, brand_cat, counter, specs["swipe_cue"])
    elif archetype == "metric_grid_cta" or (not archetype and is_last):
        content = _render_metric_grid_cta(slide, brand_cat, brand_handle, counter, specs["cta_action"])
    else:
        content = _render_fallback_card(slide, brand_cat, counter, specs["swipe_cue"])

    # Apply custom drag-and-drop element positions if present
    content = apply_element_positions_to_slide_html(content, slide.get("element_positions"))

    theme = theme or {}
    slide_bg = _escape(theme.get("card_color") or ("#FAF7F2" if archetype in ("editorial_hook", "vertical_journey", "proof_matrix", "playbook_framework", "editorial_cta") else "#FAF8F5"))
    slide_text = _escape(theme.get("text_color") or "#1E293B")
    slide_accent = _escape(theme.get("accent_color") or "")
    heading_font = _escape(theme.get("heading_font") or "Plus Jakarta Sans")
    theme_override_css = ""
    if theme:
        accent_css = f".editorial-slide .text-sky-700, .editorial-slide .text-rose-600 {{ color: {slide_accent} !important; }}" if slide_accent else ""
        theme_override_css = f"""
    .editorial-slide {{
      background-color: {slide_bg} !important;
      color: {slide_text} !important;
      font-family: '{heading_font}', 'Plus Jakarta Sans', sans-serif;
    }}
    {accent_css}
        """

    scale = specs["scale"]
    w_px = specs["pixels"].split("x")[0]
    h_px = specs["pixels"].split("x")[1]
    is_compact_layout = archetype in (
        "system_topology", "one_pager_blueprint",
        "dual_paradigm", "one_pager_dual",
        "stack_architecture",
        "decision_matrix",
        "anti_pattern_playbook",
        "editorial_hook",
        "vertical_journey",
        "proof_matrix",
        "playbook_framework",
        "editorial_cta",
    )
    slide_pad = "18px 16px" if is_compact_layout else "26px 22px"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <script src="https://www.gstatic.com/antigravity/web/dev/tailwindcss.min.js"></script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Anton&family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@500;600;700&display=swap');
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 0;
      width: {w_px}px;
      height: {h_px}px;
      overflow: hidden;
      background-color: {slide_bg};
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    }}
    .font-editorial-condensed {{
      font-family: 'Anton', 'Impact', 'Plus Jakarta Sans', sans-serif;
      text-transform: uppercase;
      letter-spacing: -0.01em;
    }}
    .font-editorial-body {{
      font-family: 'Inter', 'Plus Jakarta Sans', sans-serif;
    }}
    .editorial-slide {{
      width: {specs['css_w']};
      height: {specs['css_h']};
      transform: scale({scale});
      transform-origin: 0 0;
      background-color: {slide_bg};
      border: 1px solid #E7E4DD;
      position: relative;
      overflow: hidden;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      padding: {slide_pad};
      text-rendering: geometricPrecision;
      -webkit-font-smoothing: antialiased;
      -moz-osx-font-smoothing: grayscale;
    }}
    .editorial-slide * {{
      box-sizing: border-box;
      overflow-wrap: break-word;
      word-break: break-word;
    }}
    [contenteditable="true"] {{
      overflow-wrap: break-word;
      word-break: break-word;
      hyphens: auto;
    }}
    .font-mono-code {{
      font-family: 'JetBrains Mono', monospace;
    }}

    /* Ambient CSS/SVG Motion Engine */
    @keyframes dashTravel {{
      to {{
        stroke-dashoffset: -20;
      }}
    }}

    .motion-flow-path {{
      stroke-dasharray: 6 4;
      animation: dashTravel 1.5s linear infinite;
    }}

    @keyframes pulseDot {{
      0%, 100% {{
        opacity: 0.4;
        transform: scale(0.9);
      }}
      50% {{
        opacity: 1;
        transform: scale(1.2);
      }}
    }}

    .motion-pulse-dot {{
      animation: pulseDot 2s ease-in-out infinite;
      transform-origin: center;
    }}

    @keyframes subtleGlow {{
      0%, 100% {{
        box-shadow: 0 0 0 0 rgba(14, 165, 233, 0.4);
      }}
      50% {{
        box-shadow: 0 0 0 4px rgba(14, 165, 233, 0);
      }}
    }}

    .motion-badge-glow {{
      animation: subtleGlow 2.5s infinite;
    }}

    @keyframes fadeInUp {{
      from {{
        opacity: 0;
        transform: translateY(6px);
      }}
      to {{
        opacity: 1;
        transform: translateY(0);
      }}
    }}

    .motion-stagger {{
      animation: fadeInUp 0.4s ease-out forwards;
    }}

    /* Safe Freeze-State for crisp, zero-blur rasterization & printing */
    .export-freeze,
    .export-freeze * {{
      animation: none !important;
      transition: none !important;
      opacity: 1 !important;
    }}

    @media print {{
      * {{
        animation: none !important;
        transition: none !important;
        opacity: 1 !important;
      }}
    }}

    {theme_override_css}
  </style>
</head>
<body>
  <div class="editorial-slide export-freeze" data-slide-idx="{slide_index-1}">
    {content}
  </div>
</body>
</html>"""
