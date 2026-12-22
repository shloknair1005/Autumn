/**
 * Obsidian-Style Interactive Force-Directed Knowledge Graph & Note Reader
 */

(function () {
  const TYPE_COLORS = {
    job: "#38bdf8",
    concept: "#a855f7",
    transcript: "#94a3b8",
    blog: "#10b981",
    carousel: "#f59e0b",
    video: "#ec4899",
    note: "#64748b",
  };

  const state = {
    nodes: [],
    edges: [],
    selectedId: null,
    hoverId: null,
    dragNode: null,
    filterText: "",
    rafId: null,
    initialized: false,
  };

  function initKnowledgeBase() {
    if (state.initialized) return;
    state.initialized = true;

    const canvas = document.getElementById("kb-graph-canvas");
    const searchInp = document.getElementById("kb-graph-search");
    const btnRefresh = document.getElementById("btn-refresh-kb-graph");
    const btnRetry = document.getElementById("btn-retry-kb-syncs");

    if (searchInp) {
      searchInp.addEventListener("input", () => {
        state.filterText = searchInp.value.trim().toLowerCase();
      });
    }
    if (btnRefresh) {
      btnRefresh.addEventListener("click", () => openKnowledgeBase());
    }
    if (btnRetry) {
      btnRetry.addEventListener("click", async () => {
        btnRetry.disabled = true;
        btnRetry.textContent = "⏳ Retrying...";
        try {
          const r = await fetch("/api/kb/retry-pending", { method: "POST" }).then((x) => x.json());
          btnRetry.textContent = `✓ Retried ${r.succeeded}/${r.retried}`;
          await openKnowledgeBase();
        } catch (e) {
          btnRetry.textContent = "⚠️ Retry Failed";
        } finally {
          setTimeout(() => {
            btnRetry.disabled = false;
            btnRetry.textContent = "⚠️ Retry Failed Syncs";
          }, 2500);
        }
      });
    }

    if (canvas) {
      const getPos = (evt) => {
        const rect = canvas.getBoundingClientRect();
        return {
          x: ((evt.clientX - rect.left) / rect.width) * canvas.width,
          y: ((evt.clientY - rect.top) / rect.height) * canvas.height,
        };
      };

      const findNode = (px, py) => {
        for (let i = state.nodes.length - 1; i >= 0; i--) {
          const n = state.nodes[i];
          const r = n.type === "job" || n.type === "concept" ? 11 : 8;
          if (Math.hypot(n.x - px, n.y - py) <= r + 5) return n;
        }
        return null;
      };

      canvas.addEventListener("mousedown", (e) => {
        const p = getPos(e);
        const hit = findNode(p.x, p.y);
        if (hit) {
          state.dragNode = hit;
          state.selectedId = hit.id;
          loadNote(hit.path, hit.label);
        }
      });

      canvas.addEventListener("mousemove", (e) => {
        const p = getPos(e);
        if (state.dragNode) {
          state.dragNode.x = p.x;
          state.dragNode.y = p.y;
          state.dragNode.vx = 0;
          state.dragNode.vy = 0;
        } else {
          const hit = findNode(p.x, p.y);
          state.hoverId = hit ? hit.id : null;
          canvas.style.cursor = hit ? "pointer" : "grab";
        }
      });

      window.addEventListener("mouseup", () => {
        state.dragNode = null;
      });
    }
  }

  async function loadNote(relPath, title) {
    const header = document.getElementById("kb-reader-header");
    const reader = document.getElementById("kb-note-reader");
    if (!reader) return;
    if (header) header.textContent = title || relPath;
    reader.textContent = "Loading note...";

    try {
      const resp = await fetch(`/api/kb/note?path=${encodeURIComponent(relPath)}`);
      if (!resp.ok) throw new Error("Note not found");
      const data = await resp.json();
      const escaped = (data.content || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
      const withLinks = escaped.replace(
        /\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g,
        (_, target, label) =>
          `<span class="kb-wikilink" data-target="${target}">${label || target}</span>`
      );
      reader.innerHTML = withLinks;
      reader.querySelectorAll(".kb-wikilink").forEach((el) => {
        el.addEventListener("click", () => {
          const tgt = el.getAttribute("data-target");
          if (tgt) {
            const path = tgt.endsWith(".md") ? tgt : `${tgt}.md`;
            loadNote(path, tgt);
          }
        });
      });
    } catch (err) {
      reader.textContent = `Could not load note '${relPath}': ${err.message}`;
    }
  }

  function startSimulation() {
    if (state.rafId) cancelAnimationFrame(state.rafId);
    const canvas = document.getElementById("kb-graph-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    const tick = () => {
      const w = canvas.width;
      const h = canvas.height;
      const nodes = state.nodes;
      const nodeMap = new Map(nodes.map((n) => [n.id, n]));

      // Repulsion + Center gravity
      for (let i = 0; i < nodes.length; i++) {
        const a = nodes[i];
        if (a === state.dragNode) continue;
        a.vx += (w / 2 - a.x) * 0.0025;
        a.vy += (h / 2 - a.y) * 0.0025;
        for (let j = i + 1; j < nodes.length; j++) {
          const b = nodes[j];
          const dx = a.x - b.x || 0.1;
          const dy = a.y - b.y || 0.1;
          const dist2 = Math.max(120, dx * dx + dy * dy);
          const force = 650 / dist2;
          const fx = (dx / Math.sqrt(dist2)) * force;
          const fy = (dy / Math.sqrt(dist2)) * force;
          a.vx += fx;
          a.vy += fy;
          if (b !== state.dragNode) {
            b.vx -= fx;
            b.vy -= fy;
          }
        }
      }

      // Spring attraction on edges
      for (const e of state.edges) {
        const s = nodeMap.get(e.source);
        const t = nodeMap.get(e.target);
        if (!s || !t) continue;
        const dx = t.x - s.x;
        const dy = t.y - s.y;
        const dist = Math.hypot(dx, dy) || 1;
        const delta = (dist - 95) * 0.015;
        const fx = (dx / dist) * delta;
        const fy = (dy / dist) * delta;
        if (s !== state.dragNode) { s.vx += fx; s.vy += fy; }
        if (t !== state.dragNode) { t.vx -= fx; t.vy -= fy; }
      }

      for (const n of nodes) {
        if (n === state.dragNode) continue;
        n.vx *= 0.85;
        n.vy *= 0.85;
        n.x = Math.max(24, Math.min(w - 24, n.x + n.vx));
        n.y = Math.max(24, Math.min(h - 24, n.y + n.vy));
      }

      // Render
      ctx.clearRect(0, 0, w, h);
      const activeId = state.hoverId || state.selectedId;

      for (const e of state.edges) {
        const s = nodeMap.get(e.source);
        const t = nodeMap.get(e.target);
        if (!s || !t) continue;
        const isHi = activeId && (s.id === activeId || t.id === activeId);
        ctx.strokeStyle = isHi ? "rgba(56, 189, 248, 0.85)" : "rgba(148, 163, 184, 0.22)";
        ctx.lineWidth = isHi ? 1.8 : 1;
        ctx.beginPath();
        ctx.moveTo(s.x, s.y);
        ctx.lineTo(t.x, t.y);
        ctx.stroke();
      }

      for (const n of nodes) {
        const match = !state.filterText || n.label.toLowerCase().includes(state.filterText) || n.type.includes(state.filterText);
        const r = n.type === "job" || n.type === "concept" ? 9 : 6;
        ctx.globalAlpha = match ? 1.0 : 0.2;
        ctx.fillStyle = TYPE_COLORS[n.type] || "#94a3b8";
        ctx.beginPath();
        ctx.arc(n.x, n.y, r, 0, Math.PI * 2);
        ctx.fill();
        if (n.id === state.selectedId || n.id === state.hoverId) {
          ctx.strokeStyle = "#ffffff";
          ctx.lineWidth = 2;
          ctx.stroke();
        }
        ctx.fillStyle = "#e2e8f0";
        ctx.font = "11px Inter, system-ui, sans-serif";
        ctx.fillText(n.label.slice(0, 26), n.x + r + 5, n.y + 4);
      }
      ctx.globalAlpha = 1.0;
      state.rafId = requestAnimationFrame(tick);
    };
    state.rafId = requestAnimationFrame(tick);
  }

  async function openKnowledgeBase() {
    initKnowledgeBase();
    const label = document.getElementById("kb-active-backend-label");
    try {
      const data = await fetch("/api/kb/graph").then((r) => r.json());
      if (label) label.textContent = (data.backend || "local").toUpperCase();
      const canvas = document.getElementById("kb-graph-canvas");
      const w = canvas ? canvas.width : 760;
      const h = canvas ? canvas.height : 540;
      state.nodes = (data.nodes || []).map((n, i) => ({
        ...n,
        x: w / 2 + Math.cos(i * 1.1) * (80 + (i % 4) * 35),
        y: h / 2 + Math.sin(i * 1.1) * (80 + (i % 4) * 35),
        vx: 0,
        vy: 0,
      }));
      state.edges = data.edges || [];
      startSimulation();
    } catch (err) {
      console.warn("Failed to load Knowledge Graph:", err);
    }
  }

  window.openKnowledgeBase = openKnowledgeBase;
})();
