// Autumn Gateway UI Application

document.addEventListener("DOMContentLoaded", () => {
    const jobForm = document.getElementById("job-form");
    const sourceText = document.getElementById("source-text");
    const sourceDocFile = document.getElementById("source-doc-file");
    const sourceVideoFile = document.getElementById("source-video-file");
    const startBtn = document.getElementById("start-btn");
    const evidenceBanner = document.getElementById("evidence-guardrail-banner");
    const blogTemplateSelect = document.getElementById("blog-template-select");
    const carouselTemplateSelect = document.getElementById("carousel-template-select");
    const onePagerArchetypeGroup = document.getElementById("one-pager-archetype-group");
    const onePagerArchetypeSelect = document.getElementById("one-pager-archetype-select");
    const videoTemplateSelect = document.getElementById("video-template-select");
    const jobsTbody = document.getElementById("jobs-tbody");
    const historyCounter = document.getElementById("history-counter");
    const tabButtons = document.querySelectorAll(".tab-btn");
    const tabPanes = document.querySelectorAll(".tab-pane");

    const resultSection = document.getElementById("result-section");
    const resultTitle = document.getElementById("result-title");
    const resultBody = document.getElementById("result-body");
    const closeResultBtn = document.getElementById("close-result-btn");

    let activeTab = "tab-text";

    // Tab switcher
    tabButtons.forEach(btn => {
        btn.addEventListener("click", () => {
            tabButtons.forEach(b => b.classList.remove("active"));
            tabPanes.forEach(p => p.classList.remove("active"));

            btn.classList.add("active");
            activeTab = btn.getAttribute("data-tab");
            document.getElementById(activeTab).classList.add("active");
        });
    });

    closeResultBtn.addEventListener("click", () => {
        resultSection.classList.add("hidden");
    });

    window._templatesCache = { blog: [], carousel: [], video: [] };

    // Load templates
    async function loadTemplates() {
        try {
            const formats = [
                { key: "blog", el: blogTemplateSelect },
                { key: "carousel", el: carouselTemplateSelect },
                { key: "video", el: videoTemplateSelect },
            ];
            for (const item of formats) {
                const res = await fetch(`/api/templates/${item.key}`);
                if (!res.ok) continue;
                const data = await res.json();
                const list = data.templates || [];
                window._templatesCache[item.key] = list;
                if (item.el && list.length > 0) {
                    const prevVal = item.el.value;
                    item.el.innerHTML = list.map(t => {
                        const label = t.is_custom ? `✨ ${escapeHtml(t.name)} (Custom)` : escapeHtml(t.name);
                        return `<option value="${escapeHtml(t.id)}">${label}</option>`;
                    }).join("");
                    if (prevVal && list.some(t => t.id === prevVal)) {
                        item.el.value = prevVal;
                    }
                }
            }
        } catch (e) {
            console.error("Failed to load templates", e);
        }
    }

    function updateOnePagerArchetypeVisibility() {
        if (!onePagerArchetypeGroup || !carouselTemplateSelect) return;
        if (carouselTemplateSelect.value === "one_pager") {
            onePagerArchetypeGroup.style.display = "block";
        } else {
            onePagerArchetypeGroup.style.display = "none";
        }
    }
    if (carouselTemplateSelect) {
        carouselTemplateSelect.addEventListener("change", updateOnePagerArchetypeVisibility);
        updateOnePagerArchetypeVisibility();
    }

    // Fetch and render jobs
    window._jobsById = {};
    window._pendingRegen = null;

    async function loadJobs() {
        try {
            const res = await fetch("/api/jobs");
            if (!res.ok) return;
            const data = await res.json();
            const jobs = data.jobs || [];
            window._jobsById = {};
            jobs.forEach(j => { window._jobsById[j.id] = j; });
            renderJobs(jobs);

            if (window._pendingRegen) {
                const pending = window._pendingRegen;
                const trackedJob = window._jobsById[pending.jobId];
                if (trackedJob) {
                    const fmtStatus = trackedJob.format_status || {};
                    const stillRunning = pending.formats.some(f => fmtStatus[f] === "running");
                    if (!stillRunning) {
                        window._pendingRegen = null;
                        if (window._currentViewingJobId === trackedJob.id && !resultSection.classList.contains("hidden")) {
                            await viewJobContent(trackedJob.id);
                        }
                    }
                }
            }
        } catch (err) {
            console.error("Failed to load jobs", err);
        }
    }

    function renderJobs(jobs) {
        historyCounter.textContent = `${jobs.length} job${jobs.length === 1 ? "" : "s"}`;
        if (!jobs || jobs.length === 0) {
            jobsTbody.innerHTML = `<tr><td colspan="6" class="empty-state">No jobs found. Create one above to get started.</td></tr>`;
            return;
        }

        jobsTbody.innerHTML = jobs.map(j => {
            const dateStr = j.created_at ? new Date(j.created_at).toLocaleTimeString() : "";
            const snippet = (j.source_value || "").substring(0, 35) + ((j.source_value || "").length > 35 ? "..." : "");
            
            const fmtStatus = j.format_status || {};
            const formatHtml = Object.entries(fmtStatus).map(([fmt, st]) => {
                let retryBtn = "";
                if (st === "error") {
                    retryBtn = ` <button class="retry-btn" data-job-id="${j.id}" data-format="${fmt}" style="margin-left:4px; padding: 2px 6px; font-size: 0.7rem; background:#fee2e2; color:#b91c1c; border-radius:4px; border:1px solid #f87171; cursor:pointer;">Retry</button>`;
                } else if (st === "running") {
                    retryBtn = ` <button disabled style="margin-left:4px; padding: 2px 6px; font-size: 0.7rem; background:#e2e8f0; color:#64748b; border-radius:4px; border:1px solid #cbd5e1;">Retrying...</button>`;
                }
                return `<span class="format-tag">${fmt}: ${st}${retryBtn}</span>`;
            }).join(" ");

            const hasCompletedFormat = Object.values(fmtStatus).some(st => st === "complete");
            const viewBtn = hasCompletedFormat 
                ? `<button class="btn-action view-btn" data-id="${j.id}">View</button>` 
                : "";
            const regenBtn = (hasCompletedFormat || j.status === "error") && j.status !== "running" && j.status !== "queued"
                ? `<button type="button" class="regen-job-btn" data-id="${j.id}" title="Refine or regenerate content">✨ Refine</button>`
                : "";
            const focusTags = j.options?.focus_hashtags || [];
            const focusTagsHtml = focusTags.length > 0
                ? `<div class="job-focus-tags">${focusTags.map(t => `<span class="job-focus-pill">#${escapeHtml(t)}</span>`).join("")}</div>`
                : "";

            const studioBtn = `<button type="button" class="btn-action studio-job-btn" data-id="${j.id}" style="background:#0d9488;color:#fff;border:none;" title="Open in Pre-Computed Template Studio">⚡ Studio</button>`;
            return `
                <tr data-id="${j.id}">
                    <td>${dateStr}</td>
                    <td><span class="format-tag">${j.source_kind || "text"}</span></td>
                    <td title="${escapeHtml(j.source_value)}">${escapeHtml(snippet)}${focusTagsHtml}</td>
                    <td><span class="status-pill status-${j.status}">${j.status}</span></td>
                    <td><div class="format-tags">${formatHtml}</div></td>
                    <td>
                        ${studioBtn}
                        ${viewBtn}
                        ${regenBtn}
                        <button class="btn btn-danger delete-btn" data-id="${j.id}">Delete</button>
                    </td>
                </tr>
            `;
        }).join("");
    }

    function escapeHtml(str) {
        if (!str) return "";
        return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
    }

    window._activeEditEl = null;

    // ==========================================
    // Configuration Presets Logic
    // ==========================================
    const presetSelect = document.getElementById("preset-select");
    const btnSaveAsPreset = document.getElementById("btn-save-as-preset");
    const btnManagePresets = document.getElementById("btn-manage-presets");

    const savePresetModal = document.getElementById("save-preset-modal");
    const presetModalName = document.getElementById("preset-modal-name");
    const presetModalDesc = document.getElementById("preset-modal-desc");
    const presetModalDefault = document.getElementById("preset-modal-default");
    const presetSummaryChips = document.getElementById("preset-summary-chips");
    const btnModalPresetCancel = document.getElementById("btn-modal-preset-cancel");
    const btnModalPresetSave = document.getElementById("btn-modal-preset-save");

    const managePresetsModal = document.getElementById("manage-presets-modal");
    const managePresetsList = document.getElementById("manage-presets-list");
    const btnModalManageClose = document.getElementById("btn-modal-manage-close");

    let cachedPresets = [];
    window._activePresetId = null;
    window._userHasManuallyChangedConfig = false;

    function getCurrentFormConfig() {
        const checkedFormats = Array.from(document.querySelectorAll('input[name="format"]:checked')).map(cb => cb.value);
        const checkedChannels = Array.from(document.querySelectorAll('input[name="target_channel"]:checked')).map(cb => cb.value);
        const imageMethodRadio = document.querySelector('input[name="image_method"]:checked');
        const includeInfogToggle = document.getElementById("include-infographics-toggle");

        return {
            formats: checkedFormats.length > 0 ? checkedFormats : ["blog", "carousel", "video"],
            templates: {
                blog: blogTemplateSelect?.value || "classic",
                carousel: carouselTemplateSelect?.value || "classic",
                video: videoTemplateSelect?.value || "explainer"
            },
            target_channels: checkedChannels.length > 0 ? checkedChannels : ["instagram", "linkedin"],
            image_method: imageMethodRadio ? imageMethodRadio.value : "code_rendered",
            include_infographics: includeInfogToggle ? includeInfogToggle.checked : true,
            infographic_count: document.getElementById("infographic-count-select")?.value || "auto",
            one_pager_archetype: onePagerArchetypeSelect?.value || "auto"
        };
    }

    async function loadPresets() {
        try {
            const res = await fetch("/api/presets");
            if (!res.ok) return;
            const data = await res.json();
            cachedPresets = data.presets || [];

            if (presetSelect) {
                let optionsHtml = '<option value="">-- Custom Configuration --</option>';
                cachedPresets.forEach(p => {
                    const defTag = p.is_default ? " ★ (Default)" : "";
                    optionsHtml += `<option value="${p.id}">${escapeHtml(p.name)}${defTag}</option>`;
                });
                presetSelect.innerHTML = optionsHtml;

                if (window._activePresetId && cachedPresets.some(p => p.id === window._activePresetId)) {
                    presetSelect.value = window._activePresetId;
                } else if (!window._userHasManuallyChangedConfig) {
                    const defaultPreset = cachedPresets.find(p => p.is_default);
                    if (defaultPreset) {
                        presetSelect.value = defaultPreset.id;
                        applyPreset(defaultPreset, false);
                    }
                }
            }
        } catch (err) {
            console.error("Failed to load presets", err);
        }
    }

    function applyPreset(preset, markActive = true) {
        if (!preset) return;
        if (markActive) window._activePresetId = preset.id;

        // 1. Formats
        const presetFormats = preset.formats || ["blog", "carousel", "video"];
        document.querySelectorAll('input[name="format"]').forEach(cb => {
            cb.checked = presetFormats.includes(cb.value);
        });

        // 2. Templates
        if (preset.templates) {
            if (preset.templates.blog && blogTemplateSelect) blogTemplateSelect.value = preset.templates.blog;
            if (preset.templates.carousel && carouselTemplateSelect) carouselTemplateSelect.value = preset.templates.carousel;
            if (preset.templates.video && videoTemplateSelect) videoTemplateSelect.value = preset.templates.video;
        }

        // 3. Channels
        const presetChannels = preset.target_channels || ["instagram", "linkedin"];
        document.querySelectorAll('input[name="target_channel"]').forEach(cb => {
            cb.checked = presetChannels.includes(cb.value);
        });

        // 4. Image method
        if (preset.image_method) {
            const radio = document.querySelector(`input[name="image_method"][value="${preset.image_method}"]`);
            if (radio) radio.checked = true;
        }

        // 5. Infographics
        const includeInfogToggle = document.getElementById("include-infographics-toggle");
        const infogCountContainer = document.getElementById("infographic-count-container");
        const infogCountSelect = document.getElementById("infographic-count-select");
        if (includeInfogToggle && preset.include_infographics !== undefined) {
            includeInfogToggle.checked = Boolean(preset.include_infographics);
            if (infogCountContainer) {
                infogCountContainer.style.display = includeInfogToggle.checked ? "flex" : "none";
            }
        }
        if (infogCountSelect && preset.infographic_count) {
            infogCountSelect.value = preset.infographic_count;
        }

        // Visual feedback flash
        const bar = document.querySelector(".preset-bar-card");
        if (bar) {
            bar.style.borderColor = "#0284c7";
            setTimeout(() => { bar.style.borderColor = "#1e293b"; }, 800);
        }
    }

    if (presetSelect) {
        presetSelect.addEventListener("change", () => {
            window._userHasManuallyChangedConfig = true;
            const pId = presetSelect.value;
            if (!pId) {
                window._activePresetId = null;
                return;
            }
            const preset = cachedPresets.find(p => p.id === pId);
            if (preset) {
                applyPreset(preset, true);
            }
        });
    }

    if (btnSaveAsPreset) {
        btnSaveAsPreset.addEventListener("click", () => {
            const cfg = getCurrentFormConfig();
            presetModalName.value = "";
            presetModalDesc.value = "";
            presetModalDefault.checked = false;

            if (presetSummaryChips) {
                presetSummaryChips.innerHTML = `
                    <span class="preset-chip">Formats: ${cfg.formats.join(", ")}</span>
                    <span class="preset-chip">Blog: ${cfg.templates.blog}</span>
                    <span class="preset-chip">Carousel: ${cfg.templates.carousel}</span>
                    <span class="preset-chip">Channels: ${cfg.target_channels.join(", ")}</span>
                    <span class="preset-chip">${cfg.image_method === "ai" ? "AI Graphics" : "Code Rendered"}</span>
                    <span class="preset-chip">Infographics: ${cfg.include_infographics ? `ON (${cfg.infographic_count || "auto"})` : "OFF"}</span>
                `;
            }

            savePresetModal.style.display = "flex";
            presetModalName.focus();
        });
    }

    if (btnModalPresetCancel) {
        btnModalPresetCancel.addEventListener("click", () => {
            savePresetModal.style.display = "none";
        });
    }

    if (btnModalPresetSave) {
        btnModalPresetSave.addEventListener("click", async () => {
            const name = presetModalName.value.trim();
            if (!name) {
                alert("Please enter a preset name.");
                return;
            }

            const cfg = getCurrentFormConfig();
            const payload = {
                name: name,
                description: presetModalDesc.value.trim(),
                is_default: presetModalDefault.checked,
                formats: cfg.formats,
                templates: cfg.templates,
                target_channels: cfg.target_channels,
                image_method: cfg.image_method,
                include_infographics: cfg.include_infographics,
                infographic_count: cfg.infographic_count || "auto"
            };

            btnModalPresetSave.disabled = true;
            btnModalPresetSave.innerText = "Saving...";

            try {
                const res = await fetch("/api/presets", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });

                if (res.ok) {
                    const newPreset = await res.json();
                    savePresetModal.style.display = "none";
                    window._activePresetId = newPreset.id;
                    await loadPresets();
                    if (presetSelect) presetSelect.value = newPreset.id;
                    alert(`Preset "${newPreset.name}" saved successfully!`);
                } else {
                    const err = await res.json().catch(() => ({}));
                    alert(`Failed to save preset: ${err.detail || "Server error"}`);
                }
            } catch (err) {
                console.error("Save preset error", err);
                alert("Network error saving preset.");
            } finally {
                btnModalPresetSave.disabled = false;
                btnModalPresetSave.innerText = "Save Preset";
            }
        });
    }

    const mainInfogToggle = document.getElementById("include-infographics-toggle");
    const mainInfogContainer = document.getElementById("infographic-count-container");
    if (mainInfogToggle && mainInfogContainer) {
        mainInfogToggle.addEventListener("change", () => {
            mainInfogContainer.style.display = mainInfogToggle.checked ? "flex" : "none";
        });
    }

    if (btnManagePresets) {
        btnManagePresets.addEventListener("click", () => {
            renderManagePresetsList();
            managePresetsModal.style.display = "flex";
        });
    }

    if (btnModalManageClose) {
        btnModalManageClose.addEventListener("click", () => {
            managePresetsModal.style.display = "none";
        });
    }

    function renderManagePresetsList() {
        if (!managePresetsList) return;
        if (!cachedPresets || cachedPresets.length === 0) {
            managePresetsList.innerHTML = '<div style="color: #94a3b8; font-size: 0.85rem; padding: 12px;">No saved presets found.</div>';
            return;
        }

        managePresetsList.innerHTML = cachedPresets.map(p => {
            const defBadge = p.is_default ? '<span class="default-preset-badge">Default</span>' : '';
            const defBtn = p.is_default ? '' : `<button type="button" class="btn-preset-default" data-preset-id="${p.id}">Make Default</button>`;
            const formatsList = (p.formats || []).join(", ");
            const channelsList = (p.target_channels || []).join(", ");

            return `
                <div class="manage-preset-item" data-preset-id="${p.id}">
                    <div class="manage-preset-info">
                        <div class="manage-preset-title">
                            <span>${escapeHtml(p.name)}</span>
                            ${defBadge}
                        </div>
                        ${p.description ? `<div class="manage-preset-desc">${escapeHtml(p.description)}</div>` : ''}
                        <div class="manage-preset-meta">
                            Formats: <strong>${escapeHtml(formatsList)}</strong> | Channels: <strong>${escapeHtml(channelsList)}</strong> | Graphics: <strong>${p.image_method === "ai" ? "AI" : "Code"}</strong>
                        </div>
                    </div>
                    <div class="manage-preset-actions">
                        ${defBtn}
                        <button type="button" class="btn-preset-delete" data-preset-id="${p.id}" data-preset-name="${escapeHtml(p.name)}">Delete</button>
                    </div>
                </div>
            `;
        }).join("");
    }

    if (managePresetsList) {
        managePresetsList.addEventListener("click", async (e) => {
            const defBtn = e.target.closest(".btn-preset-default");
            if (defBtn) {
                const presetId = defBtn.getAttribute("data-preset-id");
                defBtn.disabled = true;
                defBtn.innerText = "...";
                try {
                    const res = await fetch(`/api/presets/${presetId}/default`, { method: "POST" });
                    if (res.ok) {
                        await loadPresets();
                        renderManagePresetsList();
                    } else {
                        const err = await res.json().catch(() => ({}));
                        alert(`Failed to set default: ${err.detail || "Server error"}`);
                    }
                } catch (err) {
                    alert("Network error.");
                }
                return;
            }

            const delBtn = e.target.closest(".btn-preset-delete");
            if (delBtn) {
                const presetId = delBtn.getAttribute("data-preset-id");
                const presetName = delBtn.getAttribute("data-preset-name") || "this preset";
                if (!confirm(`Are you sure you want to delete the preset "${presetName}"?`)) return;

                delBtn.disabled = true;
                delBtn.innerText = "...";
                try {
                    const res = await fetch(`/api/presets/${presetId}`, { method: "DELETE" });
                    if (res.ok) {
                        if (window._activePresetId === presetId) window._activePresetId = null;
                        await loadPresets();
                        renderManagePresetsList();
                    } else {
                        const err = await res.json().catch(() => ({}));
                        alert(`Failed to delete preset: ${err.detail || "Server error"}`);
                    }
                } catch (err) {
                    alert("Network error.");
                }
                return;
            }
        });
    }

    function promptRerenderConfirmation() {
        return new Promise((resolve) => {
            const modal = document.getElementById("rerender-confirm-modal");
            const btnYes = document.getElementById("btn-modal-rerender-yes");
            const btnNo = document.getElementById("btn-modal-rerender-no");

            if (!modal || !btnYes || !btnNo) {
                resolve(confirm("Would you like to re-render the PNG slide images now?"));
                return;
            }

            modal.style.display = "flex";

            function cleanup(val) {
                modal.style.display = "none";
                btnYes.removeEventListener("click", onYes);
                btnNo.removeEventListener("click", onNo);
                resolve(val);
            }

            function onYes() { cleanup(true); }
            function onNo() { cleanup(false); }

            btnYes.addEventListener("click", onYes);
            btnNo.addEventListener("click", onNo);
        });
    }

    function setupIframeEditable(iframe, type, toolbar) {
        function attach() {
            try {
                const doc = iframe.contentDocument || iframe.contentWindow?.document;
                if (!doc) return;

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
                            background: rgba(2, 132, 199, 0.05) !important;
                        }
                        [contenteditable="true"]:focus {
                            outline: 2px solid #0284c7 !important;
                            background: rgba(2, 132, 199, 0.08) !important;
                        }
                    `;
                    doc.head.appendChild(styleTag);
                }

                const selector = type === "carousel"
                    ? "h1, h2, h3, h4, p, li, span.font-bold, .text-center div, .slide-headline, .slide-kicker, .slide-subtitle, .highlight, .highlight-box, .stat-number, .stat-label, .stat-delta, .quote-body, .quote-author, .quote-cite, .milestone-title, .milestone-desc, .journey-step, .kicker-badge, .badge, .node-label, .node-title, .node-sub, .node-desc, .comp-title, .comp-desc, .layer-title, .pillar-title, .rule-title, .rule-desc, .anti-pattern-item, .matrix-cell-title, .matrix-cell-desc, .takeaway-text, .step-badge, .step-title, .step-desc, .metric-pill, .summary-quote, .editorial-red-box, .font-editorial-condensed, [data-field]"
                    : "h1, h2, h3, p, li, blockquote, .tldr-summary-text, .section-heading, .section-kicker, [data-field]";

                doc.querySelectorAll(selector).forEach(el => {
                    // Do not make entire slide wrappers editable
                    if (el.classList.contains("editorial-slide") || el.classList.contains("slide-card") || el.id?.startsWith("slide-")) return;
                    el.setAttribute("contenteditable", "true");
                    el.setAttribute("spellcheck", "false");
                });

                doc.addEventListener("focusin", (ev) => {
                    window._activeEditEl = ev.target;
                });

                doc.addEventListener("input", () => {
                    checkIframeOverflow(doc, toolbar, type);
                });
            } catch (err) {
                console.warn("Could not inject editable styles into iframe", err);
            }
        }

        if (iframe.contentDocument && iframe.contentDocument.readyState === "complete") {
            attach();
        } else {
            iframe.onload = attach;
        }
    }

    function checkIframeOverflow(doc, toolbar, type) {
        if (!doc) return;
        const badge = toolbar.querySelector(".editor-status-badge");
        let hasOverflow = false;

        const cards = doc.querySelectorAll(".slide-card, .deck-slide, section, .relative.w-full, .result-card");
        cards.forEach(card => {
            if (card.scrollHeight > card.clientHeight + 4) {
                hasOverflow = true;
                const ratio = Math.max(0.78, (card.clientHeight - 8) / card.scrollHeight);
                card.style.transform = `scale(${ratio})`;
                card.style.transformOrigin = "top center";
            } else {
                card.style.transform = "none";
            }
        });

        if (badge) {
            if (hasOverflow) {
                badge.className = "editor-status-badge overflowing";
                badge.textContent = "⚠️ Overflow detected (Auto-fit active)";
            } else {
                badge.className = "editor-status-badge";
                badge.textContent = type === "carousel" ? "✏️ Editing Deck" : "✏️ Editing Article";
            }
        }
    }

    // View content item
    async function viewJobContent(jobId) {
        window._currentViewingJobId = jobId;
        window._currentActiveJobId = jobId;
        try {
            const [res, regenRes] = await Promise.all([
                fetch(`/api/content/${jobId}`),
                fetch(`/api/jobs/${jobId}/regenerations`).catch(() => null),
            ]);
            if (!res.ok) return;
            const data = await res.json();
            const items = data.items || [];

            let latestRegenEvent = null;
            if (regenRes && regenRes.ok) {
                const rData = await regenRes.json().catch(() => ({}));
                const events = rData.events || [];
                if (events.length > 0) latestRegenEvent = events[0];
            }

            const topBanners = [];
            const jobObj = window._jobsById?.[jobId];
            const focusPlan = jobObj?.options?.focus_plan;
            const focusTags = jobObj?.options?.focus_hashtags || [];
            if (focusPlan && Array.isArray(focusPlan.clusters) && focusPlan.clusters.length > 0) {
                const pills = focusPlan.clusters.map(c => {
                    const tagList = (c.hashtags || []).map(t => `#${t}`).join(", ");
                    return `<span class="focus-lens-pill">${escapeHtml(c.theme)} (${escapeHtml(tagList)}) • ${c.weight_pct}%</span>`;
                }).join("");
                topBanners.push(`
                    <div class="focus-lens-card">
                        <strong>🎯 Focus Lens Breakdown</strong>
                        <div class="focus-lens-pills">${pills}</div>
                    </div>
                `);
            } else if (focusTags.length > 0) {
                const pills = focusTags.map(t => `<span class="focus-lens-pill">#${escapeHtml(t)}</span>`).join("");
                topBanners.push(`
                    <div class="focus-lens-card">
                        <strong>🎯 Focus Hashtags</strong>
                        <div class="focus-lens-pills">${pills}</div>
                    </div>
                `);
            }
            if (window._pendingRegen && window._pendingRegen.jobId === jobId) {
                topBanners.push(`
                    <div class="regen-banner">
                        <span>⏳ Refining <strong>${escapeHtml(window._pendingRegen.formats.join(", "))}</strong> using reflection loop... This view will refresh automatically when finished.</span>
                    </div>
                `);
            } else if (latestRegenEvent && latestRegenEvent.reflection_notes && Object.keys(latestRegenEvent.reflection_notes).length > 0) {
                const notesList = Object.entries(latestRegenEvent.reflection_notes)
                    .map(([fmt, note]) => `<li><strong>${escapeHtml(fmt.toUpperCase())}:</strong> ${escapeHtml(note)}</li>`)
                    .join("");
                const fbLine = latestRegenEvent.feedback
                    ? `<div style="margin-bottom: 4px; color: #5b21b6;"><em>Your feedback: "${escapeHtml(latestRegenEvent.feedback)}"</em></div>`
                    : "";
                topBanners.push(`
                    <div class="reflection-notes-card">
                        <strong>✨ Latest Reflection &amp; Refinement Summary</strong>
                        ${fbLine}
                        <ul>${notesList}</ul>
                    </div>
                `);
            }

            if (items.length === 0) {
                resultBody.innerHTML = topBanners.join("") + "<p>No generated content available for this job yet.</p>";
            } else {
                let htmlParts = [...topBanners];
                for (const item of items) {
                    let filesHtml = "";
                    let previewContent = "";
                    let previewImageHtml = "";
                    let slideImages = [];
                    let blogInfographics = [];
                    let videoUrl = "";

                    if (item.format === "carousel") {
                        const channelMeta = {
                            instagram: { name: "Instagram", ratio: "4:5", dims: "1080×1350" },
                            linkedin: { name: "LinkedIn", ratio: "4:5", dims: "1080×1350" },
                            x: { name: "X / Twitter", ratio: "16:9", dims: "1200×675" },
                            facebook: { name: "Facebook", ratio: "1:1", dims: "1080×1080" },
                            default: { name: "Default", ratio: "4:5", dims: "1080×1350" }
                        };

                        const channels = {};
                        if (item.files && item.files.length > 0) {
                            for (const filePath of item.files) {
                                const m = filePath.match(/carousel_([a-z0-9_]+)[\\/]/i);
                                const chKey = m ? m[1].toLowerCase() : "default";
                                if (!channels[chKey]) {
                                    channels[chKey] = {
                                        key: chKey,
                                        htmlUrl: null,
                                        jsonUrl: null,
                                        slides: [],
                                        allFiles: []
                                    };
                                }
                                const filename = filePath.split(/[\\/]/).pop();
                                const viewUrl = `/api/files/view?path=${encodeURIComponent(filePath)}&t=${Date.now()}`;
                                channels[chKey].allFiles.push({ name: filename, path: filePath, url: viewUrl });
                                if (filename === "carousel.html") {
                                    channels[chKey].htmlUrl = viewUrl;
                                } else if (filename === "carousel.json") {
                                    channels[chKey].jsonUrl = viewUrl;
                                } else if (filename.endsWith(".png") && filename.startsWith("slide_")) {
                                    channels[chKey].slides.push({ name: filename, url: viewUrl });
                                }
                            }
                        }

                        let channelKeys = Object.keys(channels);
                        const specificChannels = channelKeys.filter(k => k !== "default");
                        if (specificChannels.length > 0) {
                            channelKeys = specificChannels;
                        }

                        for (const k of channelKeys) {
                            channels[k].slides.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }));
                        }

                        const itemId = item.id || Math.random().toString(36).substring(2, 9);
                        let channelTabsHtml = "";

                        if (channelKeys.length > 1) {
                            channelTabsHtml = `
                                <div class="channel-tabs" data-carousel-id="${itemId}">
                                    ${channelKeys.map((k, idx) => {
                                        const meta = channelMeta[k] || { name: k.toUpperCase(), ratio: "4:5" };
                                        return `<button type="button" class="channel-tab-btn ${idx === 0 ? 'active' : ''}" data-target="panel-${itemId}-${k}">
                                            ${meta.name} (${meta.ratio})
                                        </button>`;
                                    }).join("")}
                                </div>
                            `;
                        }

                        const channelPanelsHtml = channelKeys.map((k, idx) => {
                            const ch = channels[k];
                            const meta = channelMeta[k] || { name: k.toUpperCase(), ratio: "4:5", dims: "1080×1350" };
                            const isActive = idx === 0;

                            const slideUrlsJson = escapeHtml(JSON.stringify(ch.slides.map(s => s.url)));
                            const filesLinks = ch.allFiles.map(f => `<a href="${f.url}" target="_blank">Open ${escapeHtml(f.name)}</a>`).join("");

                            return `
                                <div id="panel-${itemId}-${k}" class="carousel-channel-panel ${isActive ? '' : 'hidden'}" data-channel="${k}">
                                    <div class="channel-meta-bar">
                                        <div class="channel-tag-group">
                                            <strong>${meta.name}</strong>
                                            <span class="ratio-badge">${meta.ratio}</span>
                                            <span class="channel-spec-text">${meta.dims}</span>
                                        </div>
                                        <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap;">
                                            <button type="button" class="edit-content-btn btn-edit-carousel" data-job-id="${jobId}" data-channel="${k}">✏️ Edit Deck</button>
                                            ${ch.htmlUrl ? `<a href="${ch.htmlUrl}" target="_blank" class="download-channel-btn">Open Interactive Deck ↗</a>` : ''}
                                            ${ch.slides.length > 0 || ch.htmlUrl ? `<button type="button" class="download-channel-btn btn-download-deck" data-slides="${slideUrlsJson}">Download All Slides (${ch.slides.length || 'All'} PNG) ↓</button>` : ''}
                                            <button type="button" class="download-channel-btn btn-sync-carousel-images" data-job-id="${jobId}" data-channel="${k}" title="Re-render PNG slide images to match latest deck edits">⚡ Sync PNG Images</button>
                                            <button type="button" class="download-channel-btn btn-export-loop-video" data-job-id="${jobId}" data-channel="${k}" title="Export 6-second seamless looping MP4 reel for Instagram, LinkedIn, and X">🎬 Export Video Reel (6s MP4)</button>
                                        </div>
                                    </div>

                                    ${ch.htmlUrl ? `
                                        <div class="html-preview-frame-container">
                                            <iframe src="${ch.htmlUrl}" class="html-preview-frame" title="${meta.name} Preview"></iframe>
                                        </div>
                                    ` : ''}

                                    ${ch.slides.length > 0 ? `
                                        <div class="carousel-preview-gallery">
                                            ${ch.slides.map((s, sIdx) => `
                                                <div class="carousel-slide-thumb">
                                                    <div style="display: flex; justify-content: space-between; align-items: center; width: 100%; margin-bottom: 4px;">
                                                        <span class="slide-thumb-label">Slide ${sIdx + 1}</span>
                                                        <a href="${s.url}" download="${s.name}" class="download-slide-btn-link" title="Download Slide ${sIdx + 1} PNG" style="font-size: 0.72rem; color: #38bdf8; text-decoration: none; font-weight: 600;">↓ PNG</a>
                                                    </div>
                                                    <a href="${s.url}" target="_blank" title="Click to view full resolution">
                                                        <img src="${s.url}" alt="${escapeHtml(s.name)}" class="slide-preview-img" loading="lazy">
                                                    </a>
                                                </div>
                                            `).join("")}
                                        </div>
                                    ` : ''}

                                    <div class="result-links">${filesLinks}</div>
                                </div>
                            `;
                        }).join("");

                        htmlParts.push(`
                            <div class="result-card">
                                <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap;">
                                    <div>
                                        <h3>${escapeHtml(item.title || "CAROUSEL")}</h3>
                                        <p class="subtitle">Format: ${item.format} | Template: ${item.template}</p>
                                    </div>
                                    <button type="button" class="edit-content-btn btn-regen-format" data-job-id="${jobId}" data-format="carousel">✨ Refine Carousel</button>
                                </div>
                                ${channelTabsHtml}
                                ${channelPanelsHtml}
                            </div>
                        `);
                        continue;
                    }

                    if (item.format === "blog" && item.files && item.files.length > 0) {
                        let htmlUrl = "";
                        let mdUrl = "";
                        let mdContent = "";
                        const blogInfographics = [];

                        for (const filePath of item.files) {
                            const filename = filePath.split(/[\\/]/).pop();
                            const viewUrl = `/api/files/view?path=${encodeURIComponent(filePath)}&t=${Date.now()}`;
                            if (filename.endsWith(".html")) {
                                htmlUrl = viewUrl;
                            } else if (filename.endsWith(".md")) {
                                mdUrl = viewUrl;
                                try {
                                    const mdRes = await fetch(viewUrl);
                                    if (mdRes.ok) {
                                        mdContent = await mdRes.text();
                                    }
                                } catch (e) {}
                            } else if (filename.endsWith(".png")) {
                                blogInfographics.push({ name: filename, url: viewUrl });
                            }
                        }

                        // Extract editorial fields from mdContent if present
                        let subtitle = "";
                        let readingTime = "6 min read";
                        let authorByline = "Data Platform Architect";
                        let tldrText = "";

                        if (mdContent) {
                            const lines = mdContent.split("\n");
                            for (let i = 0; i < lines.length; i++) {
                                const line = lines[i].trim();
                                if (!subtitle && line.startsWith("*") && line.endsWith("*") && !line.includes("**")) {
                                    subtitle = line.replace(/^\*+|\*+$/g, "").trim();
                                }
                                if (line.includes("min read")) {
                                    const match = line.match(/\*\*([0-9]+\s*min\s*read)\*\*/i);
                                    if (match) readingTime = match[1];
                                    const byMatch = line.match(/\*By\s+([^|*]+)(?:\|\s*([^*]+))?\*/i);
                                    if (byMatch) authorByline = byMatch[1].trim();
                                }
                                if (line.includes("Executive Architectural Summary:") || line.includes("TL;DR:")) {
                                    tldrText = line.replace(/^>\s*(?:\*\*)?(?:Executive Architectural Summary|TL;DR):(?:\*\*)?\s*/i, "").trim();
                                }
                            }
                        }

                        // Extract figure captions from mdContent if present
                        const figureCaptions = [];
                        if (mdContent) {
                            const figRegex = /\*Figure\s+(\d+):\s*([^*]+)\*/g;
                            let match;
                            while ((match = figRegex.exec(mdContent)) !== null) {
                                figureCaptions.push({ index: parseInt(match[1], 10), caption: match[2].trim() });
                            }
                        }

                        function getArchetypeBadge(caption, name) {
                            const text = ((caption || "") + " " + (name || "")).toLowerCase();
                            if (text.includes("pipeline") || text.includes("funnel") || text.includes("continuous") || text.includes("layer")) {
                                return { label: "PIPELINE", cls: "badge-pipeline" };
                            }
                            if (text.includes("anti_pattern") || text.includes("anti-pattern") || text.includes("vs") || text.includes("contrast") || text.includes("trap") || text.includes("paradigm")) {
                                return { label: "CONTRAST", cls: "badge-contrast" };
                            }
                            if (text.includes("decision") || text.includes("matrix") || text.includes("tree") || text.includes("branch")) {
                                return { label: "DECISION MATRIX", cls: "badge-decision" };
                            }
                            if (text.includes("metric") || text.includes("stats") || text.includes("roi") || text.includes("impact")) {
                                return { label: "METRICS", cls: "badge-metrics" };
                            }
                            return { label: "ARCHITECTURE", cls: "badge-general" };
                        }

                        let infographicsHtml = "";
                        if (blogInfographics.length > 0) {
                            blogInfographics.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }));
                            infographicsHtml = `
                                <div class="blog-infographics-gallery">
                                    <div class="infographics-gallery-header">
                                        <span class="gallery-title">✦ Embedded Figures & Architecture Diagrams (${blogInfographics.length})</span>
                                        <span class="gallery-hint">Rendered inline in publication • Click to inspect high-res</span>
                                    </div>
                                    <div class="carousel-preview-gallery">
                                        ${blogInfographics.map((s, idx) => {
                                            const figNum = idx + 1;
                                            const figMeta = figureCaptions.find(f => f.index === figNum) || { caption: `Figure ${figNum} Architectural Diagram` };
                                            const badge = getArchetypeBadge(figMeta.caption, s.name);
                                            return `
                                                <div class="carousel-slide-thumb anthropic-figure-card">
                                                    <div class="figure-thumb-top">
                                                        <span class="slide-thumb-label">Figure ${figNum}</span>
                                                        <span class="anthropic-diagram-badge ${badge.cls}">${badge.label}</span>
                                                    </div>
                                                    <a href="${s.url}" target="_blank" title="Click to inspect full resolution (${escapeHtml(figMeta.caption)})">
                                                        <img src="${s.url}" alt="${escapeHtml(figMeta.caption)}" class="slide-preview-img" loading="lazy">
                                                    </a>
                                                    <div class="figure-thumb-caption" title="${escapeHtml(figMeta.caption)}">${escapeHtml(figMeta.caption)}</div>
                                                </div>
                                            `;
                                        }).join("")}
                                    </div>
                                </div>
                            `;
                        }

                        let tldrHtml = "";
                        if (tldrText) {
                            tldrHtml = `
                                <div class="blog-tldr-card">
                                    <div class="tldr-header-bar">
                                        <span class="tldr-badge-icon">💡</span>
                                        <span class="tldr-badge-label">Executive Architectural Summary</span>
                                    </div>
                                    <p class="tldr-summary-text">${escapeHtml(tldrText)}</p>
                                </div>
                            `;
                        }

                        let previewFrameHtml = "";
                        if (htmlUrl) {
                            previewFrameHtml = `
                                <div class="blog-preview-container">
                                    <div class="blog-preview-header-bar">
                                        <span class="preview-device-pill">Live Article Preview (Modern Data 101 Stone Canvas)</span>
                                        <a href="${htmlUrl}" target="_blank" class="preview-external-link">Open in New Tab ↗</a>
                                    </div>
                                    <iframe src="${htmlUrl}" class="blog-preview-frame" title="Modern Editorial Article Preview" loading="lazy"></iframe>
                                </div>
                            `;
                        }

                        const actionsHtml = `
                            <div class="blog-actions-bar">
                                <button type="button" class="edit-content-btn btn-edit-blog" data-job-id="${jobId}">✏️ Edit Article</button>
                                <button type="button" class="edit-content-btn btn-regen-format" data-job-id="${jobId}" data-format="blog">✨ Refine Blog</button>
                                ${htmlUrl ? `<a href="${htmlUrl}" target="_blank" class="download-channel-btn primary-btn">Open Full Article ↗</a>` : ""}
                                ${mdUrl ? `<a href="${mdUrl}" download="blog.md" class="download-channel-btn">Download Markdown (.md) ↓</a>` : ""}
                                ${htmlUrl ? `<a href="${htmlUrl}" download="blog.html" class="download-channel-btn">Download HTML (.html) ↓</a>` : ""}
                            </div>
                        `;

                        htmlParts.push(`
                            <div class="result-card blog-publication-card">
                                <div class="blog-publication-header">
                                    <span class="blog-kicker-pill">MODERN DATA 101 // ${escapeHtml((item.template || 'classic').toUpperCase().replace('_', ' '))}</span>
                                    <h3 class="blog-article-title">${escapeHtml(item.title || "Architectural Essay")}</h3>
                                    ${subtitle ? `<p class="blog-article-subtitle">${escapeHtml(subtitle)}</p>` : ""}
                                    <div class="blog-byline-bar">
                                        <span class="byline-author">By ${escapeHtml(authorByline)}</span>
                                        <span class="reading-time-pill">⏱ ${escapeHtml(readingTime)}</span>
                                        <span class="template-badge">Template: ${escapeHtml(item.template || 'classic')}</span>
                                    </div>
                                </div>
                                ${tldrHtml}
                                ${previewFrameHtml}
                                ${infographicsHtml}
                                ${actionsHtml}
                            </div>
                        `);
                        continue;
                    }

                    if (item.files && item.files.length > 0) {
                        for (const filePath of item.files) {
                            const filename = filePath.split(/[\\/]/).pop();
                            const viewUrl = `/api/files/view?path=${encodeURIComponent(filePath)}&t=${Date.now()}`;
                            filesHtml += `<a href="${viewUrl}" target="_blank">Open ${escapeHtml(filename)}</a>`;

                            if (filename.endsWith(".md")) {
                                try {
                                    const mdRes = await fetch(viewUrl);
                                    if (mdRes.ok) {
                                        previewContent = await mdRes.text();
                                    }
                                } catch (e) {}
                            } else if (filename.endsWith("carousel.json")) {
                                try {
                                    const jsonRes = await fetch(viewUrl);
                                    if (jsonRes.ok) {
                                        const deck = await jsonRes.json();
                                        const slidesHtml = (deck.slides || []).map(s => 
                                            `Slide ${s.n}: ${s.title}\n` + (s.bullets || []).map(b => `  • ${b}`).join("\n")
                                        ).join("\n\n");
                                        previewContent = `Deck: ${deck.title || "Untitled"}\nTotal Slides: ${(deck.slides || []).length}\n\n${slidesHtml}`;
                                    }
                                } catch (e) {}
                            } else if (filename.endsWith(".png")) {
                                if (filename.startsWith("infographic_") || item.format === "blog") {
                                    blogInfographics.push({ name: filename, url: viewUrl });
                                } else {
                                    slideImages.push({ name: filename, url: viewUrl });
                                }
                            } else if (filename.endsWith(".mp4")) {
                                videoUrl = viewUrl;
                            }
                        }

                        if (blogInfographics.length > 0) {
                            blogInfographics.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }));
                            previewImageHtml = `
                                <div class="blog-infographics-gallery">
                                    <div class="infographics-gallery-header">
                                        <span class="gallery-title">✦ Blog Infographics (${blogInfographics.length})</span>
                                        <span class="gallery-hint">Embedded inline in post • Click to view high-res</span>
                                    </div>
                                    <div class="carousel-preview-gallery">
                                        ${blogInfographics.map((s, idx) => `
                                            <div class="carousel-slide-thumb">
                                                <span class="slide-thumb-label">Infographic ${idx + 1}</span>
                                                <a href="${s.url}" target="_blank" title="Click to view full resolution">
                                                    <img src="${s.url}" alt="${escapeHtml(s.name)}" class="slide-preview-img" loading="lazy">
                                                </a>
                                            </div>
                                        `).join("")}
                                    </div>
                                </div>
                            `;
                        } else if (slideImages.length > 0) {
                            // Sort slide images so slide_01 comes before slide_02
                            slideImages.sort((a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }));
                            previewImageHtml = `
                                <div class="carousel-preview-gallery">
                                    ${slideImages.map((s, idx) => `
                                        <div class="carousel-slide-thumb">
                                            <span class="slide-thumb-label">Slide ${idx + 1}</span>
                                            <a href="${s.url}" target="_blank" title="Click to view full resolution">
                                                <img src="${s.url}" alt="${escapeHtml(s.name)}" class="slide-preview-img" loading="lazy">
                                            </a>
                                        </div>
                                    `).join("")}
                                </div>
                            `;
                        } else if (videoUrl) {
                            previewImageHtml = `
                                <div class="video-preview-wrapper">
                                    <video controls class="video-preview-player" preload="metadata" playsinline src="${videoUrl}">
                                        Your browser does not support HTML5 video.
                                    </video>
                                </div>
                            `;
                        }
                    }

                    const formatLabel = item.format === "video" ? "Video" : item.format.charAt(0).toUpperCase() + item.format.slice(1);
                    htmlParts.push(`
                        <div class="result-card">
                            <div style="display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap;">
                                <div>
                                    <h3>${escapeHtml(item.title || item.format.toUpperCase())}</h3>
                                    <p class="subtitle">Format: ${item.format} | Template: ${item.template}</p>
                                </div>
                                <div style="display: flex; gap: 8px; flex-wrap: wrap;">
                                    ${item.format === "video" ? `<button type="button" id="btn-open-in-video-studio" class="edit-content-btn btn-open-video-studio" data-job-id="${jobId}" style="background: #0284c7; color: #fff;">🎬 Open in Video Studio</button>` : ""}
                                    <button type="button" class="edit-content-btn btn-regen-format" data-job-id="${jobId}" data-format="${escapeHtml(item.format)}">✨ Refine ${escapeHtml(formatLabel)}</button>
                                </div>
                            </div>
                            ${previewImageHtml}
                            ${previewContent ? `<div class="result-content-preview">${escapeHtml(previewContent)}</div>` : ""}
                            <div class="result-links">${filesHtml}</div>
                        </div>
                    `);
                }
                resultBody.innerHTML = htmlParts.join("");
            resultBody.querySelectorAll(".btn-open-video-studio").forEach((btn) => {
                btn.addEventListener("click", () => {
                    const targetJobId = btn.getAttribute("data-job-id");
                    const navVideoStudio = document.getElementById("nav-video-studio");
                    if (navVideoStudio) navVideoStudio.click();
                    const jobSelect = document.getElementById("video-job-select");
                    if (jobSelect && targetJobId) {
                        jobSelect.value = targetJobId;
                        jobSelect.dispatchEvent(new Event("change"));
                    }
                });
            });
            }

            resultTitle.textContent = `Job Content: ${jobId.substring(0, 8)}`;
            resultSection.classList.remove("hidden");
            resultSection.scrollIntoView({ behavior: "smooth" });
        } catch (e) {
            console.error("Failed to load content for job", jobId, e);
        }
    }

    // ==========================================
    // Create Template from Post Link (2-Step Review Flow)
    // ==========================================
    const btnOpenTplUrlModal = document.getElementById("btn-open-template-url-modal");
    const btnManageCustomTpls = document.getElementById("btn-manage-custom-templates");
    const tplUrlModal = document.getElementById("template-from-url-modal");
    const tplStep1 = document.getElementById("tpl-step-1");
    const tplStep2 = document.getElementById("tpl-step-2");
    const tplFormatSelect = document.getElementById("tpl-format-select");
    const tplUrlInput = document.getElementById("tpl-url-input");
    const tplRawTextInput = document.getElementById("tpl-raw-text-input");
    const tplExtractError = document.getElementById("tpl-extract-error");
    const btnTplCancel1 = document.getElementById("btn-tpl-cancel-1");
    const btnTplAnalyze = document.getElementById("btn-tpl-analyze");
    const tplReviewName = document.getElementById("tpl-review-name");
    const tplReviewBase = document.getElementById("tpl-review-base");
    const tplReviewBadges = document.getElementById("tpl-review-badges");
    const tplReviewBody = document.getElementById("tpl-review-body");
    const tplThemeSwatchesGroup = document.getElementById("tpl-theme-swatches-group");
    const tplColorBg = document.getElementById("tpl-color-bg");
    const tplColorCard = document.getElementById("tpl-color-card");
    const tplColorAccent = document.getElementById("tpl-color-accent");
    const tplColorText = document.getElementById("tpl-color-text");
    const btnTplBack = document.getElementById("btn-tpl-back");
    const btnTplSave = document.getElementById("btn-tpl-save");

    const manageCustomTplsModal = document.getElementById("manage-custom-templates-modal");
    const manageCustomTplsList = document.getElementById("manage-custom-templates-list");
    const btnModalTplManageClose = document.getElementById("btn-modal-tpl-manage-close");

    let _extractedTemplatePreview = null;

    const BASE_STRATEGY_OPTIONS = {
        blog: [
            { id: "classic", label: "Classic Architectural Essay" },
            { id: "how_to", label: "How-To Guide" },
            { id: "listicle", label: "Listicle" }
        ],
        carousel: [
            { id: "classic", label: "Classic Carousel" },
            { id: "listicle", label: "Numbered List" },
            { id: "story", label: "Story Arc" }
        ],
        video: [
            { id: "explainer", label: "Explainer Video" },
            { id: "tips", label: "Numbered Tips Video" },
            { id: "story", label: "Story Video" }
        ]
    };

    function resetTemplateModalToStep1() {
        if (tplStep1) tplStep1.style.display = "block";
        if (tplStep2) tplStep2.style.display = "none";
        if (tplExtractError) {
            tplExtractError.style.display = "none";
            tplExtractError.textContent = "";
        }
        _extractedTemplatePreview = null;
    }

    if (btnOpenTplUrlModal && tplUrlModal) {
        btnOpenTplUrlModal.addEventListener("click", () => {
            if (tplUrlInput) tplUrlInput.value = "";
            if (tplRawTextInput) tplRawTextInput.value = "";
            resetTemplateModalToStep1();
            tplUrlModal.style.display = "flex";
            if (tplUrlInput) tplUrlInput.focus();
        });
    }

    if (btnTplCancel1 && tplUrlModal) {
        btnTplCancel1.addEventListener("click", () => {
            tplUrlModal.style.display = "none";
        });
    }

    if (btnTplBack) {
        btnTplBack.addEventListener("click", () => {
            if (tplStep1) tplStep1.style.display = "block";
            if (tplStep2) tplStep2.style.display = "none";
        });
    }

    if (btnTplAnalyze) {
        btnTplAnalyze.addEventListener("click", async () => {
            const fmt = tplFormatSelect?.value || "blog";
            const url = tplUrlInput?.value.trim() || "";
            const rawText = tplRawTextInput?.value.trim() || "";

            if (!url && !rawText) {
                if (tplExtractError) {
                    tplExtractError.textContent = "Please enter a reference post URL or paste post text in the fallback section.";
                    tplExtractError.style.display = "block";
                }
                return;
            }

            if (tplExtractError) tplExtractError.style.display = "none";
            btnTplAnalyze.disabled = true;
            btnTplAnalyze.innerText = "⏳ Analyzing Post...";

            try {
                const res = await fetch("/api/templates/extract", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ format: fmt, url: url || null, raw_text: rawText || null })
                });

                if (res.ok) {
                    const preview = await res.json();
                    _extractedTemplatePreview = preview;

                    if (tplReviewName) tplReviewName.value = preview.suggested_name || "";
                    if (tplReviewBody) tplReviewBody.value = preview.body || "";

                    if (tplReviewBase) {
                        const opts = BASE_STRATEGY_OPTIONS[fmt] || BASE_STRATEGY_OPTIONS.blog;
                        tplReviewBase.innerHTML = opts.map(o => `<option value="${o.id}">${o.label}</option>`).join("");
                        tplReviewBase.value = preview.base_template_id || opts[0].id;
                    }

                    const spec = preview.structure_spec || {};
                    if (tplReviewBadges) {
                        const badges = [
                            spec.tone ? `Tone: ${spec.tone}` : "",
                            spec.hook_style ? `Hook: ${spec.hook_style}` : "",
                            spec.section_count ? `Sections/Slides: ~${spec.section_count}` : "",
                            spec.uses_code ? "Includes Code" : "",
                            spec.uses_tables ? "Includes Tables" : ""
                        ].filter(Boolean);
                        tplReviewBadges.innerHTML = badges.map(b => `<span class="preset-chip">${escapeHtml(b)}</span>`).join("");
                    }

                    const theme = preview.theme_config || {};
                    if (tplThemeSwatchesGroup) {
                        tplThemeSwatchesGroup.style.display = fmt === "video" ? "none" : "block";
                    }
                    if (tplColorBg && theme.bg_color) tplColorBg.value = theme.bg_color;
                    if (tplColorCard && theme.card_color) tplColorCard.value = theme.card_color;
                    if (tplColorAccent && theme.accent_color) tplColorAccent.value = theme.accent_color;
                    if (tplColorText && theme.text_color) tplColorText.value = theme.text_color;

                    if (tplStep1) tplStep1.style.display = "none";
                    if (tplStep2) tplStep2.style.display = "block";
                } else {
                    const err = await res.json().catch(() => ({}));
                    if (tplExtractError) {
                        tplExtractError.textContent = err.detail || "Could not analyze this link. Try pasting the post text in the fallback section.";
                        tplExtractError.style.display = "block";
                    }
                }
            } catch (err) {
                if (tplExtractError) {
                    tplExtractError.textContent = "Network error analyzing post.";
                    tplExtractError.style.display = "block";
                }
            } finally {
                btnTplAnalyze.disabled = false;
                btnTplAnalyze.innerText = "🔍 Analyze Post";
            }
        });
    }

    if (btnTplSave) {
        btnTplSave.addEventListener("click", async () => {
            if (!_extractedTemplatePreview) return;
            const fmt = _extractedTemplatePreview.format || tplFormatSelect?.value || "blog";
            const name = tplReviewName?.value.trim() || "";
            const body = tplReviewBody?.value.trim() || "";
            const baseId = tplReviewBase?.value || _extractedTemplatePreview.base_template_id;

            if (!name || name.length < 2) {
                alert("Please enter a template name (at least 2 characters).");
                return;
            }
            if (!body || body.length < 10) {
                alert("Please provide style & structure instructions (at least 10 characters).");
                return;
            }

            const themeConfig = {
                ...(_extractedTemplatePreview.theme_config || {}),
                bg_color: tplColorBg?.value || "#FAF8F5",
                card_color: tplColorCard?.value || "#FFFFFF",
                accent_color: tplColorAccent?.value || "#0284C7",
                text_color: tplColorText?.value || "#1E293B"
            };

            btnTplSave.disabled = true;
            btnTplSave.innerText = "Saving...";

            try {
                const res = await fetch("/api/templates", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        format: fmt,
                        name: name,
                        body: body,
                        base_template_id: baseId,
                        source_url: _extractedTemplatePreview.source_url || "",
                        structure_spec: _extractedTemplatePreview.structure_spec || {},
                        theme_config: themeConfig
                    })
                });

                if (res.ok) {
                    const saved = await res.json();
                    await loadTemplates();
                    if (fmt === "blog" && blogTemplateSelect) blogTemplateSelect.value = saved.id;
                    if (fmt === "carousel" && carouselTemplateSelect) carouselTemplateSelect.value = saved.id;
                    if (fmt === "video" && videoTemplateSelect) videoTemplateSelect.value = saved.id;
                    tplUrlModal.style.display = "none";
                    alert(`Custom ${fmt} template "${saved.name}" saved and selected!`);
                } else {
                    const err = await res.json().catch(() => ({}));
                    alert(`Failed to save template: ${err.detail || "Server error"}`);
                }
            } catch (err) {
                alert("Network error saving template.");
            } finally {
                btnTplSave.disabled = false;
                btnTplSave.innerText = "💾 Save Template";
            }
        });
    }

    function renderManageTemplatesList() {
        if (!manageCustomTplsList) return;
        const allItems = [
            ...(window._templatesCache?.blog || []),
            ...(window._templatesCache?.carousel || []),
            ...(window._templatesCache?.video || []),
        ];
        if (allItems.length === 0) {
            manageCustomTplsList.innerHTML = '<div style="color: #94a3b8; font-size: 0.85rem; padding: 12px;">No templates found.</div>';
            return;
        }
        manageCustomTplsList.innerHTML = allItems.map(t => {
            const badge = t.is_custom
                ? '<span class="default-preset-badge" style="background: rgba(2,132,199,0.2); border-color: rgba(56,189,248,0.45); color: #38bdf8;">Custom</span>'
                : '<span class="default-preset-badge" style="background: rgba(148,163,184,0.15); border-color: rgba(148,163,184,0.3); color: #94a3b8;">Built-in</span>';
            const delBtn = t.is_custom
                ? `<button type="button" class="btn-preset-delete btn-delete-custom-tpl" data-tpl-id="${escapeHtml(t.id)}" data-tpl-format="${escapeHtml(t.format)}" data-tpl-name="${escapeHtml(t.name)}">Delete</button>`
                : "";
            const srcLine = t.source_url ? `<div class="manage-preset-meta">Source: ${escapeHtml(t.source_url)}</div>` : "";
            return `
                <div class="manage-preset-item">
                    <div class="manage-preset-info">
                        <div class="manage-preset-title">
                            <span>[${escapeHtml(t.format.toUpperCase())}] ${escapeHtml(t.name)}</span>
                            ${badge}
                        </div>
                        <div class="manage-preset-desc">${escapeHtml((t.body || "").slice(0, 120))}${(t.body || "").length > 120 ? "..." : ""}</div>
                        ${srcLine}
                    </div>
                    <div class="manage-preset-actions">${delBtn}</div>
                </div>
            `;
        }).join("");
    }

    if (btnManageCustomTpls && manageCustomTplsModal) {
        btnManageCustomTpls.addEventListener("click", async () => {
            await loadTemplates();
            renderManageTemplatesList();
            manageCustomTplsModal.style.display = "flex";
        });
    }

    if (btnModalTplManageClose && manageCustomTplsModal) {
        btnModalTplManageClose.addEventListener("click", () => {
            manageCustomTplsModal.style.display = "none";
        });
    }

    if (manageCustomTplsList) {
        manageCustomTplsList.addEventListener("click", async (e) => {
            const delBtn = e.target.closest(".btn-delete-custom-tpl");
            if (!delBtn) return;
            const tid = delBtn.getAttribute("data-tpl-id");
            const fmt = delBtn.getAttribute("data-tpl-format");
            const tname = delBtn.getAttribute("data-tpl-name") || "this template";
            if (!confirm(`Delete custom template "${tname}"?`)) return;

            delBtn.disabled = true;
            try {
                const res = await fetch(`/api/templates/${fmt}/${tid}`, { method: "DELETE" });
                if (res.ok) {
                    await loadTemplates();
                    renderManageTemplatesList();
                } else {
                    const err = await res.json().catch(() => ({}));
                    alert(`Delete failed: ${err.detail || "Server error"}`);
                }
            } catch (err) {
                alert("Network error deleting template.");
            }
        });
    }

    // ==========================================
    // Reflection & Selective Regeneration Modal
    // ==========================================
    const regenerateModal = document.getElementById("regenerate-modal");
    const regenFeedbackInput = document.getElementById("regen-feedback-input");
    const btnRegenAllResult = document.getElementById("btn-regen-all-result");
    const btnModalRegenCancel = document.getElementById("btn-modal-regen-cancel");
    const btnModalRegenSubmit = document.getElementById("btn-modal-regen-submit");
    let _regenModalJobId = null;

    function openRegenerateModal(jobId, defaultScope = "all") {
        if (!regenerateModal || !jobId) return;
        _regenModalJobId = jobId;
        if (regenFeedbackInput) regenFeedbackInput.value = "";

        const job = window._jobsById?.[jobId];
        const configuredFormats = job?.options?.formats || ["blog", "carousel", "video"];

        document.querySelectorAll('input[name="regen_scope"]').forEach(radio => {
            if (radio.value === "all") {
                radio.disabled = false;
            } else {
                radio.disabled = !configuredFormats.includes(radio.value);
            }
            radio.checked = radio.value === defaultScope && !radio.disabled;
        });

        const anyChecked = document.querySelector('input[name="regen_scope"]:checked');
        if (!anyChecked) {
            const allRadio = document.querySelector('input[name="regen_scope"][value="all"]');
            if (allRadio) allRadio.checked = true;
        }

        regenerateModal.style.display = "flex";
        if (regenFeedbackInput) regenFeedbackInput.focus();
    }

    if (btnRegenAllResult) {
        btnRegenAllResult.addEventListener("click", () => {
            if (window._currentViewingJobId) {
                openRegenerateModal(window._currentViewingJobId, "all");
            }
        });
    }

    if (btnModalRegenCancel && regenerateModal) {
        btnModalRegenCancel.addEventListener("click", () => {
            regenerateModal.style.display = "none";
        });
    }

    document.querySelectorAll(".regen-chip-btn").forEach(chip => {
        chip.addEventListener("click", () => {
            if (!regenFeedbackInput) return;
            const snippet = chip.getAttribute("data-chip") || "";
            const current = regenFeedbackInput.value.trim();
            regenFeedbackInput.value = current ? `${current} ${snippet}` : snippet;
            regenFeedbackInput.focus();
        });
    });

    if (btnModalRegenSubmit) {
        btnModalRegenSubmit.addEventListener("click", async () => {
            if (!_regenModalJobId) return;
            const selectedScope = document.querySelector('input[name="regen_scope"]:checked')?.value || "all";
            const feedback = regenFeedbackInput ? regenFeedbackInput.value.trim() : "";

            btnModalRegenSubmit.disabled = true;
            btnModalRegenSubmit.innerText = "Starting Refinement...";

            try {
                const res = await fetch(`/api/jobs/${_regenModalJobId}/regenerate`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        formats: [selectedScope],
                        feedback: feedback || null,
                    }),
                });

                if (res.ok) {
                    const data = await res.json();
                    const jobId = _regenModalJobId;
                    window._pendingRegen = {
                        jobId: jobId,
                        formats: data.regenerating_formats || (selectedScope === "all" ? ["blog", "carousel", "video"] : [selectedScope]),
                    };
                    regenerateModal.style.display = "none";
                    await loadJobs();
                    if (window._currentViewingJobId === jobId && !resultSection.classList.contains("hidden")) {
                        await viewJobContent(jobId);
                    }
                } else {
                    const err = await res.json().catch(() => ({}));
                    alert(`Failed to start refinement: ${err.detail || res.statusText}`);
                }
            } catch (err) {
                console.error("Regenerate request failed", err);
                alert("Network error starting content refinement.");
            } finally {
                btnModalRegenSubmit.disabled = false;
                btnModalRegenSubmit.innerText = "✨ Refine Content";
            }
        });
    }

    // Event delegation on resultBody for channel switcher tabs and slide downloads
    resultBody.addEventListener("click", async (e) => {
        const regenFormatBtn = e.target.closest(".btn-regen-format");
        if (regenFormatBtn) {
            const jobId = regenFormatBtn.getAttribute("data-job-id");
            const fmt = regenFormatBtn.getAttribute("data-format") || "all";
            openRegenerateModal(jobId, fmt);
            return;
        }

        const tabBtn = e.target.closest(".channel-tab-btn");
        if (tabBtn) {
            const tabsContainer = tabBtn.closest(".channel-tabs");
            const resultCard = tabBtn.closest(".result-card");
            if (tabsContainer && resultCard) {
                tabsContainer.querySelectorAll(".channel-tab-btn").forEach(b => b.classList.remove("active"));
                tabBtn.classList.add("active");

                const targetId = tabBtn.getAttribute("data-target");
                resultCard.querySelectorAll(".carousel-channel-panel").forEach(p => {
                    if (p.id === targetId) {
                        p.classList.remove("hidden");
                    } else {
                        p.classList.add("hidden");
                    }
                });
            }
            return;
        }

        const dlBtn = e.target.closest(".btn-download-deck");
        if (dlBtn) {
            try {
                // If the panel has an interactive deck iframe, trigger its client-side high-res htmlToImage export
                const panel = dlBtn.closest(".carousel-channel-panel");
                const iframe = panel ? panel.querySelector("iframe.html-preview-frame") : null;
                if (iframe && iframe.contentWindow && typeof iframe.contentWindow.downloadAll === "function") {
                    dlBtn.disabled = true;
                    const prevText = dlBtn.innerText;
                    dlBtn.innerText = "⏳ Exporting High-Res PNGs...";
                    try {
                        await iframe.contentWindow.downloadAll();
                    } catch (iframeErr) {
                        console.warn("Iframe export failed, falling back to static files:", iframeErr);
                    } finally {
                        dlBtn.disabled = false;
                        dlBtn.innerText = prevText;
                    }
                    return;
                }

                // Fallback to static URLs if iframe is not available
                const slidesAttr = dlBtn.getAttribute("data-slides");
                if (slidesAttr) {
                    const urls = JSON.parse(slidesAttr);
                    urls.forEach((url, i) => {
                        setTimeout(() => {
                            const a = document.createElement("a");
                            a.href = url;
                            a.download = `slide_${String(i + 1).padStart(2, "0")}.png`;
                            document.body.appendChild(a);
                            a.click();
                            document.body.removeChild(a);
                        }, i * 250);
                    });
                }
            } catch (err) {
                console.error("Failed to download slides", err);
            }
            return;
        }

        // Sync / Re-render Carousel PNG Images
        const syncImgBtn = e.target.closest(".btn-sync-carousel-images");
        if (syncImgBtn) {
            const jobId = syncImgBtn.getAttribute("data-job-id");
            const channel = syncImgBtn.getAttribute("data-channel") || "instagram";
            const prevText = syncImgBtn.innerText;
            syncImgBtn.disabled = true;
            syncImgBtn.innerText = "⏳ Rendering PNGs...";
            try {
                const res = await fetch(`/api/jobs/${jobId}/content/carousel`, {
                    method: "PATCH",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ channel: channel, rerender_images: true })
                });
                if (res.ok) {
                    alert("PNG slide images re-rendered and updated successfully!");
                    if (window._currentViewingJobId) viewJobContent(window._currentViewingJobId);
                } else {
                    const err = await res.json().catch(() => ({}));
                    alert(`Failed to sync PNG images: ${err.detail || "Server error"}`);
                }
            } catch (err) {
                console.error("Sync images error", err);
                alert("Failed to re-render PNG images.");
            } finally {
                syncImgBtn.disabled = false;
                syncImgBtn.innerText = prevText;
            }
            return;
        }

        // Export 6-Second Looping MP4 Reel
        const exportVidBtn = e.target.closest(".btn-export-loop-video");
        if (exportVidBtn) {
            const jobId = exportVidBtn.getAttribute("data-job-id");
            const channel = exportVidBtn.getAttribute("data-channel") || "instagram";
            const prevText = exportVidBtn.innerText;
            exportVidBtn.disabled = true;
            exportVidBtn.innerText = "⏳ Compiling 6s Reel...";
            try {
                const res = await fetch(`/api/jobs/${jobId}/content/carousel/export-video`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ channel: channel, duration: 6.0, fps: 30 })
                });
                if (res.ok) {
                    const data = await res.json();
                    const viewUrl = `/api/files/view?path=${encodeURIComponent(data.video_path)}&t=${Date.now()}`;
                    const a = document.createElement("a");
                    a.href = viewUrl;
                    a.download = `OnePager_Reel_${channel}.mp4`;
                    document.body.appendChild(a);
                    a.click();
                    document.body.removeChild(a);
                    alert("6-second looping MP4 video reel compiled successfully! Download started.");
                    if (window._currentViewingJobId) viewJobContent(window._currentViewingJobId);
                } else {
                    const err = await res.json().catch(() => ({}));
                    alert(`Failed to export video reel: ${err.detail || "Server error"}`);
                }
            } catch (err) {
                console.error("Export video error", err);
                alert("Failed to export video reel.");
            } finally {
                exportVidBtn.disabled = false;
                exportVidBtn.innerText = prevText;
            }
            return;
        }

        // Toggle Edit Mode for Carousel Deck
        const editCarouselBtn = e.target.closest(".btn-edit-carousel");
        if (editCarouselBtn) {
            const jobId = editCarouselBtn.getAttribute("data-job-id");
            const channel = editCarouselBtn.getAttribute("data-channel") || "instagram";
            const panel = editCarouselBtn.closest(".carousel-channel-panel");
            if (!panel) return;

            const existingToolbar = panel.querySelector(".editor-toolbar");
            if (existingToolbar) {
                existingToolbar.remove();
                editCarouselBtn.classList.remove("active");
                const iframe = panel.querySelector(".html-preview-frame");
                if (iframe) iframe.src = iframe.src;
                return;
            }

            editCarouselBtn.classList.add("active");
            const iframeContainer = panel.querySelector(".html-preview-frame-container");
            const iframe = panel.querySelector(".html-preview-frame");
            if (!iframeContainer || !iframe) return;

            const toolbar = document.createElement("div");
            toolbar.className = "editor-toolbar";
            toolbar.setAttribute("data-job-id", jobId);
            toolbar.setAttribute("data-channel", channel);
            toolbar.setAttribute("data-type", "carousel");
            toolbar.innerHTML = `
                <div class="editor-toolbar-group">
                    <button type="button" class="editor-btn editor-btn-save">💾 Save Changes</button>
                    <button type="button" class="editor-btn editor-btn-ai" title="Condense focused text by 20% using AI">🪄 Condense with AI</button>
                    <button type="button" class="editor-btn editor-btn-trim" title="Trim 10-15% words client-side">✂️ Trim Words</button>
                    <button type="button" class="editor-btn editor-btn-revert" title="Revert to original generation">↺ Reset to Original</button>
                    <button type="button" class="editor-btn editor-btn-cancel">✖ Cancel</button>
                </div>
                <div class="editor-toolbar-group">
                    <label class="editor-sync-label"><input type="checkbox" class="editor-sync-all"> Sync All Channels</label>
                    <span class="editor-status-badge">✏️ Editing Deck</span>
                </div>
            `;
            panel.insertBefore(toolbar, iframeContainer);
            setupIframeEditable(iframe, "carousel", toolbar);
            return;
        }

        // Toggle Edit Mode for Blog Article
        const editBlogBtn = e.target.closest(".btn-edit-blog");
        if (editBlogBtn) {
            const jobId = editBlogBtn.getAttribute("data-job-id");
            const card = editBlogBtn.closest(".blog-publication-card");
            if (!card) return;

            const existingToolbar = card.querySelector(".editor-toolbar");
            if (existingToolbar) {
                existingToolbar.remove();
                editBlogBtn.classList.remove("active");
                const iframe = card.querySelector(".blog-preview-frame");
                if (iframe) iframe.src = iframe.src;
                return;
            }

            editBlogBtn.classList.add("active");
            const previewContainer = card.querySelector(".blog-preview-container");
            const iframe = card.querySelector(".blog-preview-frame");
            if (!previewContainer || !iframe) return;

            const toolbar = document.createElement("div");
            toolbar.className = "editor-toolbar";
            toolbar.setAttribute("data-job-id", jobId);
            toolbar.setAttribute("data-type", "blog");
            toolbar.innerHTML = `
                <div class="editor-toolbar-group">
                    <button type="button" class="editor-btn editor-btn-save">💾 Save Changes</button>
                    <button type="button" class="editor-btn editor-btn-ai" title="Condense focused text by 20% using AI">🪄 Condense with AI</button>
                    <button type="button" class="editor-btn editor-btn-trim" title="Trim 10-15% words client-side">✂️ Trim Words</button>
                    <button type="button" class="editor-btn editor-btn-revert" title="Revert to original generation">↺ Reset to Original</button>
                    <button type="button" class="editor-btn editor-btn-cancel">✖ Cancel</button>
                </div>
                <div class="editor-toolbar-group">
                    <span class="editor-status-badge">✏️ Editing Article</span>
                </div>
            `;
            card.insertBefore(toolbar, previewContainer);
            setupIframeEditable(iframe, "blog", toolbar);
            return;
        }

        // Toolbar: Cancel Edit
        const cancelBtn = e.target.closest(".editor-btn-cancel");
        if (cancelBtn) {
            const toolbar = cancelBtn.closest(".editor-toolbar");
            if (toolbar) {
                const parent = toolbar.parentElement;
                toolbar.remove();
                const editBtn = parent.querySelector(".edit-content-btn");
                if (editBtn) editBtn.classList.remove("active");
                const iframe = parent.querySelector("iframe");
                if (iframe) iframe.src = iframe.src;
            }
            return;
        }

        // Toolbar: AI Auto-Trim
        const aiTrimBtn = e.target.closest(".editor-btn-ai");
        if (aiTrimBtn) {
            const toolbar = aiTrimBtn.closest(".editor-toolbar");
            const jobId = toolbar.getAttribute("data-job-id");
            let targetEl = window._activeEditEl;
            if (!targetEl || !targetEl.innerText || !targetEl.innerText.trim()) {
                alert("Please click or focus inside a text block first before using AI Condense.");
                return;
            }
            const origText = targetEl.innerText.trim();
            const prevBtnText = aiTrimBtn.innerHTML;
            aiTrimBtn.innerHTML = "⏳ Condensing...";
            aiTrimBtn.disabled = true;

            try {
                const res = await fetch(`/api/jobs/${jobId}/content/trim-ai`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ text: origText, target_reduction_pct: 20 })
                });
                if (res.ok) {
                    const data = await res.json();
                    targetEl.innerText = data.trimmed_text;
                    const iframe = toolbar.parentElement.querySelector("iframe");
                    if (iframe) {
                        const doc = iframe.contentDocument || iframe.contentWindow?.document;
                        checkIframeOverflow(doc, toolbar, toolbar.getAttribute("data-type"));
                    }
                } else {
                    alert("AI condensation failed. Please try again.");
                }
            } catch (err) {
                console.error("AI trim error", err);
                alert("Could not reach AI service.");
            } finally {
                aiTrimBtn.innerHTML = prevBtnText;
                aiTrimBtn.disabled = false;
            }
            return;
        }

        // Toolbar: Client-Side Word Trimmer
        const wordTrimBtn = e.target.closest(".editor-btn-trim");
        if (wordTrimBtn) {
            const toolbar = wordTrimBtn.closest(".editor-toolbar");
            let targetEl = window._activeEditEl;
            if (!targetEl || !targetEl.innerText || !targetEl.innerText.trim()) {
                alert("Please click or focus inside a text block first before trimming words.");
                return;
            }
            let text = targetEl.innerText.trim();
            // Clean filler phrases
            const fillers = [
                /\bin order to\b/gi,
                /\bit is important to note that\b/gi,
                /\bas a matter of fact\b/gi,
                /\bessentially\b/gi,
                /\bfurthermore\b/gi,
                /\bmoreover\b/gi
            ];
            fillers.forEach(f => { text = text.replace(f, ""); });
            const words = text.split(/\s+/).filter(Boolean);
            if (words.length > 6) {
                const trimCount = Math.max(1, Math.floor(words.length * 0.15));
                words.splice(words.length - trimCount, trimCount);
                targetEl.innerText = words.join(" ") + ".";
            } else {
                targetEl.innerText = text;
            }
            const iframe = toolbar.parentElement.querySelector("iframe");
            if (iframe) {
                const doc = iframe.contentDocument || iframe.contentWindow?.document;
                checkIframeOverflow(doc, toolbar, toolbar.getAttribute("data-type"));
            }
            return;
        }

        // Toolbar: Revert to Original
        const revertBtn = e.target.closest(".editor-btn-revert");
        if (revertBtn) {
            const toolbar = revertBtn.closest(".editor-toolbar");
            const jobId = toolbar.getAttribute("data-job-id");
            const type = toolbar.getAttribute("data-type");

            if (!confirm(`Are you sure you want to revert all changes to this ${type} back to the original generation?`)) {
                return;
            }

            try {
                const res = await fetch(`/api/jobs/${jobId}/content/${type}/revert`, { method: "POST" });
                if (res.ok) {
                    alert(`Reverted ${type} back to original version!`);
                    if (window._currentViewingJobId) {
                        viewJobContent(window._currentViewingJobId);
                    }
                } else {
                    const errData = await res.json().catch(() => ({}));
                    alert(`Revert failed: ${errData.detail || "No backup found"}`);
                }
            } catch (err) {
                console.error("Revert error", err);
                alert("Network error while reverting content.");
            }
            return;
        }

        // Toolbar: Save Changes
        const saveBtn = e.target.closest(".editor-btn-save");
        if (saveBtn) {
            const toolbar = saveBtn.closest(".editor-toolbar");
            const jobId = toolbar.getAttribute("data-job-id");
            const type = toolbar.getAttribute("data-type");
            const iframe = toolbar.parentElement.querySelector("iframe");
            if (!iframe) return;

            const doc = iframe.contentDocument || iframe.contentWindow?.document;
            if (!doc) return;

            saveBtn.disabled = true;
            saveBtn.innerText = "💾 Saving...";

            try {
                if (type === "blog") {
                    const title = (doc.querySelector("h1.article-title, h1")?.innerText || "").trim();
                    const subtitle = (doc.querySelector("p.article-subtitle, p.text-stone-600, .blog-article-subtitle, p.dek")?.innerText || "").trim();
                    const tldr = (doc.querySelector(".tldr-body, .tldr-card p, blockquote")?.innerText || "").trim();

                    const sections = [];
                    const sectionEls = doc.querySelectorAll("section.article-section, section");

                    if (sectionEls && sectionEls.length > 0) {
                        sectionEls.forEach((sec, idx) => {
                            const kicker = (sec.querySelector(".section-kicker")?.innerText || "").trim();
                            const heading = (sec.querySelector("h2.section-title, h2")?.innerText || "").trim();

                            // Extract narrative paragraphs from .section-body
                            let bodyParas = [];
                            const bodyEl = sec.querySelector(".section-body");
                            if (bodyEl) {
                                const pEls = bodyEl.querySelectorAll("p");
                                if (pEls.length > 0) {
                                    pEls.forEach(p => {
                                        const t = p.innerText.trim();
                                        if (t) bodyParas.push(t);
                                    });
                                } else {
                                    const t = bodyEl.innerText.trim();
                                    if (t) bodyParas.push(t);
                                }
                            } else {
                                const pEls = sec.querySelectorAll("p");
                                pEls.forEach(p => {
                                    if (!p.closest(".tldr-card") && !p.closest(".editorial-takeaways-card") && !p.closest("blockquote") && !p.closest("figure")) {
                                        const t = p.innerText.trim();
                                        if (t) bodyParas.push(t);
                                    }
                                });
                            }

                            // Extract list items / highlights
                            const listItems = [];
                            sec.querySelectorAll(".editorial-list li, .editorial-takeaways-card li").forEach(li => {
                                const t = li.innerText.trim();
                                if (t) listItems.push(t);
                            });

                            // Extract callout
                            let callout = null;
                            const calloutEl = sec.querySelector("blockquote.editorial-callout, blockquote");
                            if (calloutEl && !calloutEl.closest(".tldr-card")) {
                                const tag = (calloutEl.querySelector(".callout-tag")?.innerText || "").trim().toLowerCase() || "insight";
                                const qEl = calloutEl.querySelector("p") || calloutEl;
                                let qText = qEl.innerText.trim().replace(/^["'“”]+|["'“”]+$/g, "").trim();
                                if (qText) {
                                    callout = { type: tag, quote: qText };
                                }
                            }

                            // Extract code snippet
                            let codeSnippet = null;
                            const codeEl = sec.querySelector(".code-card");
                            if (codeEl) {
                                const fname = (codeEl.querySelector(".code-file")?.innerText || "").trim();
                                const lang = (codeEl.querySelector(".code-lang")?.innerText || "python").trim().toLowerCase();
                                const code = (codeEl.querySelector("pre code, code")?.innerText || "").trim();
                                if (code) {
                                    codeSnippet = { filename: fname, language: lang, code: code };
                                }
                            }

                            // Extract comparison table
                            let compTable = null;
                            const tableEl = sec.querySelector("table.editorial-table, table");
                            if (tableEl) {
                                const headers = Array.from(tableEl.querySelectorAll("thead th")).map(th => th.innerText.trim()).filter(Boolean);
                                const rows = Array.from(tableEl.querySelectorAll("tbody tr")).map(tr => {
                                    return Array.from(tr.querySelectorAll("td")).map(td => td.innerText.trim());
                                }).filter(r => r.length > 0);
                                if (headers.length > 0 && rows.length > 0) {
                                    compTable = { headers, rows };
                                }
                            }

                            sections.push({
                                kicker: kicker || undefined,
                                heading: heading || `Section ${idx + 1}`,
                                content: bodyParas.join("\n\n"),
                                list_items: listItems.length > 0 ? listItems : undefined,
                                callout: callout || undefined,
                                code_snippet: codeSnippet || undefined,
                                comparison_table: compTable || undefined
                            });
                        });
                    } else {
                        // Fallback when no section tag: scan h2 elements
                        const h2s = doc.querySelectorAll("h2");
                        h2s.forEach((h2, idx) => {
                            const heading = h2.innerText.trim();
                            let contentParts = [];
                            let next = h2.nextElementSibling;
                            while (next && next.tagName !== "H2" && next.tagName !== "H1") {
                                if (next.classList && next.classList.contains("section-body")) {
                                    next.querySelectorAll("p").forEach(p => {
                                        const t = p.innerText.trim();
                                        if (t) contentParts.push(t);
                                    });
                                } else if (next.tagName === "P" && !next.closest(".tldr-card") && !next.closest("blockquote")) {
                                    const t = next.innerText.trim();
                                    if (t) contentParts.push(t);
                                }
                                next = next.nextElementSibling;
                            }
                            sections.push({
                                heading: heading || `Section ${idx + 1}`,
                                content: contentParts.join("\n\n")
                            });
                        });
                    }

                    const payload = { title, subtitle, tldr, sections };
                    const res = await fetch(`/api/jobs/${jobId}/content/blog`, {
                        method: "PATCH",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify(payload)
                    });

                    if (res.ok) {
                        alert("Blog article updated and re-rendered successfully!");
                        if (window._currentViewingJobId) viewJobContent(window._currentViewingJobId);
                    } else {
                        const err = await res.json().catch(() => ({}));
                        alert(`Update failed: ${err.detail || "Server error"}`);
                    }
                } else if (type === "carousel") {
                    const channel = toolbar.getAttribute("data-channel") || "instagram";
                    const syncAll = toolbar.querySelector(".editor-sync-all")?.checked || false;

                    // Prompt user about PNG re-rendering
                    const rerenderImages = await promptRerenderConfirmation();

                    // Temporarily remove editor styles and contenteditable tags to capture clean HTML
                    const editStyle = doc.getElementById("autumn-editable-style");
                    if (editStyle) editStyle.remove();
                    const editables = doc.querySelectorAll('[contenteditable="true"]');
                    editables.forEach(el => el.removeAttribute("contenteditable"));

                    const cleanHtml = "<!DOCTYPE html>\n" + doc.documentElement.outerHTML;

                    // Re-enable editor attributes on iframe doc
                    setupIframeEditable(iframe, "carousel", toolbar);

                    const title = (doc.querySelector("h1, h2")?.innerText || "Social Carousel Deck").trim();
                    const slides = [];
                    const slideCards = doc.querySelectorAll(".editorial-slide, [id^='slide-'], .slide-card, .deck-slide, section");
                    slideCards.forEach((sCard, sIdx) => {
                        const headline = (sCard.querySelector("[data-field='headline'], [data-field='title'], h2, h3, .font-extrabold, .font-bold")?.innerText || "").trim();
                        const kicker = (sCard.querySelector("[data-field='kicker']")?.innerText || "").trim();
                        const bullets = Array.from(sCard.querySelectorAll("li, p, .text-stone-800, .text-xs, span")).map(el => el.innerText.trim()).filter(Boolean);
                        
                        // Extract all annotated data-field elements
                        const customFields = {};
                        sCard.querySelectorAll("[data-field]").forEach(el => {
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

                        slides.push({
                            n: sIdx + 1,
                            title: headline || `Slide ${sIdx + 1}`,
                            headline: headline || `Slide ${sIdx + 1}`,
                            kicker: kicker || undefined,
                            bullets: bullets.slice(0, 12),
                            custom_fields: customFields
                        });
                    });

                    const payload = {
                        channel: channel,
                        sync_all: syncAll,
                        rerender_images: rerenderImages,
                        html: cleanHtml,
                        deck: { title, slides }
                    };

                    const res = await fetch(`/api/jobs/${jobId}/content/carousel`, {
                        method: "PATCH",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify(payload)
                    });

                    if (res.ok) {
                        const data = await res.json();
                        const msg = data.images_rerendered
                            ? "Carousel deck & PNG slide images updated and re-rendered successfully!"
                            : "Carousel deck HTML updated successfully! (PNG previews not re-rendered — click '⚡ Sync PNG Images' if needed)";
                        alert(msg);
                        if (window._currentViewingJobId) viewJobContent(window._currentViewingJobId);
                    } else {
                        const err = await res.json().catch(() => ({}));
                        alert(`Update failed: ${err.detail || "Server error"}`);
                    }
                }
            } catch (err) {
                console.error("Save error", err);
                alert("Failed to save content changes.");
            } finally {
                saveBtn.disabled = false;
                saveBtn.innerText = "💾 Save Changes";
            }
            return;
        }
    });

    // ==========================================
    // Optional Focus Hashtags Input Logic
    // ==========================================
    const focusHashtagsInput = document.getElementById("focus-hashtags-input");
    const focusHashtagsChips = document.getElementById("focus-hashtags-chips");
    const btnClearFocusHashtags = document.getElementById("btn-clear-focus-hashtags");
    let focusHashtagsList = [];

    function normalizeHashtagToken(raw) {
        return (raw || "").trim().replace(/^#+/, "").replace(/[.,;:!?"'()\[\]{}]+$/g, "").replace(/[^\w-]/g, "");
    }

    function addFocusHashtagsFromText(text) {
        const parts = (text || "").split(/[\s,;]+/).map(normalizeHashtagToken).filter(Boolean);
        parts.forEach(tag => {
            if (!focusHashtagsList.some(existing => existing.toLowerCase() === tag.toLowerCase())) {
                focusHashtagsList.push(tag);
            }
        });
        renderFocusHashtagChips();
    }

    function renderFocusHashtagChips() {
        if (!focusHashtagsChips) return;
        focusHashtagsChips.innerHTML = focusHashtagsList.map((tag, idx) => `
            <span class="focus-chip">
                #${escapeHtml(tag)}
                <button type="button" class="focus-chip-remove" data-tag-index="${idx}" title="Remove #${escapeHtml(tag)}">&times;</button>
            </span>
        `).join("");
        if (btnClearFocusHashtags) {
            btnClearFocusHashtags.classList.toggle("hidden", focusHashtagsList.length === 0);
        }
    }

    function getSubmittedFocusHashtags() {
        if (focusHashtagsInput && focusHashtagsInput.value.trim()) {
            addFocusHashtagsFromText(focusHashtagsInput.value);
            focusHashtagsInput.value = "";
        }
        return [...focusHashtagsList];
    }

    function clearFocusHashtags() {
        focusHashtagsList = [];
        if (focusHashtagsInput) focusHashtagsInput.value = "";
        renderFocusHashtagChips();
    }

    if (focusHashtagsInput) {
        focusHashtagsInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter" || e.key === ",") {
                e.preventDefault();
                if (focusHashtagsInput.value.trim()) {
                    addFocusHashtagsFromText(focusHashtagsInput.value);
                    focusHashtagsInput.value = "";
                }
            } else if (e.key === "Backspace" && !focusHashtagsInput.value && focusHashtagsList.length > 0) {
                focusHashtagsList.pop();
                renderFocusHashtagChips();
            }
        });

        focusHashtagsInput.addEventListener("blur", () => {
            if (focusHashtagsInput.value.trim()) {
                addFocusHashtagsFromText(focusHashtagsInput.value);
                focusHashtagsInput.value = "";
            }
        });
    }

    if (focusHashtagsChips) {
        focusHashtagsChips.addEventListener("click", (e) => {
            const rmBtn = e.target.closest(".focus-chip-remove");
            if (rmBtn) {
                const idx = parseInt(rmBtn.getAttribute("data-tag-index"), 10);
                if (!Number.isNaN(idx)) {
                    focusHashtagsList.splice(idx, 1);
                    renderFocusHashtagChips();
                }
            }
        });
    }

    if (btnClearFocusHashtags) {
        btnClearFocusHashtags.addEventListener("click", clearFocusHashtags);
    }

    function updateEvidenceGuardrailState() {
        const hasTranscript = Boolean((sourceText?.value || "").trim()) || Boolean(sourceDocFile?.files?.length);
        const hasVideo = Boolean(sourceVideoFile?.files?.length);
        const isValid = hasTranscript && hasVideo;

        if (startBtn) startBtn.disabled = !isValid;
        if (evidenceBanner) {
            if (isValid) {
                evidenceBanner.style.borderColor = "rgba(16, 185, 129, 0.5)";
                evidenceBanner.style.background = "rgba(5, 150, 105, 0.14)";
                evidenceBanner.style.color = "#6ee7b7";
                evidenceBanner.innerHTML = "✅ Proof-of-Work Verified: Transcript/Document and Video Recording are both attached.";
            } else {
                const missing = [];
                if (!hasTranscript) missing.push("Transcript / Document");
                if (!hasVideo) missing.push("Video Recording");
                evidenceBanner.style.borderColor = "rgba(245, 158, 11, 0.45)";
                evidenceBanner.style.background = "rgba(217, 119, 6, 0.12)";
                evidenceBanner.style.color = "#fde68a";
                evidenceBanner.innerHTML = `⚠️ Proof-of-Work Required: Missing <strong>${missing.join(" and ")}</strong>. You cannot generate anything until both are provided.`;
            }
        }
        return isValid;
    }

    if (sourceText) sourceText.addEventListener("input", updateEvidenceGuardrailState);
    if (sourceDocFile) sourceDocFile.addEventListener("change", updateEvidenceGuardrailState);
    if (sourceVideoFile) sourceVideoFile.addEventListener("change", updateEvidenceGuardrailState);
    updateEvidenceGuardrailState();

    // Submit new job
    jobForm.addEventListener("submit", async (e) => {
        e.preventDefault();

        if (!updateEvidenceGuardrailState()) {
            alert("Proof-of-work guardrail: please provide BOTH a transcript/document and a video recording.");
            return;
        }

        const checkedFormats = Array.from(
            document.querySelectorAll('input[name="format"]:checked')
        ).map(cb => cb.value);

        if (checkedFormats.length === 0) {
            alert("Please select at least one format.");
            return;
        }

        const checkedChannels = Array.from(
            document.querySelectorAll('input[name="target_channel"]:checked')
        ).map(cb => cb.value);
        const targetChannels = checkedChannels.length > 0 ? checkedChannels : ["instagram", "linkedin"];

        const selectedBlogTemplate = blogTemplateSelect.value || "classic";
        const selectedCarouselTemplate = carouselTemplateSelect.value || "classic";
        const imageMethodRadio = document.querySelector('input[name="image_method"]:checked');
        const selectedImageMethod = imageMethodRadio ? imageMethodRadio.value : "code_rendered";
        const includeInfogToggle = document.getElementById("include-infographics-toggle");
        const includeInfographics = includeInfogToggle ? includeInfogToggle.checked : true;
        const focusHashtags = getSubmittedFocusHashtags();

        await submitEvidenceJob(
            sourceVideoFile.files[0],
            sourceDocFile?.files?.[0] || null,
            (sourceText?.value || "").trim(),
            checkedFormats,
            selectedBlogTemplate,
            selectedCarouselTemplate,
            selectedImageMethod,
            includeInfographics,
            targetChannels,
            focusHashtags
        );
    });

    async function submitEvidenceJob(videoFile, docFile, transcriptText, formats, blogTemplate, carouselTemplate, imageMethod, includeInfographics, targetChannels, focusHashtags = []) {
        const channels = (targetChannels && targetChannels.length > 0) ? targetChannels : ["instagram", "linkedin"];
        const formData = new FormData();
        formData.append("video_file", videoFile);
        if (docFile) formData.append("document_file", docFile);
        if (transcriptText) formData.append("transcript_text", transcriptText);
        formData.append("formats", JSON.stringify(formats));
        formData.append("blog_template", blogTemplate);
        formData.append("carousel_template", carouselTemplate);
        formData.append("target_channels", JSON.stringify(channels));
        formData.append("image_method", imageMethod || "code_rendered");
        formData.append("include_infographics", includeInfographics !== false ? "true" : "false");
        formData.append("infographic_count", document.getElementById("infographic-count-select")?.value || "auto");
        formData.append("one_pager_archetype", onePagerArchetypeSelect?.value || "auto");
        const ghInput = document.getElementById("input-github-repo");
        const ghUrl = ghInput?.value?.trim() || "";
        if (ghUrl) {
            formData.append("github_repo_url", ghUrl);
        }

        if (focusHashtags && focusHashtags.length > 0) {
            formData.append("focus_hashtags", JSON.stringify(focusHashtags));
        }
        const attestCb = document.getElementById("human-attestation-checkbox");
        formData.append("human_attested", attestCb && attestCb.checked ? "true" : "false");
        if (window._activePresetId) {
            formData.append("preset_id", window._activePresetId);
        }

        const authBanner = document.getElementById("authenticity-error-banner");
        const attestContainer = document.getElementById("human-attestation-container");
        if (authBanner) authBanner.style.display = "none";

        try {
            const res = await fetch("/api/jobs/upload", {
                method: "POST",
                body: formData
            });

            if (res.ok) {
                if (sourceText) sourceText.value = "";
                if (sourceDocFile) sourceDocFile.value = "";
                if (sourceVideoFile) sourceVideoFile.value = "";
                if (attestCb) attestCb.checked = false;
                if (attestContainer) attestContainer.style.display = "none";
                clearFocusHashtags();
                updateEvidenceGuardrailState();
                await loadJobs();
            } else {
                const errData = await res.json().catch(() => ({}));
                const detail = errData.detail;
                if (detail && typeof detail === "object") {
                    if (authBanner) {
                        authBanner.style.display = "block";
                        authBanner.textContent = detail.message || "Submission blocked by authenticity guardrail.";
                    }
                    if (attestContainer) {
                        attestContainer.style.display = detail.allow_override ? "block" : "none";
                    }
                } else {
                    if (authBanner) {
                        authBanner.style.display = "block";
                        authBanner.textContent = detail || res.statusText || "Error creating job.";
                    }
                    if (attestContainer) attestContainer.style.display = "none";
                }
            }
        } catch (err) {
            if (authBanner) {
                authBanner.style.display = "block";
                authBanner.textContent = "Network error creating job.";
            }
        }
    }

    // Schedule navigation and handlers
    const navNewJob = document.getElementById("nav-new-job");
    const navTemplateStudio = document.getElementById("nav-template-studio");
    const navVideoStudio = document.getElementById("nav-video-studio");
    const navHistory = document.getElementById("nav-history");
    const navStudio = document.getElementById("nav-studio");
    const navKb = document.getElementById("nav-kb");
    const navSchedule = document.getElementById("nav-schedule");
    const navSettings = document.getElementById("nav-settings");
    const newJobSection = document.getElementById("new-job-section");
    const templateStudioSection = document.getElementById("template-studio-section");
    const videoStudioSection = document.getElementById("video-studio-section");
    const historySection = document.getElementById("history-section");
    const studioSection = document.getElementById("studio-section");
    const kbSection = document.getElementById("kb-section");
    const scheduleSection = document.getElementById("schedule-section");
    const settingsSection = document.getElementById("settings-section");
    const scheduleForm = document.getElementById("schedule-form");
    const scheduleContentSelect = document.getElementById("schedule-content-select");
    const scheduleTimeInput = document.getElementById("schedule-time");
    const scheduleTbody = document.getElementById("schedule-tbody");
    const scheduleCounter = document.getElementById("schedule-counter");
    const settingsForm = document.getElementById("settings-form");
    const settingsAlert = document.getElementById("settings-alert");

    function setActiveNav(navEl) {
        document.querySelectorAll(".nav-links .nav-item").forEach(n => n.classList.remove("active"));
        if (navEl) navEl.classList.add("active");
    }

    if (navNewJob && navHistory && navSchedule) {
        navNewJob.addEventListener("click", (e) => {
            e.preventDefault();
            setActiveNav(navNewJob);
            newJobSection.style.display = "block";
            historySection.style.display = "block";
            if (templateStudioSection) templateStudioSection.style.display = "none";
            if (videoStudioSection) videoStudioSection.style.display = "none";
            if (studioSection) studioSection.style.display = "none";
            if (kbSection) kbSection.style.display = "none";
            scheduleSection.style.display = "none";
            if (settingsSection) settingsSection.style.display = "none";
        });

        if (navTemplateStudio) {
            navTemplateStudio.addEventListener("click", async (e) => {
                e.preventDefault();
                setActiveNav(navTemplateStudio);
                newJobSection.style.display = "none";
                historySection.style.display = "none";
                if (videoStudioSection) videoStudioSection.style.display = "none";
                if (studioSection) studioSection.style.display = "none";
                scheduleSection.style.display = "none";
                if (settingsSection) settingsSection.style.display = "none";
                if (resultSection) resultSection.classList.add("hidden");
                if (templateStudioSection) templateStudioSection.style.display = "flex";

                // Auto-load latest job or current job if available
                let activeJobId = window._currentViewingJobId || window._currentActiveJobId || null;
                if (!activeJobId) {
                    try {
                        const jobsRes = await fetch("/api/jobs").then((r) => r.json());
                        if (jobsRes.jobs && jobsRes.jobs.length > 0) {
                            activeJobId = jobsRes.jobs[0].id;
                        }
                    } catch (e) {
                        console.warn("Failed to fetch latest job for studio:", e);
                    }
                }
                if (activeJobId && window.openTemplateStudio) {
                    await window.openTemplateStudio(activeJobId);
                }
            });
        }

        if (navVideoStudio) {
            navVideoStudio.addEventListener("click", async (e) => {
                e.preventDefault();
                setActiveNav(navVideoStudio);
                newJobSection.style.display = "none";
                historySection.style.display = "none";
                if (templateStudioSection) templateStudioSection.style.display = "none";
                if (studioSection) studioSection.style.display = "none";
                scheduleSection.style.display = "none";
                if (settingsSection) settingsSection.style.display = "none";
                if (resultSection) resultSection.classList.add("hidden");
                if (videoStudioSection) videoStudioSection.style.display = "flex";

                let activeJobId = window._currentViewingJobId || window._currentActiveJobId || null;
                if (!activeJobId) {
                    try {
                        const jobsRes = await fetch("/api/jobs").then((r) => r.json());
                        if (jobsRes.jobs && jobsRes.jobs.length > 0) {
                            activeJobId = jobsRes.jobs[0].id;
                        }
                    } catch (e) {
                        console.warn("Failed to fetch latest job for video studio:", e);
                    }
                }
                if (activeJobId && window.openVideoStudio) {
                    await window.openVideoStudio(activeJobId);
                }
            });
        }

        navHistory.addEventListener("click", (e) => {
            e.preventDefault();
            setActiveNav(navHistory);
            newJobSection.style.display = "block";
            historySection.style.display = "block";
            if (templateStudioSection) templateStudioSection.style.display = "none";
            if (videoStudioSection) videoStudioSection.style.display = "none";
            if (studioSection) studioSection.style.display = "none";
            if (kbSection) kbSection.style.display = "none";
            scheduleSection.style.display = "none";
            if (settingsSection) settingsSection.style.display = "none";
            historySection.scrollIntoView({ behavior: "smooth" });
        });

        if (navStudio) {
            navStudio.addEventListener("click", async (e) => {
                e.preventDefault();
                setActiveNav(navStudio);
                newJobSection.style.display = "none";
                historySection.style.display = "none";
                if (templateStudioSection) templateStudioSection.style.display = "none";
                if (videoStudioSection) videoStudioSection.style.display = "none";
                if (scheduleSection) scheduleSection.style.display = "none";
                if (settingsSection) settingsSection.style.display = "none";
                if (resultSection) resultSection.classList.add("hidden");
                if (studioSection) studioSection.style.display = "block";
                await loadShowcaseGallery();
            });
        }

        navSchedule.addEventListener("click", async (e) => {
            e.preventDefault();
            setActiveNav(navSchedule);
            newJobSection.style.display = "none";
            historySection.style.display = "none";
            if (templateStudioSection) templateStudioSection.style.display = "none";
            if (videoStudioSection) videoStudioSection.style.display = "none";
            if (studioSection) studioSection.style.display = "none";
            if (settingsSection) settingsSection.style.display = "none";
            if (resultSection) resultSection.classList.add("hidden");
            scheduleSection.style.display = "block";
            await loadScheduleContent();
            await loadSchedules();
        });

        if (navKb) {
            navKb.addEventListener("click", async (e) => {
                e.preventDefault();
                setActiveNav(navKb);
                newJobSection.style.display = "none";
                historySection.style.display = "none";
                if (templateStudioSection) templateStudioSection.style.display = "none";
                if (videoStudioSection) videoStudioSection.style.display = "none";
                if (studioSection) studioSection.style.display = "none";
                scheduleSection.style.display = "none";
                if (settingsSection) settingsSection.style.display = "none";
                if (resultSection) resultSection.classList.add("hidden");
                if (kbSection) kbSection.style.display = "block";
                if (window.openKnowledgeBase) await window.openKnowledgeBase();
            });
        }

        if (navSettings) {
            navSettings.addEventListener("click", async (e) => {
                e.preventDefault();
                setActiveNav(navSettings);
                newJobSection.style.display = "none";
                historySection.style.display = "none";
                if (templateStudioSection) templateStudioSection.style.display = "none";
                if (videoStudioSection) videoStudioSection.style.display = "none";
                if (studioSection) studioSection.style.display = "none";
                if (kbSection) kbSection.style.display = "none";
                scheduleSection.style.display = "none";
                if (resultSection) resultSection.classList.add("hidden");
                if (settingsSection) settingsSection.style.display = "block";
                await loadSettings();
            });
        }
    }

    const btnReplaceRec = document.getElementById("btn-replace-recording");
    if (btnReplaceRec) {
        btnReplaceRec.addEventListener("click", () => {
            const uploadBox = document.getElementById("video-upload-box");
            if (uploadBox) {
                uploadBox.style.display = uploadBox.style.display === "none" ? "block" : "none";
            }
        });
    }

    async function loadScheduleContent() {
        if (!scheduleContentSelect) return;
        try {
            const res = await fetch("/api/content");
            if (res.ok) {
                const data = await res.json();
                const items = data.items || [];
                if (items.length === 0) {
                    scheduleContentSelect.innerHTML = `<option value="">-- No generated content found --</option>`;
                } else {
                    scheduleContentSelect.innerHTML = `<option value="">-- Choose generated content (${items.length} available) --</option>` +
                        items.map(item => `<option value="${item.id}">[${item.format.toUpperCase()}] ${item.title}</option>`).join("");
                }
            }
        } catch (err) {
            console.error("Failed to load schedule content items", err);
        }
    }

    async function loadSchedules() {
        if (!scheduleTbody || scheduleSection.style.display === "none") return;
        try {
            const res = await fetch("/api/schedule");
            if (res.ok) {
                const data = await res.json();
                const posts = data.posts || [];
                if (scheduleCounter) scheduleCounter.textContent = `${posts.length} post${posts.length === 1 ? '' : 's'}`;

                if (posts.length === 0) {
                    scheduleTbody.innerHTML = `<tr><td colspan="6" class="empty-state">No scheduled posts yet.</td></tr>`;
                    return;
                }

                scheduleTbody.innerHTML = posts.map(p => {
                    let statusBadge = `<span class="badge">${p.status}</span>`;
                    if (p.status === "posted") statusBadge = `<span class="badge" style="background:#059669;color:#fff;">posted</span>`;
                    if (p.status === "failed") statusBadge = `<span class="badge" style="background:#dc2626;color:#fff;">failed</span>`;
                    if (p.status === "pending") statusBadge = `<span class="badge" style="background:#d97706;color:#fff;">pending</span>`;

                    let resultCell = "-";
                    if (p.post_url) {
                        resultCell = `<a href="${p.post_url}" target="_blank" style="color:#0284c7;text-decoration:underline;">View Post</a>`;
                    } else if (p.error) {
                        resultCell = `<span style="color:#dc2626;font-size:0.85rem;" title="${p.error}">${p.error.slice(0, 50)}...</span>`;
                    }

                    return `
                        <tr>
                            <td>${new Date(p.created_at).toLocaleString()}</td>
                            <td style="text-transform: capitalize; font-weight: 600;">${p.platform}</td>
                            <td>${new Date(p.scheduled_at).toLocaleString()}</td>
                            <td>${statusBadge}</td>
                            <td>${p.attempts} / 3</td>
                            <td>${resultCell}</td>
                        </tr>
                    `;
                }).join("");
            }
        } catch (err) {
            console.error("Failed to load schedules", err);
        }
    }

    if (scheduleForm) {
        scheduleForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const contentId = scheduleContentSelect.value;
            if (!contentId) {
                alert("Please select a content item to schedule.");
                return;
            }

            const checkedPlatforms = Array.from(
                document.querySelectorAll('input[name="schedule_platform"]:checked')
            ).map(cb => cb.value);

            if (checkedPlatforms.length === 0) {
                alert("Please select at least one platform.");
                return;
            }

            const rawTime = scheduleTimeInput.value;
            if (!rawTime) {
                alert("Please select a publish time.");
                return;
            }

            const scheduledAtIso = new Date(rawTime).toISOString();

            try {
                const res = await fetch("/api/schedule", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        content_id: contentId,
                        platforms: checkedPlatforms,
                        scheduled_at: scheduledAtIso,
                    })
                });

                if (res.ok) {
                    alert("Content successfully scheduled!");
                    await loadSchedules();
                } else {
                    const errData = await res.json().catch(() => ({}));
                    alert(`Error scheduling: ${errData.detail || res.statusText}`);
                }
            } catch (err) {
                alert("Network error scheduling post.");
            }
        });
    }

    // Action handlers (Delete and View)
    jobsTbody.addEventListener("click", async (e) => {
        if (e.target.classList.contains("delete-btn")) {
            const jobId = e.target.getAttribute("data-id");
            if (!jobId) return;
            try {
                const res = await fetch(`/api/jobs/${jobId}`, { method: "DELETE" });
                if (res.ok) {
                    if (resultTitle.textContent.includes(jobId.substring(0, 8))) {
                        resultSection.classList.add("hidden");
                    }
                    await loadJobs();
                }
            } catch (err) {
                console.error("Failed to delete job", err);
            }
        } else if (e.target.classList.contains("studio-job-btn")) {
            const jobId = e.target.getAttribute("data-id");
            if (jobId) {
                setActiveNav(navTemplateStudio);
                newJobSection.style.display = "none";
                historySection.style.display = "none";
                if (studioSection) studioSection.style.display = "none";
                scheduleSection.style.display = "none";
                if (settingsSection) settingsSection.style.display = "none";
                if (resultSection) resultSection.classList.add("hidden");
                if (templateStudioSection) templateStudioSection.style.display = "flex";
                if (window.openTemplateStudio) {
                    await window.openTemplateStudio(jobId);
                }
            }
        } else if (e.target.classList.contains("view-btn")) {
            const jobId = e.target.getAttribute("data-id");
            if (jobId) {
                await viewJobContent(jobId);
            }
        } else if (e.target.classList.contains("regen-job-btn")) {
            const jobId = e.target.getAttribute("data-id");
            if (jobId) {
                openRegenerateModal(jobId, "all");
            }
        } else if (e.target.classList.contains("retry-btn")) {
            const jobId = e.target.getAttribute("data-job-id");
            const fmt = e.target.getAttribute("data-format");
            if (!jobId || !fmt) return;

            e.target.disabled = true;
            e.target.textContent = "Retrying...";
            try {
                const res = await fetch(`/api/jobs/${jobId}/retry`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ format: fmt })
                });
                if (!res.ok) {
                    const err = await res.json().catch(() => ({}));
                    alert(`Retry failed: ${err.detail || res.statusText}`);
                }
                await loadJobs();
                await loadStats();
            } catch (err) {
                alert("Network error retrying format");
            }
        }
    });

    async function loadStats() {
        try {
            const res = await fetch("/api/stats");
            if (!res.ok) return;
            const data = await res.json();

            const jobs = data.jobs || {};
            const formats = data.formats || {};
            const posts = data.posts || {};
            const errors = data.recent_errors || [];

            const statJobs = document.getElementById("stat-jobs");
            const statJobsSub = document.getElementById("stat-jobs-sub");
            if (statJobs) statJobs.textContent = jobs.total || 0;
            if (statJobsSub) statJobsSub.textContent = `${jobs.complete || 0} complete | ${jobs.error || 0} error`;

            const statFormats = document.getElementById("stat-formats");
            const statFormatsSub = document.getElementById("stat-formats-sub");
            const totalFmtComp = (formats.blog?.complete || 0) + (formats.carousel?.complete || 0) + (formats.video?.complete || 0);
            if (statFormats) statFormats.textContent = totalFmtComp;
            if (statFormatsSub) statFormatsSub.textContent = `B: ${formats.blog?.complete || 0} | C: ${formats.carousel?.complete || 0} | V: ${formats.video?.complete || 0}`;

            const statPosts = document.getElementById("stat-posts");
            const statPostsSub = document.getElementById("stat-posts-sub");
            const totalPosts = (posts.posted || 0) + (posts.pending || 0) + (posts.failed || 0);
            if (statPosts) statPosts.textContent = totalPosts;
            if (statPostsSub) statPostsSub.textContent = `${posts.posted || 0} posted | ${posts.pending || 0} pending | ${posts.failed || 0} failed`;

            const statErrors = document.getElementById("stat-errors");
            const statErrorsSub = document.getElementById("stat-errors-sub");
            if (statErrors) statErrors.textContent = errors.length;
            if (statErrorsSub) {
                if (errors.length > 0) {
                    statErrorsSub.textContent = `Latest: ${errors[0].message.slice(0, 30)}...`;
                } else {
                    statErrorsSub.textContent = "No recent errors";
                }
            }
        } catch (err) {
            console.error("Failed to load stats", err);
        }
    }

    async function loadSettings() {
        try {
            const res = await fetch("/api/settings");
            if (!res.ok) return;
            const data = await res.json();

            const brandName = document.getElementById("setting-brand-name");
            const brandHandle = document.getElementById("setting-brand-handle");
            const brandHashtags = document.getElementById("setting-brand-hashtags");
            const defaultBlog = document.getElementById("setting-default-blog");
            const defaultCarousel = document.getElementById("setting-default-carousel");
            const defaultVideo = document.getElementById("setting-default-video");
            const defaultImageMethod = document.getElementById("setting-default-image-method");

            if (brandName) brandName.value = data.brand_name || "";
            if (brandHandle) brandHandle.value = data.brand_handle || "";
            if (brandHashtags) brandHashtags.value = data.brand_hashtags || "";
            if (defaultBlog) defaultBlog.value = data.default_template_blog || "classic";
            if (defaultCarousel) defaultCarousel.value = data.default_template_carousel || "classic";
            if (defaultVideo) defaultVideo.value = data.default_template_video || "explainer";
            if (defaultImageMethod) defaultImageMethod.value = data.default_image_method || "code_rendered";

            // Preload into New Job form defaults
            if (blogTemplateSelect && data.default_template_blog) {
                blogTemplateSelect.value = data.default_template_blog;
            }
            if (carouselTemplateSelect && data.default_template_carousel) {
                carouselTemplateSelect.value = data.default_template_carousel;
            }
            if (videoTemplateSelect && data.default_template_video) {
                videoTemplateSelect.value = data.default_template_video;
            }
            if (data.default_image_method) {
                const imgRadio = document.querySelector(`input[name="image_method"][value="${data.default_image_method}"]`);
                if (imgRadio) imgRadio.checked = true;
            }

            const kbBackendSel = document.getElementById("setting-kb-backend");
            if (kbBackendSel) {
                kbBackendSel.value = data.kb_backend || "local";
                toggleKbCredPanels(kbBackendSel.value);
            }
            const setVal = (id, v) => { const el = document.getElementById(id); if (el) el.value = v || ""; };
            setVal("setting-kb-local-path", data.kb_local_path);
            setVal("setting-kb-gh-token", data.kb_github_token);
            setVal("setting-kb-gh-repo", data.kb_github_repo);
            setVal("setting-kb-gh-branch", data.kb_github_branch || "main");
            setVal("setting-kb-gh-folder", data.kb_github_folder || "AutumnKB");
            setVal("setting-kb-sp-site", data.kb_sharepoint_site_url);
            setVal("setting-kb-sp-tenant", data.kb_sharepoint_tenant_id);
            setVal("setting-kb-sp-client-id", data.kb_sharepoint_client_id);
            setVal("setting-kb-sp-secret", data.kb_sharepoint_client_secret);
            setVal("setting-kb-sp-folder", data.kb_sharepoint_folder || "AutumnKB");
        } catch (err) {
            console.error("Failed to load settings", err);
        }
    }

    function toggleKbCredPanels(backend) {
        const b = (backend || "local").toLowerCase();
        const l = document.getElementById("kb-creds-local");
        const g = document.getElementById("kb-creds-github");
        const s = document.getElementById("kb-creds-sharepoint");
        if (l) l.style.display = b === "local" ? "block" : "none";
        if (g) g.style.display = b === "github" ? "block" : "none";
        if (s) s.style.display = b === "sharepoint" ? "block" : "none";
    }

    const kbBackendSelEl = document.getElementById("setting-kb-backend");
    if (kbBackendSelEl) {
        kbBackendSelEl.addEventListener("change", () => toggleKbCredPanels(kbBackendSelEl.value));
    }

    const btnTestKbConn = document.getElementById("btn-test-kb-connection");
    if (btnTestKbConn) {
        btnTestKbConn.addEventListener("click", async () => {
            const resSpan = document.getElementById("kb-test-result");
            if (resSpan) { resSpan.textContent = "Testing..."; resSpan.style.color = "#94a3b8"; }
            const payload = {
                kb_backend: document.getElementById("setting-kb-backend")?.value || "local",
                kb_local_path: document.getElementById("setting-kb-local-path")?.value || "",
                kb_github_token: document.getElementById("setting-kb-gh-token")?.value || "",
                kb_github_repo: document.getElementById("setting-kb-gh-repo")?.value || "",
                kb_github_branch: document.getElementById("setting-kb-gh-branch")?.value || "main",
                kb_github_folder: document.getElementById("setting-kb-gh-folder")?.value || "AutumnKB",
                kb_sharepoint_site_url: document.getElementById("setting-kb-sp-site")?.value || "",
                kb_sharepoint_tenant_id: document.getElementById("setting-kb-sp-tenant")?.value || "",
                kb_sharepoint_client_id: document.getElementById("setting-kb-sp-client-id")?.value || "",
                kb_sharepoint_client_secret: document.getElementById("setting-kb-sp-secret")?.value || "",
                kb_sharepoint_folder: document.getElementById("setting-kb-sp-folder")?.value || "AutumnKB",
            };
            try {
                const r = await fetch("/api/kb/test-connection", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload),
                });
                const d = await r.json().catch(() => ({}));
                if (r.ok && d.ok) {
                    if (resSpan) { resSpan.textContent = `✅ ${d.message}`; resSpan.style.color = "#10b981"; }
                } else {
                    if (resSpan) { resSpan.textContent = `❌ ${d.detail || "Connection failed"}`; resSpan.style.color = "#ef4444"; }
                }
            } catch (e) {
                if (resSpan) { resSpan.textContent = "❌ Network error"; resSpan.style.color = "#ef4444"; }
            }
        });
    }

    const btnSyncKbResult = document.getElementById("btn-sync-kb-result");
    if (btnSyncKbResult) {
        btnSyncKbResult.addEventListener("click", async () => {
            const jid = window._currentViewingJobId;
            if (!jid) return;
            const orig = btnSyncKbResult.textContent;
            btnSyncKbResult.disabled = true;
            btnSyncKbResult.textContent = "⏳ Syncing...";
            try {
                const r = await fetch(`/api/kb/sync/${jid}`, { method: "POST" });
                btnSyncKbResult.textContent = r.ok ? "✅ Synced to KB" : "⚠️ Sync Failed";
            } catch (e) {
                btnSyncKbResult.textContent = "⚠️ Sync Failed";
            } finally {
                setTimeout(() => { btnSyncKbResult.disabled = false; btnSyncKbResult.textContent = orig; }, 2500);
            }
        });
    }

    if (settingsForm) {
        settingsForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const payload = {
                brand_name: document.getElementById("setting-brand-name")?.value || "",
                brand_handle: document.getElementById("setting-brand-handle")?.value || "",
                brand_hashtags: document.getElementById("setting-brand-hashtags")?.value || "",
                default_template_blog: document.getElementById("setting-default-blog")?.value || "classic",
                default_template_carousel: document.getElementById("setting-default-carousel")?.value || "classic",
                default_template_video: document.getElementById("setting-default-video")?.value || "explainer",
                default_image_method: document.getElementById("setting-default-image-method")?.value || "code_rendered",
                kb_backend: document.getElementById("setting-kb-backend")?.value || "local",
                kb_local_path: document.getElementById("setting-kb-local-path")?.value || "",
                kb_github_token: document.getElementById("setting-kb-gh-token")?.value || "",
                kb_github_repo: document.getElementById("setting-kb-gh-repo")?.value || "",
                kb_github_branch: document.getElementById("setting-kb-gh-branch")?.value || "main",
                kb_github_folder: document.getElementById("setting-kb-gh-folder")?.value || "AutumnKB",
                kb_sharepoint_site_url: document.getElementById("setting-kb-sp-site")?.value || "",
                kb_sharepoint_tenant_id: document.getElementById("setting-kb-sp-tenant")?.value || "",
                kb_sharepoint_client_id: document.getElementById("setting-kb-sp-client-id")?.value || "",
                kb_sharepoint_client_secret: document.getElementById("setting-kb-sp-secret")?.value || "",
                kb_sharepoint_folder: document.getElementById("setting-kb-sp-folder")?.value || "AutumnKB",
            };

            try {
                const res = await fetch("/api/settings", {
                    method: "PUT",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload)
                });

                if (res.ok) {
                    if (settingsAlert) {
                        settingsAlert.style.display = "block";
                        settingsAlert.style.background = "#dcfce7";
                        settingsAlert.style.color = "#15803d";
                        settingsAlert.style.border = "1px solid #86efac";
                        settingsAlert.textContent = "Settings saved successfully!";
                        setTimeout(() => { settingsAlert.style.display = "none"; }, 4000);
                    }
                    await loadSettings();
                } else {
                    const err = await res.json().catch(() => ({}));
                    alert(`Error saving settings: ${err.detail || res.statusText}`);
                }
            } catch (err) {
                alert("Network error saving settings.");
            }
        });
    }

    // -----------------------------------------------------------------------
    // Infographics Studio & Visual Showcase
    // -----------------------------------------------------------------------
    let showcaseItemsCache = [];
    let currentCategoryFilter = "all";
    let currentGeneratedDiagram = null;

    async function loadShowcaseGallery() {
        const grid = document.getElementById("studio-gallery-grid");
        if (!grid) return;
        if (showcaseItemsCache.length > 0) {
            renderShowcaseCards();
            return;
        }
        grid.innerHTML = `<div style="grid-column: 1 / -1; text-align: center; padding: 40px; color: #94a3b8;">⏳ Loading curated showcase gallery...</div>`;
        try {
            const res = await fetch("/api/infographics/showcase");
            if (!res.ok) throw new Error("Failed to load showcase gallery");
            const data = await res.json();
            showcaseItemsCache = data.items || [];
            renderShowcaseCards();
        } catch (err) {
            grid.innerHTML = `<div style="grid-column: 1 / -1; text-align: center; color: #ef4444; padding: 30px;">Error loading showcase: ${escapeHtml(err.message)}</div>`;
        }
    }

    function renderShowcaseCards() {
        const grid = document.getElementById("studio-gallery-grid");
        if (!grid) return;
        const filtered = currentCategoryFilter === "all"
            ? showcaseItemsCache
            : showcaseItemsCache.filter(item => item.category === currentCategoryFilter);

        if (filtered.length === 0) {
            grid.innerHTML = `<div style="grid-column: 1 / -1; color: #64748b; padding: 40px; text-align: center;">No reference diagrams found for category '${escapeHtml(currentCategoryFilter)}'.</div>`;
            return;
        }

        grid.innerHTML = filtered.map(item => {
            const src = item.data_uri || item.image_url;
            const archetypeClean = (item.archetype || "").replace(/_/g, " ");
            return `
            <div class="studio-card" data-item-id="${escapeHtml(item.id)}">
                <div class="studio-card-img-wrap" onclick="openStudioLightbox('${escapeHtml(item.id)}')">
                    <img src="${src}" alt="${escapeHtml(item.title)}" class="studio-card-img" loading="lazy">
                    <span class="studio-card-overlay-btn">🔍 Zoom</span>
                </div>
                <div class="studio-card-body">
                    <span class="studio-card-badge">${escapeHtml(archetypeClean)}</span>
                    <h4 class="studio-card-title">${escapeHtml(item.title)}</h4>
                    <p class="studio-card-caption">${escapeHtml(item.caption || '')}</p>
                    <div class="studio-card-actions">
                        <button type="button" class="studio-btn-inspect" onclick="openStudioLightbox('${escapeHtml(item.id)}')">🔍 Inspect / Spec</button>
                        <a href="${src}" download="${escapeHtml(item.id)}.png" class="studio-btn-download" style="text-decoration: none;">⬇️ Download</a>
                    </div>
                </div>
            </div>`;
        }).join("");
    }

    // Category filter pills
    const categoryFilters = document.querySelectorAll("#studio-category-filters .tab-btn");
    categoryFilters.forEach(btn => {
        btn.addEventListener("click", () => {
            categoryFilters.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            currentCategoryFilter = btn.getAttribute("data-category") || "all";
            renderShowcaseCards();
        });
    });

    // Live Diagram Generator
    const studioForm = document.getElementById("studio-generate-form");
    const studioTopicInput = document.getElementById("studio-topic-input");
    const studioArchetypeSelect = document.getElementById("studio-archetype-select");
    const btnStudioGenerate = document.getElementById("btn-studio-generate");
    const studioResult = document.getElementById("studio-generate-result");
    const studioResultImg = document.getElementById("studio-result-img");
    const studioResultTitle = document.getElementById("studio-result-title");
    const studioResultCaption = document.getElementById("studio-result-caption");
    const btnStudioResultInspect = document.getElementById("btn-studio-result-inspect");
    const btnStudioResultDownload = document.getElementById("btn-studio-result-download");
    const btnStudioResultClose = document.getElementById("btn-studio-result-close");
    const studioResultPreviewBox = document.getElementById("studio-result-preview-box");

    if (studioForm) {
        studioForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const topic = studioTopicInput.value.trim();
            if (!topic) return;
            const archetype = studioArchetypeSelect.value;

            btnStudioGenerate.disabled = true;
            btnStudioGenerate.innerHTML = `<span>⏳</span> Generating Diagram...`;

            try {
                const res = await fetch("/api/infographics/generate", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ topic, archetype }),
                });

                if (!res.ok) {
                    const err = await res.json().catch(() => ({}));
                    throw new Error(err.detail || res.statusText);
                }

                const data = await res.json();
                currentGeneratedDiagram = data;
                studioResultTitle.textContent = data.title;
                studioResultCaption.textContent = data.caption || "";
                studioResultImg.src = data.data_uri;
                studioResult.style.display = "block";
                studioResult.scrollIntoView({ behavior: "smooth" });
            } catch (err) {
                alert(`Diagram generation error: ${err.message}`);
            } finally {
                btnStudioGenerate.disabled = false;
                btnStudioGenerate.innerHTML = `<span>✨</span> Generate Diagram`;
            }
        });
    }

    if (btnStudioResultClose) {
        btnStudioResultClose.addEventListener("click", () => {
            if (studioResult) studioResult.style.display = "none";
        });
    }

    if (btnStudioResultInspect && studioResultPreviewBox) {
        const inspectHandler = () => {
            if (!currentGeneratedDiagram) return;
            openLightboxWithData(
                currentGeneratedDiagram.title,
                currentGeneratedDiagram.caption,
                currentGeneratedDiagram.archetype,
                "Live Generation",
                currentGeneratedDiagram.data_uri,
                currentGeneratedDiagram.spec
            );
        };
        btnStudioResultInspect.addEventListener("click", inspectHandler);
        studioResultPreviewBox.addEventListener("click", inspectHandler);
    }

    if (btnStudioResultDownload) {
        btnStudioResultDownload.addEventListener("click", () => {
            if (!currentGeneratedDiagram) return;
            const a = document.createElement("a");
            a.href = currentGeneratedDiagram.data_uri;
            a.download = `${(currentGeneratedDiagram.title || "diagram").replace(/[^a-zA-Z0-9]/g, "_")}.png`;
            a.click();
        });
    }

    // Lightbox Controls
    window.openStudioLightbox = function(itemId) {
        const item = showcaseItemsCache.find(x => x.id === itemId);
        if (!item) return;
        openLightboxWithData(item.title, item.caption, item.archetype, item.category, item.data_uri || item.image_url, item.spec);
    };

    function openLightboxWithData(title, caption, archetype, category, imgSrc, spec) {
        const modal = document.getElementById("studio-lightbox-modal");
        if (!modal) return;
        document.getElementById("lightbox-title").textContent = title;
        document.getElementById("lightbox-caption").textContent = caption || "";
        document.getElementById("lightbox-archetype-badge").textContent = (archetype || "diagram").replace(/_/g, " ");
        document.getElementById("lightbox-category-badge").textContent = category || "custom";
        document.getElementById("lightbox-img").src = imgSrc;
        document.getElementById("lightbox-spec-json").textContent = JSON.stringify(spec || {}, null, 2);

        const dlBtn = document.getElementById("btn-lightbox-download");
        if (dlBtn) {
            dlBtn.onclick = () => {
                const a = document.createElement("a");
                a.href = imgSrc;
                a.download = `${(title || "diagram").replace(/[^a-zA-Z0-9]/g, "_")}.png`;
                a.click();
            };
        }

        modal.style.display = "flex";
    }

    const btnLightboxClose = document.getElementById("btn-lightbox-close");
    if (btnLightboxClose) {
        btnLightboxClose.onclick = () => {
            const modal = document.getElementById("studio-lightbox-modal");
            if (modal) modal.style.display = "none";
        };
    }

    const btnCopySpec = document.getElementById("btn-copy-lightbox-spec");
    if (btnCopySpec) {
        btnCopySpec.addEventListener("click", () => {
            const jsonText = document.getElementById("lightbox-spec-json")?.textContent || "";
            navigator.clipboard.writeText(jsonText).then(() => {
                btnCopySpec.textContent = "✓ Copied!";
                setTimeout(() => { btnCopySpec.textContent = "📋 Copy JSON"; }, 2000);
            }).catch(() => {
                alert("Failed to copy JSON to clipboard.");
            });
        });
    }

    // Close lightbox on Escape key
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            const modal = document.getElementById("studio-lightbox-modal");
            if (modal && modal.style.display !== "none") {
                modal.style.display = "none";
            }
        }
    });

    // Export Presentation Hub & View Content globally
    window.viewJobContent = viewJobContent;
    window.openPresentationHub = async function(jobId) {
        const targetJobId = jobId || window._currentViewingJobId || window._currentActiveJobId;
        if (!targetJobId) return;

        if (navHistory) setActiveNav(navHistory);
        if (newJobSection) newJobSection.style.display = "block";
        if (historySection) historySection.style.display = "block";
        if (templateStudioSection) templateStudioSection.style.display = "none";
        if (videoStudioSection) videoStudioSection.style.display = "none";
        if (studioSection) studioSection.style.display = "none";
        if (scheduleSection) scheduleSection.style.display = "none";
        if (settingsSection) settingsSection.style.display = "none";
        if (resultSection) resultSection.classList.remove("hidden");

        await viewJobContent(targetJobId);
        if (resultSection) {
            resultSection.scrollIntoView({ behavior: "smooth" });
        }
    };

    async function initApp() {
        await loadTemplates();
        await loadPresets();
        await loadJobs();
        await loadStats();
        await loadSettings();
    }
    initApp();
    setInterval(loadJobs, 2000);
    setInterval(loadSchedules, 5000);
    setInterval(loadStats, 5000);
});
