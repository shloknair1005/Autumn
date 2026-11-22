/**
 * Video Studio JavaScript - Interactive Timeline & Infographic Overlay Engine
 */

(function () {
  const state = {
    jobId: null,
    recording: null,
    overlays: [],
    selectedOverlayId: null,
    duration: 30.0,
    currentTime: 0.0,
    isPlaying: false,
    saveTimeout: null,
  };

  function initVideoStudio() {
    const uploadDropzone = document.getElementById("video-upload-dropzone");
    const fileInput = document.getElementById("video-file-input");
    const videoEl = document.getElementById("studio-video-element");
    const btnPlayPause = document.getElementById("btn-video-playpause");
    const btnSaveCues = document.getElementById("btn-save-video-cues");
    const timelineRuler = document.getElementById("video-timeline-ruler");

    if (uploadDropzone && fileInput) {
      uploadDropzone.addEventListener("click", () => fileInput.click());
      uploadDropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        uploadDropzone.classList.add("drag-over");
      });
      uploadDropzone.addEventListener("dragleave", () => {
        uploadDropzone.classList.remove("drag-over");
      });
      uploadDropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        uploadDropzone.classList.remove("drag-over");
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
          uploadRecording(e.dataTransfer.files[0]);
        }
      });
      fileInput.addEventListener("change", (e) => {
        if (e.target.files && e.target.files.length > 0) {
          uploadRecording(e.target.files[0]);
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
      btnPlayPause.addEventListener("click", () => {
        if (videoEl.paused) {
          videoEl.play();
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
      btnSaveCues.addEventListener("click", saveTimelineChanges);
    }

    // Attach property editor listeners
    setupPropertyEditor();
  }

  async function openVideoStudio(jobId) {
    state.jobId = jobId;
    const badge = document.getElementById("video-job-badge");
    if (badge) badge.textContent = `JOB: ${jobId.slice(0, 8)}...`;

    try {
      const res = await fetch(`/api/jobs/${jobId}/video/timeline`).then((r) => r.json());
      state.recording = res.recording || null;
      state.overlays = res.overlays || [];
      state.duration = (state.recording && state.recording.duration) || 30.0;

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
      alert("Please select or start a job first!");
      return;
    }

    const uploadStatus = document.getElementById("video-upload-status");
    if (uploadStatus) {
      uploadStatus.style.display = "block";
      uploadStatus.textContent = "Uploading screen recording (0% - may take a few moments)...";
    }

    const formData = new FormData();
    formData.append("file", file);

    try {
      if (uploadStatus) uploadStatus.textContent = "Transcribing with local Whisper & aligning infographics (Zero Tokens)...";
      const res = await fetch(`/api/jobs/${state.jobId}/video/upload-recording`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const err = await res.json();
        throw new Error(err.detail || "Upload failed");
      }

      const data = await res.json();
      state.recording = data.recording;
      state.overlays = data.overlays;
      state.duration = data.recording.duration || 30.0;

      if (uploadStatus) {
        uploadStatus.textContent = "✅ Screen recording processed successfully!";
        setTimeout(() => {
          uploadStatus.style.display = "none";
          openVideoStudio(state.jobId);
        }, 800);
      } else {
        openVideoStudio(state.jobId);
      }
    } catch (err) {
      alert(`Recording upload failed: ${err.message}`);
      if (uploadStatus) uploadStatus.style.display = "none";
    }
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
    const activeOverlay = state.overlays.find((cue) => {
      const start = cue.start_time;
      const end = start + cue.duration;
      return timeSec >= start && timeSec <= end;
    });

    const overlayLayer = document.getElementById("video-overlay-layer");
    const overlayCard = document.getElementById("video-overlay-card");
    const overlayTitle = document.getElementById("overlay-graphic-title");
    const overlayBody = document.getElementById("overlay-graphic-body");

    if (activeOverlay && overlayLayer && overlayCard) {
      const placement = activeOverlay.layout_archetype || activeOverlay.placement || "fullscreen_focus";
      overlayLayer.className = `video-overlay-layer active ${placement}`;
      if (overlayTitle) overlayTitle.textContent = activeOverlay.title || activeOverlay.custom_label || "Infographic Overlay";
      if (overlayBody) {
        const svgContent = activeOverlay.svg_code || activeOverlay.infographic_path || "";
        if (svgContent.startsWith("<svg")) {
          overlayBody.innerHTML = svgContent;
        } else if (svgContent.endsWith(".png") || svgContent.endsWith(".jpg") || svgContent.endsWith(".webp")) {
          overlayBody.innerHTML = `<img src="${svgContent}" style="max-width:100%;max-height:100%;object-fit:contain;" alt="Infographic">`;
        } else {
          overlayBody.innerHTML = `<div style="padding:20px;color:#94a3b8;font-size:0.85rem;">[${activeOverlay.title || "Infographic Preview"}]</div>`;
        }
      }
    } else if (overlayLayer) {
      overlayLayer.className = "video-overlay-layer";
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
      block.style.width = `${Math.max(2, widthRatio)}%`;
      block.title = `${cue.title || cue.custom_label} (${cue.start_time}s - ${cue.start_time + cue.duration}s)`;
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
      listContainer.innerHTML = `<div style="font-size:0.8rem;color:#64748b;padding:8px;">No timed overlays yet.</div>`;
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
      if (inpDur) cue.duration = Math.max(1, parseFloat(inpDur.value) || 5);
      if (selLayout) {
        cue.layout_archetype = selLayout.value;
        cue.placement = selLayout.value;
      }
      if (selTrans) cue.transition = selTrans.value;

      renderCueList();
      renderTimelineCues();
      checkActiveOverlays(state.currentTime);

      // Debounce auto-save
      if (state.saveTimeout) clearTimeout(state.saveTimeout);
      state.saveTimeout = setTimeout(saveTimelineChanges, 1200);
    };

    if (inpStart) inpStart.addEventListener("input", updateCurrent);
    if (inpDur) inpDur.addEventListener("input", updateCurrent);
    if (selLayout) selLayout.addEventListener("change", updateCurrent);
    if (selTrans) selTrans.addEventListener("change", updateCurrent);
  }

  async function saveTimelineChanges() {
    if (!state.jobId || state.overlays.length === 0) return;
    try {
      await fetch(`/api/jobs/${state.jobId}/video/timeline`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ overlays: state.overlays }),
      });
      console.log("Timeline changes saved to database.");
    } catch (err) {
      console.warn("Auto-save timeline error:", err);
    }
  }

  function formatTime(seconds) {
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    return `${m}:${s < 10 ? "0" : ""}${s}`;
  }

  // Export globally
  window.openVideoStudio = openVideoStudio;
  window.initVideoStudio = initVideoStudio;

  document.addEventListener("DOMContentLoaded", initVideoStudio);
})();
