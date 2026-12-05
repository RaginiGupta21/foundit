/* Shared helpers for every page: API client, token storage, UI components. Needs icons.js first. */
const F = (() => {
  const LS_ITEMS = "foundit.items", LS_CLAIMS = "foundit.claims";
  const CAT = {"Phone": ["smartphone", 250], "Wallet": ["wallet", 35], "Keys": ["key-round", 48], "Bag": ["backpack", 170],
               "ID/Documents": ["id-card", 215], "Bottle": ["cup-soda", 195], "Earphones": ["headphones", 330],
               "Clothing": ["shirt", 280], "Books/Stationery": ["book-open", 150], "Other": ["package", 25]};
  const STATUS_LABEL = {open: "Open", claim_pending: "Claim pending", matched: "Matched", returned: "Returned", closed: "Closed", expired: "Expired"};
  const SIGNALS = {text: ["Description", "file-text"], image: ["Photo", "image"], category: ["Category", "tag"], location: ["Place", "map-pin"], date: ["Date", "calendar"]};

  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const qs = new URLSearchParams(location.search);
  const reduceMotion = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const icon = (name, size = 18, cls = "") =>
    `<svg class="i ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICON_PATHS[name] || ""}</svg>`;
  /* static HTML can say <i data-i="search" data-s="18"></i>; this swaps it for the inline SVG */
  const hydrate = (root = document) => $$("[data-i]", root).forEach(el => { el.outerHTML = icon(el.dataset.i, Number(el.dataset.s) || 18, el.dataset.c || ""); });
  const catTile = (cat, size = 28) => { const [ic, h] = CAT[cat] || CAT.Other; return `<div class="cat-tile" style="--h:${h}">${icon(ic, size)}</div>`; };

  // ---- API ---------------------------------------------------------------------------------------
  async function api(path, {method = "GET", json, form, headers = {}} = {}) {
    const opts = {method, headers: {...headers}};
    if (json !== undefined) { opts.body = JSON.stringify(json); opts.headers["Content-Type"] = "application/json"; }
    if (form) opts.body = form;
    let res;
    try { res = await fetch(path, opts); } catch (e) { throw new Error("Cannot reach the server. Check your connection."); }
    let data = null;
    if ((res.headers.get("content-type") || "").includes("json")) data = await res.json();
    if (!res.ok) {
      let msg = data && data.detail;
      if (Array.isArray(msg)) msg = msg.map(m => (m.loc ? m.loc.slice(-1)[0] + ": " : "") + m.msg).join("; ");
      throw new Error(msg || `Request failed (${res.status})`);
    }
    return data;
  }

  // ---- tokens kept in this browser only ----------------------------------------------------------
  const read = k => { try { return JSON.parse(localStorage.getItem(k) || "[]"); } catch { return []; } };
  const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
  const myItems = () => read(LS_ITEMS), myClaims = () => read(LS_CLAIMS);
  const saveItem = rec => write(LS_ITEMS, [rec, ...myItems().filter(i => i.id !== rec.id)]);
  const saveClaim = rec => write(LS_CLAIMS, [rec, ...myClaims().filter(c => c.id !== rec.id)]);
  const forgetItem = id => write(LS_ITEMS, myItems().filter(i => i.id !== id));
  const tokenFor = id => (myItems().find(i => i.id === Number(id)) || {}).token || null;
  const claimTokenFor = id => (myClaims().find(c => c.id === Number(id)) || {}).token || null;
  const authHeaders = id => { const t = tokenFor(id); return t ? {"X-Manage-Token": t} : {}; };
  let _meta; const meta = () => (_meta ||= api("/api/meta"));

  // ---- formatting --------------------------------------------------------------------------------
  const fmtDate = s => new Date(s).toLocaleDateString(undefined, {day: "numeric", month: "short", year: "numeric"});
  function ago(s) {
    const d = (Date.now() - new Date(s + (s.endsWith("Z") ? "" : "Z")).getTime()) / 1000;
    if (d < 90) return "just now"; if (d < 3600) return Math.round(d / 60) + " min ago";
    if (d < 86400) return Math.round(d / 3600) + " h ago"; return Math.round(d / 86400) + " d ago";
  }
  const pct = v => (v === null || v === undefined) ? "n/a" : Math.round(v * 100) + "%";
  const kindBadge = k => `<span class="badge b-${k}">${k}</span>`;
  const statusBadge = s => `<span class="badge s-${s}">${STATUS_LABEL[s] || s}</span>`;

  // ---- components --------------------------------------------------------------------------------
  const media = (it, size = 44) => it.thumb_url
    ? `<img loading="lazy" alt="Photo of ${esc(it.title)}" src="${esc(it.thumb_url)}">` : catTile(it.category, size);

  function itemCard(it) {
    return `<a class="icard" href="/item.html?id=${it.id}">
      <div class="icard-media">${media(it, 52)}<div class="icard-kind">${kindBadge(it.kind)}</div></div>
      <div class="icard-body"><div class="icard-title">${esc(it.title)}</div>
        <div class="icard-meta"><span>${icon("map-pin", 14)}${esc(it.zone_name)}</span><span>${icon("calendar", 14)}${fmtDate(it.event_date)}</span></div>
        <div class="icard-foot"><span class="row" style="gap:6px">${statusBadge(it.status)}${it.is_demo ? '<span class="pill" style="padding:2px 8px;font-size:.72rem">Practice</span>' : ""}</span><span class="small muted">${ago(it.created_at)}</span></div></div></a>`;
  }
  const skeletonCards = (n = 4) => Array.from({length: n}, () =>
    `<div class="skel-card" aria-hidden="true"><div class="skel" style="aspect-ratio:4/3"></div><div style="padding:16px;display:grid;gap:10px"><div class="skel" style="height:16px;width:80%"></div><div class="skel" style="height:12px;width:55%"></div><div class="skel" style="height:12px;width:40%"></div></div></div>`).join("");
  const empty = (ic, title, text, actions = "") =>
    `<div class="empty"><div class="ico">${icon(ic, 30)}</div><h3>${esc(title)}</h3><p>${text}</p>${actions}</div>`;

  function ring(p, size = 92) {
    const r = 40, c = 2 * Math.PI * r;
    return `<div class="ring" role="img" aria-label="${Math.round(p * 100)} percent match" style="width:${size}px;height:${size}px"><svg viewBox="0 0 100 100" width="${size}" height="${size}" aria-hidden="true">
      <circle class="bg" cx="50" cy="50" r="${r}" fill="none" stroke-width="9"/>
      <circle class="fg" cx="50" cy="50" r="${r}" fill="none" stroke-width="9" stroke-dasharray="${c}" stroke-dashoffset="${c}" data-off="${c * (1 - p)}"/></svg>
      <big aria-hidden="true" style="font-size:${Math.round(size * 0.27)}px">${Math.round(p * 100)}<small>%</small></big></div>`;
  }
  function scoreBars(b, used = {}) {
    return `<div class="bars">` + Object.keys(SIGNALS).map(k => {
      const [label, ic] = SIGNALS[k], v = b[k];
      if (v === null || v === undefined)
        return `<div class="bar na" role="img" aria-label="${label}: no photo to compare"><span>${label}</span><div class="track2"></div><span>no photo</span></div>`;
      const w = used[k] ? ` title="This signal carries ${Math.round(used[k] * 100)}% of the total score"` : "";
      return `<div class="bar" role="img" aria-label="${label}: ${Math.round(v * 100)} percent similar"${w}><span>${label}</span><div class="track2"><div class="fill" style="width:0" data-w="${Math.round(v * 100)}"></div></div><span>${Math.round(v * 100)}%</span></div>`;
    }).join("") + `</div>`;
  }
  /* fill rings / bars after they are in the DOM so they animate */
  function animate(root = document) {
    const go = () => { $$(".ring .fg[data-off]", root).forEach(c => c.style.strokeDashoffset = c.dataset.off); $$(".fill[data-w]", root).forEach(f => f.style.width = f.dataset.w + "%"); };
    if (reduceMotion()) go(); else requestAnimationFrame(() => requestAnimationFrame(go));
  }
  function countUp(el, to, {suffix = "", decimals = 0} = {}) {
    if (to === null || to === undefined || isNaN(to)) { el.textContent = "-"; return; }
    if (reduceMotion()) { el.textContent = to.toFixed(decimals) + suffix; return; }
    const t0 = performance.now(), dur = 900;
    const tick = t => { const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3); el.textContent = (to * e).toFixed(decimals) + suffix; if (k < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }
  function toast(msg, type = "") {
    let box = $("#toasts");
    if (!box) { box = document.createElement("div"); box.id = "toasts"; box.setAttribute("role", "status"); box.setAttribute("aria-live", "polite"); document.body.appendChild(box); }
    const t = document.createElement("div");
    t.className = "toast " + type; t.innerHTML = icon(type === "err" ? "circle-alert" : type === "ok" ? "circle-check" : "info", 18) + `<span>${esc(msg)}</span>`;
    box.appendChild(t); setTimeout(() => t.remove(), 4800);
  }
  const copyText = async text => { try { await navigator.clipboard.writeText(text); toast("Copied to clipboard", "ok"); } catch { toast("Select the text and copy it manually"); } };

  // ---- theme -------------------------------------------------------------------------------------
  const theme = () => document.documentElement.getAttribute("data-theme") || "light";
  function setTheme(t) {
    document.documentElement.setAttribute("data-theme", t);
    try { localStorage.setItem("foundit.theme", t); } catch {}
    const b = $("#theme-btn"); if (b) { b.innerHTML = icon(t === "dark" ? "sun" : "moon", 18); b.setAttribute("aria-label", t === "dark" ? "Switch to light theme" : "Switch to dark theme"); }
    window.dispatchEvent(new CustomEvent("foundit:theme", {detail: t}));
  }

  // ---- layout: top bar + footer ------------------------------------------------------------------
  const LOGO = `<svg width="34" height="34" viewBox="0 0 32 32" aria-hidden="true"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#6366f1"/><stop offset="1" stop-color="#8b5cf6"/></linearGradient></defs><rect width="32" height="32" rx="9" fill="url(#lg)"/><circle cx="14" cy="14" r="6.5" fill="none" stroke="#fff" stroke-width="2.4"/><path d="M19 19l5.5 5.5" stroke="#fff" stroke-width="2.6" stroke-linecap="round"/><path d="M11.3 14.2l2 2 3.6-4" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  function nav(active) {
    const links = [["home", "/", "Home", "layout-dashboard"], ["browse", "/browse.html", "Browse", "search"], ["my", "/my.html", "My reports", "clipboard-check"],
                   ["dashboard", "/dashboard.html", "Analytics", "chart-column"], ["guide", "/guide.html", "Guide", "book-open"], ["about", "/about.html", "About", "info"]];
    document.body.insertAdjacentHTML("afterbegin", `
      <svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><linearGradient id="ringgrad" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#818cf8"/><stop offset="1" stop-color="#7c3aed"/></linearGradient></defs></svg>
      <a class="skip-link" href="#main">Skip to content</a>
      <header class="topbar" id="topbar"><div class="container topbar-in">
        <a class="brand" href="/" aria-label="FoundIt - home">${LOGO}<span>Found<b>It</b></span></a>
        <nav class="nav-links" id="nav-links" aria-label="Main">${links.map(([k, h, t, ic]) => `<a class="nav-link" href="${h}"${k === active ? ' aria-current="page"' : ""}>${icon(ic, 17)}${t}</a>`).join("")}</nav>
        <div class="nav-actions">
          <button class="icon-btn" id="help-btn" type="button" aria-label="Help: take a tour of this page" title="Take a tour of this page">${icon("circle-help", 18)}</button>
          <button class="icon-btn" id="theme-btn" type="button"></button>
          <a class="btn sm" href="/report.html?kind=lost">${icon("plus", 16)}Report an item</a>
          <button class="icon-btn nav-toggle" id="nav-toggle" type="button" aria-label="Open menu" aria-expanded="false" aria-controls="nav-links">${icon("menu", 20)}</button>
        </div></div></header>`);
    document.body.insertAdjacentHTML("beforeend", `<footer class="site-footer"><div class="container">
      <div class="foot-grid">
        <div><a class="brand" href="/" style="margin-bottom:10px">${LOGO}<span>Found<b>It</b></span></a><p style="max-width:300px">A community lost-and-found network that ranks likely matches and explains every score - with privacy built in.</p></div>
        <div><h4>Use it</h4><a href="/report.html?kind=lost">Report a lost item</a><a href="/report.html?kind=found">Report a found item</a><a href="/browse.html">Browse reports</a><a href="/my.html">My reports</a></div>
        <div><h4>Learn</h4><a href="/guide.html">User guide</a><a href="/guide.html#demo">2-minute demo</a><a href="/about.html">How matching works</a><a href="/about.html#privacy">Privacy &amp; safety</a><a href="/dashboard.html">Community analytics</a></div>
        <div><h4>Project</h4><a href="/docs">API documentation</a><a href="/admin.html">Admin</a><a href="/about.html#feedback">Give feedback</a></div>
      </div>
      <div class="foot-bottom"><span>FoundIt - a Data Science community project</span><span>No accounts. Contact details stay private until an owner is verified.</span></div></div></footer>`);
    hydrate();
    $("#help-btn").addEventListener("click", () => (typeof Tour !== "undefined" ? Tour.startCurrent() : (location.href = "/guide.html")));
    const tb = $("#theme-btn"); tb.addEventListener("click", () => setTheme(theme() === "dark" ? "light" : "dark")); setTheme(theme());
    const tg = $("#nav-toggle");
    tg.addEventListener("click", () => { const o = $("#topbar").classList.toggle("open"); tg.setAttribute("aria-expanded", o); tg.setAttribute("aria-label", o ? "Close menu" : "Open menu"); });
    document.addEventListener("keydown", e => { if (e.key === "Escape" && $("#topbar").classList.contains("open")) { $("#topbar").classList.remove("open"); tg.setAttribute("aria-expanded", "false"); tg.focus(); } });
  }

  /* "?" popover: F.help("id", "text") -> accessible disclosure button; closes on outside click / Escape */
  const help = (id, text) => `<span class="help-wrap"><button type="button" class="help-btn" aria-label="What does this mean?" aria-expanded="false" aria-controls="${id}">${icon("circle-help", 16)}</button><span class="help-pop" id="${id}" role="note" hidden>${text}</span></span>`;
  document.addEventListener("click", e => {
    const b = e.target.closest(".help-btn");
    $$(".help-btn[aria-expanded=true]").forEach(x => { if (x !== b) { x.setAttribute("aria-expanded", "false"); document.getElementById(x.getAttribute("aria-controls")).hidden = true; } });
    if (b) { const pop = document.getElementById(b.getAttribute("aria-controls")), open = pop.hidden; pop.hidden = !open; b.setAttribute("aria-expanded", open); }
  });
  document.addEventListener("keydown", e => { if (e.key === "Escape") $$(".help-btn[aria-expanded=true]").forEach(x => { x.setAttribute("aria-expanded", "false"); document.getElementById(x.getAttribute("aria-controls")).hidden = true; x.focus(); }); });

  /* "Demo mission": which steps of the guided demo this browser has completed */
  const MISSION_KEY = "foundit.mission";
  const mission = {
    get: () => { try { return JSON.parse(localStorage.getItem(MISSION_KEY) || "{}"); } catch { return {}; } },
    mark: k => { const m = mission.get(); if (!m[k]) { m[k] = true; try { localStorage.setItem(MISSION_KEY, JSON.stringify(m)); } catch {} } },
    reset: () => { try { localStorage.removeItem(MISSION_KEY); } catch {} },
  };

  async function download(path, filename, headers) {
    const res = await fetch(path, {headers});
    if (!res.ok) throw new Error("Download failed");
    const url = URL.createObjectURL(await res.blob());
    const a = Object.assign(document.createElement("a"), {href: url, download: filename});
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
  }
  function fillSelect(sel, options, {all, selected} = {}) {
    sel.innerHTML = (all ? `<option value="">${esc(all)}</option>` : "") +
      options.map(o => `<option value="${esc(o.value)}"${String(o.value) === String(selected) ? " selected" : ""}>${esc(o.label)}</option>`).join("");
  }

  return {api, esc, $, $$, qs, icon, hydrate, catTile, CAT, myItems, myClaims, saveItem, saveClaim, forgetItem, tokenFor, claimTokenFor, authHeaders, meta,
          fmtDate, ago, pct, kindBadge, statusBadge, media, itemCard, skeletonCards, empty, ring, scoreBars, animate, countUp, toast, copyText,
          theme, setTheme, nav, help, mission, download, fillSelect, STATUS_LABEL, SIGNALS};
})();
