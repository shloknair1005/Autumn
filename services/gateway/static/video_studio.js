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
    crop: null,
    isEditingCrop: false,
    cropSaveTimeout: null,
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

    const btnAutoPlace = document.getElementById("btn-auto-place-cues");
    const btnAiAlign = document.getElementById("btn-ai-align-cues");
    const btnConfirmAuto = document.getElementById("btn-confirm-auto-align");
    const btnCancelAuto = document.getElementById("btn-cancel-auto-align");

    if (btnAutoPlace) btnAutoPlace.addEventListener("click", () => requestAutoAlign(false));
    if (btnAiAlign) btnAiAlign.addEventListener("click", () => requestAutoAlign(true));
    if (btnConfirmAuto) {
      btnConfirmAuto.addEventListener("click", () => {
        const bar = document.getElementById("video-auto-align-confirm");
        if (bar) bar.style.display = "none";
        executeAutoAlign(Boolean(state.pendingAutoAlignAi));
      });
    }
    if (btnCancelAuto) {
      btnCancelAuto.addEventListener("click", () => {
        const bar = document.getElementById("video-auto-align-confirm");
        if (bar) bar.style.display = "none";
      });
    }

    const btnAutoCrop = document.getElementById("btn-auto-crop-video");
    const btnToggleCrop = document.getElementById("btn-toggle-crop-box");
    const btnResetCrop = document.getElementById("btn-reset-crop-video");
    if (btnAutoCrop) btnAutoCrop.addEventListener("click", runAutoCropVideo);
    if (btnToggleCrop) {
      btnToggleCrop.addEventListener("click", () => {
        state.isEditingCrop = !state.isEditingCrop;
        btnToggleCrop.textContent = state.isEditingCrop ? "✓ Done Crop" : "✂️ Edit Crop";
        btnToggleCrop.style.background = state.isEditingCrop ? "#059669" : "";
        btnToggleCrop.style.color = state.isEditingCrop ? "#fff" : "";
        applyLiveCropPreview();
      });
    }
    if (btnResetCrop) btnResetCrop.addEventListener("click", resetVideoCrop);
    setupCropBoxHandles();

    const cleanupToggle = document.getElementById("cleanupToggle");
    const cleanupSoftFillers = document.getElementById("cleanupSoftFillers");
    const cleanupThreshold = document.getElementById("cleanupThreshold");
    if (cleanupToggle) cleanupToggle.addEventListener("change", syncCleanupToServer);
    if (cleanupSoftFillers) cleanupSoftFillers.addEventListener("change", syncCleanupToServer);
    if (cleanupThreshold) cleanupThreshold.addEventListener("change", syncCleanupToServer);

    const btnProReelPreset = document.getElementById("btnProReelPreset");
    const captionStyleSelect = document.getElementById("captionStyleSelect");
    const chkDynamicSplit = document.getElementById("chkDynamicSplit");
    const chkSmartZoom = document.getElementById("chkSmartZoom");
    const chkStudioSound = document.getElementById("chkStudioSound");
    const chkHookEnabled = document.getElementById("chkHookEnabled");
    const hookTopInput = document.getElementById("hookTopInput");
    const hookBottomInput = document.getElementById("hookBottomInput");

    if (btnProReelPreset) btnProReelPreset.addEventListener("click", applyProReelPreset);
    if (captionStyleSelect) captionStyleSelect.addEventListener("change", syncProConfigToServer);
    if (chkDynamicSplit) chkDynamicSplit.addEventListener("change", syncProConfigToServer);
    if (chkSmartZoom) chkSmartZoom.addEventListener("change", syncProConfigToServer);
    if (chkStudioSound) chkStudioSound.addEventListener("change", syncProConfigToServer);
    if (chkHookEnabled) chkHookEnabled.addEventListener("change", syncProConfigToServer);
    if (hookTopInput) hookTopInput.addEventListener("change", syncProConfigToServer);
    if (hookBottomInput) hookBottomInput.addEventListener("change", syncProConfigToServer);

    document.querySelectorAll(".nle-inspector-tab").forEach((tabBtn) => {
      tabBtn.addEventListener("click", () => {
        const target = tabBtn.getAttribute("data-nle-tab");
        document.querySelectorAll(".nle-inspector-tab").forEach((b) => b.classList.remove("active"));
        document.querySelectorAll(".nle-inspector-body").forEach((p) => p.classList.remove("active"));
        tabBtn.classList.add("active");
        const panel = document.querySelector(`.nle-inspector-body[data-nle-panel="${target}"]`);
        if (panel) panel.classList.add("active");
      });
    });

    setupRangeMarkers();
    syncFullWidthStudioLayout();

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
      state.crop = res.crop || null;
      state.cleanupConfig = res.cleanup_config || { enabled: false, silence_threshold_sec: 0.7, include_soft: false };
      state.cleanupPlan = res.cleanup_plan || { cut_segments: [], time_saved_sec: 0, cut_count: 0 };
      state.proConfig = res.pro_config || {};
      state.isEditingCrop = false;
      state.duration = (state.recording && state.recording.duration) || 10.0;
      state.rangeStart = 0.0;
      state.rangeEnd = Math.min(5.0, state.duration);
      state.isPreviewingExported = false;
      applyLiveCropPreview();
      updateCleanupUI();
      updateProConfigUI();
      renderRangeMarkers();

      const exportBanner = document.getElementById("video-export-banner");
      if (exportBanner) exportBanner.style.display = "none";
      const overlayLayer = document.getElementById("video-overlay-layer");
      if (overlayLayer) overlayLayer.style.display = "block";

      const uploadBox = document.getElementById("video-upload-box");
      const workspaceBox = document.getElementById("video-workspace-box");

      if (state.recording) {
        if (uploadBox) uploadBox.style.display = "none";
        if (workspaceBox) workspaceBox.style.display = "flex";

        const videoEl = document.getElementById("studio-video-element");
        if (videoEl) {
          videoEl.src = `/api/jobs/${jobId}/video/stream`;
          videoEl.load();
        }

        renderCueList();
        renderTimelineCues();
        renderWaveform();
        renderNleRuler();
        renderV3CaptionsTrack();
        renderV1VideoTrack();
        renderMediaPool();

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

  function isInSpotlightContinuityGap(timeSec) {
    const spotlightCues = state.overlays
      .filter((c) => (c.layout_archetype || c.placement || "spotlight_pip_left") === "spotlight_pip_left")
      .slice()
      .sort((a, b) => a.start_time - b.start_time);

    for (let i = 0; i < spotlightCues.length - 1; i++) {
      const prevEnd = spotlightCues[i].start_time + spotlightCues[i].duration;
      const nextStart = spotlightCues[i + 1].start_time;
      if (nextStart - prevEnd < 0.7 && timeSec >= prevEnd && timeSec <= nextStart) {
        return true;
      }
    }
    return false;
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
      const placement = activeOverlay.layout_archetype || activeOverlay.placement || "spotlight_pip_left";
      if (videoEl) {
        videoEl.classList.toggle("pip-left", placement === "spotlight_pip_left");
      }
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
      if (videoEl) {
        const keepMinimized = !isPaused && isInSpotlightContinuityGap(timeSec);
        videoEl.classList.toggle("pip-left", keepMinimized);
      }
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
        ctx.fillStyle = "rgba(16, 185, 129, 0.95)";
      } else {
        ctx.fillStyle = "rgba(16, 185, 129, 0.4)";
      }

      ctx.beginPath();
      if (ctx.roundRect) {
        ctx.roundRect(x, y, barWidth, barH, 1.5);
      } else {
        ctx.rect(x, y, barWidth, barH);
      }
      ctx.fill();
    }

    const cuts = (state.cleanupPlan && state.cleanupPlan.cut_segments) || [];
    if (cuts.length > 0 && state.duration > 0) {
      ctx.fillStyle = state.cleanupConfig && state.cleanupConfig.enabled
        ? "rgba(239, 68, 68, 0.35)"
        : "rgba(251, 191, 36, 0.2)";
      for (const cut of cuts) {
        const x1 = Math.max(0, (cut.start / state.duration) * width);
        const x2 = Math.min(width, (cut.end / state.duration) * width);
        ctx.fillRect(x1, 0, Math.max(2, x2 - x1), height);
      }
    }
  }

  function updateCleanupUI() {
    const toggle = document.getElementById("cleanupToggle");
    const soft = document.getElementById("cleanupSoftFillers");
    const thresh = document.getElementById("cleanupThreshold");
    const badge = document.getElementById("cleanupSavedBadge");
    const cfg = state.cleanupConfig || {};
    const plan = state.cleanupPlan || {};
    if (toggle) toggle.checked = Boolean(cfg.enabled);
    if (soft) soft.checked = Boolean(cfg.include_soft);
    if (thresh && cfg.silence_threshold_sec) thresh.value = String(cfg.silence_threshold_sec);
    if (badge) {
      const saved = Number(plan.time_saved_sec || 0).toFixed(1);
      const count = Number(plan.cut_count || 0);
      badge.textContent = `Saved ${saved}s (${count} cuts)`;
    }
  }

  async function syncCleanupToServer() {
    if (!state.jobId) return;
    const toggle = document.getElementById("cleanupToggle");
    const soft = document.getElementById("cleanupSoftFillers");
    const thresh = document.getElementById("cleanupThreshold");
    const payload = {
      enabled: toggle ? toggle.checked : false,
      include_soft: soft ? soft.checked : false,
      silence_threshold_sec: thresh ? parseFloat(thresh.value) || 0.7 : 0.7,
    };
    try {
      const resp = await fetch(`/api/jobs/${state.jobId}/video/cleanup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) throw new Error("Cleanup update failed");
      const data = await resp.json();
      state.cleanupConfig = data.cleanup_config || payload;
      state.cleanupPlan = data.cleanup_plan || { cut_segments: [], time_saved_sec: 0, cut_count: 0 };
      updateCleanupUI();
      renderWaveform();
      renderV1VideoTrack();
    } catch (err) {
      console.error("Cleanup sync error:", err);
    }
  }

  function renderNleRuler() {
    const ruler = document.getElementById("nle-timecode-ruler");
    if (!ruler || !state.duration) return;
    ruler.innerHTML = "";
    const dur = Math.max(1, state.duration);
    const step = dur <= 20 ? 2 : dur <= 60 ? 5 : 10;
    for (let t = 0; t <= dur; t += step) {
      const tick = document.createElement("div");
      tick.className = "nle-ruler-tick";
      tick.style.left = `${(t / dur) * 100}%`;
      const mins = String(Math.floor(t / 60)).padStart(2, "0");
      const secs = String(Math.floor(t % 60)).padStart(2, "0");
      tick.textContent = `${mins}:${secs}`;
      ruler.appendChild(tick);
    }
  }

  function renderV3CaptionsTrack() {
    const container = document.getElementById("nle-captions-blocks");
    if (!container || !state.duration) return;
    container.innerHTML = "";
    const dur = Math.max(0.5, state.duration);
    const words = [];
    (state.transcript || []).forEach((seg) => {
      if (seg.words && seg.words.length > 0) {
        seg.words.forEach((w) => words.push(w));
      } else if (seg.text) {
        words.push({ word: seg.text, start: seg.start || 0, end: seg.end || 1 });
      }
    });
    for (let i = 0; i < words.length; i += 2) {
      const w1 = words[i];
      const w2 = words[i + 1];
      const st = Number(w1.start || 0);
      const en = Number((w2 ? w2.end : w1.end) || st + 0.3);
      const chip = document.createElement("div");
      chip.className = "nle-caption-chip";
      chip.style.left = `${Math.max(0, (st / dur) * 100)}%`;
      chip.style.width = `${Math.max(1.2, ((en - st) / dur) * 100)}%`;
      chip.textContent = w2 ? `${w1.word} ${w2.word}` : w1.word;
      container.appendChild(chip);
    }
  }

  function renderV1VideoTrack() {
    const container = document.getElementById("nle-video-track");
    if (!container || !state.duration) return;
    container.innerHTML = "";
    const dur = Math.max(0.5, state.duration);
    const cfg = state.cleanupConfig || {};
    const keeps = (cfg.enabled && state.cleanupPlan && state.cleanupPlan.keep_segments && state.cleanupPlan.keep_segments.length > 0)
      ? state.cleanupPlan.keep_segments
      : [{ start: 0, end: dur }];

    keeps.forEach((seg, idx) => {
      const block = document.createElement("div");
      block.className = "nle-video-clip-seg";
      block.style.left = `${Math.max(0, (seg.start / dur) * 100)}%`;
      block.style.width = `${Math.max(1.5, ((seg.end - seg.start) / dur) * 100)}%`;
      block.textContent = `🎬 Clip ${idx + 1}`;
      container.appendChild(block);
    });
  }

  async function renderMediaPool() {
    const pool = document.getElementById("nle-media-pool-list");
    if (!pool || !state.jobId) return;
    const cards = [];
    if (state.recording) {
      cards.push(`
        <div class="nle-pool-card" title="Uploaded Screen Recording">
          <div class="nle-pool-thumb">🎬</div>
          <div class="nle-pool-meta">
            <div class="nle-pool-title">${state.recording.filename || "Recording.mp4"}</div>
            <div class="nle-pool-sub">${Number(state.duration || 0).toFixed(1)}s • Screen Rec</div>
          </div>
        </div>
      `);
    }
    try {
      const data = await fetch(`/api/jobs/${state.jobId}/video/available-assets`).then((r) => r.json());
      const assets = data.assets || [];
      assets.forEach((asset, idx) => {
        const previewUrl = asset.image_path
          ? `/api/jobs/${state.jobId}/video/asset-preview?path=${encodeURIComponent(asset.image_path)}`
          : "";
        const thumbHtml = previewUrl
          ? `<img src="${previewUrl}" class="nle-pool-thumb" alt="">`
          : `<div class="nle-pool-thumb">📊</div>`;
        cards.push(`
          <div class="nle-pool-card" data-pool-idx="${idx}" title="Click to jump to or inspect ${asset.title || "Infographic"}">
            ${thumbHtml}
            <div class="nle-pool-meta">
              <div class="nle-pool-title">${asset.title || `Infographic ${idx + 1}`}</div>
              <div class="nle-pool-sub">${asset.archetype || "diagram"}</div>
            </div>
          </div>
        `);
      });
    } catch (_) {
      // Optional asset list
    }
    pool.innerHTML = cards.length > 0 ? cards.join("") : `<div class="nle-pool-empty">No media assets yet.</div>`;
  }

  function syncFullWidthStudioLayout() {
    const studioSection = document.getElementById("video-studio-section");
    const appLayout = document.querySelector(".app-layout");
    if (!studioSection || !appLayout) return;
    const apply = () => {
      const visible = studioSection.style.display !== "none";
      appLayout.classList.toggle("video-studio-fullwidth", visible);
    };
    apply();
    const obs = new MutationObserver(apply);
    obs.observe(studioSection, { attributes: true, attributeFilter: ["style"] });
  }

  function renderRangeMarkers() {
    const dur = Math.max(0.5, state.duration || 10.0);
    const st = Math.max(0, Math.min(dur - 0.2, Number(state.rangeStart || 0)));
    const en = Math.max(st + 0.2, Math.min(dur, Number(state.rangeEnd || Math.min(5.0, dur))));
    state.rangeStart = st;
    state.rangeEnd = en;

    const leftPct = (st / dur) * 100;
    const rightPct = (en / dur) * 100;
    const inEl = document.getElementById("nle-in-marker");
    const outEl = document.getElementById("nle-out-marker");
    const hiEl = document.getElementById("nle-range-highlight");
    const readout = document.getElementById("nle-range-readout");

    if (inEl) inEl.style.left = `${leftPct}%`;
    if (outEl) outEl.style.left = `${rightPct}%`;
    if (hiEl) {
      hiEl.style.left = `${leftPct}%`;
      hiEl.style.width = `${Math.max(0.5, rightPct - leftPct)}%`;
    }
    if (readout) readout.textContent = `${st.toFixed(1)}s → ${en.toFixed(1)}s`;
  }

  function setupRangeMarkers() {
    const btnIn = document.getElementById("btn-set-in");
    const btnOut = document.getElementById("btn-set-out");
    const btnMake = document.getElementById("btn-make-section-infographic");
    const inMarker = document.getElementById("nle-in-marker");
    const outMarker = document.getElementById("nle-out-marker");
    const ruler = document.getElementById("video-timeline-ruler");

    if (btnIn) {
      btnIn.addEventListener("click", () => {
        const t = Number(state.currentTime || 0);
        state.rangeStart = Math.min(t, Math.max(0, (state.rangeEnd || 5) - 0.5));
        renderRangeMarkers();
      });
    }
    if (btnOut) {
      btnOut.addEventListener("click", () => {
        const t = Number(state.currentTime || 0);
        state.rangeEnd = Math.max(t, (state.rangeStart || 0) + 0.5);
        renderRangeMarkers();
      });
    }
    if (btnMake) {
      btnMake.addEventListener("click", generateSectionInfographic);
    }

    const bindDrag = (markerEl, isStart) => {
      if (!markerEl || !ruler) return;
      markerEl.addEventListener("mousedown", (e) => {
        e.stopPropagation();
        e.preventDefault();
        const rect = ruler.getBoundingClientRect();
        const dur = Math.max(0.5, state.duration || 10.0);
        const onMove = (mv) => {
          const ratio = Math.max(0, Math.min(1, (mv.clientX - rect.left) / Math.max(1, rect.width)));
          const t = ratio * dur;
          if (isStart) {
            state.rangeStart = Math.min(t, state.rangeEnd - 0.3);
          } else {
            state.rangeEnd = Math.max(t, state.rangeStart + 0.3);
          }
          renderRangeMarkers();
        };
        const onUp = () => {
          window.removeEventListener("mousemove", onMove);
          window.removeEventListener("mouseup", onUp);
        };
        window.addEventListener("mousemove", onMove);
        window.addEventListener("mouseup", onUp);
      });
    };
    bindDrag(inMarker, true);
    bindDrag(outMarker, false);
  }

  async function generateSectionInfographic() {
    if (!state.jobId) return;
    const btn = document.getElementById("btn-make-section-infographic");
    const archSel = document.getElementById("section-archetype-select");
    const origText = btn ? btn.innerHTML : "";
    if (btn) {
      btn.disabled = true;
      btn.innerHTML = "⏳ Generating...";
    }
    try {
      const resp = await fetch(`/api/jobs/${state.jobId}/video/section-infographic`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          start_time: Number(state.rangeStart || 0),
          end_time: Number(state.rangeEnd || 5),
          archetype: archSel ? archSel.value : "auto",
        }),
      });
      const data = await resp.json();
      if (!resp.ok) throw new Error(data.detail || "Section infographic failed");
      state.overlays = data.overlays || state.overlays;
      renderCueList();
      renderTimelineCues();
      renderMediaPool();
      if (data.overlay && data.overlay.id) {
        selectOverlay(data.overlay.id);
      }
      const videoEl = document.getElementById("studio-video-element");
      if (videoEl) {
        videoEl.currentTime = Number(state.rangeStart || 0);
      }
    } catch (err) {
      alert(`Section infographic error: ${err.message}`);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origText;
      }
    }
  }

  function updateProConfigUI() {
    const cfg = state.proConfig || {};
    const captionSel = document.getElementById("captionStyleSelect");
    const dynSplit = document.getElementById("chkDynamicSplit");
    const smartZoom = document.getElementById("chkSmartZoom");
    const studioSound = document.getElementById("chkStudioSound");
    const hookEn = document.getElementById("chkHookEnabled");
    const hookTop = document.getElementById("hookTopInput");
    const hookBot = document.getElementById("hookBottomInput");

    if (captionSel && cfg.caption_style) captionSel.value = cfg.caption_style;
    if (dynSplit) dynSplit.checked = Boolean(cfg.dynamic_split_50_50);
    if (smartZoom) smartZoom.checked = Boolean(cfg.smart_zoom);
    if (studioSound) studioSound.checked = Boolean(cfg.studio_sound);
    if (hookEn) hookEn.checked = Boolean(cfg.hook_enabled);
    if (hookTop && typeof cfg.hook_top === "string") hookTop.value = cfg.hook_top;
    if (hookBot && typeof cfg.hook_bottom === "string") hookBot.value = cfg.hook_bottom;

    const hookLane = document.getElementById("nle-hook-track-lane");
    const hookBar = document.getElementById("nle-hook-track-bar");
    if (hookLane && hookBar) {
      if (cfg.hook_enabled && state.duration > 0) {
        hookLane.style.display = "block";
        const pct = Math.min(100, Math.max(8, ((cfg.hook_duration_sec || 2.5) / state.duration) * 100));
        hookBar.style.width = `${pct}%`;
        hookBar.textContent = `🏷️ ${cfg.hook_top || "Hook"}`;
      } else {
        hookLane.style.display = "none";
      }
    }
  }

  async function syncProConfigToServer() {
    if (!state.jobId) return;
    const captionSel = document.getElementById("captionStyleSelect");
    const dynSplit = document.getElementById("chkDynamicSplit");
    const smartZoom = document.getElementById("chkSmartZoom");
    const studioSound = document.getElementById("chkStudioSound");
    const hookEn = document.getElementById("chkHookEnabled");
    const hookTop = document.getElementById("hookTopInput");
    const hookBot = document.getElementById("hookBottomInput");

    const payload = {
      caption_style: captionSel ? captionSel.value : "karaoke",
      accent_color: "#EA4300",
      dynamic_split_50_50: dynSplit ? dynSplit.checked : false,
      smart_zoom: smartZoom ? smartZoom.checked : false,
      studio_sound: studioSound ? studioSound.checked : false,
      hook_enabled: hookEn ? hookEn.checked : false,
      hook_top: hookTop ? hookTop.value : "The $0 video editor",
      hook_bottom: hookBot ? hookBot.value : "Autumn Studio",
      hook_duration_sec: 2.5,
    };

    try {
      const resp = await fetch(`/api/jobs/${state.jobId}/video/pro-config`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) throw new Error("Pro config update failed");
      const data = await resp.json();
      state.proConfig = data.pro_config || payload;
      updateProConfigUI();
    } catch (err) {
      console.error("Pro config sync error:", err);
    }
  }

  async function applyProReelPreset() {
    const ratioSel = document.getElementById("video-export-ratio");
    const captionSel = document.getElementById("captionStyleSelect");
    const dynSplit = document.getElementById("chkDynamicSplit");
    const smartZoom = document.getElementById("chkSmartZoom");
    const studioSound = document.getElementById("chkStudioSound");
    const hookEn = document.getElementById("chkHookEnabled");
    const cleanupToggle = document.getElementById("cleanupToggle");

    if (ratioSel) ratioSel.value = "9:16";
    if (captionSel) captionSel.value = "pro_pill";
    if (dynSplit) dynSplit.checked = true;
    if (smartZoom) smartZoom.checked = true;
    if (studioSound) studioSound.checked = true;
    if (hookEn) hookEn.checked = true;
    if (cleanupToggle) cleanupToggle.checked = true;

    await Promise.all([syncProConfigToServer(), syncCleanupToServer()]);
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
      const voiceCue = (cue.custom_props && cue.custom_props.voice_cue) || "";
      row.innerHTML = `
        <div style="display:flex;flex-direction:column;overflow:hidden;flex:1;min-width:0;">
          <div style="font-weight:600;display:flex;align-items:center;gap:6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">
            <span>📊</span>
            <span style="overflow:hidden;text-overflow:ellipsis;">${cue.title || cue.custom_label || "Diagram"}</span>
          </div>
          ${voiceCue ? `<div class="cue-item-quote" title="${voiceCue.replace(/"/g, '&quot;')}">“${voiceCue}”</div>` : ""}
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
    const quoteBox = document.getElementById("cue-voice-match-box");

    if (inpStart) inpStart.value = cue.start_time;
    if (inpDur) inpDur.value = cue.duration;
    if (selLayout) selLayout.value = cue.layout_archetype || cue.placement || "spotlight_pip_left";
    if (selTrans) selTrans.value = cue.transition || "fade_in_scale";

    if (quoteBox) {
      const voiceCue = (cue.custom_props && cue.custom_props.voice_cue) || "";
      if (voiceCue) {
        quoteBox.style.display = "block";
        quoteBox.textContent = `🎙️ Matched transcript: “${voiceCue}”`;
      } else {
        quoteBox.style.display = "none";
      }
    }

    checkActiveOverlays(state.currentTime);
  }

  function requestAutoAlign(useAi) {
    if (!state.jobId) return;
    state.pendingAutoAlignAi = useAi;
    if (state.overlays && state.overlays.length > 0) {
      const bar = document.getElementById("video-auto-align-confirm");
      if (bar) {
        bar.style.display = "block";
        return;
      }
    }
    executeAutoAlign(useAi);
  }

  async function executeAutoAlign(useAi) {
    if (!state.jobId) return;
    const btn = document.getElementById(useAi ? "btn-ai-align-cues" : "btn-auto-place-cues");
    const origText = btn ? btn.textContent : "";
    if (btn) {
      btn.disabled = true;
      btn.textContent = "⏳ Aligning...";
    }
    try {
      const resp = await fetch(`/api/jobs/${state.jobId}/video/auto-align`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ use_ai: Boolean(useAi) }),
      });
      if (!resp.ok) throw new Error("Auto-align failed");
      const data = await resp.json();
      state.overlays = data.overlays || [];
      state.selectedOverlayId = state.overlays.length > 0 ? state.overlays[0].id : null;
      renderCueList();
      renderTimelineCues();
      if (state.selectedOverlayId) {
        selectOverlay(state.selectedOverlayId);
      } else {
        checkActiveOverlays(state.currentTime);
      }
    } catch (err) {
      console.error("Auto-align error:", err);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = origText;
      }
    }
  }

  function addNewCueAtCurrentTime() {
    const newStart = Math.round(state.currentTime * 10) / 10;
    const newCue = {
      id: "cue_" + Math.random().toString(36).substr(2, 9),
      title: "New Architectural Callout",
      archetype: "topology",
      start_time: newStart,
      duration: Math.min(5.0, Math.max(2.0, state.duration - newStart)),
      layout_archetype: "spotlight_pip_left",
      placement: "spotlight_pip_left",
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

  function applyLiveCropPreview() {
    const videoEl = document.getElementById("studio-video-element");
    const cropOverlay = document.getElementById("video-crop-overlay");
    const cropRect = document.getElementById("video-crop-rect");
    const statusEl = document.getElementById("video-crop-status");

    const fw = (state.crop && state.crop.frame_width) || (state.recording && state.recording.width) || 1920;
    const fh = (state.crop && state.crop.frame_height) || (state.recording && state.recording.height) || 1080;
    const c = state.crop || { x: 0, y: 0, width: fw, height: fh, frame_width: fw, frame_height: fh, is_cropped: false };

    if (statusEl) {
      statusEl.textContent = c.is_cropped ? `Cropped ${c.width}×${c.height}` : "Full Frame";
      statusEl.style.color = c.is_cropped ? "#38bdf8" : "#94a3b8";
    }

    if (cropOverlay && cropRect) {
      if (state.isEditingCrop) {
        cropOverlay.style.display = "block";
        cropRect.style.left = `${(c.x / fw) * 100}%`;
        cropRect.style.top = `${(c.y / fh) * 100}%`;
        cropRect.style.width = `${(c.width / fw) * 100}%`;
        cropRect.style.height = `${(c.height / fh) * 100}%`;
      } else {
        cropOverlay.style.display = "none";
      }
    }

    if (videoEl) {
      if (!state.isEditingCrop && c.is_cropped) {
        const topPct = (c.y / fh) * 100;
        const leftPct = (c.x / fw) * 100;
        const rightPct = Math.max(0, 100 - ((c.x + c.width) / fw) * 100);
        const bottomPct = Math.max(0, 100 - ((c.y + c.height) / fh) * 100);
        videoEl.style.clipPath = `inset(${topPct.toFixed(2)}% ${rightPct.toFixed(2)}% ${bottomPct.toFixed(2)}% ${leftPct.toFixed(2)}%)`;
      } else {
        videoEl.style.clipPath = "";
      }
    }
  }

  async function runAutoCropVideo() {
    if (!state.jobId) return;
    const btn = document.getElementById("btn-auto-crop-video");
    const orig = btn ? btn.textContent : "";
    if (btn) {
      btn.disabled = true;
      btn.textContent = "⏳ Cropping...";
    }
    try {
      const resp = await fetch(`/api/jobs/${state.jobId}/video/auto-crop`, { method: "POST" });
      if (!resp.ok) throw new Error("Auto-crop failed");
      const data = await resp.json();
      state.crop = data.crop || null;
      applyLiveCropPreview();
    } catch (err) {
      console.error("Auto-crop error:", err);
    } finally {
      if (btn) {
        btn.disabled = false;
        btn.textContent = orig;
      }
    }
  }

  async function resetVideoCrop() {
    if (!state.jobId) return;
    const fw = (state.crop && state.crop.frame_width) || (state.recording && state.recording.width) || 1920;
    const fh = (state.crop && state.crop.frame_height) || (state.recording && state.recording.height) || 1080;
    await saveVideoCrop({ x: 0, y: 0, width: fw, height: fh, frame_width: fw, frame_height: fh });
  }

  async function saveVideoCrop(cropPayload) {
    if (!state.jobId) return;
    try {
      const resp = await fetch(`/api/jobs/${state.jobId}/video/crop`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(cropPayload),
      });
      if (resp.ok) {
        const data = await resp.json();
        state.crop = data.crop || cropPayload;
        applyLiveCropPreview();
      }
    } catch (err) {
      console.warn("Failed to save crop:", err);
    }
  }

  function setupCropBoxHandles() {
    const cropOverlay = document.getElementById("video-crop-overlay");
    if (!cropOverlay) return;

    cropOverlay.querySelectorAll(".crop-edge-handle").forEach((handle) => {
      handle.addEventListener("mousedown", (e) => {
        e.preventDefault();
        e.stopPropagation();
        const edge = handle.getAttribute("data-edge");
        const rect = cropOverlay.getBoundingClientRect();
        const fw = (state.crop && state.crop.frame_width) || (state.recording && state.recording.width) || 1920;
        const fh = (state.crop && state.crop.frame_height) || (state.recording && state.recording.height) || 1080;
        const startCrop = Object.assign({ x: 0, y: 0, width: fw, height: fh, frame_width: fw, frame_height: fh }, state.crop || {});
        const startX = e.clientX;
        const startY = e.clientY;

        const onMove = (mv) => {
          const dxPx = ((mv.clientX - startX) / rect.width) * fw;
          const dyPx = ((mv.clientY - startY) / rect.height) * fh;
          let { x, y, width, height } = startCrop;

          if (edge === "left") {
            const nx = Math.max(0, Math.min(x + width - 64, Math.round((x + dxPx) / 2) * 2));
            width = width + (x - nx);
            x = nx;
          } else if (edge === "right") {
            width = Math.max(64, Math.min(fw - x, Math.round((width + dxPx) / 2) * 2));
          } else if (edge === "top") {
            const ny = Math.max(0, Math.min(y + height - 64, Math.round((y + dyPx) / 2) * 2));
            height = height + (y - ny);
            y = ny;
          } else if (edge === "bottom") {
            height = Math.max(64, Math.min(fh - y, Math.round((height + dyPx) / 2) * 2));
          }

          state.crop = { x, y, width, height, frame_width: fw, frame_height: fh, is_cropped: !(x === 0 && y === 0 && width >= fw && height >= fh) };
          applyLiveCropPreview();
        };

        const onUp = () => {
          window.removeEventListener("mousemove", onMove);
          window.removeEventListener("mouseup", onUp);
          if (state.cropSaveTimeout) clearTimeout(state.cropSaveTimeout);
          state.cropSaveTimeout = setTimeout(() => saveVideoCrop(state.crop), 300);
        };

        window.addEventListener("mousemove", onMove);
        window.addEventListener("mouseup", onUp);
      });
    });
  }

  window.openVideoStudio = openVideoStudio;
  window.initVideoStudio = initVideoStudio;

  document.addEventListener("DOMContentLoaded", initVideoStudio);
})();
