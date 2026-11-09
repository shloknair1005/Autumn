// Autumn Gateway UI Application

document.addEventListener("DOMContentLoaded", () => {
    const jobForm = document.getElementById("job-form");
    const sourceText = document.getElementById("source-text");
    const sourceFile = document.getElementById("source-file");
    const sourceTopic = document.getElementById("source-topic");
    const blogTemplateSelect = document.getElementById("blog-template-select");
    const carouselTemplateSelect = document.getElementById("carousel-template-select");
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

    // Load templates
    async function loadTemplates() {
        try {
            const blogRes = await fetch("/api/templates/blog");
            if (blogRes.ok) {
                const data = await blogRes.json();
                if (data.templates && data.templates.length > 0) {
                    blogTemplateSelect.innerHTML = data.templates.map(t => 
                        `<option value="${t.id}">${t.name}</option>`
                    ).join("");
                }
            }

            const carouselRes = await fetch("/api/templates/carousel");
            if (carouselRes.ok) {
                const data = await carouselRes.json();
                if (data.templates && data.templates.length > 0) {
                    carouselTemplateSelect.innerHTML = data.templates.map(t => 
                        `<option value="${t.id}">${t.name}</option>`
                    ).join("");
                }
            }

            const videoRes = await fetch("/api/templates/video");
            if (videoRes.ok) {
                const data = await videoRes.json();
                if (data.templates && data.templates.length > 0) {
                    videoTemplateSelect.innerHTML = data.templates.map(t => 
                        `<option value="${t.id}">${t.name}</option>`
                    ).join("");
                }
            }
        } catch (e) {
            console.error("Failed to load templates", e);
        }
    }

    // Fetch and render jobs
    async function loadJobs() {
        try {
            const res = await fetch("/api/jobs");
            if (!res.ok) return;
            const data = await res.json();
            renderJobs(data.jobs || []);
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

            return `
                <tr data-id="${j.id}">
                    <td>${dateStr}</td>
                    <td><span class="format-tag">${j.source_kind || "text"}</span></td>
                    <td title="${escapeHtml(j.source_value)}">${escapeHtml(snippet)}</td>
                    <td><span class="status-pill status-${j.status}">${j.status}</span></td>
                    <td><div class="format-tags">${formatHtml}</div></td>
                    <td>
                        ${viewBtn}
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
                    ? "h1, h2, h3, p, li, span.font-bold, .text-center div, .slide-headline, .slide-kicker"
                    : "h1, h2, h3, p, li, blockquote, .tldr-summary-text, .section-heading, .section-kicker";

                doc.querySelectorAll(selector).forEach(el => {
                    el.setAttribute("contenteditable", "true");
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
        try {
            const res = await fetch(`/api/content/${jobId}`);
            if (!res.ok) return;
            const data = await res.json();
            const items = data.items || [];

            if (items.length === 0) {
                resultBody.innerHTML = "<p>No generated content available for this job yet.</p>";
            } else {
                let htmlParts = [];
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
                                            ${ch.slides.length > 0 ? `<button type="button" class="download-channel-btn btn-download-deck" data-slides="${slideUrlsJson}">Download All Slides (${ch.slides.length} PNG) ↓</button>` : ''}
                                            <button type="button" class="download-channel-btn btn-sync-carousel-images" data-job-id="${jobId}" data-channel="${k}" title="Re-render PNG slide images to match latest deck edits">⚡ Sync PNG Images</button>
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
                                                    <span class="slide-thumb-label">Slide ${sIdx + 1}</span>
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
                                <h3>${escapeHtml(item.title || "CAROUSEL")}</h3>
                                <p class="subtitle">Format: ${item.format} | Template: ${item.template}</p>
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

                    htmlParts.push(`
                        <div class="result-card">
                            <h3>${escapeHtml(item.title || item.format.toUpperCase())}</h3>
                            <p class="subtitle">Format: ${item.format} | Template: ${item.template}</p>
                            ${previewImageHtml}
                            ${previewContent ? `<div class="result-content-preview">${escapeHtml(previewContent)}</div>` : ""}
                            <div class="result-links">${filesHtml}</div>
                        </div>
                    `);
                }
                resultBody.innerHTML = htmlParts.join("");
            }

            resultTitle.textContent = `Job Content: ${jobId.substring(0, 8)}`;
            resultSection.classList.remove("hidden");
            resultSection.scrollIntoView({ behavior: "smooth" });
        } catch (e) {
            console.error("Failed to load content for job", jobId, e);
        }
    }

    // Event delegation on resultBody for channel switcher tabs and slide downloads
    resultBody.addEventListener("click", async (e) => {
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
                        const headline = (sCard.querySelector("h2, h3, .font-extrabold, .font-bold")?.innerText || "").trim();
                        const bullets = Array.from(sCard.querySelectorAll("li, p, .text-stone-800, .text-xs, span")).map(el => el.innerText.trim()).filter(Boolean);
                        slides.push({
                            n: sIdx + 1,
                            title: headline || `Slide ${sIdx + 1}`,
                            headline: headline || `Slide ${sIdx + 1}`,
                            bullets: bullets.slice(0, 8)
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

    // Submit new job
    jobForm.addEventListener("submit", async (e) => {
        e.preventDefault();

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

        if (activeTab === "tab-text") {
            const textVal = sourceText.value.trim();
            if (!textVal) {
                alert("Please enter text content.");
                return;
            }
            await submitJsonJob("text", textVal, checkedFormats, selectedBlogTemplate, selectedCarouselTemplate, selectedImageMethod, includeInfographics, targetChannels);
        } else if (activeTab === "tab-topic") {
            const topicVal = sourceTopic.value.trim();
            if (!topicVal) {
                alert("Please enter a topic.");
                return;
            }
            await submitJsonJob("topic", topicVal, checkedFormats, selectedBlogTemplate, selectedCarouselTemplate, selectedImageMethod, includeInfographics, targetChannels);
        } else if (activeTab === "tab-file") {
            if (!sourceFile.files || sourceFile.files.length === 0) {
                alert("Please select a file to upload.");
                return;
            }
            await submitFileJob(sourceFile.files[0], checkedFormats, selectedBlogTemplate, selectedCarouselTemplate, selectedImageMethod, includeInfographics, targetChannels);
        }
    });

    async function submitJsonJob(kind, val, formats, blogTemplate, carouselTemplate, imageMethod, includeInfographics, targetChannels) {
        const channels = (targetChannels && targetChannels.length > 0) ? targetChannels : ["instagram", "linkedin"];
        const payload = {
            source_kind: kind,
            source_value: val,
            target_channels: channels,
            options: {
                formats: formats,
                templates: { blog: blogTemplate, carousel: carouselTemplate },
                target_channels: channels,
                image_method: imageMethod || "code_rendered",
                include_infographics: includeInfographics !== false
            }
        };

        try {
            const res = await fetch("/api/jobs", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            if (res.ok) {
                if (kind === "text") sourceText.value = "";
                if (kind === "topic") sourceTopic.value = "";
                await loadJobs();
            } else {
                const errData = await res.json().catch(() => ({}));
                alert(`Error creating job: ${errData.detail || res.statusText}`);
            }
        } catch (err) {
            alert("Network error creating job.");
        }
    }

    async function submitFileJob(file, formats, blogTemplate, carouselTemplate, imageMethod, includeInfographics, targetChannels) {
        const channels = (targetChannels && targetChannels.length > 0) ? targetChannels : ["instagram", "linkedin"];
        const formData = new FormData();
        formData.append("file", file);
        formData.append("formats", JSON.stringify(formats));
        formData.append("blog_template", blogTemplate);
        formData.append("carousel_template", carouselTemplate);
        formData.append("target_channels", JSON.stringify(channels));
        formData.append("image_method", imageMethod || "code_rendered");
        formData.append("include_infographics", includeInfographics !== false ? "true" : "false");

        try {
            const res = await fetch("/api/jobs/upload", {
                method: "POST",
                body: formData
            });

            if (res.ok) {
                sourceFile.value = "";
                await loadJobs();
            } else {
                const errData = await res.json().catch(() => ({}));
                alert(`Error uploading file: ${errData.detail || res.statusText}`);
            }
        } catch (err) {
            alert("Network error uploading file.");
        }
    }

    // Schedule navigation and handlers
    const navNewJob = document.getElementById("nav-new-job");
    const navHistory = document.getElementById("nav-history");
    const navSchedule = document.getElementById("nav-schedule");
    const navSettings = document.getElementById("nav-settings");
    const newJobSection = document.getElementById("new-job-section");
    const historySection = document.getElementById("history-section");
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
            scheduleSection.style.display = "none";
            if (settingsSection) settingsSection.style.display = "none";
        });

        navHistory.addEventListener("click", (e) => {
            e.preventDefault();
            setActiveNav(navHistory);
            newJobSection.style.display = "block";
            historySection.style.display = "block";
            scheduleSection.style.display = "none";
            if (settingsSection) settingsSection.style.display = "none";
            historySection.scrollIntoView({ behavior: "smooth" });
        });

        navSchedule.addEventListener("click", async (e) => {
            e.preventDefault();
            setActiveNav(navSchedule);
            newJobSection.style.display = "none";
            historySection.style.display = "none";
            if (settingsSection) settingsSection.style.display = "none";
            if (resultSection) resultSection.classList.add("hidden");
            scheduleSection.style.display = "block";
            await loadScheduleContent();
            await loadSchedules();
        });

        if (navSettings) {
            navSettings.addEventListener("click", async (e) => {
                e.preventDefault();
                setActiveNav(navSettings);
                newJobSection.style.display = "none";
                historySection.style.display = "none";
                scheduleSection.style.display = "none";
                if (resultSection) resultSection.classList.add("hidden");
                if (settingsSection) settingsSection.style.display = "block";
                await loadSettings();
            });
        }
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
        } else if (e.target.classList.contains("view-btn")) {
            const jobId = e.target.getAttribute("data-id");
            if (jobId) {
                await viewJobContent(jobId);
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
        } catch (err) {
            console.error("Failed to load settings", err);
        }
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

    loadTemplates();
    loadJobs();
    loadStats();
    loadSettings();
    setInterval(loadJobs, 2000);
    setInterval(loadSchedules, 5000);
    setInterval(loadStats, 5000);
});
