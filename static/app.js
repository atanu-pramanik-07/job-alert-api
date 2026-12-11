(() => {
  "use strict";

  const FALLBACK_ROLES = [
    { label: "AI ML Engineer", tag: "AI / ML" },
    { label: "AI ML Intern", tag: "Internship" },
    { label: "Machine Learning Engineer", tag: "AI / ML" },
    { label: "Generative AI Engineer", tag: "GenAI" },
    { label: "Computer Vision Engineer", tag: "Vision" },
    { label: "NLP Engineer", tag: "NLP" },
    { label: "Data Scientist", tag: "Data" },
    { label: "Data Analyst", tag: "Data" },
    { label: "Data Engineer", tag: "Data" },
    { label: "MLOps Engineer", tag: "MLOps" },
    { label: "Python Backend Engineer", tag: "Backend" },
    { label: "FastAPI Developer", tag: "Backend" },
    { label: "Backend Engineer", tag: "Backend" },
    { label: "Full Stack Engineer", tag: "Full Stack" },
    { label: "Software Engineer", tag: "SWE" },
  ];

  const FALLBACK_COMPANIES = [
    { label: "any company", display: "Any Company (All Startups, ATS & Portals)", tag: "All Mode", special: true },
    { label: "Google", tag: "Big Tech" },
    { label: "Amazon", tag: "Big Tech" },
    { label: "Microsoft", tag: "Big Tech" },
    { label: "NVIDIA", tag: "AI" },
    { label: "Stripe", tag: "Fintech" },
    { label: "Swiggy", tag: "Unicorn" },
    { label: "Razorpay", tag: "Fintech" },
    { label: "Zerodha", tag: "Fintech" },
  ];

  const FALLBACK_LOCATIONS = [
    { label: "India", tag: "Nationwide", country: "India" },
    { label: "Bengaluru, India", tag: "Tech Hub", country: "India" },
    { label: "Hyderabad, India", tag: "Tech Hub", country: "India" },
    { label: "Kolkata, India", tag: "East Hub", country: "India" },
    { label: "Pune, India", tag: "Tech Hub", country: "India" },
    { label: "Remote", tag: "Global", country: null },
  ];

  const KEYS = { saved: "ji_saved_v3", roles: "ji_roles_v3", comps: "ji_comps_v3", college: "ji_college_v3" };
  const load = (k, fb) => { try { return JSON.parse(localStorage.getItem(k)) ?? fb; } catch { return fb; } };
  const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };

  const state = {
    tab: "search",
    anyCompany: true,
    selectedRoles: [],
    level: "any",
    jobType: "any",
    sources: new Set(["all"]),
    verifyMode: "url",
    eligJdMode: "url",
    resumeMode: "file",
    verifyJdFile: null,
    eligJdFile: null,
    resumeFile: null,
    lastSearch: null,
    platformFilter: "ALL",
    roleFilter: "ALL",
    sortMode: "trust",
    viewMode: "grid",
    copyBuffers: [],
    savedJobs: load(KEYS.saved, []),
    recentRoles: load(KEYS.roles, []),
    recentComps: load(KEYS.comps, []),
  };

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const safeHref = (u) => { try { const p = new URL(u); return (p.protocol === "http:" || p.protocol === "https:") ? p.href : "#"; } catch { return "#"; } };

  function highlight(text, q) {
    if (!q) return esc(text);
    const i = text.toLowerCase().indexOf(q.toLowerCase());
    return i < 0 ? esc(text) : `${esc(text.slice(0, i))}<span class="ac-match">${esc(text.slice(i, i + q.length))}</span>${esc(text.slice(i + q.length))}`;
  }

  function pushRecent(prop, key, val) {
    const clean = String(val || "").trim();
    if (!clean || clean.toLowerCase() === "any company") return;
    state[prop] = [clean, ...state[prop].filter((x) => x.toLowerCase() !== clean.toLowerCase())].slice(0, 5);
    save(key, state[prop]);
  }

  function avatarStyle(name) {
    const p = [["#eff6ff","#1d4ed8"],["#ecfdf5","#047857"],["#eef2ff","#4338ca"],["#fff7ed","#c2410c"],["#fdf2f8","#be185d"],["#f0f9ff","#0369a1"]];
    let h = 0; for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) | 0;
    const [bg, fg] = p[Math.abs(h) % p.length];
    return `background:${bg};color:${fg};`;
  }

  function toast(msg) {
    const el = document.createElement("div");
    el.className = "toast"; el.textContent = msg;
    $("#toastStack").appendChild(el);
    setTimeout(() => { el.style.opacity = "0"; el.style.transition = "opacity .2s"; setTimeout(() => el.remove(), 220); }, 2600);
  }

  function setStatus(el, mode, text) {
    if (!mode) { el.className = "status-bar hidden"; el.innerHTML = ""; return; }
    el.className = `status-bar ${mode === "error" ? "error" : ""}`;
    el.innerHTML = mode === "loading" ? `<span class="spinner"></span><span>${esc(text)}</span>` : esc(text);
  }

  async function errDetail(resp) {
    try {
      const d = await resp.json();
      if (typeof d.detail === "string") return d.detail;
      if (Array.isArray(d.detail)) return d.detail.map((x) => x.msg || JSON.stringify(x)).join("; ");
    } catch {}
    return `Request failed (HTTP ${resp.status})`;
  }

  /* ---------- Live Pipeline Monitor ---------- */
  const PIPE_CFG = {
    search: [
      ["Multi-Source Fetch", "Portals, startups & official career ATS"],
      ["SSRF & Role Shield", "Live HTTP, strict role accuracy & scam filters"],
      ["Trust & Referral Map", "Verified roles + alumni & HR links"],
    ],
    verify: [
      ["Safe URL / File Intake", "Redirects, text scan & red flags"],
      ["Web Cross-Verify", "Domain & company scam lookup"],
      ["Gemini Model", "Structured authenticity verdict"],
    ],
    eligibility: [
      ["JD Extraction", "Live link or uploaded/pasted JD"],
      ["Requirement Parser", "Must-have skills, YoE & education"],
      ["Gemini Model", "Eligibility score & gap roadmap"],
    ],
    referrals: [
      ["People & Alumni Scan", "Alumni, employees, HR & tech leaders"],
      ["Referral Posts Lookup", "Live LinkedIn hiring/referral posts"],
      ["Gemini Model", "Tailored referral DM & cold emails"],
    ],
  };
  let pipeTimer = null, clockTimer = null;

  function setPipeLabels(tab) {
    (PIPE_CFG[tab] || PIPE_CFG.search).forEach(([t, s], i) => {
      $(`#pipeTitle${i}`).textContent = t;
      $(`#pipeSub${i}`).textContent = s;
    });
    if (!pipeTimer) {
      $$(".pipe-step").forEach((n) => n.classList.remove("active", "done"));
      $("#pipelineTimer").textContent = "Ready";
      $("#pipelineTimer").classList.remove("running");
    }
  }

  function startPipe(tab, statusEl, msgs) {
    stopPipe(false); setPipeLabels(tab);
    const steps = $$(".pipe-step"), clock = $("#pipelineTimer"), t0 = performance.now();
    let idx = 0;
    const mark = (k) => {
      steps.forEach((n, i) => { n.classList.toggle("done", i < k); n.classList.toggle("active", i === k); });
      if (statusEl && msgs[k]) setStatus(statusEl, "loading", msgs[k]);
    };
    mark(0); clock.classList.add("running");
    clockTimer = setInterval(() => { clock.textContent = `${((performance.now() - t0) / 1000).toFixed(1)}s`; }, 100);
    pipeTimer = setInterval(() => { if (idx < steps.length - 1) mark(++idx); }, 2300);
    return (ok) => stopPipe(ok, t0);
  }

  function stopPipe(ok, t0) {
    clearInterval(pipeTimer); clearInterval(clockTimer);
    pipeTimer = clockTimer = null;
    const clock = $("#pipelineTimer"); clock.classList.remove("running");
    $$(".pipe-step").forEach((n) => { n.classList.remove("active"); n.classList.toggle("done", !!ok); });
    clock.textContent = ok && t0 ? `Done ${((performance.now() - t0) / 1000).toFixed(1)}s` : "Ready";
  }

  /* ---------- Live Backend + Ghost Typeahead Autocomplete ---------- */
  const acCache = new Map();

  async function fetchSuggestions(kind, q, fallbackList, excludeSpecial = false) {
    const key = `${kind}:${q.toLowerCase()}:${excludeSpecial}`;
    if (acCache.has(key)) return acCache.get(key);
    try {
      const resp = await fetch(`/api/meta/autocomplete?kind=${encodeURIComponent(kind)}&q=${encodeURIComponent(q)}&limit=10`);
      if (!resp.ok) throw new Error();
      const data = await resp.json();
      const items = (data.items || []).filter((x) => !(excludeSpecial && x.special));
      acCache.set(key, items);
      return items;
    } catch {
      const low = q.toLowerCase();
      return fallbackList
        .filter((x) => !(excludeSpecial && x.special))
        .filter((x) => !low || x.label.toLowerCase().includes(low) || (x.tag || "").toLowerCase().includes(low))
        .slice(0, 8);
    }
  }

  function bindAutocomplete({ input, menu, ghost, kind, fallbackList, recentProp, excludeSpecial, customLabel, onType, onSelect }) {
    let active = -1, items = [], reqSeq = 0;

    const updateGhost = (rawVal) => {
      if (!ghost) return;
      if (!rawVal) { ghost.textContent = ""; return; }
      const hit = items.find((x) => !x.special && !x.custom && x.label.toLowerCase().startsWith(rawVal.toLowerCase()));
      ghost.textContent = hit && hit.label.length > rawVal.length ? rawVal + hit.label.slice(rawVal.length) : "";
    };

    const renderList = (open = true) => {
      const q = input.value.trim();
      active = items.length ? 0 : -1;
      updateGhost(input.value);
      if (!open || !items.length) { menu.classList.add("hidden"); return; }

      let html = "", lastGrp = null;
      items.forEach((it, i) => {
        const grp = it.group || (it.special ? "Scope" : "Suggestions");
        if (grp !== lastGrp) { html += `<div class="ac-grp">${esc(grp)}</div>`; lastGrp = grp; }
        const txt = it.display || it.label;
        html += `<button type="button" class="ac-item ${i === active ? "active" : ""}" data-idx="${i}">
          <span>${it.special || it.custom ? esc(txt) : highlight(txt, q)}</span>
          ${it.tag ? `<span class="ac-tag">${esc(it.tag)}</span>` : ""}
        </button>`;
      });
      menu.innerHTML = html;
      menu.classList.remove("hidden");
    };

    const queryAndDraw = async (open = true) => {
      const seq = ++reqSeq;
      const q = input.value.trim();
      const fetched = await fetchSuggestions(kind, q, fallbackList, excludeSpecial);
      if (seq !== reqSeq) return;

      const merged = [], seen = new Set();
      if (!q && recentProp && state[recentProp]?.length) {
        state[recentProp].forEach((r) => { seen.add(r.toLowerCase()); merged.push({ label: r, tag: "Recent", group: "Recent" }); });
      }
      fetched.forEach((it) => { if (!seen.has(it.label.toLowerCase())) { seen.add(it.label.toLowerCase()); merged.push(it); } });
      if (customLabel && q.length >= 2 && !merged.some((x) => x.label.toLowerCase() === q.toLowerCase())) {
        merged.push({ label: q, display: customLabel(q), tag: "Custom", custom: true, group: "Custom" });
      }
      items = merged;
      renderList(open);
    };

    const close = () => { menu.classList.add("hidden"); active = -1; };
    const pick = (it) => { if (!it) return; onSelect(it); if (ghost) ghost.textContent = ""; close(); };

    input.addEventListener("focus", () => queryAndDraw(true));
    input.addEventListener("input", () => { if (onType) onType(input.value); queryAndDraw(true); });
    input.addEventListener("keydown", (e) => {
      if ((e.key === "Tab" || (e.key === "ArrowRight" && input.selectionStart === input.value.length)) && ghost?.textContent) {
        e.preventDefault();
        const match = items.find((x) => x.label.toLowerCase() === ghost.textContent.toLowerCase());
        pick(match || { label: ghost.textContent });
        return;
      }
      if (menu.classList.contains("hidden")) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        active = (active + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
        $$(".ac-item", menu).forEach((el, i) => {
          el.classList.toggle("active", i === active);
          if (i === active) el.scrollIntoView({ block: "nearest" });
        });
      } else if (e.key === "Enter" && active >= 0) {
        e.preventDefault(); pick(items[active]);
      } else if (e.key === "Escape") close();
    });
    menu.addEventListener("mousedown", (e) => {
      const btn = e.target.closest(".ac-item");
      if (btn) { e.preventDefault(); pick(items[Number(btn.dataset.idx)]); }
    });
    document.addEventListener("click", (e) => { if (!input.contains(e.target) && !menu.contains(e.target)) close(); });
  }

  /* ---------- Multi-Role Tag Picker & Search Autocompletes ---------- */
  const roleIn = $("#searchRole"), compIn = $("#searchCompany"), locIn = $("#searchLocation");
  const anyBtn = $("#anyCompanyToggle"), anyLbl = $("#anyCompanyLabel");
  const clrRole = $("#clearRoleBtn"), clrComp = $("#clearCompanyBtn");
  const roleChipsEl = $("#roleChips"), roleCountHint = $("#roleCountHint");

  function setAnyCompany(isAny) {
    state.anyCompany = isAny;
    anyBtn.classList.toggle("active", isAny);
    anyLbl.textContent = isAny ? "Any Company" : "Specific";
    if (isAny) { compIn.value = ""; $("#companyGhost").textContent = ""; }
    clrComp.classList.toggle("hidden", isAny || !compIn.value.trim());
  }

  function syncRoleUI() {
    roleChipsEl.innerHTML = state.selectedRoles
      .map((r, i) => `<span class="role-chip"><span>${esc(r)}</span><button type="button" class="role-chip-x" data-rm-role="${i}" aria-label="Remove ${esc(r)}">&times;</button></span>`)
      .join("");
    const count = state.selectedRoles.length;
    roleCountHint.textContent = count ? `${count}/6 selected · Enter to add` : "Multi-select · Enter/Click to add";
    roleIn.placeholder = count >= 6 ? "Max 6 roles selected" : (count ? "Add another role..." : "Add 1–6 roles (e.g. Data Scientist, AI ML Engineer)...");
    clrRole.classList.toggle("hidden", !count && !roleIn.value.trim());
  }

  function addRoleChip(raw) {
    const parts = String(raw || "").split(",").map((s) => s.trim()).filter((s) => s.length >= 2);
    if (!parts.length) return false;
    let added = false;
    for (const p of parts) {
      if (state.selectedRoles.length >= 6) {
        toast("Maximum 6 desired roles per search");
        break;
      }
      if (!state.selectedRoles.some((x) => x.toLowerCase() === p.toLowerCase())) {
        state.selectedRoles.push(p);
        added = true;
      }
    }
    if (added) {
      roleIn.value = "";
      $("#roleGhost").textContent = "";
      syncRoleUI();
    }
    return added;
  }

  roleChipsEl.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-rm-role]");
    if (!btn) return;
    state.selectedRoles.splice(Number(btn.dataset.rmRole), 1);
    syncRoleUI();
    roleIn.focus();
  });

  $("#roleChipArea").addEventListener("click", (e) => {
    if (!e.target.closest("button")) roleIn.focus();
  });

  roleIn.addEventListener("keydown", (e) => {
    if (e.key === "Backspace" && !roleIn.value && state.selectedRoles.length) {
      state.selectedRoles.pop();
      syncRoleUI();
    } else if (e.key === "," && roleIn.value.trim().length >= 2) {
      e.preventDefault();
      addRoleChip(roleIn.value);
    } else if (e.key === "Enter" && $("#roleAcMenu").classList.contains("hidden") && roleIn.value.trim().length >= 2) {
      e.preventDefault();
      addRoleChip(roleIn.value);
    }
  });

  anyBtn.addEventListener("click", () => {
    if (state.anyCompany) { setAnyCompany(false); compIn.focus(); }
    else { setAnyCompany(true); toast("Searching across all startups & companies"); }
  });

  clrRole.addEventListener("click", () => {
    state.selectedRoles = [];
    roleIn.value = "";
    $("#roleGhost").textContent = "";
    syncRoleUI();
    roleIn.focus();
  });
  clrComp.addEventListener("click", () => setAnyCompany(true));

  bindAutocomplete({
    input: roleIn, menu: $("#roleAcMenu"), ghost: $("#roleGhost"),
    kind: "role", fallbackList: FALLBACK_ROLES, recentProp: "recentRoles",
    customLabel: (q) => `Add role "${q}"`,
    onType: (v) => {
      if (v.includes(",")) { addRoleChip(v); return; }
      clrRole.classList.toggle("hidden", !state.selectedRoles.length && !v.trim());
    },
    onSelect: (it) => { addRoleChip(it.label); roleIn.focus(); },
  });

  bindAutocomplete({
    input: compIn, menu: $("#companyAcMenu"), ghost: $("#companyGhost"),
    kind: "company", fallbackList: FALLBACK_COMPANIES, recentProp: "recentComps",
    customLabel: (q) => `Search "${q}" across all ATS & portals`,
    onType: (v) => {
      const t = v.trim();
      if (!t || t.toLowerCase() === "any company") setAnyCompany(true);
      else { state.anyCompany = false; anyBtn.classList.remove("active"); anyLbl.textContent = "Specific"; clrComp.classList.remove("hidden"); }
    },
    onSelect: (it) => {
      if (it.special || it.label.toLowerCase() === "any company") setAnyCompany(true);
      else { compIn.value = it.label; state.anyCompany = false; anyBtn.classList.remove("active"); anyLbl.textContent = "Specific"; clrComp.classList.remove("hidden"); }
    },
  });

  bindAutocomplete({
    input: locIn, menu: $("#locationAcMenu"), ghost: $("#locationGhost"),
    kind: "location", fallbackList: FALLBACK_LOCATIONS,
    onSelect: (it) => {
      locIn.value = it.label;
      if (it.country) $("#searchCountry").value = it.country;
      if (it.label.toLowerCase().startsWith("remote")) $("#searchRemote").checked = true;
    },
  });

  bindAutocomplete({
    input: $("#verifyCompany"), menu: $("#verifyCompanyAcMenu"), ghost: $("#verifyCompanyGhost"),
    kind: "company", fallbackList: FALLBACK_COMPANIES, recentProp: "recentComps", excludeSpecial: true,
    onSelect: (it) => { $("#verifyCompany").value = it.label; },
  });

  $("#levelPills").addEventListener("click", (e) => {
    const b = e.target.closest("[data-level]"); if (!b) return;
    state.level = b.dataset.level;
    $$("[data-level]").forEach((x) => x.classList.toggle("active", x === b));
  });

  $("#jobTypePills").addEventListener("click", (e) => {
    const b = e.target.closest("[data-jtype]"); if (!b) return;
    state.jobType = b.dataset.jtype;
    $$("[data-jtype]").forEach((x) => x.classList.toggle("active", x === b));
  });

  $("#sourcePills").addEventListener("click", (e) => {
    const b = e.target.closest("[data-src]"); if (!b) return;
    const src = b.dataset.src;
    if (src === "all") { state.sources = new Set(["all"]); }
    else {
      state.sources.delete("all");
      state.sources.has(src) ? state.sources.delete(src) : state.sources.add(src);
      if (!state.sources.size) state.sources.add("all");
    }
    $$("[data-src]").forEach((x) => x.classList.toggle("active", state.sources.has(x.dataset.src)));
  });

  /* ---------- Navigation, Shortcuts, Spotlight & Saved Drawer ---------- */
  function moveSlider() {
    const a = $(".tab-btn.active"), s = $(".tab-slider");
    if (a && s) { s.style.width = `${a.offsetWidth}px`; s.style.transform = `translateX(${a.offsetLeft - 4}px)`; }
  }
  function switchTab(t) {
    state.tab = t;
    $$(".tab-btn").forEach((b) => { const m = b.dataset.tab === t; b.classList.toggle("active", m); b.setAttribute("aria-selected", String(m)); });
    $$(".panel").forEach((p) => p.classList.toggle("active", p.id === `panel-${t}`));
    moveSlider(); setPipeLabels(t);
  }
  $$(".tab-btn").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));
  window.addEventListener("resize", moveSlider);

  document.addEventListener("keydown", (e) => {
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) return;
    if (e.key === "1") switchTab("search");
    if (e.key === "2") switchTab("verify");
    if (e.key === "3") switchTab("eligibility");
    if (e.key === "4") switchTab("referrals");
    if (e.key === "/") { e.preventDefault(); switchTab("search"); roleIn.focus(); }
  });

  document.addEventListener("pointermove", (e) => {
    const c = e.target.closest(".spot-card"); if (!c) return;
    const r = c.getBoundingClientRect();
    c.style.setProperty("--mx", `${e.clientX - r.left}px`);
    c.style.setProperty("--my", `${e.clientY - r.top}px`);
  });

  const isSaved = (url) => state.savedJobs.some((j) => j.url === url);
  const syncSavedCount = () => { $("#savedCountBadge").textContent = String(state.savedJobs.length); };

  function toggleSaveJob(job) {
    if (isSaved(job.url)) {
      state.savedJobs = state.savedJobs.filter((j) => j.url !== job.url);
      toast("Removed from Saved Shortlist");
    } else {
      state.savedJobs = [job, ...state.savedJobs].slice(0, 50);
      toast("Saved to Shortlist");
    }
    save(KEYS.saved, state.savedJobs); syncSavedCount(); renderDrawer();
    if (state.lastSearch) renderJobs(state.lastSearch, $("#instantFilter")?.value || "");
  }

  function renderDrawer() {
    const body = $("#savedListBody");
    if (!state.savedJobs.length) {
      body.innerHTML = `<div class="empty-box" style="border:0;"><h4>No saved jobs yet</h4><p>Bookmark any verified card to compare, run Resume Fit, or find referrals later.</p></div>`;
      return;
    }
    body.innerHTML = state.savedJobs.map((j) => `
      <div class="saved-card">
        <h4>${esc(j.title)}</h4>
        <div class="saved-meta">${esc(j.company)} &middot; ${esc(j.source_platform || j.source)} &middot; ${j.trust_score}% Trust</div>
        <div class="saved-acts">
          <a class="btn btn-soft" href="${esc(safeHref(j.url))}" target="_blank" rel="noopener noreferrer">Apply &nearr;</a>
          <button type="button" class="btn btn-soft" data-sa="elig" data-url="${esc(safeHref(j.url))}">Check Fit</button>
          <button type="button" class="btn btn-soft" data-sa="ref" data-comp="${esc(j.company)}" data-role="${esc(j.title)}" data-url="${esc(safeHref(j.url))}">Referrals</button>
          <button type="button" class="btn btn-soft" data-sa="del" data-url="${esc(j.url)}">Remove</button>
        </div>
      </div>`).join("");
  }

  const setDrawer = (open) => { $("#savedDrawer").classList.toggle("open", open); $("#savedBackdrop").classList.toggle("hidden", !open); if (open) renderDrawer(); };
  $("#openSavedBtn").addEventListener("click", () => setDrawer(true));
  $("#closeSavedBtn").addEventListener("click", () => setDrawer(false));
  $("#savedBackdrop").addEventListener("click", () => setDrawer(false));
  $("#savedListBody").addEventListener("click", (e) => {
    const b = e.target.closest("[data-sa]"); if (!b) return;
    if (b.dataset.sa === "del") {
      state.savedJobs = state.savedJobs.filter((j) => j.url !== b.dataset.url);
      save(KEYS.saved, state.savedJobs); syncSavedCount(); renderDrawer();
      if (state.lastSearch) renderJobs(state.lastSearch, $("#instantFilter")?.value || "");
    } else if (b.dataset.sa === "elig") {
      setDrawer(false); setEligJdMode("url"); $("#eligUrl").value = b.dataset.url; switchTab("eligibility"); toast("Loaded saved job into Resume Fit");
    } else if (b.dataset.sa === "ref") {
      setDrawer(false); launchReferralsForJob(b.dataset.comp, b.dataset.role, "", b.dataset.url);
    }
  });

  /* ---------- Dropzone Wiring ---------- */
  function wireDropzone({ zone, input, copy, pill, nameEl, clearBtn, onFile }) {
    const set = (file) => {
      onFile(file);
      if (file) { nameEl.textContent = `${file.name} (${Math.max(1, Math.round(file.size / 1024))} KB)`; pill.classList.remove("hidden"); copy.classList.add("hidden"); }
      else { input.value = ""; pill.classList.add("hidden"); copy.classList.remove("hidden"); }
    };
    zone.addEventListener("click", (e) => { if (!e.target.closest("button")) input.click(); });
    zone.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); } });
    clearBtn.addEventListener("click", (e) => { e.stopPropagation(); set(null); });
    input.addEventListener("change", () => { if (input.files?.[0]) set(input.files[0]); });
    ["dragenter", "dragover"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add("dragover"); }));
    ["dragleave", "drop"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove("dragover"); }));
    zone.addEventListener("drop", (e) => { if (e.dataTransfer?.files?.[0]) set(e.dataTransfer.files[0]); });
  }

  wireDropzone({ zone: $("#verifyJdDropzone"), input: $("#verifyJdFile"), copy: $("#verifyJdCopy"), pill: $("#verifyJdPill"), nameEl: $("#verifyJdName"), clearBtn: $("#clearVerifyJdBtn"), onFile: (f) => { state.verifyJdFile = f; } });
  wireDropzone({ zone: $("#eligJdDropzone"), input: $("#eligJdFile"), copy: $("#eligJdCopy"), pill: $("#eligJdPill"), nameEl: $("#eligJdName"), clearBtn: $("#clearEligJdBtn"), onFile: (f) => { state.eligJdFile = f; } });
  wireDropzone({ zone: $("#resumeDropzone"), input: $("#resumeFile"), copy: $("#resumeCopy"), pill: $("#resumePill"), nameEl: $("#resumeName"), clearBtn: $("#clearResumeBtn"), onFile: (f) => { state.resumeFile = f; } });

  /* ---------- Animated SVG Score Gauge ---------- */
  function buildGauge(score, cap, color) {
    const val = Math.max(0, Math.min(100, Number(score) || 0)), r = 46, c = 2 * Math.PI * r, id = `g-${Math.random().toString(36).slice(2, 8)}`;
    requestAnimationFrame(() => {
      const ci = document.getElementById(id), nu = document.getElementById(`${id}-n`);
      if (ci) ci.style.strokeDashoffset = String(c * (1 - val / 100));
      if (nu) {
        const t0 = performance.now();
        const tick = (now) => { const p = Math.min(1, (now - t0) / 820); nu.textContent = String(Math.round((1 - Math.pow(1 - p, 3)) * val)); if (p < 1) requestAnimationFrame(tick); };
        requestAnimationFrame(tick);
      }
    });
    return `<div class="gauge"><svg viewBox="0 0 114 114"><circle class="g-track" cx="57" cy="57" r="${r}"/><circle id="${id}" class="g-fill" cx="57" cy="57" r="${r}" stroke="${color}" stroke-dasharray="${c}" stroke-dashoffset="${c}"/></svg><div class="g-mid"><span class="g-num" id="${id}-n">0</span><span class="g-cap">${esc(cap)}</span></div></div>`;
  }

  /* ==================== 1. DISCOVER SEARCH ==================== */
  $("#searchForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (roleIn.value.trim().length >= 2) addRoleChip(roleIn.value);
    const roles = [...state.selectedRoles];
    const company = state.anyCompany || !compIn.value.trim() ? "any company" : compIn.value.trim();
    const status = $("#searchStatus"), area = $("#searchResultsArea"), btn = $("#searchSubmitBtn");
    if (!roles.length) { setStatus(status, "error", "Add at least one desired role (2+ characters)."); roleIn.focus(); return; }

    roles.forEach((r) => pushRecent("recentRoles", KEYS.roles, r));
    if (company !== "any company") pushRecent("recentComps", KEYS.comps, company);

    btn.disabled = true; state.platformFilter = "ALL"; state.roleFilter = "ALL";
    area.innerHTML = `<div class="skel-grid">${'<div class="skel-card"></div>'.repeat(4)}</div>`;
    const endPipe = startPipe("search", status, [
      `Searching ${roles.length > 1 ? roles.length + " roles" : roles[0]} across selected portals & official career ATS...`,
      "Verifying live links, strict role accuracy, redirects & scam signals...",
      "Attaching referral, alumni & HR shortcuts and ranking by trust...",
    ]);

    try {
      const resp = await fetch("/api/jobs/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          role: roles.join(", "),
          roles,
          company,
          location: locIn.value.trim() || "India",
          country: $("#searchCountry").value,
          college: $("#searchCollege").value.trim() || null,
          experience_level: state.level,
          job_type: state.jobType,
          sources: Array.from(state.sources),
          remote_only: $("#searchRemote").checked,
          hours_old: Number($("#searchHours").value),
          max_results: Number($("#searchMax").value),
          deep_llm_filter: $("#searchDeepFilter").checked,
        }),
      });
      if (!resp.ok) throw new Error(await errDetail(resp));
      const data = await resp.json();
      endPipe(true); setStatus(status, null);
      state.lastSearch = data;
      renderJobs(data);
    } catch (err) {
      endPipe(false); area.innerHTML = ""; setStatus(status, "error", err.message || "Search failed.");
    } finally { btn.disabled = false; }
  });

  function renderJobs(data, q = "") {
    const area = $("#searchResultsArea"), low = q.trim().toLowerCase();
    let jobs = [...data.jobs];
    if (state.platformFilter === "REMOTE") jobs = jobs.filter((j) => j.is_remote);
    else if (state.platformFilter !== "ALL") jobs = jobs.filter((j) => (j.source_platform || j.source) === state.platformFilter);
    if (state.roleFilter !== "ALL") jobs = jobs.filter((j) => (j.matched_role || "") === state.roleFilter);
    if (low) jobs = jobs.filter((j) => `${j.title} ${j.company} ${j.location} ${j.source_platform} ${j.matched_role || ""}`.toLowerCase().includes(low));
    state.sortMode === "company" ? jobs.sort((a, b) => a.company.localeCompare(b.company)) : jobs.sort((a, b) => b.trust_score - a.trust_score);

    const platforms = [...new Set(data.jobs.map((j) => j.source_platform || j.source))];
    const matchedRoles = [...new Set(data.jobs.map((j) => j.matched_role).filter(Boolean))];
    const chips = [
      `<button type="button" class="src-chip ${state.platformFilter === "ALL" ? "active" : ""}" data-pf="ALL">All (${data.jobs.length})</button>`,
      `<button type="button" class="src-chip ${state.platformFilter === "REMOTE" ? "active" : ""}" data-pf="REMOTE">Remote</button>`,
      ...platforms.map((p) => `<button type="button" class="src-chip ${state.platformFilter === p ? "active" : ""}" data-pf="${esc(p)}">${esc(p)} (${data.jobs.filter((j) => (j.source_platform || j.source) === p).length})</button>`),
    ].join("");
    const roleFilterRow = matchedRoles.length > 1
      ? `<div class="src-bar">${[
          `<button type="button" class="src-chip ${state.roleFilter === "ALL" ? "active" : ""}" data-rf="ALL">All Roles</button>`,
          ...matchedRoles.map((mr) => `<button type="button" class="src-chip ${state.roleFilter === mr ? "active" : ""}" data-rf="${esc(mr)}">${esc(mr)} (${data.jobs.filter((j) => j.matched_role === mr).length})</button>`),
        ].join("")}</div>`
      : "";

    const cards = jobs.length ? jobs.map((j, i) => {
      const href = safeHref(j.url), saved = isSaved(j.url), plat = j.source_platform || j.source;
      const posted = j.posted_at ? `<span class="m-tag">Posted: ${esc(String(j.posted_at).slice(0, 10))}</span>` : "";
      const expTag = j.min_years_detected !== null && j.min_years_detected !== undefined ? `<span class="m-tag">${j.min_years_detected}+ yrs exp</span>` : "";
      const refStrip = j.referral_links?.length
        ? `<div class="ref-strip"><span class="ref-strip-lbl">Get Referral:</span>${j.referral_links
            .map((rl) => `<a class="ref-link-pill cat-${esc(rl.category)}" href="${esc(safeHref(rl.url))}" target="_blank" rel="noopener noreferrer">${esc(rl.label)} &nearr;</a>`)
            .join("")}</div>`
        : "";

      return `<article class="spot-card job-card" style="--i:${i}">
        <div>
          <div class="j-head">
            <div class="j-who">
              <span class="avatar" style="${avatarStyle(j.company || "X")}">${esc((j.company || "?")[0].toUpperCase())}</span>
              <div><h3 class="j-title">${esc(j.title)}</h3><div class="j-comp">${esc(j.company)}</div></div>
            </div>
            <span class="badge ${j.trust_score >= 90 ? "b-green" : "b-blue-pill"}">${j.trust_score}% Trust</span>
          </div>
          <div class="j-meta" style="margin-top:11px;">
            <span class="m-tag m-platform">Posted on: ${esc(plat)}</span>
            ${j.matched_role ? `<span class="m-tag m-role">Role: ${esc(j.matched_role)}</span>` : ""}
            <span class="m-tag">${esc(j.location || "Unspecified")}</span>
            ${j.is_remote ? `<span class="m-tag b-green">Remote</span>` : ""}
            ${expTag}${posted}
          </div>
          ${j.description_snippet ? `<p class="j-snip" style="margin-top:11px;">${esc(j.description_snippet)}</p>` : ""}
          ${refStrip}
        </div>
        <div class="j-act">
          <button type="button" class="btn btn-save ${saved ? "saved" : ""}" data-save="${esc(j.url)}" title="${saved ? "Unsave" : "Save"}">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="${saved ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2.2"><path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg>
          </button>
          <button type="button" class="btn btn-soft" data-act="verify" data-url="${esc(href)}" data-comp="${esc(j.company)}">Audit Link</button>
          <button type="button" class="btn btn-soft" data-act="elig" data-url="${esc(href)}">Check Fit</button>
          <button type="button" class="btn btn-soft" data-act="referrals" data-url="${esc(href)}" data-comp="${esc(j.company)}" data-role="${esc(j.title)}" data-loc="${esc(j.location || "")}">Find Referrals &amp; HR</button>
          <a class="btn btn-apply" href="${esc(href)}" target="_blank" rel="noopener noreferrer">Apply &nearr;</a>
        </div>
      </article>`;
    }).join("") : `<div class="empty-box"><h3>No verified openings match this filter</h3><p>Try switching Experience Level to "Any Experience", enabling "All Portals", or widening the date window.</p></div>`;

    area.innerHTML = `
      <div class="res-toolbar">
        <div class="tb-top">
          <div class="stats">
            <div><span class="st-n ok">${data.returned_count}</span><span class="st-l">Verified Live</span></div>
            <div><span class="st-n bad">${data.rejected_fake_or_dead}</span><span class="st-l">Fake / Dead Blocked</span></div>
            <div><span class="st-n">${data.total_found_raw}</span><span class="st-l">Scanned Raw</span></div>
          </div>
          <div class="tb-right">
            <input type="text" id="instantFilter" class="f-in" placeholder="Filter title, company, city..." value="${esc(q)}" />
            <select id="sortSel" class="s-sel"><option value="trust" ${state.sortMode === "trust" ? "selected" : ""}>Sort: Trust</option><option value="company" ${state.sortMode === "company" ? "selected" : ""}>Sort: Company A–Z</option></select>
            <button type="button" class="btn btn-soft" id="viewBtn">${state.viewMode === "grid" ? "List" : "Grid"}</button>
          </div>
        </div>
        <div class="src-bar">${chips}</div>
        ${roleFilterRow}
      </div>
      <div class="jobs-grid ${state.viewMode === "list" ? "list" : ""}">${cards}</div>`;

    $("#instantFilter")?.addEventListener("input", (ev) => {
      const v = ev.target.value, pos = ev.target.selectionStart;
      renderJobs(state.lastSearch, v);
      const nx = $("#instantFilter"); if (nx) { nx.focus(); nx.setSelectionRange(pos, pos); }
    });
    $("#sortSel")?.addEventListener("change", (ev) => { state.sortMode = ev.target.value; renderJobs(state.lastSearch, $("#instantFilter")?.value || ""); });
    $("#viewBtn")?.addEventListener("click", () => { state.viewMode = state.viewMode === "grid" ? "list" : "grid"; renderJobs(state.lastSearch, $("#instantFilter")?.value || ""); });
  }

  function launchReferralsForJob(comp, role, loc, url) {
    $("#refCompany").value = comp || "";
    $("#refRole").value = role || "";
    if (loc) $("#refLocation").value = loc;
    $("#refJobUrl").value = url && url !== "#" ? url : "";
    const col = $("#searchCollege").value.trim();
    if (col) $("#refCollege").value = col;
    switchTab("referrals");
    if (comp) {
      toast(`Finding alumni, HR & referral posts for ${comp}`);
      $("#referralForm").requestSubmit();
    }
  }

  $("#searchResultsArea").addEventListener("click", (e) => {
    const pf = e.target.closest("[data-pf]");
    if (pf && state.lastSearch) { state.platformFilter = pf.dataset.pf; renderJobs(state.lastSearch, $("#instantFilter")?.value || ""); return; }
    const rf = e.target.closest("[data-rf]");
    if (rf && state.lastSearch) { state.roleFilter = rf.dataset.rf; renderJobs(state.lastSearch, $("#instantFilter")?.value || ""); return; }
    const sv = e.target.closest("[data-save]");
    if (sv && state.lastSearch) { const job = state.lastSearch.jobs.find((j) => j.url === sv.dataset.save); if (job) toggleSaveJob(job); return; }
    const act = e.target.closest("[data-act]");
    if (!act) return;
    if (act.dataset.act === "verify") {
      setVerifyMode("url"); $("#verifyUrl").value = act.dataset.url; $("#verifyCompany").value = act.dataset.comp || "";
      switchTab("verify"); toast("Loaded job into Scam Audit");
    } else if (act.dataset.act === "elig") {
      setEligJdMode("url"); $("#eligUrl").value = act.dataset.url;
      switchTab("eligibility"); toast("Loaded job into Resume Fit");
    } else if (act.dataset.act === "referrals") {
      launchReferralsForJob(act.dataset.comp, act.dataset.role, act.dataset.loc, act.dataset.url);
    }
  });

  /* ==================== 2. SCAM AUDIT ==================== */
  function setVerifyMode(mode) {
    state.verifyMode = mode;
    $$("[data-vmode]").forEach((b) => b.classList.toggle("active", b.dataset.vmode === mode));
    $("#verifyTextPane").classList.toggle("hidden", mode !== "text");
    $("#verifyFilePane").classList.toggle("hidden", mode !== "file");
    $("#verifyUrlOpt").textContent = mode === "url" ? "Required in Link mode" : "Optional (keep URL to also audit domain)";
  }

  $("#verifyModeTabs").addEventListener("click", (e) => { const b = e.target.closest("[data-vmode]"); if (b) setVerifyMode(b.dataset.vmode); });

  $("#verifyForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const url = $("#verifyUrl").value.trim(), comp = $("#verifyCompany").value.trim(), text = $("#verifyJobText").value.trim();
    const status = $("#verifyStatus"), area = $("#verifyResultsArea"), btn = $("#verifySubmitBtn");

    const fd = new FormData();
    if (url) fd.append("job_url", url);
    if (comp) fd.append("claimed_company", comp);

    if (state.verifyMode === "url") {
      if (!url) { setStatus(status, "error", "Paste a job posting URL, or switch to Paste Text / Upload File."); return; }
    } else if (state.verifyMode === "text") {
      if (text.length < 40) { setStatus(status, "error", "Paste at least 40 characters of the job post."); return; }
      fd.append("job_text", text);
    } else if (state.verifyMode === "file") {
      if (!state.verifyJdFile) { setStatus(status, "error", "Upload a job post file (.pdf, .docx, .doc, or .txt)."); return; }
      fd.append("job_file", state.verifyJdFile);
    }

    btn.disabled = true; area.innerHTML = "";
    const endPipe = startPipe("verify", status, [
      "Inspecting job link / uploaded content & scam patterns...",
      "Cross-checking company domain reputation across live web results...",
      "Running Gemini Model authenticity synthesis...",
    ]);

    try {
      const resp = await fetch("/api/jobs/verify/upload", { method: "POST", body: fd });
      if (!resp.ok) throw new Error(await errDetail(resp));
      const data = await resp.json();
      endPipe(true); setStatus(status, null);
      renderVerify(data);
    } catch (err) {
      endPipe(false); setStatus(status, "error", err.message || "Verification failed.");
    } finally { btn.disabled = false; }
  });

  function renderVerify(data) {
    const r = data.result;
    const themes = {
      REAL: { b: "b-green", ring: "var(--g-ring)", lbl: "Verified Real" },
      LIKELY_REAL: { b: "b-green", ring: "var(--g-ring)", lbl: "Likely Real" },
      SUSPICIOUS: { b: "b-amber", ring: "var(--a-ring)", lbl: "Suspicious" },
      FAKE: { b: "b-red", ring: "var(--r-ring)", lbl: "Fake / Scam" },
      EXPIRED: { b: "b-slate", ring: "#64748b", lbl: "Expired / Closed" },
    };
    const th = themes[r.verdict] || themes.SUSPICIOUS;
    const list = (arr, empty) => arr?.length ? `<ul class="d-list">${arr.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : `<p class="foot-hint" style="margin:0;">${esc(empty)}</p>`;

    const blockedFallback = data.scrape_blocked ? `
      <div class="fallback-alert" style="margin-bottom:16px;">
        <span>This portal blocked automated scraping (HTTP ${data.http_status ?? "blocked"}). Paste the job post text or upload a PDF/DOCX/DOC/TXT copy to audit its full content.</span>
        <div class="fallback-actions">
          <button type="button" class="btn btn-soft" data-vfallback="text">Paste Job Text</button>
          <button type="button" class="btn btn-soft" data-vfallback="file">Upload JD File</button>
        </div>
      </div>` : "";

    $("#verifyResultsArea").innerHTML = `
      ${blockedFallback}
      <div class="rep-hero">
        <div style="flex:1;">
          <span class="badge ${th.b}">${esc(th.lbl)}</span>
          <span class="badge b-slate" style="margin-left:6px;">Mode: ${esc(data.input_mode)}</span>
          <h3>${esc(r.detected_role || "Job Posting")} &mdash; ${esc(r.detected_company || "Unknown Company")}</h3>
          <p>${esc(r.reasoning)}</p>
        </div>
        ${buildGauge(r.confidence_score, "Confidence", th.ring)}
      </div>
      <div class="rep-grid">
        <div class="spot-card d-card" style="--i:0"><h4>Green Flags</h4>${list(r.green_flags, "No strong authenticity signals detected.")}</div>
        <div class="spot-card d-card" style="--i:1"><h4>Red Flags</h4>${list(r.red_flags, "No major scam indicators detected.")}</div>
        <div class="spot-card d-card" style="--i:2">
          <h4>Domain &amp; Telemetry</h4>
          <p style="margin:0 0 10px;font-size:.88rem;color:var(--ink-2);">${esc(r.domain_analysis)}</p>
          <div class="mono-box"><strong>Final URL:</strong> ${esc(data.final_url || "Direct text / file")}<br/><strong>HTTP Status:</strong> ${data.http_status ?? "N/A"}</div>
          ${data.deterministic_flags.length ? `<div class="tag-cloud" style="margin-top:10px;">${data.deterministic_flags.map((f) => `<span class="s-chip b-amber" style="font-family:'JetBrains Mono',monospace;font-size:.7rem;">${esc(f)}</span>`).join("")}</div>` : ""}
        </div>
        <div class="spot-card d-card" style="--i:3"><h4>Recommended Action</h4><p style="margin:0;font-size:.91rem;font-weight:500;">${esc(r.recommended_action)}</p></div>
      </div>`;
  }

  $("#verifyResultsArea").addEventListener("click", (e) => {
    const b = e.target.closest("[data-vfallback]"); if (!b) return;
    setVerifyMode(b.dataset.vfallback);
    if (b.dataset.vfallback === "text") $("#verifyJobText").focus();
    else $("#verifyJdDropzone").scrollIntoView({ behavior: "smooth", block: "center" });
  });

  /* ==================== 3. RESUME ELIGIBILITY ==================== */
  function setEligJdMode(mode) {
    state.eligJdMode = mode;
    $$("[data-jmode]").forEach((b) => b.classList.toggle("active", b.dataset.jmode === mode));
    $("#eligJdTextPane").classList.toggle("hidden", mode !== "text");
    $("#eligJdFilePane").classList.toggle("hidden", mode !== "file");
    $("#eligUrlOpt").textContent = mode === "url" ? "Required in Link mode" : "Optional";
  }

  $("#eligJdModeTabs").addEventListener("click", (e) => { const b = e.target.closest("[data-jmode]"); if (b) setEligJdMode(b.dataset.jmode); });

  $$("[data-rmode]").forEach((b) => {
    b.addEventListener("click", () => {
      state.resumeMode = b.dataset.rmode;
      $$("[data-rmode]").forEach((x) => x.classList.toggle("active", x === b));
      $("#resumeFilePane").classList.toggle("hidden", state.resumeMode !== "file");
      $("#resumeTextPane").classList.toggle("hidden", state.resumeMode !== "text");
    });
  });

  $("#eligibilityForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const url = $("#eligUrl").value.trim(), jdText = $("#eligJobText").value.trim();
    const status = $("#eligStatus"), fb = $("#eligFallbackBanner"), area = $("#eligResultsArea"), btn = $("#eligSubmitBtn");
    fb.classList.add("hidden"); fb.innerHTML = "";

    const fd = new FormData();
    if (url) fd.append("job_url", url);

    if (state.eligJdMode === "url") {
      if (!url) { setStatus(status, "error", "Paste a job URL, or switch to Paste JD / Upload JD."); return; }
    } else if (state.eligJdMode === "text") {
      if (jdText.length < 40) { setStatus(status, "error", "Paste at least 40 characters of the job description."); return; }
      fd.append("job_text", jdText);
    } else if (state.eligJdMode === "file") {
      if (!state.eligJdFile) { setStatus(status, "error", "Upload a job description file (.pdf, .docx, .doc, or .txt)."); return; }
      fd.append("job_file", state.eligJdFile);
    }

    if (state.resumeMode === "file") {
      if (!state.resumeFile) { setStatus(status, "error", "Attach your resume (.pdf, .docx, .doc, or .txt) or switch to Paste Text."); return; }
      fd.append("resume_file", state.resumeFile);
    } else {
      const rt = $("#resumeText").value.trim();
      if (rt.length < 50) { setStatus(status, "error", "Paste at least 50 characters of your resume."); return; }
      fd.append("resume_text", rt);
    }

    btn.disabled = true; area.innerHTML = "";
    const endPipe = startPipe("eligibility", status, [
      "Reading job description from link or uploaded copy...",
      "Extracting must-have skills, YoE & education requirements...",
      "Benchmarking your resume with Gemini Model...",
    ]);

    try {
      const resp = await fetch("/api/jobs/eligibility", { method: "POST", body: fd });
      if (!resp.ok) throw new Error(await errDetail(resp));
      const data = await resp.json();
      endPipe(true); setStatus(status, null);
      renderEligibility(data);
    } catch (err) {
      endPipe(false);
      const msg = err.message || "Eligibility evaluation failed.";
      if (msg.includes("SCRAPE_BLOCKED:")) {
        setStatus(status, null);
        fb.innerHTML = `
          <span>${esc(msg.replace("SCRAPE_BLOCKED:", "").trim())}</span>
          <div class="fallback-actions">
            <button type="button" class="btn btn-soft" data-efallback="text">Paste JD Text</button>
            <button type="button" class="btn btn-soft" data-efallback="file">Upload JD (PDF/DOCX/DOC/TXT)</button>
          </div>`;
        fb.classList.remove("hidden");
      } else {
        setStatus(status, "error", msg);
      }
    } finally { btn.disabled = false; }
  });

  $("#eligFallbackBanner").addEventListener("click", (e) => {
    const b = e.target.closest("[data-efallback]"); if (!b) return;
    setEligJdMode(b.dataset.efallback);
    if (b.dataset.efallback === "text") $("#eligJobText").focus();
    else $("#eligJdDropzone").scrollIntoView({ behavior: "smooth", block: "center" });
    toast("Your resume is still attached—add the JD and click Evaluate.");
  });

  function renderEligibility(data) {
    const req = data.extracted_requirements, ev = data.evaluation;
    const themes = {
      ELIGIBLE: { b: "b-green", ring: "var(--g-ring)", lbl: "Eligible" },
      PARTIALLY_ELIGIBLE: { b: "b-amber", ring: "var(--a-ring)", lbl: "Partially Eligible" },
      NOT_ELIGIBLE: { b: "b-red", ring: "var(--r-ring)", lbl: "Not Eligible" },
    };
    const th = themes[ev.eligibility_status] || themes.PARTIALLY_ELIGIBLE;
    const tags = (arr, cls, empty) => arr?.length ? `<div class="tag-cloud">${arr.map((s) => `<span class="s-chip ${cls}">${esc(s)}</span>`).join("")}</div>` : `<p class="foot-hint" style="margin:0;">${esc(empty)}</p>`;
    const list = (arr, empty) => arr?.length ? `<ul class="d-list">${arr.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>` : `<p class="foot-hint" style="margin:0;">${esc(empty)}</p>`;

    $("#eligResultsArea").innerHTML = `
      ${data.job_authenticity_warning ? `<div class="warn-bar">${esc(data.job_authenticity_warning)}</div>` : ""}
      <div class="rep-hero">
        <div style="flex:1;">
          <span class="badge ${th.b}">${esc(th.lbl)}</span>
          <span class="badge b-slate" style="margin-left:6px;">JD Source: ${esc(data.input_mode)}</span>
          <h3>${esc(req.job_title)} &mdash; ${esc(req.company_name)}</h3>
          <p>${esc(ev.verdict_summary)}</p>
        </div>
        ${buildGauge(ev.match_score, "ATS Fit", th.ring)}
      </div>
      <div class="rep-grid">
        <div class="spot-card d-card" style="--i:0"><h4>Matched Skills</h4>${tags(ev.matched_skills, "b-green", "No direct skill matches detected.")}</div>
        <div class="spot-card d-card" style="--i:1">
          <h4>Missing Must-Have Skills</h4>${tags(ev.missing_must_have_skills, "b-red", "All must-have skills covered.")}
          ${ev.missing_nice_to_have_skills?.length ? `<h4 style="margin-top:15px;">Nice-to-Have Gaps</h4>${tags(ev.missing_nice_to_have_skills, "b-amber", "")}` : ""}
        </div>
        <div class="spot-card d-card" style="--i:2">
          <h4>Experience &amp; Education Fit</h4>
          <p style="margin:0 0 9px;font-size:.88rem;color:var(--ink-2);"><strong style="color:var(--ink);">Experience:</strong> ${esc(ev.experience_assessment)}</p>
          <p style="margin:0;font-size:.88rem;color:var(--ink-2);"><strong style="color:var(--ink);">Education:</strong> ${esc(ev.education_assessment)}</p>
        </div>
        <div class="spot-card d-card" style="--i:3">
          <h4>Strengths &amp; Blockers</h4>${list(ev.strengths, "No highlighted strengths.")}
          ${ev.gaps_and_blockers?.length ? `<h4 style="margin-top:15px;">Gaps &amp; Blockers</h4>${list(ev.gaps_and_blockers, "")}` : ""}
        </div>
        <div class="spot-card d-card full" style="--i:4"><h4>Actionable Resume Improvement Tips</h4>${list(ev.resume_improvement_tips, "Your resume already aligns well with this posting.")}</div>
      </div>`;
  }

  /* ==================== 4. REFERRALS, ALUMNI & COLD OUTREACH ==================== */
  const savedCollege = load(KEYS.college, "");
  if (savedCollege) {
    $("#searchCollege").value = savedCollege;
    $("#refCollege").value = savedCollege;
  }

  const syncCollege = (val) => {
    save(KEYS.college, val.trim());
    if ($("#searchCollege").value !== val) $("#searchCollege").value = val;
    if ($("#refCollege").value !== val) $("#refCollege").value = val;
  };
  $("#searchCollege").addEventListener("input", (e) => syncCollege(e.target.value));
  $("#refCollege").addEventListener("input", (e) => syncCollege(e.target.value));

  bindAutocomplete({
    input: $("#refCompany"), menu: $("#refCompanyAcMenu"), ghost: $("#refCompanyGhost"),
    kind: "company", fallbackList: FALLBACK_COMPANIES, recentProp: "recentComps", excludeSpecial: true,
    onSelect: (it) => { $("#refCompany").value = it.label; },
  });

  bindAutocomplete({
    input: $("#refRole"), menu: $("#refRoleAcMenu"), ghost: $("#refRoleGhost"),
    kind: "role", fallbackList: FALLBACK_ROLES, recentProp: "recentRoles",
    onSelect: (it) => { $("#refRole").value = it.label; },
  });

  bindAutocomplete({
    input: $("#refLocation"), menu: $("#refLocationAcMenu"), ghost: $("#refLocationGhost"),
    kind: "location", fallbackList: FALLBACK_LOCATIONS,
    onSelect: (it) => { $("#refLocation").value = it.label; },
  });

  $("#referralForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const company = $("#refCompany").value.trim();
    const role = $("#refRole").value.trim();
    const location = $("#refLocation").value.trim() || "India";
    const college = $("#refCollege").value.trim() || null;
    const rawUrl = $("#refJobUrl").value.trim();
    const jobUrl = rawUrl || null;
    const status = $("#refStatus"), area = $("#refResultsArea"), btn = $("#refSubmitBtn");

    if (company.length < 2) {
      setStatus(status, "error", "Enter a target company name (at least 2 characters).");
      $("#refCompany").focus();
      return;
    }

    pushRecent("recentComps", KEYS.comps, company);
    if (role) pushRecent("recentRoles", KEYS.roles, role);
    if (college) save(KEYS.college, college);

    btn.disabled = true;
    area.innerHTML = `<div class="skel-grid">${'<div class="skel-card"></div>'.repeat(4)}</div>`;
    const endPipe = startPipe("referrals", status, [
      `Searching LinkedIn profiles at ${company} (alumni, employees, HR, tech leaders)...`,
      `Scanning live LinkedIn referral & hiring posts for ${company}...`,
      "Drafting tailored referral DM & cold email templates with Gemini Model...",
    ]);

    try {
      const resp = await fetch("/api/referrals/find", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          company, role, location, college,
          job_url: jobUrl,
          max_per_category: Number($("#refMaxPerCat").value),
          generate_templates: $("#refGenTemplates").checked,
        }),
      });
      if (!resp.ok) throw new Error(await errDetail(resp));
      const data = await resp.json();
      endPipe(true); setStatus(status, null);
      renderReferrals(data);
    } catch (err) {
      endPipe(false); area.innerHTML = "";
      setStatus(status, "error", err.message || "Referral discovery failed.");
    } finally { btn.disabled = false; }
  });

  function renderProfileGroup(title, badgeCls, profiles, emptyHint, quickSearchUrl) {
    const cards = profiles.length
      ? `<div class="people-grid">${profiles.map((p, i) => `
          <article class="spot-card person-card" style="--i:${i}">
            <div>
              <div class="person-top">
                <div class="j-who">
                  <span class="avatar" style="${avatarStyle(p.name)}">${esc((p.name || "?")[0].toUpperCase())}</span>
                  <div>
                    <h5 class="person-name">${esc(p.name)}</h5>
                    <div class="person-role">${esc(p.headline || "LinkedIn Profile")}</div>
                  </div>
                </div>
                <span class="badge ${badgeCls}">${esc(p.category.replace("_", " "))}</span>
              </div>
              ${p.snippet ? `<p class="person-snip" style="margin-top:9px;">${esc(p.snippet)}</p>` : ""}
            </div>
            <div class="person-foot">
              <span class="foot-hint" style="font-family:'JetBrains Mono',monospace;font-size:.7rem;">linkedin.com/in</span>
              <a class="btn btn-soft" href="${esc(safeHref(p.profile_url))}" target="_blank" rel="noopener noreferrer">Open LinkedIn Profile &nearr;</a>
            </div>
          </article>`).join("")}</div>`
      : `<div class="empty-box" style="padding:22px;"><p style="margin:0 0 10px;">${esc(emptyHint)}</p>${
          quickSearchUrl ? `<a class="btn btn-soft" href="${esc(safeHref(quickSearchUrl))}" target="_blank" rel="noopener noreferrer">Open Direct LinkedIn Search &nearr;</a>` : ""
        }</div>`;

    return `
      <div class="people-section">
        <div class="people-sec-head">
          <h4>${esc(title)} <span class="badge b-slate">${profiles.length}</span></h4>
          ${quickSearchUrl ? `<a class="ref-link-pill" href="${esc(safeHref(quickSearchUrl))}" target="_blank" rel="noopener noreferrer">See all on LinkedIn &nearr;</a>` : ""}
        </div>
        ${cards}
      </div>`;
  }

  function renderReferrals(data) {
    const qlByCat = Object.fromEntries((data.quick_links || []).map((q) => [q.category, q.url]));
    state.copyBuffers = [];

    const registerCopy = (txt) => {
      const idx = state.copyBuffers.length;
      state.copyBuffers.push(txt);
      return idx;
    };

    const launchpad = `
      <div class="launchpad-card">
        <div class="launchpad-head">
          <h3>Direct LinkedIn Search Shortcuts &mdash; ${esc(data.company)}</h3>
          <span class="foot-hint">Opens inside your logged-in LinkedIn session</span>
        </div>
        <div class="launchpad-links">
          ${(data.quick_links || [])
            .map((q) => `<a class="ref-link-pill cat-${esc(q.category)}" href="${esc(safeHref(q.url))}" target="_blank" rel="noopener noreferrer" style="padding:7px 13px;font-size:.8rem;">${esc(q.label)} &nearr;</a>`)
            .join("")}
        </div>
      </div>`;

    const alumniHtml = data.college
      ? renderProfileGroup(
          `College Alumni at ${data.company} (${data.college})`,
          "b-green",
          data.alumni || [],
          `No public alumni profiles indexed for "${data.college}" at ${data.company}—open LinkedIn directly for full logged-in results.`,
          qlByCat.alumni
        )
      : "";

    const postsHtml = `
      <div class="people-section">
        <div class="people-sec-head">
          <h4>Live LinkedIn Referral &amp; Hiring Posts <span class="badge b-slate">${(data.referral_posts || []).length}</span></h4>
          ${qlByCat.referral_post ? `<a class="ref-link-pill cat-referral_post" href="${esc(safeHref(qlByCat.referral_post))}" target="_blank" rel="noopener noreferrer">Latest Referral Posts on LinkedIn &nearr;</a>` : ""}
        </div>
        ${
          data.referral_posts?.length
            ? `<div class="people-grid">${data.referral_posts.map((post, i) => `
                <article class="spot-card person-card" style="--i:${i}">
                  <div>
                    <h5 class="person-name">${esc(post.title)}</h5>
                    ${post.snippet ? `<p class="person-snip" style="margin-top:6px;">${esc(post.snippet)}</p>` : ""}
                  </div>
                  <div class="person-foot">
                    <span class="badge b-blue-pill">Referral Post</span>
                    <a class="btn btn-soft" href="${esc(safeHref(post.post_url))}" target="_blank" rel="noopener noreferrer">Open Post &nearr;</a>
                  </div>
                </article>`).join("")}</div>`
            : `<div class="empty-box" style="padding:20px;"><p style="margin:0;">No indexed referral posts found right now—use the "Latest Referral Posts on LinkedIn" button above.</p></div>`
        }
      </div>`;

    const tpl = data.outreach_templates;
    let templatesHtml = "";
    if (tpl) {
      const dmIdx = registerCopy(tpl.alumni_referral_dm);
      const recIdx = registerCopy(`Subject: ${tpl.recruiter_cold_email_subject}\n\n${tpl.recruiter_cold_email_body}`);
      const leadIdx = registerCopy(`Subject: ${tpl.tech_leader_cold_email_subject}\n\n${tpl.tech_leader_cold_email_body}`);
      templatesHtml = `
        <div class="people-section">
          <div class="people-sec-head"><h4>AI-Drafted Referral DM &amp; Cold Emails</h4></div>
          <div class="rep-grid">
            <div class="spot-card template-card full">
              <div class="template-head">
                <h4>LinkedIn Referral DM (Alumni / Employee)</h4>
                <button type="button" class="btn btn-soft" data-copy-idx="${dmIdx}">Copy DM</button>
              </div>
              <pre class="template-body">${esc(tpl.alumni_referral_dm)}</pre>
            </div>
            <div class="spot-card template-card">
              <div class="template-head">
                <h4>HR / Tech Recruiter Cold Email</h4>
                <button type="button" class="btn btn-soft" data-copy-idx="${recIdx}">Copy Email</button>
              </div>
              <div class="template-subj">Subject: ${esc(tpl.recruiter_cold_email_subject)}</div>
              <pre class="template-body">${esc(tpl.recruiter_cold_email_body)}</pre>
            </div>
            <div class="spot-card template-card">
              <div class="template-head">
                <h4>Tech Leader / Hiring Manager Cold Email</h4>
                <button type="button" class="btn btn-soft" data-copy-idx="${leadIdx}">Copy Email</button>
              </div>
              <div class="template-subj">Subject: ${esc(tpl.tech_leader_cold_email_subject)}</div>
              <pre class="template-body">${esc(tpl.tech_leader_cold_email_body)}</pre>
            </div>
          </div>
        </div>`;
    }

    $("#refResultsArea").innerHTML =
      launchpad +
      alumniHtml +
      renderProfileGroup(`Employees at ${data.company} (Ask for Referral)`, "b-blue-pill", data.employees || [], "No public employee profiles indexed—use the LinkedIn shortcut above.", qlByCat.employee) +
      renderProfileGroup(`HR, Talent & Tech Recruiters at ${data.company}`, "b-amber", data.recruiters || [], "No public recruiter profiles indexed—use the LinkedIn shortcut above.", qlByCat.recruiter) +
      renderProfileGroup(`Tech Leaders & Hiring Managers at ${data.company}`, "b-green", data.tech_leaders || [], "No public tech leader profiles indexed—use the LinkedIn shortcut above.", qlByCat.tech_leader) +
      postsHtml +
      templatesHtml;
  }

  $("#refResultsArea").addEventListener("click", async (e) => {
    const btn = e.target.closest("[data-copy-idx]");
    if (!btn) return;
    const text = state.copyBuffers[Number(btn.dataset.copyIdx)];
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      toast("Copied outreach template to clipboard");
    } catch {
      toast("Clipboard blocked—select and copy manually");
    }
  });

  /* ==================== HEALTH & INIT ==================== */
  async function checkHealth() {
    const pill = $("#healthPill"), txt = $("#healthText");
    try {
      const r = await fetch("/api/health");
      if (!r.ok) throw new Error();
      await r.json();
      pill.classList.remove("offline"); pill.classList.add("online");
      txt.textContent = "Gemini Model";
    } catch {
      pill.classList.remove("online"); pill.classList.add("offline");
      txt.textContent = "API Offline";
    }
  }

  syncSavedCount();
  checkHealth();
  requestAnimationFrame(moveSlider);
})();