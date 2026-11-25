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
    customDraftsMap: new Map(), // key: `${format}:${templateId}` -> custom edited draft object
    currentFormat: "carousel",
    currentTemplateId: "bold_editorial",
    currentSlide: 1,
    totalSlides: 1,
    isDrawerOpen: false,
    isEditMode: true,
    hasUnsavedStudioChanges: false,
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

    // In-Studio Live Editing Controls
    const btnEditMode = document.getElementById("btn-studio-edit-mode");
    const btnSaveDraft = document.getElementById("btn-studio-save-draft");
    const btnResetDraft = document.getElementById("btn-studio-reset-draft");
    const btnResetLayout = document.getElementById("btn-studio-reset-layout");

    if (btnEditMode) {
      if (state.isEditMode) {
        btnEditMode.textContent = "👁️ View Mode";
        btnEditMode.style.background = "#0284c7";
        btnEditMode.style.color = "#ffffff";
        btnEditMode.style.borderColor = "#38bdf8";
      }
      btnEditMode.addEventListener("click", toggleStudioEditMode);
    }
    if (btnSaveDraft) {
      btnSaveDraft.addEventListener("click", saveStudioDraft);
    }
    if (btnResetDraft) {
      btnResetDraft.addEventListener("click", resetStudioDraft);
    }
    if (btnResetLayout) {
      btnResetLayout.addEventListener("click", resetSlideLayout);
    }

    // Job Selector Dropdown
    const jobSelect = document.getElementById("studio-job-select");
    if (jobSelect) {
      jobSelect.addEventListener("change", (e) => {
        const selectedId = e.target.value;
        if (selectedId && selectedId !== state.jobId) {
          openTemplateStudio(selectedId);
        }
      });
    }

    // GitHub Code Source Modal Wiring
    const btnGhModal = document.getElementById("btn-studio-github-modal");
    const ghModal = document.getElementById("studio-github-modal");
    const btnCloseGhModal = document.getElementById("btn-close-github-modal");
    const btnCancelGhModal = document.getElementById("btn-cancel-github-modal");
    const btnApplyGhCode = document.getElementById("btn-apply-github-code");
    const modalGhUrl = document.getElementById("modal-github-url");
    const modalGhStatus = document.getElementById("modal-github-status");

    if (btnGhModal && ghModal) {
      btnGhModal.addEventListener("click", () => {
        ghModal.style.display = "flex";
        if (modalGhStatus) modalGhStatus.style.display = "none";
        const currentDraft = state.draftsMap.get(`${state.currentFormat}:${state.currentTemplateId}`);
        const currentUrl = currentDraft?.draft_data?.github_repo_url || "";
        if (modalGhUrl && currentUrl) {
          modalGhUrl.value = currentUrl;
        }
      });
    }

    const closeGhModal = () => {
      if (ghModal) ghModal.style.display = "none";
    };
    if (btnCloseGhModal) btnCloseGhModal.addEventListener("click", closeGhModal);
    if (btnCancelGhModal) btnCancelGhModal.addEventListener("click", closeGhModal);
    if (ghModal) {
      ghModal.addEventListener("click", (e) => {
        if (e.target === ghModal) closeGhModal();
      });
    }

    if (btnApplyGhCode) {
      btnApplyGhCode.addEventListener("click", async () => {
        const url = modalGhUrl ? modalGhUrl.value.trim() : "";
        if (!url) {
          alert("Please enter a valid GitHub repository URL.");
          return;
        }
        if (!state.jobId) return;

        if (modalGhStatus) {
          modalGhStatus.style.display = "block";
          modalGhStatus.style.background = "#0c4a6e";
          modalGhStatus.style.color = "#38bdf8";
          modalGhStatus.textContent = "⏳ Scanning repository and matching authentic code blocks...";
        }
        btnApplyGhCode.disabled = true;

        try {
          const res = await fetch(`/api/jobs/${state.jobId}/github-code/match`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              github_repo_url: url,
              template_id: state.currentTemplateId,
            }),
          });
          if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.detail || "Failed to match GitHub code blocks");
          }
          const data = await res.json();
          const draftKey = `${state.currentFormat}:${state.currentTemplateId}`;
          const existing = state.draftsMap.get(draftKey) || {};
          existing.draft_data = data.draft_data;
          existing.preview_html = data.preview_html;
          state.draftsMap.set(draftKey, existing);

          const iframe = document.getElementById("studio-preview-iframe");
          if (iframe && data.preview_html) {
            iframe.srcdoc = data.preview_html;
          }

          if (modalGhStatus) {
            modalGhStatus.style.background = "#064e3b";
            modalGhStatus.style.color = "#34d399";
            modalGhStatus.textContent = `✅ Success! Matched ${data.matched_blocks_count || 1} authentic code block(s) from GitHub.`;
          }

          setTimeout(() => {
            closeGhModal();
            btnApplyGhCode.disabled = false;
          }, 1200);
        } catch (err) {
          if (modalGhStatus) {
            modalGhStatus.style.background = "#450a0a";
            modalGhStatus.style.color = "#f87171";
            modalGhStatus.textContent = `❌ ${err.message}`;
          }
          btnApplyGhCode.disabled = false;
        }
      });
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

  async function populateJobSelect(currentJobId) {
    const select = document.getElementById("studio-job-select");
    if (!select) return;
    try {
      const res = await fetch("/api/jobs").then((r) => r.json());
      const jobs = res.jobs || [];
      select.innerHTML = jobs
        .map((j) => {
          const dateStr = j.created_at ? new Date(j.created_at).toLocaleTimeString() : "";
          const snippet = (j.source_value || "").slice(0, 30);
          return `<option value="${j.id}" ${j.id === currentJobId ? "selected" : ""}>${j.id.slice(0, 8)} - ${snippet} (${dateStr})</option>`;
        })
        .join("");
    } catch (e) {
      console.warn("Failed to populate job select:", e);
    }
  }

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
        let currentDraft = state.customDraftsMap.get(`${state.currentFormat}:${state.currentTemplateId}`) || state.draftsMap.get(`${state.currentFormat}:${state.currentTemplateId}`);
        
        // If current template draft is still missing, auto-fallback to any ready draft in current format
        if (!currentDraft) {
          const readyDraftInFormat = drafts.find((d) => d.format === state.currentFormat);
          if (readyDraftInFormat) {
            state.currentTemplateId = readyDraftInFormat.template_id;
            currentDraft = readyDraftInFormat;
            renderCatalog();
          }
        }

        if (currentDraft && currentDraft.preview_html) {
          const iframe = document.getElementById("studio-preview-iframe");
          if (iframe && iframe.srcdoc !== currentDraft.preview_html) {
            iframe.onload = () => {
              applyStudioEditModeToIframe();
            };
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

    populateJobSelect(jobId);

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

      // Trigger precomputation immediately if drafts are incomplete (< 9)
      if (drafts.length < 9) {
        fetch(`/api/jobs/${jobId}/precompute`, { method: "POST" }).catch((err) => {
          console.warn("Auto-trigger precomputation error:", err);
        });
        if (!pollInterval) {
          pollInterval = setInterval(() => pollDrafts(jobId), 1500);
          setTimeout(() => {
            if (pollInterval) {
              clearInterval(pollInterval);
              pollInterval = null;
            }
          }, 45000);
        }
      }

      // Default template selection
      const firstCarouselDraft = drafts.find((d) => d.format === "carousel");
      if (firstCarouselDraft) {
        selectTemplate("carousel", firstCarouselDraft.template_id);
      } else if (drafts.length > 0) {
        selectTemplate(drafts[0].format, drafts[0].template_id);
      } else {
        selectTemplate("carousel", "bold_editorial");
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

    const btnGhModal = document.getElementById("btn-studio-github-modal");
    if (btnGhModal) {
      btnGhModal.style.display = format === "blog" ? "inline-flex" : "none";
    }

    const draftKey = `${format}:${templateId}`;
    const customDraft = state.customDraftsMap.get(draftKey);
    const draft = customDraft || state.draftsMap.get(draftKey);
    const iframe = document.getElementById("studio-preview-iframe");

    // Update reset/save draft buttons visibility
    const btnResetDraft = document.getElementById("btn-studio-reset-draft");
    const btnSaveDraft = document.getElementById("btn-studio-save-draft");
    if (btnResetDraft) btnResetDraft.style.display = customDraft ? "inline-flex" : "none";
    if (btnSaveDraft) btnSaveDraft.style.display = state.hasUnsavedStudioChanges ? "inline-flex" : "none";

    if (draft && draft.preview_html) {
      // 0ms INSTANT SWITCHING VIA SRCDOC
      iframe.onload = () => {
        applyStudioEditModeToIframe();
      };
      iframe.srcdoc = draft.preview_html;

      // Update slide counts if carousel
      if (format === "carousel") {
        const slides = (draft.draft_data && draft.draft_data.slides) || [];
        state.totalSlides = Math.max(1, slides.length);
        state.currentSlide = 1;
        updateStepper();
      }
    } else {
      iframe.srcdoc = `<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;font-family:system-ui,-apple-system,sans-serif;color:#94a3b8;gap:12px;background:#090d16;">
        <div style="width:28px;height:28px;border:3px solid #334155;border-top-color:#0d9488;border-radius:50%;animation:spin 1s linear infinite;"></div>
        <div style="font-size:0.95rem;font-weight:600;color:#f8fafc;">Synthesizing ${meta.name}...</div>
        <div style="font-size:0.8rem;color:#64748b;">Code-rendered zero-token preview generating in background</div>
        <style>@keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }</style>
      </div>`;
      if (state.jobId) {
        fetch(`/api/jobs/${state.jobId}/precompute`, { method: "POST" }).catch(() => {});
        if (!pollInterval) {
          pollInterval = setInterval(() => pollDrafts(state.jobId), 1500);
          setTimeout(() => {
            if (pollInterval) {
              clearInterval(pollInterval);
              pollInterval = null;
            }
          }, 45000);
        }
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

  function toggleStudioEditMode() {
    state.isEditMode = !state.isEditMode;
    const btn = document.getElementById("btn-studio-edit-mode");
    if (btn) {
      if (state.isEditMode) {
        btn.textContent = "👁️ View Mode";
        btn.style.background = "#0284c7";
        btn.style.color = "#ffffff";
        btn.style.borderColor = "#38bdf8";
      } else {
        btn.textContent = "✏️ Edit Mode";
        btn.style.background = "#0f172a";
        btn.style.color = "#38bdf8";
        btn.style.borderColor = "#0284c7";
      }
    }
    applyStudioEditModeToIframe();
  }

  function applyStudioEditModeToIframe() {
    const iframe = document.getElementById("studio-preview-iframe");
    if (!iframe) return;
    try {
      const doc = iframe.contentDocument || iframe.contentWindow?.document;
      if (!doc) return;

      const btnResetLayout = document.getElementById("btn-studio-reset-layout");
      if (btnResetLayout) {
        btnResetLayout.style.display = (state.isEditMode && state.currentFormat === "carousel") ? "inline-flex" : "none";
      }

      let styleTag = doc.getElementById("autumn-editable-style");
      if (!styleTag) {
        styleTag = doc.createElement("style");
        styleTag.id = "autumn-editable-style";
        styleTag.textContent = `
          [contenteditable="true"] {
            outline: 1.5px dashed rgba(2, 132, 199, 0.45) !important;
            border-radius: 4px !important;
            cursor: text !important;
            transition: outline 0.15s ease, background 0.15s ease !important;
          }
          [contenteditable="true"]:hover {
            outline: 1.5px dashed #0284c7 !important;
            background: rgba(2, 132, 199, 0.08) !important;
          }
          [contenteditable="true"]:focus {
            outline: 2px solid #0284c7 !important;
            background: rgba(2, 132, 199, 0.12) !important;
          }
          .autumn-draggable-item {
            cursor: grab !important;
            touch-action: none !important;
            transition: box-shadow 0.15s ease, outline 0.15s ease;
          }
          .autumn-draggable-item:hover {
            outline: 1.5px dashed #0284c7 !important;
          }
          .autumn-draggable-item.is-dragging {
            cursor: grabbing !important;
            opacity: 0.92 !important;
            box-shadow: 0 16px 36px rgba(0, 0, 0, 0.35) !important;
            z-index: 9999 !important;
            outline: 2px solid #38bdf8 !important;
            user-select: none !important;
          }
          .snap-guide-line {
            position: absolute;
            pointer-events: none;
            z-index: 9998;
          }
          .snap-guide-x {
            top: 0;
            bottom: 0;
            width: 1px;
            border-left: 1.5px dashed #38bdf8;
          }
          .snap-guide-y {
            left: 0;
            right: 0;
            height: 1px;
            border-top: 1.5px dashed #38bdf8;
          }
          .custom-drag-positioned {
            box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.45);
          }
          .code-card pre code[contenteditable="true"],
          pre code[contenteditable="true"],
          code[contenteditable="true"] {
            outline: 1.5px dashed rgba(56, 189, 248, 0.6) !important;
            outline-offset: 3px !important;
            cursor: text !important;
            white-space: pre !important;
            font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace !important;
            tab-size: 2 !important;
            display: block !important;
            min-height: 2em;
            user-select: text !important;
            -webkit-user-select: text !important;
            border-radius: 4px;
          }
          .code-card pre code[contenteditable="true"]:hover,
          pre code[contenteditable="true"]:hover,
          code[contenteditable="true"]:hover {
            outline: 1.5px dashed #38bdf8 !important;
            background-color: rgba(56, 189, 248, 0.05) !important;
          }
          .code-card pre code[contenteditable="true"]:focus,
          pre code[contenteditable="true"]:focus,
          code[contenteditable="true"]:focus {
            outline: 2px solid #38bdf8 !important;
            background-color: rgba(56, 189, 248, 0.08) !important;
          }
        `;
        doc.head.appendChild(styleTag);
      }

      const selector = "h1, h2, h3, h4, p, li, span.font-bold, .text-center div, .slide-headline, .slide-kicker, .slide-subtitle, .highlight, .highlight-box, .stat-number, .stat-label, .stat-delta, .quote-body, .quote-author, .quote-cite, .milestone-title, .milestone-desc, .journey-step, .kicker-badge, .badge, .node-label, .node-title, .node-sub, .node-desc, .comp-title, .comp-desc, .layer-title, .pillar-title, .rule-title, .rule-desc, .anti-pattern-item, .matrix-cell-title, .matrix-cell-desc, .takeaway-text, .step-badge, .step-title, .step-desc, .metric-pill, .summary-quote, .editorial-red-box, .font-editorial-condensed, [data-field], [data-draggable], pre code, code[data-field], [data-field='code_snippet'], .code-card pre code";

      doc.querySelectorAll(selector).forEach((el) => {
        if (el.tagName === "PRE" && el.querySelector("code")) return;
        if (el.classList.contains("editorial-slide") || el.classList.contains("slide-card") || el.id?.startsWith("slide-")) return;
        if (el.classList.contains("code-card") || el.classList.contains("code-bar") || el.classList.contains("table-wrap")) return;
        if (state.isEditMode) {
          el.setAttribute("contenteditable", "true");
          el.setAttribute("spellcheck", "false");
          if (state.currentFormat === "carousel" && el.tagName !== "CODE" && !el.closest(".code-card")) {
            el.classList.add("autumn-draggable-item");
          }
        } else {
          el.removeAttribute("contenteditable");
          el.classList.remove("autumn-draggable-item", "is-dragging");
        }
      });

      if (!doc._autumnStudioCodeTabBound) {
        doc._autumnStudioCodeTabBound = true;
        doc.addEventListener("keydown", (e) => {
          if (e.key === "Tab") {
            const codeEl = e.target.closest("code[contenteditable='true'], pre[contenteditable='true']");
            if (codeEl) {
              e.preventDefault();
              if (doc.queryCommandSupported && doc.queryCommandSupported("insertText")) {
                doc.execCommand("insertText", false, "  ");
              } else {
                const sel = doc.getSelection();
                if (sel && sel.rangeCount > 0) {
                  const range = sel.getRangeAt(0);
                  range.deleteContents();
                  const textNode = doc.createTextNode("  ");
                  range.insertNode(textNode);
                  range.setStartAfter(textNode);
                  range.setEndAfter(textNode);
                  sel.removeAllRanges();
                  sel.addRange(range);
                }
              }
              state.hasUnsavedStudioChanges = true;
              const btnSave = document.getElementById("btn-studio-save-draft");
              const btnReset = document.getElementById("btn-studio-reset-draft");
              if (btnSave) btnSave.style.display = "inline-flex";
              if (btnReset) btnReset.style.display = "inline-flex";
            }
          }
        });
      }

      if (!doc._autumnStudioInputBound) {
        doc._autumnStudioInputBound = true;
        doc.addEventListener("input", () => {
          state.hasUnsavedStudioChanges = true;
          const btnSave = document.getElementById("btn-studio-save-draft");
          const btnReset = document.getElementById("btn-studio-reset-draft");
          if (btnSave) btnSave.style.display = "inline-flex";
          if (btnReset) btnReset.style.display = "inline-flex";
        });
      }

      // Drag and Drop Engine
      if (!doc._autumnStudioDragBound) {
        doc._autumnStudioDragBound = true;
        let dragCandidate = null;
        let guideX = null;
        let guideY = null;

        const getSlideContainer = (el) => {
          return el.closest(".editorial-slide, [id^='slide-'], .slide-card, .deck-slide") || doc.body;
        };

        const showSnapGuide = (container, type, posPct) => {
          if (type === "x") {
            if (!guideX) {
              guideX = doc.createElement("div");
              guideX.className = "snap-guide-line snap-guide-x";
            }
            if (!container.contains(guideX)) container.appendChild(guideX);
            guideX.style.left = `${posPct}%`;
            guideX.style.display = "block";
          } else {
            if (!guideY) {
              guideY = doc.createElement("div");
              guideY.className = "snap-guide-line snap-guide-y";
            }
            if (!container.contains(guideY)) container.appendChild(guideY);
            guideY.style.top = `${posPct}%`;
            guideY.style.display = "block";
          }
        };

        const hideSnapGuides = () => {
          if (guideX) guideX.style.display = "none";
          if (guideY) guideY.style.display = "none";
        };

        // Suppress browser native text drag & drop inside iframe so it never cancels mousemove
        doc.addEventListener("dragstart", (e) => {
          e.preventDefault();
          return false;
        });

        const startDragCandidate = (e) => {
          if (e.button !== undefined && e.button !== 0) return;
          if (state.currentFormat !== "carousel") return;

          // If currently in view mode, auto-activate edit mode on first interaction
          if (!state.isEditMode) {
            state.isEditMode = true;
            const btn = document.getElementById("btn-studio-edit-mode");
            if (btn) {
              btn.textContent = "👁️ View Mode";
              btn.style.background = "#0284c7";
              btn.style.color = "#ffffff";
              btn.style.borderColor = "#38bdf8";
            }
            applyStudioEditModeToIframe();
          }

          const target = e.target.closest(".autumn-draggable-item, [data-field], [data-draggable]");
          if (!target || target.classList.contains("editorial-slide") || target.id?.startsWith("slide-")) return;

          const container = getSlideContainer(target);
          const rect = target.getBoundingClientRect();

          dragCandidate = {
            el: target,
            container: container,
            pointerId: e.pointerId,
            startX: e.clientX,
            startY: e.clientY,
            offsetX: e.clientX - rect.left,
            offsetY: e.clientY - rect.top,
            origWidth: rect.width,
            hasMoved: false,
          };
        };

        const handleDragMove = (e) => {
          if (!dragCandidate) return;
          const dx = e.clientX - dragCandidate.startX;
          const dy = e.clientY - dragCandidate.startY;

          if (!dragCandidate.hasMoved) {
            if (Math.hypot(dx, dy) < 4) return;
            dragCandidate.hasMoved = true;
            dragCandidate.el.classList.add("is-dragging");

            // Pointer capture guarantees tracking across fast moves
            if (dragCandidate.pointerId !== undefined && dragCandidate.el.setPointerCapture) {
              try {
                dragCandidate.el.setPointerCapture(dragCandidate.pointerId);
              } catch (err) {}
            }

            if (doc.activeElement && doc.activeElement.blur) doc.activeElement.blur();
            try {
              doc.getSelection()?.removeAllRanges();
            } catch (err) {}

            dragCandidate.el.setAttribute("contenteditable", "false");
            doc.body.style.userSelect = "none";
            if (!dragCandidate.el.style.width && dragCandidate.origWidth > 20) {
              dragCandidate.el.style.width = `${Math.ceil(dragCandidate.origWidth)}px`;
            }
          }

          if (e.preventDefault) e.preventDefault();

          const container = dragCandidate.container;
          const cRect = container.getBoundingClientRect();

          let rawX = e.clientX - cRect.left - dragCandidate.offsetX;
          let rawY = e.clientY - cRect.top - dragCandidate.offsetY;

          let xPct = (rawX / cRect.width) * 100;
          let yPct = (rawY / cRect.height) * 100;

          // Safe margin constraints (1% to 92%)
          xPct = Math.max(1, Math.min(92, xPct));
          yPct = Math.max(1, Math.min(92, yPct));

          hideSnapGuides();

          // Magnetic snapping to horizontal center (50%)
          if (Math.abs(xPct - 50) < 2.0) {
            xPct = 50;
            showSnapGuide(container, "x", 50);
          }
          // Magnetic snapping to vertical center (50%)
          if (Math.abs(yPct - 50) < 2.0) {
            yPct = 50;
            showSnapGuide(container, "y", 50);
          }

          dragCandidate.el.style.position = "absolute";
          dragCandidate.el.style.left = `${xPct.toFixed(2)}%`;
          dragCandidate.el.style.top = `${yPct.toFixed(2)}%`;
          dragCandidate.el.style.margin = "0";
          dragCandidate.el.style.zIndex = "50";
          dragCandidate.el.setAttribute("data-pos-x", xPct.toFixed(2));
          dragCandidate.el.setAttribute("data-pos-y", yPct.toFixed(2));
          dragCandidate.el.classList.add("custom-drag-positioned");
        };

        const endDrag = (e) => {
          if (dragCandidate) {
            if (dragCandidate.pointerId !== undefined && dragCandidate.el.releasePointerCapture) {
              try {
                if (dragCandidate.el.hasPointerCapture(dragCandidate.pointerId)) {
                  dragCandidate.el.releasePointerCapture(dragCandidate.pointerId);
                }
              } catch (err) {}
            }
            doc.body.style.userSelect = "";

            if (dragCandidate.hasMoved) {
              dragCandidate.el.classList.remove("is-dragging");
              const movedEl = dragCandidate.el;
              setTimeout(() => {
                if (state.isEditMode) movedEl.setAttribute("contenteditable", "true");
              }, 80);

              state.hasUnsavedStudioChanges = true;
              const btnSave = document.getElementById("btn-studio-save-draft");
              const btnReset = document.getElementById("btn-studio-reset-draft");
              const btnResetLayout = document.getElementById("btn-studio-reset-layout");
              if (btnSave) btnSave.style.display = "inline-flex";
              if (btnReset) btnReset.style.display = "inline-flex";
              if (btnResetLayout) btnResetLayout.style.display = "inline-flex";
            }
            hideSnapGuides();
            dragCandidate = null;
          }
        };

        // Pointer event listeners (primary modern mechanism)
        doc.addEventListener("pointerdown", startDragCandidate, { passive: false });
        doc.addEventListener("pointermove", handleDragMove, { passive: false });
        doc.addEventListener("pointerup", endDrag);
        doc.addEventListener("pointercancel", endDrag);

        // Mouse event fallbacks
        doc.addEventListener("mousedown", startDragCandidate);
        doc.addEventListener("mousemove", handleDragMove);
        doc.addEventListener("mouseup", endDrag);
        doc.addEventListener("mouseleave", endDrag);
      }
    } catch (e) {
      console.warn("applyStudioEditModeToIframe warning", e);
    }
  }

  function resetSlideLayout() {
    const iframe = document.getElementById("studio-preview-iframe");
    if (!iframe) return;
    try {
      const doc = iframe.contentDocument || iframe.contentWindow?.document;
      if (!doc) return;

      const activeSlide = doc.querySelector(`.editorial-slide[data-slide-idx="${state.currentSlide - 1}"], #slide-${state.currentSlide}`);
      const targetContainer = activeSlide || doc;

      const positioned = targetContainer.querySelectorAll(".custom-drag-positioned, [data-pos-x]");
      if (positioned.length === 0) {
        alert("No custom element positions to reset on this slide.");
        return;
      }

      positioned.forEach((el) => {
        el.removeAttribute("data-pos-x");
        el.removeAttribute("data-pos-y");
        el.style.position = "";
        el.style.left = "";
        el.style.top = "";
        el.style.margin = "";
        el.style.zIndex = "";
        el.classList.remove("custom-drag-positioned");
      });

      state.hasUnsavedStudioChanges = true;
      const btnSave = document.getElementById("btn-studio-save-draft");
      if (btnSave) btnSave.style.display = "inline-flex";

      const btnResetLayout = document.getElementById("btn-studio-reset-layout");
      if (btnResetLayout) btnResetLayout.style.display = "none";
    } catch (e) {
      console.error("Reset slide layout error", e);
    }
  }

  function saveStudioDraft() {
    const iframe = document.getElementById("studio-preview-iframe");
    if (!iframe) return;
    try {
      const doc = iframe.contentDocument || iframe.contentWindow?.document;
      if (!doc) return;

      const draftKey = `${state.currentFormat}:${state.currentTemplateId}`;
      const cloneDoc = doc.documentElement.cloneNode(true);
      cloneDoc.querySelectorAll("[contenteditable]").forEach((el) => el.removeAttribute("contenteditable"));
      cloneDoc.querySelectorAll(".autumn-draggable-item, .is-dragging").forEach((el) => el.classList.remove("autumn-draggable-item", "is-dragging"));
      cloneDoc.querySelectorAll("#autumn-editable-style, .snap-guide-line").forEach((el) => el.remove());
      const cleanHtml = "<!DOCTYPE html>\n" + cloneDoc.outerHTML;

      let draftData = null;

      if (state.currentFormat === "blog") {
        const baseDraft = state.draftsMap.get(draftKey);
        const originalData = (baseDraft && baseDraft.draft_data) ? JSON.parse(JSON.stringify(baseDraft.draft_data)) : {};

        const titleEl = doc.querySelector("[data-field='title'], .article-title, h1");
        if (titleEl) originalData.title = titleEl.innerText.trim();

        const subtitleEl = doc.querySelector("[data-field='subtitle'], .article-subtitle");
        if (subtitleEl) originalData.subtitle = subtitleEl.innerText.trim();

        const tldrEl = doc.querySelector("[data-field='tldr'], .tldr-body");
        if (tldrEl) originalData.tldr = tldrEl.innerText.trim();

        const sectionNodes = doc.querySelectorAll(".article-section, section.article-section");
        if (sectionNodes.length > 0) {
          if (!Array.isArray(originalData.sections)) originalData.sections = [];

          sectionNodes.forEach((sec, idx) => {
            const secIdxAttr = sec.getAttribute("data-section-idx");
            const targetIdx = (secIdxAttr !== null && !isNaN(parseInt(secIdxAttr, 10))) ? parseInt(secIdxAttr, 10) : idx;

            if (!originalData.sections[targetIdx]) {
              originalData.sections[targetIdx] = {};
            }
            const secData = originalData.sections[targetIdx];

            const headingEl = sec.querySelector("[data-field='section_title'], .section-title, h2, h3");
            if (headingEl) secData.heading = headingEl.innerText.trim();

            const kickerEl = sec.querySelector(".section-kicker");
            if (kickerEl) secData.kicker = kickerEl.innerText.trim();

            const contentEl = sec.querySelector("[data-field='section_content'], .section-body");
            if (contentEl) secData.content = contentEl.innerText.trim();

            const codeEl = sec.querySelector("[data-field='code_snippet'], .code-card pre code, pre code");
            if (codeEl) {
              if (!secData.code_snippet) secData.code_snippet = {};
              secData.code_snippet.code = codeEl.innerText;
              const fileEl = sec.querySelector("[data-field='code_file'], .code-file");
              if (fileEl) secData.code_snippet.filename = fileEl.innerText.trim();
              const langEl = sec.querySelector("[data-field='code_lang'], .code-lang");
              if (langEl) secData.code_snippet.language = langEl.innerText.trim().toLowerCase();
            }
          });
        }
        draftData = originalData;
      } else {
        // Extract custom slide fields
        const slideCards = doc.querySelectorAll(".editorial-slide, [id^='slide-'], .slide-card, .deck-slide, section");
        const slides = [];
        slideCards.forEach((sCard, sIdx) => {
          const headline = (sCard.querySelector("[data-field='headline'], [data-field='title'], h2, h3, .font-extrabold, .font-bold")?.innerText || "").trim();
          const kicker = (sCard.querySelector("[data-field='kicker']")?.innerText || "").trim();
          const bullets = Array.from(sCard.querySelectorAll("li, p, .text-stone-800, .text-xs, span")).map((el) => el.innerText.trim()).filter(Boolean);
          const customFields = {};
          sCard.querySelectorAll("[data-field]").forEach((el) => {
            const fieldName = el.getAttribute("data-field");
            const subIdx = el.getAttribute("data-sub-idx");
            const textVal = el.innerText.trim();
            if (subIdx !== null && subIdx !== undefined) {
              if (!customFields[fieldName]) customFields[fieldName] = [];
              const idxNum = parseInt(subIdx, 10);
              customFields[fieldName][idxNum] = textVal;
            } else {
              customFields[fieldName] = textVal;
            }
          });
          const elementPositions = {};
          sCard.querySelectorAll("[data-pos-x], .custom-drag-positioned").forEach((el, pIdx) => {
            const posX = parseFloat(el.getAttribute("data-pos-x"));
            const posY = parseFloat(el.getAttribute("data-pos-y"));
            if (!isNaN(posX) && !isNaN(posY)) {
              const fieldId = el.getAttribute("data-field") || el.getAttribute("data-field-id") || el.id || `elem_${pIdx}`;
              const subIdx = el.getAttribute("data-sub-idx");
              const key = (subIdx !== null && subIdx !== undefined) ? `${fieldId}_${subIdx}` : fieldId;
              elementPositions[key] = { x: posX, y: posY };
            }
          });

          slides.push({
            n: sIdx + 1,
            title: headline || `Slide ${sIdx + 1}`,
            headline: headline || `Slide ${sIdx + 1}`,
            kicker: kicker || undefined,
            bullets: bullets.slice(0, 12),
            custom_fields: customFields,
            element_positions: Object.keys(elementPositions).length > 0 ? elementPositions : undefined,
          });
        });

        const title = (doc.querySelector("h1, h2")?.innerText || `${state.currentTemplateId} Custom Draft`).trim();
        draftData = { title, slides };
      }

      const customDraft = {
        preview_html: cleanHtml,
        draft_data: draftData,
      };

      state.customDraftsMap.set(draftKey, customDraft);
      const originalDraft = state.draftsMap.get(draftKey);
      if (originalDraft) {
        originalDraft.preview_html = cleanHtml;
        originalDraft.draft_data = customDraft.draft_data;
      }

      state.hasUnsavedStudioChanges = false;
      const btnSave = document.getElementById("btn-studio-save-draft");
      if (btnSave) {
        btnSave.textContent = "✓ Draft Saved";
        setTimeout(() => {
          if (btnSave) btnSave.textContent = "💾 Save Draft";
        }, 2000);
      }
    } catch (e) {
      console.error("Save studio draft error", e);
      alert("Failed to save draft in Studio: " + e.message);
    }
  }

  function resetStudioDraft() {
    const draftKey = `${state.currentFormat}:${state.currentTemplateId}`;
    if (!state.customDraftsMap.has(draftKey)) return;
    const confirmed = confirm("Discard your custom in-studio edits for this template and restore the original generated draft?");
    if (!confirmed) return;

    state.customDraftsMap.delete(draftKey);
    state.hasUnsavedStudioChanges = false;
    const btnSave = document.getElementById("btn-studio-save-draft");
    const btnReset = document.getElementById("btn-studio-reset-draft");
    if (btnSave) btnSave.style.display = "none";
    if (btnReset) btnReset.style.display = "none";

    // Reload template preview
    selectTemplate(state.currentFormat, state.currentTemplateId);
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
    if (!state.jobId) {
      alert("Please select an active job first before finalizing.");
      return;
    }
    const meta = (TEMPLATE_METADATA[state.currentFormat] || {})[state.currentTemplateId] || { name: state.currentTemplateId };

    // Auto-save any in-studio changes / element positions before promoting to final assets
    if (state.hasUnsavedStudioChanges) {
      saveStudioDraft();
    }

    const draftKey = `${state.currentFormat}:${state.currentTemplateId}`;
    const customDraft = state.customDraftsMap.get(draftKey);
    const hasCustomEdits = !!customDraft;

    const btnFinalize = document.getElementById("btn-studio-finalize");
    const origHtml = btnFinalize ? btnFinalize.innerHTML : "";
    if (btnFinalize) {
      btnFinalize.disabled = true;
      btnFinalize.innerHTML = `<span class="spinner" style="display:inline-block; width:13px; height:13px; border:2px solid #fff; border-top-color:transparent; border-radius:50%; animation:spin 1s linear infinite; vertical-align:middle; margin-right:6px;"></span> Rendering 1080x1350 PNGs & Bundle...`;
      btnFinalize.style.opacity = "0.85";
    }

    // Top status indicator in studio stage
    let statusBanner = document.getElementById("studio-finalizing-banner");
    if (!statusBanner) {
      statusBanner = document.createElement("div");
      statusBanner.id = "studio-finalizing-banner";
      statusBanner.style.cssText = "background: rgba(14, 165, 233, 0.15); border: 1px solid #0284c7; color: #38bdf8; font-size: 0.85rem; font-weight: 600; padding: 10px 16px; border-radius: 6px; margin-bottom: 12px; display: flex; align-items: center; justify-content: space-between;";
      const stageHeader = document.querySelector(".studio-stage-header");
      if (stageHeader && stageHeader.parentNode) {
        stageHeader.parentNode.insertBefore(statusBanner, stageHeader.nextSibling);
      }
    }
    statusBanner.style.display = "flex";
    statusBanner.innerHTML = `<span>⏳ Rendering master deliverables for <strong>${meta.name}</strong>... Generating full-bleed 1080x1350 PNG slides, video loop, and master ZIP bundle.</span>`;

    try {
      const res = await fetch(`/api/jobs/${state.jobId}/finalize`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          format: state.currentFormat,
          template_id: state.currentTemplateId,
          expand_with_ai: !hasCustomEdits,
          custom_draft: customDraft || undefined,
        }),
      });

      if (res.ok) {
        const data = await res.json();
        statusBanner.style.background = "rgba(16, 185, 129, 0.15)";
        statusBanner.style.borderColor = "#10b981";
        statusBanner.style.color = "#34d399";
        statusBanner.innerHTML = `
          <span>🎉 <strong>Master Finalization Complete!</strong> High-res PNG slides and ZIP bundle generated. Directing to Presentation Hub...</span>
          <a href="/api/jobs/${state.jobId}/bundle" download="autumn_asset_bundle_${state.jobId.slice(0, 8)}.zip" style="background: #047857; color: #fff; padding: 4px 10px; border-radius: 4px; text-decoration: none; font-size: 0.75rem; margin-left: 12px; font-weight: 700;">📦 Download ZIP</a>
        `;

        if (btnFinalize) {
          btnFinalize.innerHTML = "✓ Master Assets Rendered";
          btnFinalize.style.background = "#047857";
        }

        // Direct to presentation hub seamlessly
        setTimeout(async () => {
          if (window.openPresentationHub) {
            await window.openPresentationHub(state.jobId);
          } else if (window.viewJobContent) {
            await window.viewJobContent(state.jobId);
          }
        }, 700);
      } else {
        const err = await res.json().catch(() => ({}));
        statusBanner.style.background = "rgba(239, 68, 68, 0.15)";
        statusBanner.style.borderColor = "#ef4444";
        statusBanner.style.color = "#f87171";
        statusBanner.innerHTML = `<span>❌ Finalization failed: ${err.detail || "Server error while rendering assets"}</span>`;
        if (btnFinalize) {
          btnFinalize.disabled = false;
          btnFinalize.innerHTML = origHtml;
          btnFinalize.style.opacity = "1";
        }
      }
    } catch (err) {
      statusBanner.style.background = "rgba(239, 68, 68, 0.15)";
      statusBanner.style.borderColor = "#ef4444";
      statusBanner.style.color = "#f87171";
      statusBanner.innerHTML = `<span>❌ Network error: ${err.message}</span>`;
      if (btnFinalize) {
        btnFinalize.disabled = false;
        btnFinalize.innerHTML = origHtml;
        btnFinalize.style.opacity = "1";
      }
    }
  }

  // Export to global scope
  window.openTemplateStudio = openTemplateStudio;
  window.initTemplateStudio = initTemplateStudio;

  document.addEventListener("DOMContentLoaded", initTemplateStudio);
})();
