/**
 * Template Studio JavaScript - Interactive Split-Screen Live Preview & Pre-Computation Hub
 */

(function () {
  const TEMPLATE_METADATA = {
    carousel: {
      bold_editorial: {
        name: "Bold Editorial Playbook",
        desc: "Neel Sikdar visual-editorial style with condensed typography, solid crimson red highlight boxes, and milestone journeys.",
        tags: ["Neel Sikdar", "Playbook", "1080x1350", "High Contrast"],
        ratio: "ratio-portrait",
      },
      one_pager: {
        name: "Architectural One-Pager",
        desc: "Executive 4:5 cheat sheet with dual-paradigm architecture comparisons, metric callouts, and step flows.",
        tags: ["Cheat Sheet", "Architecture", "1-Slide", "4:5 Portrait"],
        ratio: "ratio-portrait",
      },
      visual_infographic: {
        name: "Visual Infographic",
        desc: "Minimalist visual-first layout emphasizing crisp cards, diagrams, and low-text density.",
        tags: ["Infographic", "Minimalist", "Diagram-First"],
        ratio: "ratio-portrait",
      },
      classic: {
        name: "Classic Editorial",
        desc: "Balanced multi-channel carousel with clean typography, contrast panels, and structured steps.",
        tags: ["Classic", "Balanced", "Multi-Channel"],
        ratio: "ratio-square",
      },
      listicle: {
        name: "Tactical Listicle",
        desc: "Punchy, fast-reading breakdown of 5 core engineering tactics or architecture principles.",
        tags: ["Listicle", "Actionable", "Fast-Paced"],
        ratio: "ratio-square",
      },
      story: {
        name: "Narrative Story Arc",
        desc: "Engaging case study sequence: Hook, problem, crisis, breakthrough, and key takeaways.",
        tags: ["Case Study", "Story Arc", "Narrative"],
        ratio: "ratio-portrait",
      },
    },
    blog: {
      classic: {
        name: "Modern Data 101 Publication",
        desc: "Publication-grade Substack essay with thesis statement, deep-dive sections, and inline SVGs.",
        tags: ["Longform", "Substack Style", "SVG Diagrams"],
        ratio: "ratio-desktop",
      },
      how_to: {
        name: "Engineering How-To",
        desc: "Step-by-step technical implementation tutorial with phases, checklists, and code snippets.",
        tags: ["Tutorial", "Checklists", "Technical"],
        ratio: "ratio-desktop",
      },
      listicle: {
        name: "Curated Technical Deep-Dive",
        desc: "Pillar-by-pillar comparative analysis highlighting architectural trade-offs.",
        tags: ["Pillars", "Deep-Dive", "Comparative"],
        ratio: "ratio-desktop",
      },
    },
  };

  const state = {
    jobId: null,
    jobData: null,
    draftsMap: new Map(), // key: `${format}:${templateId}` -> draft object
    currentFormat: "carousel",
    currentTemplateId: "bold_editorial",
    currentSlide: 1,
    totalSlides: 1,
    isDrawerOpen: false,
  };

  function initTemplateStudio() {
    const btnDrawer = document.getElementById("btn-studio-summary");
    const btnDrawerClose = document.getElementById("summary-drawer-close");
    const btnFinalize = document.getElementById("btn-studio-finalize");
    const btnPrevSlide = document.getElementById("stage-btn-prev");
    const btnNextSlide = document.getElementById("stage-btn-next");
    const tabCarousel = document.getElementById("studio-tab-carousel");
    const tabBlog = document.getElementById("studio-tab-blog");

    if (btnDrawer) {
      btnDrawer.addEventListener("click", () => toggleSummaryDrawer(true));
    }
    if (btnDrawerClose) {
      btnDrawerClose.addEventListener("click", () => toggleSummaryDrawer(false));
    }
    if (tabCarousel) {
      tabCarousel.addEventListener("click", () => switchFormat("carousel"));
    }
    if (tabBlog) {
      tabBlog.addEventListener("click", () => switchFormat("blog"));
    }
    if (btnPrevSlide) {
      btnPrevSlide.addEventListener("click", () => stepSlide(-1));
    }
    if (btnNextSlide) {
      btnNextSlide.addEventListener("click", () => stepSlide(1));
    }
    if (btnFinalize) {
      btnFinalize.addEventListener("click", finalizeSelection);
    }

    // Ratio toggle buttons
    document.querySelectorAll(".stage-ratio-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".stage-ratio-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        const ratio = btn.dataset.ratio;
        const container = document.getElementById("studio-iframe-container");
        if (container) {
          container.className = `studio-iframe-container ${ratio}`;
        }
      });
    });
  }

  let pollInterval = null;

  async function pollDrafts(jobId) {
    if (!jobId) return;
    try {
      const draftsRes = await fetch(`/api/jobs/${jobId}/drafts`).then((r) => r.json());
      const drafts = draftsRes.drafts || [];
      if (drafts.length > 0) {
        drafts.forEach((d) => {
          state.draftsMap.set(`${d.format}:${d.template_id}`, d);
        });

        renderCatalog();

        // If current template now has preview, render it
        const currentDraft = state.draftsMap.get(`${state.currentFormat}:${state.currentTemplateId}`);
        if (currentDraft && currentDraft.preview_html) {
          const iframe = document.getElementById("studio-preview-iframe");
          if (iframe && iframe.srcdoc !== currentDraft.preview_html) {
            iframe.srcdoc = currentDraft.preview_html;
          }
          if (state.currentFormat === "carousel") {
            const slides = (currentDraft.draft_data && currentDraft.draft_data.slides) || [];
            state.totalSlides = Math.max(1, slides.length);
            updateStepper();
          } else {
            const stepper = document.getElementById("stage-stepper-controls");
            if (stepper) stepper.style.display = "none";
          }
        }
      }

      if (drafts.length >= 9) {
        if (pollInterval) {
          clearInterval(pollInterval);
          pollInterval = null;
        }
      }
    } catch (err) {
      console.warn("Poll drafts error:", err);
    }
  }

  async function openTemplateStudio(jobId) {
    state.jobId = jobId;
    if (pollInterval) {
      clearInterval(pollInterval);
      pollInterval = null;
    }

    const badge = document.getElementById("studio-job-badge");
    if (badge) badge.textContent = `JOB: ${jobId.slice(0, 8)}...`;

    // Fetch job details and drafts
    try {
      const [jobRes, draftsRes] = await Promise.all([
        fetch(`/api/jobs/${jobId}`).then((r) => r.json()),
        fetch(`/api/jobs/${jobId}/drafts`).then((r) => r.json()),
      ]);

      state.jobData = jobRes;
      state.draftsMap.clear();

      const drafts = draftsRes.drafts || [];
      drafts.forEach((d) => {
        state.draftsMap.set(`${d.format}:${d.template_id}`, d);
      });

      populateExecutiveSummary(jobRes);
      renderCatalog();

      // Default template selection
      const firstCarouselDraft = drafts.find((d) => d.format === "carousel");
      if (firstCarouselDraft) {
        selectTemplate("carousel", firstCarouselDraft.template_id);
      } else if (drafts.length > 0) {
        selectTemplate(drafts[0].format, drafts[0].template_id);
      } else {
        selectTemplate("carousel", "bold_editorial");
      }

      // If drafts are still synthesizing (less than 9), poll periodically
      if (drafts.length < 9) {
        pollInterval = setInterval(() => pollDrafts(jobId), 1500);
        setTimeout(() => {
          if (pollInterval) {
            clearInterval(pollInterval);
            pollInterval = null;
          }
        }, 45000);
      }
    } catch (err) {
      console.error("Failed to load template studio data:", err);
    }
  }

  function switchFormat(format) {
    state.currentFormat = format;
    document.querySelectorAll(".studio-format-tab").forEach((tab) => {
      tab.classList.toggle("active", tab.dataset.format === format);
    });

    renderCatalog();

    // Select first template of this format
    const candidate = Array.from(state.draftsMap.values()).find((d) => d.format === format);
    if (candidate) {
      selectTemplate(format, candidate.template_id);
    } else {
      const metaKeys = Object.keys(TEMPLATE_METADATA[format] || {});
      if (metaKeys.length > 0) {
        selectTemplate(format, metaKeys[0]);
      }
      if (state.jobId) {
        pollDrafts(state.jobId);
      }
    }
  }

  function renderCatalog() {
    const catalogContainer = document.getElementById("studio-catalog-list");
    if (!catalogContainer) return;
    catalogContainer.innerHTML = "";

    const templates = TEMPLATE_METADATA[state.currentFormat] || {};
    Object.entries(templates).forEach(([templateId, meta]) => {
      const draftKey = `${state.currentFormat}:${templateId}`;
      const draft = state.draftsMap.get(draftKey);
      const isReady = !!draft;

      const card = document.createElement("div");
      card.className = `template-card ${state.currentTemplateId === templateId ? "active" : ""}`;
      card.dataset.templateId = templateId;
      card.dataset.format = state.currentFormat;

      card.innerHTML = `
        <div class="template-card-header">
          <h3 class="template-card-title">${meta.name}</h3>
          ${isReady ? '<span class="template-tag tag-teal">⚡ Ready (0ms)</span>' : '<span class="template-tag">Generating...</span>'}
        </div>
        <p class="template-card-desc">${meta.desc}</p>
        <div class="template-card-tags">
          ${meta.tags.map((t) => `<span class="template-tag ${t.includes("4:5") || t.includes("Neel") ? "tag-gold" : ""}">${t}</span>`).join("")}
        </div>
      `;

      card.addEventListener("click", () => {
        selectTemplate(state.currentFormat, templateId);
      });

      catalogContainer.appendChild(card);
    });
  }

  function selectTemplate(format, templateId) {
    state.currentFormat = format;
    state.currentTemplateId = templateId;

    // Update active catalog card styling
    document.querySelectorAll(".template-card").forEach((card) => {
      const match = card.dataset.templateId === templateId && card.dataset.format === format;
      card.classList.toggle("active", match);
    });

    const meta = (TEMPLATE_METADATA[format] || {})[templateId] || { name: templateId, ratio: "ratio-portrait" };
    const stageTitle = document.getElementById("stage-template-title");
    if (stageTitle) stageTitle.textContent = `${meta.name} (${format.toUpperCase()})`;

    // Adjust aspect ratio container
    const container = document.getElementById("studio-iframe-container");
    if (container) {
      container.className = `studio-iframe-container ${meta.ratio || "ratio-portrait"}`;
    }

    // Always hide stepper for non-carousel formats
    const stepper = document.getElementById("stage-stepper-controls");
    if (format !== "carousel" && stepper) {
      stepper.style.display = "none";
    }

    const draftKey = `${format}:${templateId}`;
    const draft = state.draftsMap.get(draftKey);
    const iframe = document.getElementById("studio-preview-iframe");

    if (draft && draft.preview_html) {
      // 0ms INSTANT SWITCHING VIA SRCDOC
      iframe.srcdoc = draft.preview_html;

      // Update slide counts if carousel
      if (format === "carousel") {
        const slides = (draft.draft_data && draft.draft_data.slides) || [];
        state.totalSlides = Math.max(1, slides.length);
        state.currentSlide = 1;
        updateStepper();
      }
    } else {
      iframe.srcdoc = `<div style="display:flex;align-items:center;justify-content:center;height:100%;font-family:sans-serif;color:#64748b;">Loading live preview for ${meta.name}...</div>`;
      if (state.jobId) {
        pollDrafts(state.jobId);
      }
    }
  }

  function updateStepper() {
    const stepper = document.getElementById("stage-stepper-controls");
    if (!stepper) return;
    stepper.style.display = state.currentFormat === "carousel" ? "flex" : "none";

    const text = document.getElementById("stage-step-counter");
    if (text) text.textContent = `Slide ${state.currentSlide} of ${state.totalSlides}`;

    const btnPrev = document.getElementById("stage-btn-prev");
    const btnNext = document.getElementById("stage-btn-next");
    if (btnPrev) btnPrev.disabled = state.currentSlide <= 1;
    if (btnNext) btnNext.disabled = state.currentSlide >= state.totalSlides;
  }

  function stepSlide(delta) {
    const nextSlide = state.currentSlide + delta;
    if (nextSlide >= 1 && nextSlide <= state.totalSlides) {
      state.currentSlide = nextSlide;
      updateStepper();

      // Scroll/jump slide in iframe
      const iframe = document.getElementById("studio-preview-iframe");
      if (iframe && iframe.contentWindow) {
        try {
          const targetEl = iframe.contentDocument.getElementById(`slide-${nextSlide}`);
          if (targetEl) {
            targetEl.scrollIntoView({ behavior: "smooth" });
          }
        } catch (e) {
          // ignore cross-origin if any
        }
      }
    }
  }

  function toggleSummaryDrawer(open) {
    const drawer = document.getElementById("studio-summary-drawer");
    if (!drawer) return;
    state.isDrawerOpen = typeof open === "boolean" ? open : !state.isDrawerOpen;
    drawer.classList.toggle("open", state.isDrawerOpen);
  }

  function populateExecutiveSummary(job) {
    const container = document.getElementById("summary-drawer-body");
    if (!container) return;

    const opts = (job && job.options) || {};
    const sum = opts.executive_summary || {};

    const thesis = sum.thesis || (job && job.source_value) || "No executive summary available.";
    const takeaways = sum.takeaways || ["Standard analysis extracted from source content."];
    const metrics = sum.metrics || ["Platform High Efficiency"];
    const flow = sum.flow || ["1. Ingest", "2. Synthesize", "3. Finalize"];

    container.innerHTML = `
      <div class="summary-card">
        <div class="summary-card-title">Core Thesis</div>
        <p class="summary-card-text">${thesis}</p>
      </div>

      <div class="summary-card">
        <div class="summary-card-title">Key Takeaways</div>
        <ul class="summary-bullet-list">
          ${takeaways.map((t) => `<li>${t}</li>`).join("")}
        </ul>
      </div>

      <div class="summary-card">
        <div class="summary-card-title">Key Hard Metrics</div>
        <div>
          ${metrics.map((m) => `<span class="summary-metric-pill">${m}</span>`).join("")}
        </div>
      </div>

      <div class="summary-card">
        <div class="summary-card-title">Chronological / Step Flow</div>
        <ul class="summary-bullet-list">
          ${flow.map((f) => `<li>${f}</li>`).join("")}
        </ul>
      </div>
    `;
  }

  async function finalizeSelection() {
    if (!state.jobId) return;
    const meta = (TEMPLATE_METADATA[state.currentFormat] || {})[state.currentTemplateId] || { name: state.currentTemplateId };
    const confirmed = confirm(`Finalize and render high-resolution assets using "${meta.name}"?\n\nThis will run a targeted AI narrative expansion specifically for this template, then render 1080x1350 PNG slides, an animated 6-second MP4 reel, and standalone publication files.`);
    if (!confirmed) return;

    const btnFinalize = document.getElementById("btn-finalize-template");
    const origHtml = btnFinalize ? btnFinalize.innerHTML : "";
    if (btnFinalize) {
      btnFinalize.disabled = true;
      btnFinalize.innerHTML = `<span class="spinner" style="display:inline-block; width:14px; height:14px; border:2px solid #fff; border-top-color:transparent; border-radius:50%; animation:spin 1s linear infinite; vertical-align:middle; margin-right:8px;"></span> Refining narrative copy with AI & rendering high-res assets...`;
    }

    try {
      const res = await fetch(`/api/jobs/${state.jobId}/finalize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          format: state.currentFormat,
          template_id: state.currentTemplateId,
          expand_with_ai: true,
        }),
      });

      if (res.ok) {
        const data = await res.json();
        alert(`Master high-res asset finalization complete!\n\nAll deliverables (PNG slides, video loop, markdown) are packaged into a 1-click ZIP bundle.\nDirecting to the Presentation Hub...`);
        if (window.openPresentationHub) {
          window.openPresentationHub(state.jobId);
        } else {
          window.location.hash = "#history";
        }
      } else {
        const err = await res.json();
        alert(`Finalization failed: ${err.detail || "Unknown error"}`);
      }
    } catch (err) {
      alert(`Network error: ${err.message}`);
    } finally {
      if (btnFinalize) {
        btnFinalize.disabled = false;
        btnFinalize.innerHTML = origHtml;
      }
    }
  }

  // Export to global scope
  window.openTemplateStudio = openTemplateStudio;
  window.initTemplateStudio = initTemplateStudio;

  document.addEventListener("DOMContentLoaded", initTemplateStudio);
})();
