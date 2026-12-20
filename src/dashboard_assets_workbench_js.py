#!/usr/bin/env python3
"""
dashboard_assets_workbench_js — DOM event bindings, shortcuts, and live project switcher JS.

Zero external dependencies; embedded inline by `dashboard_assets.DASHBOARD_JS`.
"""
from __future__ import annotations

DASHBOARD_JS_WORKBENCH = r"""
  /* Event Bindings */
  initTheme();
  document.querySelectorAll("button[data-filter-severity]").forEach(function (btn) {
    btn.addEventListener("click", function () { state.severity = dataOf(btn, "filter-severity") || "all"; applyFilters(); });
  });
  document.querySelectorAll("button[data-filter-category]").forEach(function (btn) {
    btn.addEventListener("click", function () { state.category = dataOf(btn, "filter-category") || "all"; applyFilters(); });
  });
  var searchEl = byId("finding-search"), groupBtn = byId("group-toggle"), downloadBtn = byId("download-json");
  if (searchEl) { searchEl.addEventListener("input", function () { state.query = searchEl.value || ""; applyFilters(); }); }
  if (fileChipEl) { fileChipEl.addEventListener("click", function () { state.file = ""; applyFilters(); announce("Cleared file filter."); }); }
  var resetBtn = byId("reset-filters");
  if (resetBtn) { resetBtn.addEventListener("click", function () { state.severity = "all"; state.category = "all"; state.file = ""; state.query = ""; applyFilters(); announce("Filters reset."); }); }
  var remToggle = byId("toggle-remediation");
  if (remToggle) {
    remToggle.addEventListener("click", function () {
      state.expandRem = !state.expandRem;
      remToggle.setAttribute("aria-pressed", state.expandRem ? "true" : "false");
      document.querySelectorAll("details.rem-box").forEach(function (d) { d.open = state.expandRem; });
    });
  }
  document.querySelectorAll("a.loc-link").forEach(function (link) {
    link.addEventListener("click", function (ev) {
      ev.preventDefault();
      var f = dataOf(link, "file");
      state.file = state.file === f ? "" : f;
      applyFilters();
      announce(state.file ? "Filtered to file: " + state.file : "Cleared file filter.");
    });
  });
  document.querySelectorAll("button.copy-btn[data-copy-location]").forEach(function (btn) {
    btn.addEventListener("click", function () { copyText(dataOf(btn, "copy-location"), btn, "Copied location: " + dataOf(btn, "copy-location")); });
  });
  document.querySelectorAll("button.ai-fix-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var prompt = buildAiPrompt(dataOf(btn, "loc"), dataOf(btn, "sev"), dataOf(btn, "cat"), dataOf(btn, "cwe"), dataOf(btn, "msg"), dataOf(btn, "rem"));
      copyText(prompt, btn, "Copied AI fix prompt.");
    });
  });
  document.querySelectorAll("button.sort-btn").forEach(function (btn) {
    btn.addEventListener("click", function () { sortByColumn(dataOf(btn, "sort-col")); });
  });
  if (groupBtn) {
    groupBtn.addEventListener("click", function () {
      state.grouped = !state.grouped;
      groupBtn.setAttribute("aria-pressed", state.grouped ? "true" : "false");
      if (tableWrapEl) { tableWrapEl.classList.toggle("hidden", state.grouped); }
      if (groupedEl) { groupedEl.classList.toggle("hidden", !state.grouped); }
      renderGroupedView();
      announce(state.grouped ? "Grouped findings by file." : "Showing flat findings table.");
    });
  }
  if (downloadBtn) { downloadBtn.addEventListener("click", function () { downloadJson(false); }); }
  var dlFiltered = byId("download-filtered-json"), dlCsv = byId("download-csv");
  if (dlFiltered) { dlFiltered.addEventListener("click", function () { downloadJson(true); }); }
  if (dlCsv) { dlCsv.addEventListener("click", downloadCsv); }
  document.querySelectorAll("button[data-download-sbom]").forEach(function (btn) {
    btn.addEventListener("click", function () { downloadSbom(dataOf(btn, "download-sbom")); });
  });
  document.querySelectorAll("button[data-copy-ai-plan]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var rank = { high: 4, medium: 3, low: 2, info: 1 };
      var items = rows.map(function (r) {
        return {
          severity: dataOf(r, "severity"), category: dataOf(r, "category"),
          file: dataOf(r, "file"), line: Number(dataOf(r, "line") || 0),
          cwe: dataOf(r, "cwe"), owasp: dataOf(r, "owasp"),
          message: dataOf(r, "message"), remediation: dataOf(r, "remediation")
        };
      }).sort(function (a, b) {
        var sd = (rank[b.severity] || 0) - (rank[a.severity] || 0);
        if (sd !== 0) { return sd; }
        var fd = (a.file || "").localeCompare(b.file || "");
        return fd !== 0 ? fd : (a.line || 0) - (b.line || 0);
      });
      var plan = "# repo-guard Complete Fix Plan (" + items.length + " issues)\n\n" + items.map(function (f, i) {
        return (i + 1) + ". [" + f.severity.toUpperCase() + "] `" + f.file + (f.line ? ":" + f.line : "") + "` (" + f.category + (f.cwe ? " / " + f.cwe : "") + ") — " + f.message + (f.remediation ? "\n   Fix: " + f.remediation : "");
      }).join("\n");
      copyText(plan, btn, "Copied AI fix plan (" + items.length + " issues).");
    });
  });
  document.querySelectorAll("[data-jump-severity]").forEach(function (elBtn) {
    elBtn.addEventListener("click", function () { jumpToFindings({ severity: dataOf(elBtn, "jump-severity") }); });
  });
  document.querySelectorAll("[data-jump-category]").forEach(function (elBtn) {
    elBtn.addEventListener("click", function () { jumpToFindings({ category: dataOf(elBtn, "jump-category") }); });
  });
  document.querySelectorAll("[data-jump-file]").forEach(function (elBtn) {
    elBtn.addEventListener("click", function () { jumpToFindings({ file: dataOf(elBtn, "jump-file") }); });
  });
  document.querySelectorAll("[data-jump-query]").forEach(function (elBtn) {
    elBtn.addEventListener("click", function () { jumpToFindings({ query: dataOf(elBtn, "jump-query") }); });
  });
  document.querySelectorAll("[data-jump-tab]").forEach(function (elBtn) {
    elBtn.addEventListener("click", function () { activateTab(dataOf(elBtn, "jump-tab")); });
  });
  var sbomSearch = byId("sbom-search"), sbomEcoSel = byId("sbom-eco-select"), sbomDirectBtn = byId("sbom-direct-toggle");
  if (sbomSearch) { sbomSearch.addEventListener("input", function () { state.sbomQuery = sbomSearch.value || ""; applySbomFilters(); }); }
  if (sbomEcoSel) { sbomEcoSel.addEventListener("change", function () { state.sbomEco = sbomEcoSel.value || "all"; applySbomFilters(); }); }
  if (sbomDirectBtn) {
    sbomDirectBtn.addEventListener("click", function () {
      state.sbomDirectOnly = !state.sbomDirectOnly;
      sbomDirectBtn.setAttribute("aria-pressed", state.sbomDirectOnly ? "true" : "false");
      applySbomFilters();
    });
  }
  document.addEventListener("keydown", function (ev) {
    var tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toLowerCase() : "";
    if (tag === "input" || tag === "textarea" || tag === "select") {
      if (ev.key === "Escape") { ev.target.blur(); }
      return;
    }
    if (ev.key === "Escape") { closeExportMenu(); closeProjectModal(); }
    if (ev.key === "p" && byId("project-switcher-btn")) { ev.preventDefault(); openProjectModal(); }
    if (ev.key === "/") { ev.preventDefault(); activateTab("findings"); if (searchEl) { searchEl.focus(); } }
    else if (ev.key === "g" && state.tab === "findings" && groupBtn) { groupBtn.click(); }
    else if (ev.key >= "1" && ev.key <= "5") {
      var targetBtn = tabBtns[Number(ev.key) - 1];
      if (targetBtn) { activateTab(dataOf(targetBtn, "tab")); }
    }
  });
  /* Live Workbench Project Switcher & Analyzer */
  var projBtn = byId("project-switcher-btn"), projModal = byId("project-modal");
  var projClose = byId("proj-modal-close"), projInput = byId("proj-path-input");
  var projAnalyzeBtn = byId("proj-analyze-btn"), projListEl = byId("proj-list");
  var projStatusEl = byId("proj-status-bar"), rescanBtn = byId("rescan-btn");
  var copyMcpBtn = byId("copy-mcp-cfg");
  var wbProjects = [];

  function setProjStatus(msg, isErr, busy) {
    if (!projStatusEl) { return; }
    projStatusEl.textContent = "";
    projStatusEl.classList.remove("hidden", "is-err");
    if (isErr) { projStatusEl.classList.add("is-err"); }
    if (busy) { projStatusEl.appendChild(el("span", "spinner")); }
    projStatusEl.appendChild(el("span", "", msg));
  }
  function clearProjStatus() { if (projStatusEl) { projStatusEl.classList.add("hidden"); } }
  function closeProjectModal() {
    if (projModal) { projModal.classList.add("hidden"); }
    if (projBtn) { projBtn.setAttribute("aria-expanded", "false"); }
  }
  function renderProjectList(filterText) {
    if (!projListEl) { return; }
    projListEl.textContent = "";
    var q = String(filterText || "").trim().toLowerCase();
    var looksLikePath = q.indexOf("/") !== -1 || q.indexOf("~") === 0 || q.indexOf(".") === 0;
    var items = wbProjects.filter(function (p) {
      if (!q || looksLikePath) { return true; }
      return (p.name + " " + (p.tags || []).join(" ") + " " + p.path).toLowerCase().indexOf(q) !== -1;
    });
    if (!items.length) {
      projListEl.appendChild(el("div", "meta", "No matching workspace projects — paste any local folder path above and click Analyze."));
      projListEl.lastChild.style.padding = "1rem";
      return;
    }
    items.forEach(function (p) {
      var btn = el("button", "proj-item" + (p.active ? " is-active" : ""));
      btn.type = "button";
      btn.title = p.path;
      var main = el("div", "proj-item-main");
      var title = el("div", "proj-item-name", p.name);
      if (p.active) { title.appendChild(el("span", "cat-tag", "Current")); }
      main.appendChild(title);
      if (p.tags && p.tags.length) {
        var tags = el("div", "proj-tags");
        p.tags.forEach(function (t) { tags.appendChild(el("span", "proj-tag", t)); });
        main.appendChild(tags);
      }
      var stat = el("div", "proj-item-stat tnum");
      if (p.scanned) {
        stat.appendChild(el("span", "status-dot " + (p.passed ? "dot-pass" : "dot-fail")));
        var qVal = p.quality_display != null ? p.quality_display : ((p.scores && p.scores.quality != null) ? Math.round(p.scores.quality) : "–");
        stat.appendChild(el("span", "", "Q " + qVal + " · " + p.total_findings + " issues"));
      } else {
        stat.appendChild(el("span", "", "Analyze \u2192"));
      }
      btn.appendChild(main); btn.appendChild(stat);
      btn.addEventListener("click", function () { triggerProjectAnalysis(p.path, p.name); });
      projListEl.appendChild(btn);
    });
  }
  function refreshProjects() {
    fetch("/api/projects", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        wbProjects = (data && data.projects) || [];
        renderProjectList(projInput ? projInput.value : "");
      })
      .catch(function () {});
  }
  function openProjectModal() {
    if (!projModal) { return; }
    clearProjStatus();
    projModal.classList.remove("hidden");
    if (projBtn) { projBtn.setAttribute("aria-expanded", "true"); }
    refreshProjects();
    if (projInput) { projInput.value = ""; projInput.focus(); }
  }
  function triggerProjectAnalysis(targetPath, label) {
    var clean = String(targetPath || "").trim();
    if (!clean) { setProjStatus("Enter a local project folder path or pick a project below.", true, false); return; }
    var optSca = byId("opt-sca"), optAi = byId("opt-aiguard"), optHist = byId("opt-history");
    var payload = {
      path: clean,
      include_sca: optSca ? optSca.checked : true,
      include_ai_guard: optAi ? optAi.checked : true,
      scan_history: optHist ? optHist.checked : false
    };
    setProjStatus("Analyzing " + (label || clean) + "… running quality, security, AI guard, git forensics & SBOM", false, true);
    if (projAnalyzeBtn) { projAnalyzeBtn.disabled = true; }
    if (rescanBtn) { rescanBtn.disabled = true; }
    var rgTokEl = document.querySelector('meta[name="rg-auth-token"]');
    var rgHeaders = { "Content-Type": "application/json" };
    if (rgTokEl && rgTokEl.content) { rgHeaders["X-RG-Token"] = rgTokEl.content; }
    fetch("/api/analyze", {
      method: "POST",
      headers: rgHeaders,
      body: JSON.stringify(payload)
    })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, data: d }; }); })
      .then(function (res) {
        if (!res.ok || !res.data || !res.data.ok) {
          setProjStatus((res.data && res.data.error) || "Analysis failed.", true, false);
          if (projAnalyzeBtn) { projAnalyzeBtn.disabled = false; }
          if (rescanBtn) { rescanBtn.disabled = false; }
          return;
        }
        window.location.href = res.data.url || ("/?project=" + encodeURIComponent(clean));
      })
      .catch(function (err) {
        setProjStatus("Could not reach local workbench server: " + err, true, false);
        if (projAnalyzeBtn) { projAnalyzeBtn.disabled = false; }
        if (rescanBtn) { rescanBtn.disabled = false; }
      });
  }
  if (projBtn && projModal) {
    var initPayload = getPayload();
    if (initPayload && initPayload.workbench && initPayload.workbench.projects) {
      wbProjects = initPayload.workbench.projects;
    }
    projBtn.addEventListener("click", openProjectModal);
    if (projClose) { projClose.addEventListener("click", closeProjectModal); }
    projModal.addEventListener("click", function (ev) { if (ev.target === projModal) { closeProjectModal(); } });
    if (projInput) {
      projInput.addEventListener("input", function () { renderProjectList(projInput.value); });
      projInput.addEventListener("keydown", function (ev) {
        if (ev.key === "Enter") { ev.preventDefault(); triggerProjectAnalysis(projInput.value); }
        if (ev.key === "Escape") { closeProjectModal(); }
      });
    }
    if (projAnalyzeBtn) { projAnalyzeBtn.addEventListener("click", function () { triggerProjectAnalysis(projInput ? projInput.value : ""); }); }
    if (rescanBtn) {
      rescanBtn.addEventListener("click", function () {
        var cur = dataOf(rescanBtn, "project-path");
        openProjectModal();
        triggerProjectAnalysis(cur, dataOf(rescanBtn, "project-name"));
      });
    }
    if (copyMcpBtn) {
      copyMcpBtn.addEventListener("click", function () {
        var cfg = JSON.stringify({ mcpServers: { "repo-guard": { command: "repo-guard", args: ["mcp-serve"] } } }, null, 2);
        copyText(cfg, copyMcpBtn, "Copied MCP server JSON config.");
      });
    }
  }
""".strip("\n")
