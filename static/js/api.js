/* Shared helpers for every page: API client, token storage, rendering utilities. */
const F = (() => {
  const LS_ITEMS = "foundit.items", LS_CLAIMS = "foundit.claims";
  const EMOJI = {"Phone": "📱", "Wallet": "👛", "Keys": "🔑", "Bag": "🎒", "ID/Documents": "🪪", "Bottle": "🧴",
                 "Earphones": "🎧", "Clothing": "🧥", "Books/Stationery": "📚", "Other": "📦"};
  const STATUS_LABEL = {open: "Open", claim_pending: "Claim pending", matched: "Matched", returned: "Returned",
                        closed: "Closed", expired: "Expired"};
  const SIGNAL_LABEL = {text: "Description", image: "Photo", category: "Category", location: "Place", date: "Date"};

  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const qs = new URLSearchParams(location.search);

  async function api(path, {method = "GET", json, form, headers = {}} = {}) {
    const opts = {method, headers: {...headers}};
    if (json !== undefined) { opts.body = JSON.stringify(json); opts.headers["Content-Type"] = "application/json"; }
    if (form) opts.body = form;
    let res;
    try { res = await fetch(path, opts); } catch (e) { throw new Error("Cannot reach the server. Check your connection."); }
    let data = null;
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("json")) data = await res.json();
    if (!res.ok) {
      let msg = data && data.detail;
      if (Array.isArray(msg)) msg = msg.map(m => (m.loc ? m.loc.slice(-1)[0] + ": " : "") + m.msg).join("; ");
      throw new Error(msg || `Request failed (${res.status})`);
    }
    return data;
  }

  // ---- tokens kept in this browser only --------------------------------------------------------
  const read = k => { try { return JSON.parse(localStorage.getItem(k) || "[]"); } catch { return []; } };
  const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
  const myItems = () => read(LS_ITEMS);
  const myClaims = () => read(LS_CLAIMS);
  function saveItem(rec) { write(LS_ITEMS, [rec, ...myItems().filter(i => i.id !== rec.id)]); }
  function saveClaim(rec) { write(LS_CLAIMS, [rec, ...myClaims().filter(c => c.id !== rec.id)]); }
  function forgetItem(id) { write(LS_ITEMS, myItems().filter(i => i.id !== id)); }
  const tokenFor = id => (myItems().find(i => i.id === Number(id)) || {}).token || null;
  const claimTokenFor = id => (myClaims().find(c => c.id === Number(id)) || {}).token || null;
  const authHeaders = id => { const t = tokenFor(id); return t ? {"X-Manage-Token": t} : {}; };

  let _meta;
  const meta = () => (_meta ||= api("/api/meta"));

  // ---- formatting -----------------------------------------------------------------------------
  const fmtDate = s => new Date(s).toLocaleDateString(undefined, {day: "numeric", month: "short", year: "numeric"});
  function ago(s) {
    const d = (Date.now() - new Date(s + (s.endsWith("Z") ? "" : "Z")).getTime()) / 1000;
    if (d < 90) return "just now"; if (d < 3600) return Math.round(d / 60) + " min ago";
    if (d < 86400) return Math.round(d / 3600) + " h ago"; return Math.round(d / 86400) + " d ago";
  }
  const pct = v => (v === null || v === undefined) ? "n/a" : Math.round(v * 100) + "%";
  const kindBadge = k => `<span class="badge b-${k}">${k}</span>`;
  const statusBadge = s => `<span class="badge s-${s}">${STATUS_LABEL[s] || s}</span>`;
  const pic = (it, thumb = true) => it.thumb_url
    ? `<img loading="lazy" alt="" src="${esc(thumb ? it.thumb_url : it.image_url)}">` : (EMOJI[it.category] || "📦");

  function itemCard(it) {
    return `<a class="icard" href="/item.html?id=${it.id}">
      <div class="pic">${pic(it)}</div>
      <div class="body"><div>${kindBadge(it.kind)} ${statusBadge(it.status)}</div>
        <div class="title">${esc(it.title)}</div>
        <div class="meta">📍 ${esc(it.zone_name)} · ${fmtDate(it.event_date)}</div></div></a>`;
  }

  function scoreBars(breakdown, used = {}) {
    return `<div class="bars">` + ["text", "image", "category", "location", "date"].map(k => {
      const v = breakdown[k];
      if (v === null || v === undefined)
        return `<div class="bar na"><span>${SIGNAL_LABEL[k]}</span><div class="track2"></div><span>no photo</span></div>`;
      const w = used[k] ? ` title="weight ${Math.round(used[k] * 100)}% of the total"` : "";
      return `<div class="bar"${w}><span>${SIGNAL_LABEL[k]}</span><div class="track2"><div class="fill" style="width:${Math.round(v * 100)}%"></div></div><span>${Math.round(v * 100)}%</span></div>`;
    }).join("") + `</div>`;
  }

  function toast(msg, type = "") {
    let box = $("#toasts");
    if (!box) { box = document.createElement("div"); box.id = "toasts"; document.body.appendChild(box); }
    const t = document.createElement("div");
    t.className = "toast " + type; t.textContent = msg; box.appendChild(t);
    setTimeout(() => t.remove(), 4500);
  }

  function nav(active) {
    const links = [["home", "/", "Home"], ["browse", "/browse.html", "Browse"], ["report", "/report.html?kind=lost", "Report"],
                   ["my", "/my.html", "My reports"], ["dashboard", "/dashboard.html", "Dashboard"], ["about", "/about.html", "How it works"]];
    document.body.insertAdjacentHTML("afterbegin", `<header class="nav"><div class="wrap">
      <a class="logo" href="/">🔎 Found<span>It</span></a>
      ${links.map(([k, h, t]) => `<a class="link ${k === active ? "active" : ""}" href="${h}">${t}</a>`).join("")}
    </div></header>`);
    document.body.insertAdjacentHTML("beforeend", `<footer><div class="wrap">FoundIt · a community lost-and-found network ·
      no accounts, your contact details stay private until an owner is verified ·
      <a href="/about.html#privacy">Privacy</a> · <a href="/admin.html">Admin</a></div></footer>`);
  }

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

  return {api, esc, $, $$, qs, myItems, myClaims, saveItem, saveClaim, forgetItem, tokenFor, claimTokenFor, authHeaders, meta,
          fmtDate, ago, pct, kindBadge, statusBadge, pic, itemCard, scoreBars, toast, nav, download, fillSelect, EMOJI, STATUS_LABEL};
})();
