"""HTML generator for Modern Data 101 editorial social media carousels."""

import html
from typing import Any, Dict, List, Optional


def _escape(val: Any) -> str:
    """Escape HTML characters."""
    return html.escape(str(val or ""))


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
            <div class="w-10 h-10 rounded-lg bg-{color_class}-100 border border-{color_class}-300 flex items-center justify-center text-{color_class}-700 font-bold text-sm mx-auto shadow-sm">{badge}</div>
            <div class="text-[10px] font-bold text-stone-800 mt-1.5">{n_title}</div>
            <div class="text-[8.5px] text-stone-500">{n_sub}</div>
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
        <div class="text-[11px] font-bold uppercase tracking-wider text-rose-600 mb-2">{kicker}</div>
        <h2 class="text-[25px] font-extrabold text-stone-900 leading-[1.2] tracking-tight">{title}</h2>
        <p class="text-[13px] text-stone-600 font-normal mt-2.5 leading-relaxed">{subtitle}</p>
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

    old_bullets = "".join([f"<li>&bull; {_escape(p)}</li>" for p in old_way.get("points", [])[:3]])
    new_bullets = "".join([f"<li>&bull; {_escape(p)}</li>" for p in new_way.get("points", [])[:3]])

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-3">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-stone-500 mb-1">{kicker}</div>
        <h2 class="text-[22px] font-extrabold text-stone-900 leading-tight tracking-tight">{title}</h2>
      </div>

      <div class="space-y-2.5 my-auto">
        <div class="bg-rose-50/70 border border-rose-200 rounded-xl p-3">
          <div class="flex items-center justify-between mb-1.5">
            <span class="text-[11px] font-extrabold text-rose-700 uppercase tracking-wide">&#10007; {_escape(old_way.get('label'))}</span>
            <span class="text-[10px] font-bold text-rose-600 bg-rose-100 px-2 py-0.5 rounded">{_escape(old_way.get('badge'))}</span>
          </div>
          <ul class="text-[11px] text-rose-950 space-y-1">
            {old_bullets}
          </ul>
        </div>

        <div class="bg-emerald-50/80 border border-emerald-200 rounded-xl p-3">
          <div class="flex items-center justify-between mb-1.5">
            <span class="text-[11px] font-extrabold text-emerald-800 uppercase tracking-wide">&#10003; {_escape(new_way.get('label'))}</span>
            <span class="text-[10px] font-bold text-emerald-700 bg-emerald-100 px-2 py-0.5 rounded">{_escape(new_way.get('badge'))}</span>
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
    for stp in steps[:2]:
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
              <span>{s_num}. {s_title}</span>
              <span class="text-[9.5px] font-mono {badge_class} px-1.5 py-0.5 rounded">{s_badge}</span>
            </div>
            <p class="text-[10.5px] text-stone-600 mt-1">{code_tag}{s_desc}</p>
          </div>
        """)

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-3">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-emerald-600 mb-1">{kicker}</div>
        <h2 class="text-[22px] font-extrabold text-stone-900 leading-tight tracking-tight">{title}</h2>
      </div>

      <div class="space-y-2 my-auto">
        {"".join(steps_html)}
        <div class="bg-rose-50/80 border border-rose-200 rounded-xl p-2.5">
          <div class="text-[10.5px] font-bold text-rose-800">&#9888; {_escape(warning_box.get('title'))}:</div>
          <p class="text-[10px] text-rose-900 mt-0.5">{_escape(warning_box.get('desc'))}</p>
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
    for st in streams[:3]:
        color = st.get("color", "teal")
        b_title = _escape(st.get("title", "Asset Stream"))
        b_badge = _escape(st.get("badge", "Deliverable"))
        b_desc = _escape(st.get("desc", ""))
        boxes_html.append(f"""
          <div class="bg-{color}-50/80 border border-{color}-200 rounded-xl p-3">
            <div class="flex items-center justify-between text-[11.5px] font-bold text-{color}-900">
              <span>&#9642; {b_title}</span>
              <span class="text-[9.5px] font-semibold text-{color}-700">{b_badge}</span>
            </div>
            <p class="text-[10.5px] text-{color}-950 mt-1">{b_desc}</p>
          </div>
        """)

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-3">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-purple-600 mb-1">{kicker}</div>
        <h2 class="text-[22px] font-extrabold text-stone-900 leading-tight tracking-tight">{title}</h2>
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
    for m in metrics[:4]:
        val = _escape(m.get("val", "100%"))
        label = _escape(m.get("label", "Metric"))
        sub = _escape(m.get("sub", ""))
        color = m.get("color", "stone-900")
        grid_items.append(f"""
          <div class="bg-white border border-[#E7E4DD] rounded-xl p-2.5 text-center shadow-sm">
            <div class="text-2xl font-extrabold text-{color}">{val}</div>
            <div class="text-[10px] font-bold text-stone-500 uppercase mt-0.5">{label}</div>
            <div class="text-[9px] text-emerald-600 mt-0.5 font-semibold">{sub}</div>
          </div>
        """)

    footer_handle = f"Follow {brand_handle}" if brand_handle else "Autumn Repurpose"

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-3">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-amber-600 mb-1">{kicker}</div>
        <h2 class="text-[22px] font-extrabold text-stone-900 leading-tight tracking-tight">{title}</h2>
      </div>

      <div class="space-y-2.5 my-auto">
        <div class="grid grid-cols-2 gap-2">
          {"".join(grid_items)}
        </div>
        <div class="bg-stone-900 text-white rounded-xl p-2.5 text-center shadow-sm">
          <div class="text-[11.5px] font-bold">{_escape(cta_box.get('title'))}</div>
          <div class="text-[10px] text-stone-400 mt-0.5">{_escape(cta_box.get('sub'))}</div>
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
        f'<span class="text-xs text-stone-800 leading-relaxed">{_escape(b)}</span></div>'
        for idx, b in enumerate(bullets[:4])
    ])

    return f"""
      <div>
        <div class="flex items-center justify-between border-b border-[#E7E4DD] pb-3 mb-3">
          <span class="text-[10px] font-bold tracking-[0.2em] uppercase text-sky-700">{brand_cat}</span>
          <span class="text-[10px] font-bold tracking-widest uppercase text-stone-400">{counter}</span>
        </div>
        <div class="text-[11px] font-bold uppercase tracking-wider text-sky-600 mb-1">KEY INSIGHT</div>
        <h2 class="text-[22px] font-extrabold text-stone-900 leading-tight tracking-tight">{title}</h2>
      </div>

      <div class="space-y-2 my-auto">
        {bullets_html}
      </div>

      <div class="border-t border-[#E7E4DD] pt-3 flex items-center justify-between text-stone-500 text-[11px] font-semibold">
        <span>Autumn Editorial Series</span>
        <span class="text-sky-700 font-bold flex items-center gap-1">{swipe_cue}</span>
      </div>
    """


def generate_carousel_html(deck_data: Dict[str, Any], channel: str = "instagram", brand: Optional[Dict[str, str]] = None) -> str:
    """Compile an interactive, responsive HTML presentation with high-res PNG export."""
    brand = brand or {}
    brand_name = brand.get("name") or "AUTUMN"
    brand_handle = brand.get("handle") or "@AutumnRepurpose"
    brand_cat = f"{brand_name.upper()} &bull; STRATEGY"
    brand_series = f"{brand_name} Architecture Series"

    specs = get_channel_specs(channel)
    deck_title = _escape(deck_data.get("title") or "Social Carousel Deck")
    slides = deck_data.get("slides", [])
    total_slides = len(slides)

    slides_rendered = []
    for idx, slide in enumerate(slides, start=1):
        counter = f"{idx:02d} / {total_slides:02d}"
        archetype = slide.get("archetype")
        is_last = (idx == total_slides)

        if archetype == "hook_circuit" or (idx == 1 and not slide.get("bullets")):
            content = _render_hook_circuit(slide, brand_cat, brand_series, counter, specs["swipe_cue"])
        elif archetype == "comparison" or idx == 2:
            content = _render_comparison(slide, brand_cat, counter, specs["swipe_cue"])
        elif archetype == "pipeline_steps" or idx == 3:
            content = _render_pipeline_steps(slide, brand_cat, counter, specs["swipe_cue"])
        elif archetype == "multiplier_streams" or idx == 4:
            content = _render_multiplier_streams(slide, brand_cat, counter, specs["swipe_cue"])
        elif archetype == "metric_grid_cta" or is_last:
            content = _render_metric_grid_cta(slide, brand_cat, brand_handle, counter, specs["cta_action"])
        else:
            content = _render_fallback_card(slide, brand_cat, counter, specs["swipe_cue"])

        slides_rendered.append(f"""
          <div id="slide-{idx}" class="editorial-slide" style="width: {specs['css_w']}; height: {specs['css_h']};">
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
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700&display=swap');

    body {{
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      background-color: #0F172A;
      color: #1E293B;
    }}

    .editorial-slide {{
      background-color: #FAF8F5;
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
    }}

    .font-mono-code {{
      font-family: 'JetBrains Mono', monospace;
    }}
  </style>
