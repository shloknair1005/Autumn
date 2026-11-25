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
    waveform: [],
    transcript: [],
    selectedOverlayId: null,
    duration: 30.0,
    currentTime: 0.0,
    isPlaying: false,
    saveTimeout: null,
    isPreviewingExported: false,
    lastExportUrl: null,
  };

  let activeDrag = null;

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
    const btnToggleSafeZones = document.getElementById("btn-toggle-safe-zones");
    const safeZoneOverlay = document.getElementById("video-safe-zone-overlay");
    const btnOpenAssetPicker = document.getElementById("btn-open-asset-picker");
    const btnCloseAssetPicker = document.getElementById("btn-close-asset-picker");
    const diagramModal = document.getElementById("diagram-picker-modal");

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

    if (btnToggleSafeZones && safeZoneOverlay) {
      btnToggleSafeZones.addEventListener("click", () => {
        const isHidden = safeZoneOverlay.style.display === "none" || !safeZoneOverlay.style.display;
        safeZoneOverlay.style.display = isHidden ? "flex" : "none";
        btnToggleSafeZones.style.background = isHidden ? "#0284c7" : "";
        btnToggleSafeZones.style.color = isHidden ? "#fff" : "";
      });
    }

    if (btnOpenAssetPicker) {
      btnOpenAssetPicker.addEventListener("click", () => {
        if (!state.selectedOverlayId && state.overlays.length > 0) {
          selectOverlay(state.overlays[0].id);
        }
        if (diagramModal) diagramModal.style.display = "flex";
        loadAvailableDiagramAssets();
      });
    }

    if (btnCloseAssetPicker && diagramModal) {
      btnCloseAssetPicker.addEventListener("click", () => {
        diagramModal.style.display = "none";
      });
      diagramModal.addEventListener("click", (e) => {
        if (e.target === diagramModal) {
          diagramModal.style.display = "none";
        }
      });
    }

    if (videoEl) {
      videoEl.addEventListener("timeupdate", onVideoTimeUpdate);
      videoEl.addEventListener("loadedmetadata", () => {
        if (videoEl.duration && !isNaN(videoEl.duration)) {
          state.duration = videoEl.duration;
          renderTimelineCues();
          renderWaveform();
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
        if (activeDrag && activeDrag.moved) return;
        const rect = timelineRuler.getBoundingClientRect();
        const clickRatio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
        const seekTime = clickRatio * state.duration;
        seekToTime(seekTime);
      });
    }

    window.addEventListener("resize", () => {
      renderWaveform();
    });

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
        const burnSubtitles = document.getElementById("chk-burn-subtitles")?.checked ?? true;
        const enableSfx = document.getElementById("chk-enable-sfx")?.checked ?? true;

        const origText = btnExportVideo.innerHTML;
        btnExportVideo.disabled = true;
        btnExportVideo.innerHTML = "<span>⏳</span> Rendering with FFmpeg (0 Tokens)...";

        try {
          const res = await fetch(
            `/api/jobs/${state.jobId}/video/export?aspect_ratio=${encodeURIComponent(ratio)}&burn_subtitles=${burnSubtitles}&enable_sfx=${enableSfx}`,
            { method: "POST" }
          );
          if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || "Export failed");
          }
          const data = await res.json();
          state.lastExportUrl = data.download_url;

          if (exportBanner) exportBanner.style.display = "flex";
          if (btnDirectDownload) {
            btnDirectDownload.href = data.download_url;
            btnDirectDownload.download = data.filename || `autumn_video_${ratio.replace(":", "x")}.mp4`;
          }
          const bannerDetails = document.getElementById("video-export-banner-details");
          if (bannerDetails) {
            const subStr = burnSubtitles ? "Karaoke Subtitles" : "No Subtitles";
            const sfxStr = enableSfx ? "Pop SFX" : "No SFX";
            bannerDetails.textContent = `Aspect ratio: ${ratio} • Overlays, ${subStr}, and ${sfxStr} baked into video track (zero tokens).`;
          }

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
      state.waveform = res.waveform || [];
      state.transcript = res.transcript || [];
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
        renderWaveform();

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
    renderWaveform();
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
    renderWaveform();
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
        const svgContent = activeOverlay.svg_code || activeOverlay.infographic_path || activeOverlay.image_path || "";
        if (svgContent.startsWith("<svg") && svgContent.length > 50 && !svgContent.includes("></svg>")) {
          overlayBody.innerHTML = svgContent;
        } else if (
          svgContent.endsWith(".png") ||
          svgContent.endsWith(".jpg") ||
          svgContent.endsWith(".webp") ||
          svgContent.includes("infographic_") ||
          svgContent.includes("slide_")
        ) {
          const imgUrl = `/api/jobs/${state.jobId}/video/asset-preview?path=${encodeURIComponent(svgContent)}`;
          overlayBody.innerHTML = `<img src="${imgUrl}" style="max-width:100%;max-height:100%;object-fit:contain;border-radius:6px;" alt="${title}">`;
        } else {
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

  function renderWaveform() {
    const canvas = document.getElementById("video-waveform-canvas");
    if (!canvas) return;
    const parent = canvas.parentElement;
    if (!parent) return;

    const width = parent.clientWidth || 600;
    const height = parent.clientHeight || 52;
    const dpr = window.devicePixelRatio || 1;

    canvas.width = width * dpr;
    canvas.height = height * dpr;
    canvas.style.width = width + "px";
    canvas.style.height = height + "px";

    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, width, height);

    const peaks = state.waveform && state.waveform.length > 0 ? state.waveform : null;
    const centerY = height / 2;

    if (!peaks || peaks.length === 0) {
      ctx.strokeStyle = "rgba(56, 189, 248, 0.15)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(0, centerY);
      ctx.lineTo(width, centerY);
      ctx.stroke();
      return;
    }

    const n = peaks.length;
    const step = width / n;
    const barWidth = Math.max(1.5, step * 0.65);

    const playedRatio = state.duration > 0 ? Math.max(0, Math.min(1, state.currentTime / state.duration)) : 0;
    const playedX = playedRatio * width;

    for (let i = 0; i < n; i++) {
      const peak = peaks[i];
      const barH = Math.max(2, peak * (height * 0.85));
      const x = i * step + (step - barWidth) / 2;
      const y = centerY - barH / 2;

      if (x <= playedX) {
        ctx.fillStyle = "rgba(56, 189, 248, 0.9)";
      } else {
        ctx.fillStyle = "rgba(56, 189, 248, 0.35)";
      }

      ctx.beginPath();
      if (ctx.roundRect) {
        ctx.roundRect(x, y, barWidth, barH, 1.5);
      } else {
        ctx.rect(x, y, barWidth, barH);
      }
      ctx.fill();
    }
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
      block.style.width = `${Math.max(2.5, widthRatio)}%`;
      block.title = `${cue.title || cue.custom_label} (${cue.start_time.toFixed(1)}s - ${(cue.start_time + cue.duration).toFixed(1)}s)`;

      const leftHandle = document.createElement("div");
      leftHandle.className = "cue-handle-left";
      leftHandle.title = "Drag left edge to adjust start time";
      block.appendChild(leftHandle);

      const label = document.createElement("span");
      label.className = "cue-label";
      label.style.overflow = "hidden";
      label.style.textOverflow = "ellipsis";
      label.style.whiteSpace = "nowrap";
      label.style.pointerEvents = "none";
      label.textContent = cue.title || cue.custom_label || "Infographic";
      block.appendChild(label);

      const rightHandle = document.createElement("div");
      rightHandle.className = "cue-handle-right";
      rightHandle.title = "Drag right edge to adjust duration";
      block.appendChild(rightHandle);

      block.addEventListener("click", (e) => {
        if (block._hasDragged) {
          block._hasDragged = false;
          return;
        }
        e.stopPropagation();
        selectOverlay(cue.id);
        seekToTime(cue.start_time);
      });

      leftHandle.addEventListener("mousedown", (e) => {
        e.stopPropagation();
        e.preventDefault();
        startDrag(e, "trim-left", cue.id, block);
      });

      rightHandle.addEventListener("mousedown", (e) => {
        e.stopPropagation();
        e.preventDefault();
        startDrag(e, "trim-right", cue.id, block);
      });

      block.addEventListener("mousedown", (e) => {
        if (e.target === leftHandle || e.target === rightHandle) return;
        e.stopPropagation();
        startDrag(e, "move", cue.id, block);
      });

      container.appendChild(block);
    });
  }

  function startDrag(e, type, cueId, blockEl) {
    const cue = state.overlays.find((c) => c.id === cueId);
    if (!cue) return;

    selectOverlay(cueId);
    const ruler = document.getElementById("video-timeline-ruler");
    const rulerWidth = ruler ? ruler.clientWidth : 600;

    activeDrag = {
      type: type,
      cueId: cueId,
      startX: e.clientX,
      initialStart: cue.start_time,
      initialDuration: cue.duration,
      rulerWidth: rulerWidth,
      moved: false,
      blockEl: blockEl,
    };

    const onMove = (moveEvt) => {
      if (!activeDrag) return;
      const curCue = state.overlays.find((c) => c.id === activeDrag.cueId);
      if (!curCue) return;

      const deltaPx = moveEvt.clientX - activeDrag.startX;
      if (Math.abs(deltaPx) > 3) {
        activeDrag.moved = true;
        if (activeDrag.blockEl) activeDrag.blockEl._hasDragged = true;
      }

      const deltaSec = (deltaPx / activeDrag.rulerWidth) * state.duration;

      if (activeDrag.type === "move") {
        let newStart = activeDrag.initialStart + deltaSec;
        newStart = Math.max(0, Math.min(state.duration - curCue.duration, newStart));
        curCue.start_time = Math.round(newStart * 10) / 10;
      } else if (activeDrag.type === "trim-left") {
        let newStart = activeDrag.initialStart + deltaSec;
        const originalEnd = activeDrag.initialStart + activeDrag.initialDuration;
        newStart = Math.max(0, Math.min(originalEnd - 0.5, newStart));
        curCue.start_time = Math.round(newStart * 10) / 10;
        curCue.duration = Math.round((originalEnd - curCue.start_time) * 10) / 10;
      } else if (activeDrag.type === "trim-right") {
        let newDur = activeDrag.initialDuration + deltaSec;
        newDur = Math.max(0.5, Math.min(state.duration - curCue.start_time, newDur));
        curCue.duration = Math.round(newDur * 10) / 10;
      }

      const inpStart = document.getElementById("field-cue-start");
      const inpDur = document.getElementById("field-cue-duration");
      if (inpStart) inpStart.value = curCue.start_time;
      if (inpDur) inpDur.value = curCue.duration;

      renderTimelineCues();
      renderCueList();
      checkActiveOverlays(state.currentTime);
    };

    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);

      if (activeDrag && activeDrag.moved) {
        saveTimelineChanges(false);
      }
      activeDrag = null;
    };

    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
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
        <div style="font-weight:600;display:flex;align-items:center;gap:6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">
          <span>📊</span>
          <span style="overflow:hidden;text-overflow:ellipsis;">${cue.title || cue.custom_label || "Diagram"}</span>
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

  async function loadAvailableDiagramAssets() {
    const grid = document.getElementById("diagram-assets-grid");
    if (!grid) return;
    grid.innerHTML = '<div style="color:#94a3b8;font-size:0.85rem;padding:24px;text-align:center;grid-column:1/-1;">Loading diagram assets...</div>';

    try {
      const resp = await fetch(`/api/jobs/${state.jobId}/video/available-assets`);
      if (!resp.ok) {
        const errText = await resp.text();
        throw new Error(`Server returned ${resp.status}: ${errText.slice(0, 80)}`);
      }
      const res = await resp.json();
      const assets = res.assets || [];

      if (assets.length === 0) {
        grid.innerHTML = `
          <div style="color:#94a3b8;font-size:0.85rem;padding:28px;text-align:center;grid-column:1/-1;">
            <p style="font-size:1.1rem;margin-bottom:8px;">ℹ️ No infographic assets found for this job yet.</p>
            <p style="font-size:0.78rem;color:#64748b;">Run an Infographic or Carousel generation in the Template Studio to make diagrams available here.</p>
          </div>
        `;
        return;
      }

      grid.innerHTML = "";
      assets.forEach((asset) => {
        const card = document.createElement("div");
        card.className = "diagram-asset-card";
        card.innerHTML = `
          <img class="diagram-asset-thumb" src="${asset.preview_url}" alt="${asset.title}" loading="lazy">
          <div class="diagram-asset-card-content">
            <div class="diagram-asset-title">${asset.title}</div>
            <div class="diagram-asset-meta">
              <span class="diagram-asset-badge">${asset.source === "infographics" ? "⚡ Infographic" : "📱 Slide Deck"}</span>
              <span>${asset.archetype}</span>
            </div>
          </div>
        `;

        card.addEventListener("click", () => {
          applyAssetToSelectedCue(asset);
        });

        grid.appendChild(card);
      });
    } catch (err) {
      grid.innerHTML = `<div style="color:#ef4444;font-size:0.85rem;padding:20px;grid-column:1/-1;">Failed to load assets: ${err.message}</div>`;
    }
  }

  function applyAssetToSelectedCue(asset) {
    const cue = state.overlays.find((c) => c.id === state.selectedOverlayId);
    if (!cue) return;

    cue.title = asset.title;
    cue.custom_label = asset.title;
    cue.infographic_path = asset.file_path;
    cue.image_path = asset.file_path;
    cue.svg_code = "";

    const modal = document.getElementById("diagram-picker-modal");
    if (modal) modal.style.display = "none";

    renderCueList();
    renderTimelineCues();
    checkActiveOverlays(state.currentTime);
    saveTimelineChanges(false);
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
