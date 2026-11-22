/**
 * Video Studio JavaScript - Interactive Timeline & Infographic Overlay Engine
 */

(function () {
  let isInitialized = false;

  const state = {
    jobId: null,
    allJobs: [],
    recording: null,
    overlays: [],
    selectedOverlayId: null,
    duration: 30.0,
    currentTime: 0.0,
    isPlaying: false,
    saveTimeout: null,
    isPreviewingExported: false,
    lastExportUrl: null,
  };

  function initVideoStudio() {
    if (isInitialized) return;
    isInitialized = true;

    const uploadDropzone = document.getElementById("video-upload-box") || document.getElementById("video-upload-dropzone");
    const btnBrowse = document.getElementById("btn-browse-video");
    const fileInput = document.getElementById("video-file-input");
    const videoEl = document.getElementById("studio-video-element");
    const btnPlayPause = document.getElementById("btn-video-playpause");
    const btnSaveCues = document.getElementById("btn-save-video-cues");
    const btnAddCue = document.getElementById("btn-add-video-cue");
    const btnDeleteCue = document.getElementById("btn-delete-video-cue");
    const timelineRuler = document.getElementById("video-timeline-ruler");
    const jobSelect = document.getElementById("video-job-select");
    const btnReplaceRec = document.getElementById("btn-replace-recording");

    const triggerFilePicker = (e) => {
      if (e) e.stopPropagation();
      if (fileInput) fileInput.click();
    };

    if (btnBrowse) {
      btnBrowse.addEventListener("click", triggerFilePicker);
    }

    if (uploadDropzone && fileInput) {
      uploadDropzone.addEventListener("click", (e) => {
        if (e.target !== btnBrowse && !btnBrowse?.contains(e.target)) {
          triggerFilePicker(e);
        }
      });

      uploadDropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        e.stopPropagation();
        uploadDropzone.classList.add("drag-over");
      });

      uploadDropzone.addEventListener("dragleave", (e) => {
        e.preventDefault();
        e.stopPropagation();
        uploadDropzone.classList.remove("drag-over");
      });

      uploadDropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        e.stopPropagation();
        uploadDropzone.classList.remove("drag-over");
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length > 0) {
          uploadRecording(e.dataTransfer.files[0]);
        }
      });

      fileInput.addEventListener("change", (e) => {
        if (e.target.files && e.target.files.length > 0) {
          uploadRecording(e.target.files[0]);
        }
      });
    }

    if (btnReplaceRec) {
      btnReplaceRec.addEventListener("click", () => {
        const uploadBox = document.getElementById("video-upload-box");
        if (uploadBox) {
          uploadBox.style.display = uploadBox.style.display === "none" ? "block" : "none";
        }
      });
    }

    if (videoEl) {
      videoEl.addEventListener("timeupdate", onVideoTimeUpdate);
      videoEl.addEventListener("loadedmetadata", () => {
        if (videoEl.duration && !isNaN(videoEl.duration)) {
          state.duration = videoEl.duration;
          renderTimelineCues();
        }
      });
      videoEl.addEventListener("play", () => {
        state.isPlaying = true;
        if (btnPlayPause) btnPlayPause.textContent = "⏸️ Pause";
      });
      videoEl.addEventListener("pause", () => {
        state.isPlaying = false;
        if (btnPlayPause) btnPlayPause.textContent = "▶️ Play";
      });
    }

    if (btnPlayPause && videoEl) {
      btnPlayPause.addEventListener("click", (e) => {
        e.preventDefault();
        if (videoEl.paused) {
          videoEl.play().catch((err) => console.warn("Play error:", err));
        } else {
          videoEl.pause();
        }
      });
    }

    if (timelineRuler) {
      timelineRuler.addEventListener("click", (e) => {
        const rect = timelineRuler.getBoundingClientRect();
        const clickRatio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        const seekTime = clickRatio * state.duration;
        seekToTime(seekTime);
      });
    }

    if (btnSaveCues) {
      btnSaveCues.addEventListener("click", () => {
        saveTimelineChanges(true);
      });
    }

    const btnExportVideo = document.getElementById("btn-export-video");
    const exportRatioSelect = document.getElementById("video-export-ratio");
    const exportBanner = document.getElementById("video-export-banner");
    const btnDirectDownload = document.getElementById("btn-direct-download-video");
    const btnTogglePreview = document.getElementById("btn-toggle-preview-mode");

    if (btnTogglePreview) {
      btnTogglePreview.addEventListener("click", () => {
        const overlayLayer = document.getElementById("video-overlay-layer");
        if (!state.isPreviewingExported) {
          // Switch to playing composited video with baked-in overlays
          if (!state.lastExportUrl) return;
          state.isPreviewingExported = true;
          if (videoEl) {
            videoEl.src = state.lastExportUrl;
            videoEl.load();
            videoEl.play().catch(() => {});
          }
          if (overlayLayer) overlayLayer.style.display = "none";
          btnTogglePreview.textContent = "✏️ Switch Back to Edit Mode";
          btnTogglePreview.style.background = "#d97706";
        } else {
          // Switch back to raw stream + live editing overlay layer
          state.isPreviewingExported = false;
          if (videoEl && state.jobId) {
            videoEl.src = `/api/jobs/${state.jobId}/video/stream`;
            videoEl.load();
            videoEl.currentTime = state.currentTime;
          }
          if (overlayLayer) overlayLayer.style.display = "block";
          btnTogglePreview.textContent = "▶️ Preview Exported Video in Player";
          btnTogglePreview.style.background = "#0284c7";
          checkActiveOverlays(state.currentTime);
        }
      });
    }

    if (btnExportVideo) {
      btnExportVideo.addEventListener("click", async () => {
        if (!state.jobId) return;
        const ratio = (exportRatioSelect && exportRatioSelect.value) || "16:9";
        const origText = btnExportVideo.innerHTML;
        btnExportVideo.disabled = true;
        btnExportVideo.innerHTML = "<span>⏳</span> Rendering with FFmpeg (0 Tokens)...";

        try {
          const res = await fetch(`/api/jobs/${state.jobId}/video/export?aspect_ratio=${encodeURIComponent(ratio)}`, {
            method: "POST",
          });
          if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || "Export failed");
          }
          const data = await res.json();
          state.lastExportUrl = data.download_url;

          // Reveal success banner with direct download button and preview toggle
          if (exportBanner) exportBanner.style.display = "flex";
          if (btnDirectDownload) {
            btnDirectDownload.href = data.download_url;
            btnDirectDownload.download = data.filename || `autumn_video_${ratio.replace(":", "x")}.mp4`;
          }
          const bannerDetails = document.getElementById("video-export-banner-details");
          if (bannerDetails) {
            bannerDetails.textContent = `Aspect ratio: ${ratio} • Overlays baked into video track (zero tokens).`;
          }

          // Trigger browser download via window.location.assign for reliable delivery
          window.location.assign(data.download_url);

          btnExportVideo.innerHTML = "<span>✅</span> Export Complete!";
          setTimeout(() => {
            btnExportVideo.disabled = false;
            btnExportVideo.innerHTML = origText;
          }, 3000);
        } catch (err) {
          alert(`Video export failed: ${err.message}`);
          btnExportVideo.disabled = false;
          btnExportVideo.innerHTML = origText;
        }
      });
    }

    if (btnAddCue) {
      btnAddCue.addEventListener("click", addNewCueAtCurrentTime);
    }

    if (btnDeleteCue) {
      btnDeleteCue.addEventListener("click", deleteSelectedCue);
    }

    if (jobSelect) {
      jobSelect.addEventListener("change", (e) => {
        const selectedId = e.target.value;
        if (selectedId && selectedId !== state.jobId) {
          openVideoStudio(selectedId);
        }
      });
    }

    setupPropertyEditor();
    loadAllJobsForSelect();
  }

  async function loadAllJobsForSelect() {
    const jobSelect = document.getElementById("video-job-select");
    if (!jobSelect) return;

    try {
      const res = await fetch("/api/jobs").then((r) => r.json());
      state.allJobs = res.jobs || [];

      jobSelect.innerHTML = state.allJobs
        .map((j) => {
          const shortId = j.id.slice(0, 8);
          const title = (j.source_value || "Job").slice(0, 24);
          return `<option value="${j.id}" ${j.id === state.jobId ? "selected" : ""}>Job: ${shortId} (${title}...)</option>`;
        })
        .join("");

      if (!state.jobId && state.allJobs.length > 0) {
        openVideoStudio(state.allJobs[0].id);
      }
    } catch (err) {
      console.warn("Failed to load jobs list for video studio:", err);
    }
  }

  async function openVideoStudio(jobId) {
    state.jobId = jobId;
    initVideoStudio();

    const jobSelect = document.getElementById("video-job-select");
    if (jobSelect && jobSelect.value !== jobId) {
      jobSelect.value = jobId;
    }

    try {
      const res = await fetch(`/api/jobs/${jobId}/video/timeline`).then((r) => r.json());
      state.recording = res.recording || null;
      state.overlays = res.overlays || [];
      state.duration = (state.recording && state.recording.duration) || 10.0;
      state.isPreviewingExported = false;

      const exportBanner = document.getElementById("video-export-banner");
      if (exportBanner) exportBanner.style.display = "none";
      const overlayLayer = document.getElementById("video-overlay-layer");
      if (overlayLayer) overlayLayer.style.display = "block";

      const uploadBox = document.getElementById("video-upload-box");
      const workspaceBox = document.getElementById("video-workspace-box");

      if (state.recording) {
        if (uploadBox) uploadBox.style.display = "none";
        if (workspaceBox) workspaceBox.style.display = "grid";

        const videoEl = document.getElementById("studio-video-element");
        if (videoEl) {
          videoEl.src = `/api/jobs/${jobId}/video/stream`;
          videoEl.load();
        }

        renderCueList();
        renderTimelineCues();

        // Default to first overlay if present
        if (state.overlays.length > 0) {
          selectOverlay(state.overlays[0].id);
        }
      } else {
        if (uploadBox) uploadBox.style.display = "block";
        if (workspaceBox) workspaceBox.style.display = "none";
      }
    } catch (err) {
      console.error("Failed to load video timeline data:", err);
    }
  }

  async function uploadRecording(file) {
    if (!state.jobId) {
      try {
        const jobsRes = await fetch("/api/jobs").then((r) => r.json());
        if (jobsRes.jobs && jobsRes.jobs.length > 0) {
          state.jobId = jobsRes.jobs[0].id;
        } else {
          const newJob = await fetch("/api/jobs", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ source_type: "text", source_value: "Faceless Screen Recording Job" }),
          }).then((r) => r.json());
          state.jobId = newJob.id;
        }
      } catch (e) {
        console.warn("Failed to auto-resolve job:", e);
      }
    }

    if (!state.jobId) {
      alert("Please select or start a job first!");
      return;
    }

    const uploadStatus = document.getElementById("video-upload-status");
    if (uploadStatus) {
      uploadStatus.style.display = "block";
      uploadStatus.textContent = "Uploading screen recording (0%)...";
    }

    const formData = new FormData();
    formData.append("file", file);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/jobs/${state.jobId}/video/upload-recording`, true);

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && uploadStatus) {
        const percent = Math.round((e.loaded / e.total) * 100);
        if (percent < 100) {
          uploadStatus.textContent = `Uploading screen recording (${percent}%)...`;
        } else {
          uploadStatus.textContent = `Transcribing audio with local Whisper & aligning infographics (Zero Tokens)...`;
        }
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const data = JSON.parse(xhr.responseText);
          state.recording = data.recording;
          state.overlays = data.overlays;
          state.duration = data.recording.duration || 10.0;

          if (uploadStatus) {
            uploadStatus.textContent = "✅ Screen recording processed successfully!";
            setTimeout(() => {
              uploadStatus.style.display = "none";
              openVideoStudio(state.jobId);
            }, 600);
          } else {
            openVideoStudio(state.jobId);
          }
        } catch (err) {
          alert("Error parsing upload response: " + err.message);
          if (uploadStatus) uploadStatus.style.display = "none";
        }
      } else {
        let msg = "Upload failed";
        try {
          const err = JSON.parse(xhr.responseText);
          msg = err.detail || msg;
        } catch (e) {}
        alert(`Recording upload failed: ${msg}`);
        if (uploadStatus) uploadStatus.style.display = "none";
      }
    };

    xhr.onerror = () => {
      alert("Network error while uploading video recording.");
      if (uploadStatus) uploadStatus.style.display = "none";
    };

    xhr.send(formData);
  }

  function seekToTime(timeSec) {
    const videoEl = document.getElementById("studio-video-element");
    if (videoEl) {
      videoEl.currentTime = timeSec;
    }
    state.currentTime = timeSec;
    updatePlayhead(timeSec);
    checkActiveOverlays(timeSec);
  }

  function onVideoTimeUpdate() {
    const videoEl = document.getElementById("studio-video-element");
    if (!videoEl) return;
    state.currentTime = videoEl.currentTime;

    const timeDisplay = document.getElementById("video-time-display");
    if (timeDisplay) {
      timeDisplay.textContent = `${formatTime(state.currentTime)} / ${formatTime(state.duration)}`;
    }

    updatePlayhead(state.currentTime);
    checkActiveOverlays(state.currentTime);
  }

  function updatePlayhead(timeSec) {
    const playhead = document.getElementById("video-playhead");
    if (!playhead || !state.duration) return;
    const ratio = Math.max(0, Math.min(1, timeSec / state.duration));
    playhead.style.left = `${ratio * 100}%`;
  }

  function checkActiveOverlays(timeSec) {
    const videoEl = document.getElementById("studio-video-element");
    const isPaused = !videoEl || videoEl.paused;

    // In play mode: match cue containing currentTime.
    // In paused / edit mode: show the selected overlay directly so user sees changes live!
    let activeOverlay = state.overlays.find((cue) => {
      const start = cue.start_time;
      const end = start + cue.duration;
      return timeSec >= start && timeSec <= end;
    });

    if (isPaused && state.selectedOverlayId) {
      const sel = state.overlays.find((c) => c.id === state.selectedOverlayId);
      if (sel) activeOverlay = sel;
    }

    const overlayLayer = document.getElementById("video-overlay-layer");
    const overlayCard = document.getElementById("video-overlay-card");
    const overlayTitle = document.getElementById("overlay-graphic-title");
    const overlayBody = document.getElementById("overlay-graphic-body");

    if (activeOverlay && overlayLayer && overlayCard) {
      const placement = activeOverlay.layout_archetype || activeOverlay.placement || "fullscreen_focus";
      overlayLayer.className = `video-overlay-layer active ${placement}`;
      const title = activeOverlay.title || activeOverlay.custom_label || "Infographic Overlay";
      if (overlayTitle) overlayTitle.textContent = title;

      if (overlayBody) {
        const svgContent = activeOverlay.svg_code || activeOverlay.infographic_path || "";
        if (svgContent.startsWith("<svg") && svgContent.length > 50 && !svgContent.includes("></svg>")) {
          overlayBody.innerHTML = svgContent;
        } else if (svgContent.endsWith(".png") || svgContent.endsWith(".jpg") || svgContent.endsWith(".webp")) {
          overlayBody.innerHTML = `<img src="${svgContent}" style="max-width:100%;max-height:100%;object-fit:contain;" alt="Infographic">`;
        } else {
          // Render rich code-rendered visual architecture diagram fallback
          overlayBody.innerHTML = renderRichInfographicSVG(title, activeOverlay.archetype || "topology");
        }
      }
    } else if (overlayLayer) {
      overlayLayer.className = "video-overlay-layer";
    }
  }

  function renderRichInfographicSVG(title, archetype) {
    return `
      <div style="display:flex;flex-direction:column;gap:10px;padding:8px;width:100%;">
        <div style="display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #1e293b;padding-bottom:6px;">
          <span style="font-size:0.75rem;font-weight:700;color:#38bdf8;text-transform:uppercase;">⚡ ${archetype} ARCHITECTURE</span>
          <span style="font-size:0.7rem;background:#1e293b;color:#94a3b8;padding:2px 8px;border-radius:4px;">Zero Token Code-Rendered</span>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-around;gap:12px;margin:8px 0;">
          <div style="background:#0f172a;border:1px solid #0284c7;border-radius:8px;padding:8px 12px;text-align:center;flex:1;">
            <div style="font-size:0.7rem;color:#94a3b8;">INPUT INGESTION</div>
            <div style="font-size:0.82rem;font-weight:700;color:#f8fafc;margin-top:2px;">Producer Gateway</div>
          </div>
          <div style="font-size:1.1rem;color:#38bdf8;">➔</div>
          <div style="background:#0f172a;border:1px solid #0d9488;border-radius:8px;padding:8px 12px;text-align:center;flex:1;">
            <div style="font-size:0.7rem;color:#94a3b8;">EXECUTION POOL</div>
            <div style="font-size:0.82rem;font-weight:700;color:#2dd4bf;margin-top:2px;">Worker Daemon</div>
          </div>
          <div style="font-size:1.1rem;color:#38bdf8;">➔</div>
          <div style="background:#0f172a;border:1px solid #6366f1;border-radius:8px;padding:8px 12px;text-align:center;flex:1;">
            <div style="font-size:0.7rem;color:#94a3b8;">STATE STORE</div>
            <div style="font-size:0.82rem;font-weight:700;color:#a5b4fc;margin-top:2px;">Decoupled Store</div>
          </div>
        </div>
        <div style="display:flex;justify-content:space-between;font-size:0.72rem;color:#64748b;margin-top:2px;">
          <span>Throughput: 140k msg/s</span>
          <span>Latency: P99 &lt; 12ms</span>
          <span>Concurrency: 32 Cores</span>
        </div>
      </div>
    `;
  }

  function renderTimelineCues() {
    const container = document.getElementById("video-timeline-cues");
    if (!container || !state.duration) return;
    container.innerHTML = "";

    state.overlays.forEach((cue) => {
      const block = document.createElement("div");
      const leftRatio = (cue.start_time / state.duration) * 100;
      const widthRatio = (cue.duration / state.duration) * 100;

      block.className = `timeline-cue-block ${cue.id === state.selectedOverlayId ? "active" : ""}`;
      block.style.left = `${leftRatio}%`;
      block.style.width = `${Math.max(2, widthRatio)}%`;
      block.title = `${cue.title || cue.custom_label} (${cue.start_time.toFixed(1)}s - ${(cue.start_time + cue.duration).toFixed(1)}s)`;
      block.textContent = cue.title || cue.custom_label || "Infographic";

      block.addEventListener("click", (e) => {
        e.stopPropagation();
        selectOverlay(cue.id);
        seekToTime(cue.start_time);
      });

      container.appendChild(block);
    });
  }

  function renderCueList() {
    const listContainer = document.getElementById("video-cue-list");
    if (!listContainer) return;
    listContainer.innerHTML = "";

    if (state.overlays.length === 0) {
      listContainer.innerHTML = `<div style="font-size:0.8rem;color:#64748b;padding:8px;">No timed overlays yet. Click "+ Add" to create one.</div>`;
      return;
    }

    state.overlays.forEach((cue) => {
      const row = document.createElement("div");
      row.className = `cue-item-row ${cue.id === state.selectedOverlayId ? "active" : ""}`;
      row.innerHTML = `
        <div style="font-weight:600;display:flex;align-items:center;gap:6px;">
          <span>📊</span>
          <span>${cue.title || cue.custom_label || "Diagram"}</span>
        </div>
        <div class="cue-time-tag">${cue.start_time.toFixed(1)}s - ${(cue.start_time + cue.duration).toFixed(1)}s</div>
      `;

      row.addEventListener("click", () => {
        selectOverlay(cue.id);
        seekToTime(cue.start_time);
      });

      listContainer.appendChild(row);
    });
  }

  function selectOverlay(cueId) {
    state.selectedOverlayId = cueId;
    renderCueList();
    renderTimelineCues();

    const cue = state.overlays.find((c) => c.id === cueId);
    if (!cue) return;

    const inpStart = document.getElementById("field-cue-start");
    const inpDur = document.getElementById("field-cue-duration");
    const selLayout = document.getElementById("field-cue-layout");
    const selTrans = document.getElementById("field-cue-transition");

    if (inpStart) inpStart.value = cue.start_time;
    if (inpDur) inpDur.value = cue.duration;
    if (selLayout) selLayout.value = cue.layout_archetype || cue.placement || "fullscreen_focus";
    if (selTrans) selTrans.value = cue.transition || "fade_in_scale";

    checkActiveOverlays(state.currentTime);
  }

  function addNewCueAtCurrentTime() {
    const newStart = Math.round(state.currentTime * 10) / 10;
    const newCue = {
      id: "cue_" + Math.random().toString(36).substr(2, 9),
      title: "New Architectural Callout",
      archetype: "topology",
      start_time: newStart,
      duration: Math.min(5.0, Math.max(2.0, state.duration - newStart)),
      layout_archetype: "dock_bottom",
      placement: "dock_bottom",
      transition: "fade_in_scale",
    };
    state.overlays.push(newCue);
    state.overlays.sort((a, b) => a.start_time - b.start_time);
    selectOverlay(newCue.id);
    saveTimelineChanges(false);
  }

  function deleteSelectedCue() {
    if (!state.selectedOverlayId) return;
    state.overlays = state.overlays.filter((c) => c.id !== state.selectedOverlayId);
    state.selectedOverlayId = state.overlays.length > 0 ? state.overlays[0].id : null;
    renderCueList();
    renderTimelineCues();
    if (state.selectedOverlayId) {
      selectOverlay(state.selectedOverlayId);
    } else {
      checkActiveOverlays(state.currentTime);
    }
    saveTimelineChanges(false);
  }

  function setupPropertyEditor() {
    const inpStart = document.getElementById("field-cue-start");
    const inpDur = document.getElementById("field-cue-duration");
    const selLayout = document.getElementById("field-cue-layout");
    const selTrans = document.getElementById("field-cue-transition");

    const updateCurrent = () => {
      const cue = state.overlays.find((c) => c.id === state.selectedOverlayId);
      if (!cue) return;

      if (inpStart) cue.start_time = Math.max(0, parseFloat(inpStart.value) || 0);
      if (inpDur) cue.duration = Math.max(0.5, parseFloat(inpDur.value) || 5);
      if (selLayout) {
        cue.layout_archetype = selLayout.value;
        cue.placement = selLayout.value;
      }
      if (selTrans) cue.transition = selTrans.value;

      renderCueList();
      renderTimelineCues();
      checkActiveOverlays(state.currentTime);

      if (state.saveTimeout) clearTimeout(state.saveTimeout);
      state.saveTimeout = setTimeout(() => saveTimelineChanges(false), 800);
    };

    if (inpStart) inpStart.addEventListener("input", updateCurrent);
    if (inpDur) inpDur.addEventListener("input", updateCurrent);
    if (selLayout) selLayout.addEventListener("change", updateCurrent);
    if (selTrans) selTrans.addEventListener("change", updateCurrent);
  }

  async function saveTimelineChanges(showToast = false) {
    if (!state.jobId || state.overlays.length === 0) return;
    try {
      const res = await fetch(`/api/jobs/${state.jobId}/video/timeline`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ overlays: state.overlays }),
      });
      if (res.ok && showToast) {
        const btnSave = document.getElementById("btn-save-video-cues");
        if (btnSave) {
          const orig = btnSave.textContent;
          btnSave.textContent = "✅ Saved!";
          setTimeout(() => {
            btnSave.textContent = orig;
          }, 1500);
        }
      }
    } catch (err) {
      console.warn("Save timeline error:", err);
    }
  }

  function formatTime(seconds) {
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    return `${m}:${s < 10 ? "0" : ""}${s}`;
  }

  window.openVideoStudio = openVideoStudio;
  window.initVideoStudio = initVideoStudio;

  document.addEventListener("DOMContentLoaded", initVideoStudio);
})();