</head>
<body class="min-h-screen py-8 px-4 md:px-8 flex flex-col items-center">

  <div class="w-full max-w-6xl flex flex-wrap items-center justify-between gap-4 mb-6 text-white">
    <div>
      <div class="text-xs font-bold tracking-widest uppercase text-sky-400">{specs['name']} Carousel Deck &bull; {specs['ratio']} Ratio ({specs['pixels']})</div>
      <h1 class="text-xl md:text-2xl font-extrabold tracking-tight">{deck_title}</h1>
    </div>

    <div class="flex items-center gap-3">
      <span class="text-xs text-slate-400 font-medium">Rendered in Modern Data 101 Editorial Style</span>
      <button onclick="downloadAll()" class="px-4 py-2 rounded-lg bg-sky-500 hover:bg-sky-600 text-white font-semibold text-xs transition shadow flex items-center gap-2">
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
        Download All Slides (PNG)
      </button>
    </div>
  </div>

  <div class="w-full max-w-6xl flex gap-6 overflow-x-auto pb-8 pt-2 scrollbar-thin">
    {"".join(slides_rendered)}
  </div>

  <script src="https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js"></script>
  <script>
    async function downloadSlide(slideId, slideNumber) {{
      const element = document.getElementById(slideId);
      if (!element) return;
      
      const canvas = await html2canvas(element, {{
        scale: {specs['scale']},
        useCORS: true,
        backgroundColor: '#FAF8F5'
      }});
      
      const link = document.createElement('a');
      link.download = `Slide_${{slideNumber}}_{channel}.png`;
      link.href = canvas.toDataURL('image/png');
      link.click();
    }}

    async function downloadAll() {{
      const total = {total_slides};
      for (let i = 1; i <= total; i++) {{
        await downloadSlide(`slide-${{i}}`, i);
        await new Promise(r => setTimeout(r, 500));
      }}
    }}
  </script>
</body>
</html>
"""
