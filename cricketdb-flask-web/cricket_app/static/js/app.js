/* CricketDB Interactive Client Scripts */

(function () {
  const savedTheme = localStorage.getItem("cricketdb-theme") || "dark";
  document.documentElement.setAttribute("data-theme", savedTheme);

  const themeBtn = document.getElementById("themeToggle");
  if (themeBtn) {
    const syncLabel = (t) => {
      themeBtn.textContent = t === "light" ? "Dark Mode" : "Light Mode";
    };
    syncLabel(savedTheme);
    themeBtn.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme") || "dark";
      const next = current === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      localStorage.setItem("cricketdb-theme", next);
      syncLabel(next);
    });
  }

  window.showToast = function (msg) {
    const el = document.getElementById("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    setTimeout(() => el.classList.remove("show"), 3200);
  };

  // Sync external matches button
  const syncBtn = document.getElementById("syncMatchesBtn");
  if (syncBtn) {
    syncBtn.addEventListener("click", async () => {
      syncBtn.disabled = true;
      syncBtn.textContent = "Syncing...";
      try {
        const res = await fetch("/api/matches/sync", { method: "POST" });
        const data = await res.json();
        window.showToast(`${data.status}: ${data.message || "Sync complete"}`);
        if (data.syncedCount > 0 || data.updatedCount > 0) {
          setTimeout(() => window.location.reload(), 800);
        }
      } catch (err) {
        window.showToast("Sync request failed.");
      } finally {
        syncBtn.disabled = false;
        syncBtn.textContent = "Sync Live";
      }
    });
  }

  // Match details tabs
  const tabBtns = document.querySelectorAll(".tab-btn[data-tab]");
  tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.getAttribute("data-tab");
      tabBtns.forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const panel = document.getElementById(`tab-${target}`);
      if (panel) panel.classList.add("active");
    });
  });

  // Fan Win Predictor Poll
  document.querySelectorAll(".vote-btn[data-match-id]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const matchId = btn.getAttribute("data-match-id");
      const teamSlot = Number(btn.getAttribute("data-team"));
      try {
        const res = await fetch(`/api/matches/${matchId}/vote`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ team: teamSlot }),
        });
        if (!res.ok) return;
        const data = await res.json();
        const t1Bar = document.getElementById("pollBarT1");
        const t2Bar = document.getElementById("pollBarT2");
        const t1Label = document.getElementById("pollPctT1");
        const t2Label = document.getElementById("pollPctT2");
        const totalEl = document.getElementById("pollTotalVotes");
        if (t1Bar) t1Bar.style.width = `${data.team1VotePct}%`;
        if (t2Bar) t2Bar.style.width = `${data.team2VotePct}%`;
        if (t1Label) t1Label.textContent = `${data.team1VotePct}%`;
        if (t2Label) t2Label.textContent = `${data.team2VotePct}%`;
        if (totalEl) totalEl.textContent = `${data.totalVotes} fan votes`;
        window.showToast("Vote recorded!");
      } catch (e) {
        window.showToast("Could not submit vote.");
      }
    });
  });

  // Over-by-over SVG Run Progression Chart on Match Details
  const chartContainer = document.getElementById("runWormChart");
  if (chartContainer && window.MATCH_CHART_SERIES) {
    const series = window.MATCH_CHART_SERIES;
    const s1 = series["1"] || series[1] || [];
    const s2 = series["2"] || series[2] || [];
    const allPts = [...s1, ...s2];
    if (allPts.length > 0) {
      const maxOver = Math.max(...allPts.map((p) => p.over), 20);
      const maxRuns = Math.max(...allPts.map((p) => p.cumulative), 50);
      const w = 640;
      const h = 220;
      const pad = 32;
      const toX = (ov) => pad + (ov / maxOver) * (w - pad * 2);
      const toY = (runs) => h - pad - (runs / maxRuns) * (h - pad * 2);

      const buildPath = (pts) =>
        pts.length === 0
          ? ""
          : pts.map((p, idx) => `${idx === 0 ? "M" : "L"}${toX(p.over).toFixed(1)},${toY(p.cumulative).toFixed(1)}`).join(" ");

      const dots = (pts, color) =>
        pts
          .map(
            (p) =>
              `<circle cx="${toX(p.over).toFixed(1)}" cy="${toY(p.cumulative).toFixed(1)}" r="${p.wickets > 0 ? 5 : 3.5}" fill="${p.wickets > 0 ? "#ef4444" : color}"><title>Over ${p.over}: ${p.cumulative} runs</title></circle>`
          )
          .join("");

      chartContainer.innerHTML = `
        <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;display:block;">
          <line x1="${pad}" y1="${h - pad}" x2="${w - pad}" y2="${h - pad}" stroke="rgba(148,163,184,0.3)" />
          <line x1="${pad}" y1="${pad}" x2="${pad}" y2="${h - pad}" stroke="rgba(148,163,184,0.3)" />
          <path d="${buildPath(s1)}" fill="none" stroke="#eab308" stroke-width="3" />
          <path d="${buildPath(s2)}" fill="none" stroke="#3b82f6" stroke-width="3" />
          ${dots(s1, "#eab308")}
          ${dots(s2, "#3b82f6")}
          <text x="${pad}" y="18" fill="#94a3b8" font-size="11">Cumulative Runs (Red dot = Wicket)</text>
        </svg>
      `;
    } else {
      chartContainer.innerHTML = `<p style="color:var(--text-muted);font-size:0.9rem;">Ball-by-ball progression chart will appear once deliveries are recorded.</p>`;
    }
  }

  // Fantasy XI Builder interactive state
  const fantasyRoot = document.getElementById("fantasyBuilder");
  if (fantasyRoot) {
    const selected = new Set();
    const updateFantasySummary = async () => {
      const countEl = document.getElementById("fxCount");
      const creditsEl = document.getElementById("fxCredits");
      const statusEl = document.getElementById("fxStatus");
      const listEl = document.getElementById("fxSelectedList");

      const res = await fetch("/api/fantasy/validate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ playerIds: Array.from(selected) }),
      });
      const data = await res.json();
      if (countEl) countEl.textContent = `${data.count} / 11`;
      if (creditsEl) creditsEl.textContent = `${data.remainingCredits} cr left`;
      if (listEl) {
        listEl.innerHTML = data.players
          .map(
            (p) =>
              `<div style="display:flex;justify-content:space-between;padding:0.35rem 0;border-bottom:1px solid var(--border);font-size:0.85rem;">
                <span><strong>${p.name}</strong> (${p.teamCode} • ${p.role})</span>
                <span>${p.credits} cr</span>
              </div>`
          )
          .join("");
      }
      if (statusEl) {
        if (data.valid) {
          statusEl.innerHTML = `<span class="badge badge-completed">Valid XI Ready!</span>`;
        } else {
          statusEl.innerHTML = data.errors
            .map((e) => `<div style="color:#f87171;font-size:0.82rem;">• ${e}</div>`)
            .join("");
        }
      }
    };

    document.querySelectorAll(".fx-toggle[data-player-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const pid = Number(btn.getAttribute("data-player-id"));
        if (selected.has(pid)) {
          selected.delete(pid);
          btn.textContent = "+ Add";
          btn.classList.remove("btn-primary");
        } else {
          if (selected.size >= 11) {
            window.showToast("Maximum 11 players already selected.");
            return;
          }
          selected.add(pid);
          btn.textContent = "Picked";
          btn.classList.add("btn-primary");
        }
        updateFantasySummary();
      });
    });
    updateFantasySummary();
  }
})();
