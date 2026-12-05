/* Lightweight guided tour (no dependencies): spotlight + step card, keyboard accessible,
   focus is trapped while open and restored on close. Needs api.js (F). */
const Tour = (() => {
  const OFF = "foundit.tour.off";
  const seenKey = id => `foundit.tour.${id}`;
  const store = {get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} }};
  const isOff = () => store.get(OFF) === "1";
  const visible = el => !!el && !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  let current = null;        // {id, steps} registered by the page
  let active = null;         // running tour state

  function register(id, steps, {banner = true, text = "New here? Take a 30-second tour of this page."} = {}) {
    current = {id, steps};
    if (banner && !isOff() && !store.get(seenKey(id))) tipBar(id, text);
  }
  function tipBar(id, text) {
    const host = F.$("main .container"); if (!host) return;
    const el = document.createElement("div"); el.className = "tipbar"; el.setAttribute("role", "region"); el.setAttribute("aria-label", "Page tour");
    el.innerHTML = `${F.icon("lightbulb", 18)}<span class="grow">${F.esc(text)}</span><button class="btn sm" type="button" data-go>Show me around</button><button class="btn ghost sm" type="button" data-no>Dismiss</button>`;
    host.prepend(el);
    F.$("[data-go]", el).addEventListener("click", () => { el.remove(); start(current.steps, {id})});
    F.$("[data-no]", el).addEventListener("click", () => { store.set(seenKey(id), "1"); el.remove(); });
  }

  function start(rawSteps, {id = (current && current.id) || "tour", onEnd} = {}) {
    if (active) stop(false);
    const steps = rawSteps.filter(s => !s.target || !s.optional || visible(F.$(s.target)));
    if (!steps.length) return;
    const root = document.createElement("div"); root.className = "tour-root";
    root.innerHTML = `<div class="tour-dim"></div><div class="tour-spot" style="display:none"></div>
      <div class="tour-card" role="dialog" aria-modal="true" aria-labelledby="tour-title" aria-describedby="tour-body" tabindex="-1">
        <div class="tour-top"><span class="tour-count" id="tour-count"></span><button class="tour-x" type="button" aria-label="Close tour">${F.icon("x", 18)}</button></div>
        <h3 id="tour-title"></h3><p id="tour-body"></p><div class="tour-dots" aria-hidden="true"></div>
        <div class="tour-actions"><button class="tour-skip" type="button">Skip tour</button><button class="btn secondary sm" type="button" data-back>Back</button><button class="btn sm" type="button" data-next></button></div>
      </div><div class="sr-only" role="status" aria-live="polite" id="tour-live"></div>`;
    document.body.appendChild(root);
    active = {root, steps, i: 0, id, onEnd, opener: document.activeElement};
    const card = F.$(".tour-card", root);
    F.$(".tour-x", root).addEventListener("click", () => stop(true));
    F.$(".tour-skip", root).addEventListener("click", () => stop(true));
    F.$("[data-back]", root).addEventListener("click", () => go(active.i - 1));
    F.$("[data-next]", root).addEventListener("click", () => active.i === active.steps.length - 1 ? stop(true) : go(active.i + 1));
    active.onKey = e => {
      if (e.key === "Escape") { e.preventDefault(); stop(true); }
      else if (e.key === "ArrowRight") { e.preventDefault(); F.$("[data-next]", root).click(); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); if (active.i > 0) go(active.i - 1); }
      else if (e.key === "Tab") {                                   // focus trap
        const f = [...card.querySelectorAll("button:not([disabled])")].filter(visible); if (!f.length) return;
        const first = f[0], last = f[f.length - 1];
        if (e.shiftKey && (document.activeElement === first || document.activeElement === card)) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    active.onResize = () => place();
    document.addEventListener("keydown", active.onKey, true);
    window.addEventListener("resize", active.onResize); window.addEventListener("scroll", active.onResize, true);
    go(0);
  }

  function go(i) {
    const a = active; if (!a) return;
    a.i = Math.max(0, Math.min(a.steps.length - 1, i));
    const s = a.steps[a.i], root = a.root;
    F.$("#tour-count", root).textContent = `Step ${a.i + 1} of ${a.steps.length}`;
    F.$("#tour-title", root).textContent = s.title; F.$("#tour-body", root).innerHTML = s.body;
    F.$(".tour-dots", root).innerHTML = a.steps.map((_, k) => `<i class="${k === a.i ? "on" : ""}"></i>`).join("");
    F.$("[data-back]", root).style.visibility = a.i === 0 ? "hidden" : "visible";
    F.$("[data-next]", root).innerHTML = a.i === a.steps.length - 1 ? `Done ${F.icon("check", 15)}` : `Next ${F.icon("arrow-right", 15)}`;
    F.$("#tour-live", root).textContent = `Step ${a.i + 1} of ${a.steps.length}: ${s.title}`;
    const t = s.target ? F.$(s.target) : null;
    if (t && visible(t)) {
      // keep the target clear of the card: on phones the card is docked at the bottom, so the target must sit in the upper part
      const r = t.getBoundingClientRect(), mobile = innerWidth <= 760;
      const limit = mobile ? innerHeight - F.$(".tour-card", root).offsetHeight - 28 : innerHeight - 20;
      if (r.top < 80 || r.bottom > limit) window.scrollBy({top: r.top - (mobile ? 90 : innerHeight * 0.25), behavior: "instant"});
    }
    place();
    F.$("[data-next]", root).focus({preventScroll: true});
  }

  function place() {
    const a = active; if (!a) return;
    const s = a.steps[a.i], root = a.root, spot = F.$(".tour-spot", root), dim = F.$(".tour-dim", root), card = F.$(".tour-card", root);
    const t = s.target ? F.$(s.target) : null, has = t && visible(t);
    dim.style.display = has ? "none" : "block"; spot.style.display = has ? "block" : "none";
    const vw = innerWidth, vh = innerHeight, cw = card.offsetWidth, ch = card.offsetHeight, pad = 8;
    if (!has) { card.style.left = Math.max(12, (vw - cw) / 2) + "px"; card.style.top = Math.max(12, (vh - ch) / 2) + "px"; return; }
    const r = t.getBoundingClientRect();
    Object.assign(spot.style, {left: r.left - pad + "px", top: r.top - pad + "px", width: r.width + pad * 2 + "px", height: r.height + pad * 2 + "px"});
    let top;
    if (r.bottom + pad + 14 + ch < vh) top = r.bottom + pad + 14;
    else if (r.top - pad - 14 - ch > 0) top = r.top - pad - 14 - ch;
    else top = Math.max(12, vh - ch - 12);                         // no room above/below: dock near the bottom
    let left = Math.min(Math.max(12, r.left + r.width / 2 - cw / 2), vw - cw - 12);
    card.style.top = top + "px"; card.style.left = left + "px";
  }

  function stop(markSeen) {
    const a = active; if (!a) return;
    document.removeEventListener("keydown", a.onKey, true);
    window.removeEventListener("resize", a.onResize); window.removeEventListener("scroll", a.onResize, true);
    a.root.remove(); active = null;
    if (markSeen) store.set(seenKey(a.id), "1");
    if (a.opener && a.opener.focus && document.contains(a.opener)) a.opener.focus({preventScroll: true});
    if (a.onEnd) a.onEnd();
  }

  /* ---- welcome dialog (home page, first visit) ------------------------------------------------ */
  function welcome({onTour} = {}) {
    if (isOff() || store.get(seenKey("welcome"))) return;
    const d = document.createElement("dialog"); d.className = "welcome"; d.setAttribute("aria-labelledby", "wl-title");
    d.innerHTML = `<div class="mark">${F.icon("sparkles", 34)}</div><h2 id="wl-title">Welcome to FoundIt</h2>
      <p class="lead">Lost or found something on campus? FoundIt ranks likely matches and shows you why. What would you like to do?</p>
      <div class="welcome-opts">
        <a class="welcome-opt" href="/report.html?kind=lost"><div class="ico">${F.icon("search", 20)}</div><strong>I lost something</strong><span>Report it and see matches</span></a>
        <a class="welcome-opt" href="/report.html?kind=found"><div class="ico">${F.icon("hand-heart", 20)}</div><strong>I found something</strong><span>Help it get home</span></a>
        <button class="welcome-opt" type="button" data-tour><div class="ico">${F.icon("sparkles", 20)}</div><strong>Show me around</strong><span>A 60-second tour</span></button>
      </div>
      <div class="welcome-foot"><a href="/guide.html#demo" class="linkbtn">Try the 2-minute demo</a><a href="/guide.html" class="linkbtn">Read the guide</a><button class="linkbtn" type="button" data-skip>Skip for now</button><button class="linkbtn" type="button" data-never>Don't show again</button></div>`;
    document.body.appendChild(d);
    const close = () => { store.set(seenKey("welcome"), "1"); d.close(); d.remove(); };
    F.$("[data-tour]", d).addEventListener("click", () => { close(); if (onTour) onTour(); });
    F.$("[data-skip]", d).addEventListener("click", close);
    F.$("[data-never]", d).addEventListener("click", () => { store.set(OFF, "1"); close(); });
    d.addEventListener("cancel", () => store.set(seenKey("welcome"), "1"));
    d.showModal();
  }

  const startCurrent = () => current ? start(current.steps, {id: current.id}) : (location.href = "/guide.html");
  const reset = () => { try { Object.keys(localStorage).filter(k => k.startsWith("foundit.tour.")).forEach(k => localStorage.removeItem(k)); } catch {} };
  return {register, start, startCurrent, welcome, stop, reset, isOff};
})();
