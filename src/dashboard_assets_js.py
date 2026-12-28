#!/usr/bin/env python3
"""
dashboard_assets_js — Core client-side JS helpers, filtering, sorting, and exports.

Zero external dependencies; embedded inline by `dashboard_assets.DASHBOARD_JS`.
"""
from __future__ import annotations

DASHBOARD_JS_CORE = r"""
  var MODES = ["auto", "dark", "light"], LABELS = { auto: "Auto", dark: "Dark", light: "Light" };
  var state = {
    tab: "overview", severity: "all", category: "all", file: "", query: "",
    sortCol: "", sortDir: "none", grouped: false, expandRem: false,
    sbomQuery: "", sbomEco: "all", sbomDirectOnly: false
  };
  var byId = function (id) { return document.getElementById(id); };
  var dataOf = function (node, name) { return node.getAttribute("data-" + name) || ""; };
  var tbody = document.querySelector("#findings-table-wrap tbody");
  var rows = Array.prototype.slice.call(document.querySelectorAll("tbody tr[data-severity]"));
  var statusEl = byId("filter-status"), copyEl = byId("copy-status"), fileChipEl = byId("file-filter-chip");
  var tableWrapEl = byId("findings-table-wrap"), groupedEl = byId("grouped-findings");

  function announce(msg) { if (copyEl) { copyEl.textContent = msg; } }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }
  function getPayload() {
    var dataEl = byId("report-data");
    if (!dataEl) { return {}; }
    try { return JSON.parse(dataEl.textContent || "{}"); } catch (e) { return {}; }
  }
  function downloadBlob(text, filename, mime) {
    var url = URL.createObjectURL(new Blob([text], { type: mime })), a = el("a");
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }
  function slugName(payload) {
    return String((payload && payload.project_name) || "repo-guard").replace(/[^a-z0-9_-]+/gi, "-");
  }

  /* Export dropdown menu */
  var exportBtn = byId("export-menu-btn"), exportMenu = byId("export-menu-panel");
  function closeExportMenu() {
    if (exportMenu) { exportMenu.classList.add("hidden"); }
    if (exportBtn) { exportBtn.setAttribute("aria-expanded", "false"); }
  }
  if (exportBtn && exportMenu) {
    exportBtn.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var open = exportMenu.classList.contains("hidden");
      exportMenu.classList.toggle("hidden", !open);
      exportBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", closeExportMenu);
    exportMenu.addEventListener("click", function () { closeExportMenu(); });
  }

  /* Theme */
  function applyTheme(mode, persist) {
    var safe = LABELS[mode] ? mode : "auto", btn = byId("theme-toggle");
    document.documentElement.setAttribute("data-theme", safe);
    if (btn) {
      var lbl = btn.querySelector(".theme-label");
      if (lbl) { lbl.textContent = "Theme: " + LABELS[safe]; } else { btn.textContent = "Theme: " + LABELS[safe]; }
      btn.setAttribute("data-theme-mode", safe);
      btn.setAttribute("aria-label", "Color theme: " + LABELS[safe] + ". Click to cycle Auto, Dark, Light.");
    }
    if (persist) { try { window.localStorage.setItem("repo-guard-theme", safe); } catch (e) {} }
  }
  function initTheme() {
    var saved = "auto", btn = byId("theme-toggle");
    try { saved = window.localStorage.getItem("repo-guard-theme") || "auto"; } catch (e) {}
    applyTheme(saved, false);
    if (!btn) { return; }
    btn.addEventListener("click", function () {
      var next = MODES[(MODES.indexOf(dataOf(btn, "theme-mode") || "auto") + 1) % MODES.length];
      applyTheme(next, true);
      announce("Theme set to " + LABELS[next] + ".");
    });
  }

  /* Tabs */
  var tabBtns = Array.prototype.slice.call(document.querySelectorAll("button.tab-btn[data-tab]"));
  var tabPanels = Array.prototype.slice.call(document.querySelectorAll(".tab-panel[data-panel]"));
  function activateTab(name) {
    state.tab = name;
    tabBtns.forEach(function (b) {
      var active = dataOf(b, "tab") === name;
      b.setAttribute("aria-selected", active ? "true" : "false");
      b.tabIndex = active ? 0 : -1;
    });
    tabPanels.forEach(function (p) { p.classList.toggle("hidden", dataOf(p, "panel") !== name); });
    window.scrollTo(0, 0);
  }
  tabBtns.forEach(function (btn) {
    btn.addEventListener("click", function () { activateTab(dataOf(btn, "tab")); });
  });

  /* Clipboard */
  function markCopied(btn, label) {
    announce(label);
    if (!btn) { return; }
    var orig = btn.getAttribute("data-orig-label") || btn.textContent;
    if (!btn.getAttribute("data-orig-label")) { btn.setAttribute("data-orig-label", orig); }
    btn.textContent = "Copied";
    btn.classList.add("copied");
    clearTimeout(btn._copyTimer);
    btn._copyTimer = setTimeout(function () { btn.textContent = orig; btn.classList.remove("copied"); }, 1500);
  }
  function copyText(text, btn, announceMsg) {
    if (!text) { return; }
    var fallback = function () {
      var area = el("textarea");
      area.value = text; area.setAttribute("readonly", ""); area.style.cssText = "position:fixed;opacity:0";
      document.body.appendChild(area); area.select();
      try { document.execCommand("copy"); } catch (e) {}
      document.body.removeChild(area);
      markCopied(btn, announceMsg || ("Copied: " + text));
    };
    if (window.isSecureContext && navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { markCopied(btn, announceMsg || ("Copied: " + text)); }, fallback);
    } else { fallback(); }
  }
  function buildAiPrompt(loc, sev, cat, cwe, msg, rem) {
    return [
      "Fix this repo-guard finding safely without introducing regressions:",
      "- Location: " + loc,
      "- Severity: " + sev.toUpperCase() + " | Category: " + cat + (cwe ? " | " + cwe : ""),
      "- Issue: " + msg,
      rem ? "- Guidance: " + rem : "",
      "Keep existing tests passing and add a regression test."
    ].filter(Boolean).join("\n");
  }

  /* Grouped View */
  function buildGroupItem(row) {
    var sev = dataOf(row, "severity") || "low", loc = dataOf(row, "location") || ".", line = dataOf(row, "line");
    var cwe = dataOf(row, "cwe"), rem = dataOf(row, "remediation");
    var item = el("div", "group-item"), meta = el("div", "group-loc"), body = el("div");
    item.appendChild(el("span", "badge sev-" + sev, sev));
    meta.appendChild(el("span", "", (dataOf(row, "category") || "general") + (line && line !== "0" ? " :L" + line : "")));
    if (cwe) { meta.appendChild(el("span", "cwe-pill", cwe)); }
    var copyBtn = el("button", "copy-btn", "Copy");
    copyBtn.type = "button";
    copyBtn.setAttribute("aria-label", "Copy location " + loc);
    copyBtn.addEventListener("click", function () { copyText(loc, copyBtn, "Copied location: " + loc); });
    meta.appendChild(copyBtn);
    body.appendChild(el("div", "msg-main", dataOf(row, "message")));
    if (dataOf(row, "related")) { body.appendChild(el("div", "related-note", "Related: " + dataOf(row, "related"))); }
    if (rem) { body.appendChild(el("div", "meta", "Fix: " + rem)); }
    item.appendChild(meta); item.appendChild(body);
    return item;
  }
  function renderGroupedView() {
    if (!groupedEl || !state.grouped) { return; }
    groupedEl.textContent = "";
    var visible = rows.filter(function (row) { return !row.classList.contains("hidden"); });
    if (!visible.length) {
      groupedEl.appendChild(el("div", "empty-group", rows.length ? "No issues match your current filters." : "No issues found. Repository passed all active checks."));
      return;
    }
    var groups = {}, order = [];
    visible.forEach(function (row) {
      var file = dataOf(row, "file") || ".";
      if (!groups[file]) { groups[file] = []; order.push(file); }
      groups[file].push(row);
    });
    order.forEach(function (file) {
      var fileRows = groups[file], details = el("details", "file-group"), summary = el("summary", "file-group-summary"), badges = el("span", "group-badges");
      details.open = true;
      summary.appendChild(el("span", "file-group-title", file));
      ["high", "medium", "low", "info"].forEach(function (sev) {
        var count = fileRows.filter(function (r) { return dataOf(r, "severity") === sev; }).length;
        if (count) { badges.appendChild(el("span", "badge sev-" + sev, count + " " + sev)); }
      });
      badges.appendChild(el("span", "meta tnum", fileRows.length + " total"));
      summary.appendChild(badges); details.appendChild(summary);
      fileRows.forEach(function (row) { details.appendChild(buildGroupItem(row)); });
      groupedEl.appendChild(details);
    });
  }

  /* Filter & Sort */
  function syncFilterButtons() {
    document.querySelectorAll("button[data-filter-severity]").forEach(function (b) {
      b.setAttribute("aria-pressed", dataOf(b, "filter-severity") === state.severity ? "true" : "false");
    });
    document.querySelectorAll("button[data-filter-category]").forEach(function (b) {
      b.setAttribute("aria-pressed", dataOf(b, "filter-category") === state.category ? "true" : "false");
    });
    var searchEl = byId("finding-search");
    if (searchEl && searchEl.value !== state.query) { searchEl.value = state.query; }
  }
  function applyFilters() {
    var shown = 0, q = state.query.trim().toLowerCase();
    rows.forEach(function (row) {
      var visible = (state.severity === "all" || dataOf(row, "severity") === state.severity)
        && (state.category === "all" || dataOf(row, "category") === state.category)
        && (!state.file || dataOf(row, "file") === state.file)
        && (!q || dataOf(row, "search").indexOf(q) !== -1);
      row.classList.toggle("hidden", !visible);
      if (visible) { shown += 1; }
    });
    if (fileChipEl) {
      fileChipEl.classList.toggle("hidden", !state.file);
      fileChipEl.textContent = state.file ? "File: " + state.file + " \u00d7" : "";
      fileChipEl.setAttribute("aria-label", state.file ? "Clear file filter for " + state.file : "Clear file filter");
    }
    if (statusEl) {
      statusEl.textContent = "Showing " + shown + " of " + rows.length + " finding(s)." + (state.file ? " (file: " + state.file + ")" : "");
    }
    syncFilterButtons();
    renderGroupedView();
  }
  function jumpToFindings(opts) {
    state.severity = opts.severity !== undefined ? opts.severity : "all";
    state.category = opts.category !== undefined ? opts.category : "all";
    state.file = opts.file !== undefined ? opts.file : "";
    state.query = opts.query !== undefined ? opts.query : "";
    activateTab("findings");
    applyFilters();
  }
  function compareRows(a, b, col, dir) {
    var f = dir === "ascending" ? 1 : -1;
    if (col === "severity") { return (Number(dataOf(a, "severity-rank")) - Number(dataOf(b, "severity-rank"))) * f; }
    if (col === "location") {
      var cmp = dataOf(a, "file").localeCompare(dataOf(b, "file"));
      return cmp !== 0 ? cmp * f : (Number(dataOf(a, "line")) - Number(dataOf(b, "line"))) * f;
    }
    return dataOf(a, "category").localeCompare(dataOf(b, "category")) * f;
  }
  function sortByColumn(col) {
    if (!tbody || !rows.length) { return; }
    var nextDir = state.sortCol === col ? (state.sortDir === "ascending" ? "descending" : "ascending") : (col === "severity" ? "descending" : "ascending");
    state.sortCol = col; state.sortDir = nextDir;
    rows.sort(function (a, b) { return compareRows(a, b, col, nextDir); });
    rows.forEach(function (row) { tbody.appendChild(row); });
    document.querySelectorAll("button.sort-btn").forEach(function (btn) {
      var active = dataOf(btn, "sort-col") === col, ind = btn.querySelector(".sort-indicator");
      if (btn.parentElement) { btn.parentElement.setAttribute("aria-sort", active ? nextDir : "none"); }
      if (ind) { ind.textContent = active ? (nextDir === "ascending" ? "\u2191" : "\u2193") : "\u2195"; }
    });
    renderGroupedView();
    announce("Sorted by " + col + " (" + nextDir + ").");
  }

  /* Exports */
  function visibleFindingsJson() {
    var visible = rows.filter(function (r) { return !r.classList.contains("hidden"); });
    return visible.map(function (r) {
      return {
        severity: dataOf(r, "severity"), category: dataOf(r, "category"),
        file: dataOf(r, "file"), line: Number(dataOf(r, "line") || 0),
        cwe: dataOf(r, "cwe"), owasp: dataOf(r, "owasp"),
        message: dataOf(r, "message"), remediation: dataOf(r, "remediation")
      };
    });
  }
  function downloadJson(filteredOnly) {
    var payload = getPayload();
    if (filteredOnly) { payload = Object.assign({}, payload, { filtered: true, findings: visibleFindingsJson() }); }
    downloadBlob(JSON.stringify(payload, null, 2), slugName(payload) + (filteredOnly ? "-filtered-report.json" : "-report.json"), "application/json;charset=utf-8");
    announce(filteredOnly ? "Downloaded filtered JSON report." : "Downloaded JSON report.");
  }
  function downloadCsv() {
    var items = visibleFindingsJson(), payload = getPayload();
    var escCsv = function (v) { return '"' + String(v == null ? "" : v).replace(/"/g, '""') + '"'; };
    var lines = ["severity,category,cwe,owasp,file,line,message,remediation"].concat(items.map(function (f) {
      return [f.severity, f.category, f.cwe, f.owasp, f.file, f.line, f.message, f.remediation].map(escCsv).join(",");
    }));
    downloadBlob(lines.join("\n"), slugName(payload) + "-findings.csv", "text/csv;charset=utf-8");
    announce("Downloaded CSV (" + items.length + " rows).");
  }
  function downloadSbom(fmt) {
    var payload = getPayload(), sbom = payload.sbom || {};
    var comps = sbom.components || [], vulns = sbom.vulnerabilities || [], now = new Date().toISOString();
    if (fmt === "spdx") {
      var spdx = {
        spdxVersion: "SPDX-2.3", dataLicense: "CC0-1.0", SPDXID: "SPDXRef-DOCUMENT",
        name: (sbom.project_name || payload.project_name || "project") + "-sbom",
        creationInfo: { created: now, creators: ["Tool: repo-guard-" + (payload.version || "4.0.0")] },
        packages: comps.map(function (c, i) {
          return {
            SPDXID: "SPDXRef-Pkg-" + (i + 1), name: c.name, versionInfo: c.version,
            downloadLocation: "NOASSERTION", filesAnalyzed: false,
            licenseDeclared: (c.licenses && c.licenses.length) ? c.licenses.join(" AND ") : "NOASSERTION",
            externalRefs: [{ referenceCategory: "PACKAGE-MANAGER", referenceType: "purl", referenceLocator: c.purl }]
          };
        })
      };
      downloadBlob(JSON.stringify(spdx, null, 2), slugName(payload) + ".spdx.json", "application/json;charset=utf-8");
      announce("Downloaded SPDX 2.3 SBOM.");
      return;
    }
    if (fmt === "openvex") {
      var triageMap = {};
      document.querySelectorAll("select.vex-select[data-vex-id]").forEach(function (sel) { triageMap[dataOf(sel, "vex-id")] = sel.value; });
      var validUntil = new Date(Date.now() + 90 * 86400000).toISOString();
      var vex = {
        "@context": "https://openvex.dev/ns/v0.2.0",
        "@id": "https://repo-guard.local/vex/" + slugName(payload) + "/" + Date.now(),
        author: "repo-guard", timestamp: now, version: 1,
        statements: vulns.map(function (v) {
          var cid = (v.aliases && v.aliases[0]) || (v.ids && v.ids[0]) || "UNKNOWN";
          var status = triageMap[cid] || ((v.reachability === "Unreachable Dependency" || v.reachability === "Test/Dev-Only") && !v.kev ? "not_affected" : "affected");
          var stmt = {
            vulnerability: { name: cid }, products: [{ "@id": v.purl || v.name }], status: status, timestamp: now,
            x_repo_guard_horizon: { valid_until: validUntil, reachability: v.reachability || "Potentially Reachable", kev_at_triage: !!v.kev }
          };
          if (status === "not_affected") { stmt.justification = "vulnerable_code_not_in_execute_path"; stmt.impact_statement = "Triaged as unreachable in repo-guard dashboard."; }
          else if (status === "affected") { stmt.action_statement = v.fixed_version ? ("Upgrade " + v.name + " to " + v.fixed_version) : ("Review advisory " + cid); }
          return stmt;
        })
      };
      downloadBlob(JSON.stringify(vex, null, 2), slugName(payload) + ".openvex.json", "application/json;charset=utf-8");
      announce("Downloaded OpenVEX 0.2.0 document.");
      return;
    }
    var euCra = fmt === "eu-cra";
    var cdx = {
      "$schema": "http://cyclonedx.org/schema/bom-1.6.schema.json",
      bomFormat: "CycloneDX", specVersion: "1.6", version: 1,
      metadata: {
        timestamp: now,
        tools: { components: [{ type: "application", name: "repo-guard", version: payload.version || "4.0.0" }] },
        component: { type: "application", name: sbom.project_name || payload.project_name || "project", version: sbom.project_version || "0.0.0" }
      },
      components: comps.map(function (c) {
        var obj = { type: "library", "bom-ref": c.purl, name: c.name, version: c.version, purl: c.purl, scope: c.dev ? "optional" : "required" };
        if (c.hashes && c.hashes.length) { obj.hashes = c.hashes; }
        if (c.licenses && c.licenses.length) { obj.licenses = c.licenses.map(function (l) { return { license: { id: l } }; }); }
        if (euCra) {
          obj.properties = [
            { name: "bsi:component:filename", value: c.name + "-" + c.version },
            { name: "bsi:component:executable", value: "false" },
            { name: "bsi:component:archive", value: "true" },
            { name: "bsi:component:structured", value: "true" }
          ];
        }
        return obj;
      })
    };
    if (!euCra && vulns.length) {
      cdx.vulnerabilities = vulns.map(function (v) {
        return {
          id: (v.ids && v.ids[0]) || "UNKNOWN",
          ratings: [{ severity: v.severity || "medium", score: v.cvss_score }],
          description: v.summary || "", recommendation: v.fixed_version ? ("Upgrade to " + v.fixed_version) : "",
          affects: [{ ref: v.purl || v.name }]
        };
      });
    }
    downloadBlob(JSON.stringify(cdx, null, 2), slugName(payload) + (euCra ? "-eu-cra.cdx.json" : ".cdx.json"), "application/json;charset=utf-8");
    announce(euCra ? "Downloaded EU CRA CycloneDX 1.6 SBOM." : "Downloaded CycloneDX 1.6 SBOM.");
  }

  /* SBOM table filters */
  var sbomRows = Array.prototype.slice.call(document.querySelectorAll("#sbom-components-table tbody tr[data-eco]"));
  function applySbomFilters() {
    var q = state.sbomQuery.trim().toLowerCase(), shown = 0;
    sbomRows.forEach(function (r) {
      var ok = (state.sbomEco === "all" || dataOf(r, "eco") === state.sbomEco)
        && (!state.sbomDirectOnly || dataOf(r, "direct") === "true")
        && (!q || dataOf(r, "search").indexOf(q) !== -1);
      r.classList.toggle("hidden", !ok);
      if (ok) { shown += 1; }
    });
    var st = byId("sbom-filter-status");
    if (st) { st.textContent = "Showing " + shown + " of " + sbomRows.length + " package(s)."; }
  }
""".strip("\n")
