F.nav("report");
const form = F.$("#f"), steps = F.$$("[data-step]"), stepper = F.$$("#stepper li");
let step = 1, kind = F.qs.get("kind") === "found" ? "found" : "lost", photoBlob = null, photoUrl = null, sensitive = new Set(), ZONES = [];
const COLOURS = {black: "#111827", white: "#ffffff", grey: "#9ca3af", silver: "#cbd5e1", blue: "#2563eb", red: "#dc2626", green: "#16a34a", yellow: "#facc15",
                 orange: "#f97316", pink: "#ec4899", purple: "#7c3aed", brown: "#92400e", gold: "#d4a017", multicolour: "conic-gradient(#ef4444,#facc15,#22c55e,#3b82f6,#a855f7,#ef4444)"};
const val = n => { const e = form.querySelector(`[name="${n}"]:not(:disabled)`); return e ? e.value.trim() : ""; };
const setVal = (n, v) => { form.elements[n].value = v; };

function setKind(k) {
  kind = k;
  F.$$("#kindseg button").forEach(b => b.setAttribute("aria-pressed", b.dataset.k === k));
  F.$("#h").textContent = k === "lost" ? "Report a lost item" : "Report a found item";
  F.$("#foundfields").classList.toggle("hidden", k !== "found");
  F.$("#lostfields").classList.toggle("hidden", k === "found");
  F.$("#foundhint").classList.toggle("hidden", k !== "found");
  F.$("#lostphoto").classList.toggle("hidden", k !== "lost");
  // two inputs share the name "reporter_contact": only the visible one is submitted
  F.$$("#foundfields input, #lostfields input").forEach(i => { i.disabled = i.closest("#foundfields") ? k !== "found" : k === "found"; });
  F.$("#datehint").textContent = k === "lost" ? "Roughly when did you last have it?" : "When did you find it?";
  history.replaceState(null, "", `?kind=${k}`);
  preview();
}

function show(n) {
  step = n;
  steps.forEach(s => s.classList.toggle("hidden", Number(s.dataset.step) !== n));
  stepper.forEach((li, i) => { li.classList.toggle("on", i === n - 1); li.classList.toggle("done", i < n - 1); li.toggleAttribute("aria-current", i === n - 1); });
  F.$("#back").style.visibility = n === 1 ? "hidden" : "visible";
  F.$("#next").innerHTML = n === 4 ? `Submit report ${F.icon("check", 17)}` : `Next ${F.icon("arrow-right", 17)}`;
  window.scrollTo({top: 0, behavior: "smooth"});
}

function validate() {
  if (step === 1) {
    if (val("title").length < 3) return "Please give a short title (at least 3 characters).";
    if (!val("category")) return "Please choose a category.";
  }
  if (step === 3) {
    if (!val("zone_id")) return "Please choose a place.";
    if (!val("event_date")) return "Please choose a date.";
    if (val("event_date") > today()) return "The date cannot be in the future.";
  }
  if (step === 4) {
    if (kind === "found") {
      if (val("verification_question").length < 5) return "Add a verification question only the owner could answer.";
      if (val("verification_answer").length < 2) return "Add the correct answer to your question.";
      if (val("reporter_contact").length < 3) return "Add a hand-over contact or location.";
    }
    if (!F.$("#consent").checked) return "Please accept the privacy notice to continue.";
  }
  return null;
}
const today = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };
const shiftDay = n => { const d = new Date(); d.setDate(d.getDate() - n); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };

// ---------------------------------------------------------------- photo handling
async function downscale(file, max = 1280) {
  try {
    const bmp = await createImageBitmap(file, {imageOrientation: "from-image"});
    const r = Math.min(1, max / Math.max(bmp.width, bmp.height));
    const c = document.createElement("canvas");
    c.width = Math.round(bmp.width * r); c.height = Math.round(bmp.height * r);
    c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
    return await new Promise(res => c.toBlob(res, "image/jpeg", 0.85));
  } catch { return file; }
}
async function takePhoto(f) {
  if (!f) return;
  if (!/^image\/(jpeg|png|webp)$/.test(f.type)) { F.toast("Please choose a JPEG, PNG or WebP image.", "err"); return; }
  photoBlob = await downscale(f);
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  photoUrl = URL.createObjectURL(photoBlob);
  F.$("#prev").src = photoUrl; F.$("#prevwrap").classList.remove("hidden"); preview();
}
function clearPhoto() { photoBlob = null; F.$("#file").value = ""; F.$("#prevwrap").classList.add("hidden"); preview(); }
F.$("#file").addEventListener("change", e => takePhoto(e.target.files[0]));
F.$("#rmphoto").addEventListener("click", clearPhoto);
const drop = F.$("#drop");
["dragenter", "dragover"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("drag"); }));
["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("drag"); }));
drop.addEventListener("drop", e => { if (!F.$("#file").disabled) takePhoto(e.dataTransfer.files[0]); });

// ---------------------------------------------------------------- live preview
function preview() {
  const cat = val("category") || "Other", zone = ZONES.find(z => String(z.id) === val("zone_id"));
  const media = photoUrl && !sensitive.has(cat) ? `<img alt="Your photo" src="${photoUrl}">` : F.catTile(cat, 52);
  F.$("#preview-card").innerHTML = `<div class="icard" style="pointer-events:none"><div class="icard-media">${media}<div class="icard-kind">${F.kindBadge(kind)}</div></div>
    <div class="icard-body"><div class="icard-title">${F.esc(val("title")) || '<span class="muted">Your title appears here</span>'}</div>
      <div class="icard-meta"><span>${F.icon("map-pin", 14)}${F.esc(zone ? zone.name : "Choose a place")}</span><span>${F.icon("calendar", 14)}${val("event_date") ? F.fmtDate(val("event_date")) : "Choose a date"}</span></div>
      <div class="icard-foot">${F.statusBadge("open")}<span class="small muted">just now</span></div></div></div>`;
}
form.addEventListener("input", preview);

// ---------------------------------------------------------------- category + colour pickers
function buildPickers(META) {
  F.$("#catgrid").innerHTML = META.categories.map(c => `<button type="button" role="radio" aria-checked="false" class="cat-opt" data-cat="${F.esc(c)}">${F.catTile(c, 22)}<span>${F.esc(c.replace("Books/Stationery", "Books").replace("ID/Documents", "ID / Docs"))}</span></button>`).join("");
  F.$("#catgrid").addEventListener("click", e => {
    const b = e.target.closest(".cat-opt"); if (!b) return;
    F.$$(".cat-opt").forEach(x => x.setAttribute("aria-checked", x === b)); setVal("category", b.dataset.cat);
    const s = sensitive.has(b.dataset.cat);
    F.$("#sensnote").classList.toggle("hidden", !s); F.$("#file").disabled = s; drop.style.opacity = s ? .5 : 1;
    if (s) clearPhoto(); else preview();
  });
  F.$("#swatches").innerHTML = Object.entries(COLOURS).map(([n, c]) =>
    `<button type="button" role="radio" aria-checked="false" class="swatch" data-color="${n}" title="${n}" aria-label="${n}"><span style="background:${c}"></span></button>`).join("");
  F.$("#swatches").addEventListener("click", e => {
    const b = e.target.closest(".swatch"); if (!b) return;
    const same = b.getAttribute("aria-checked") === "true";
    F.$$(".swatch").forEach(x => x.setAttribute("aria-checked", x === b && !same)); setVal("color", same ? "" : b.dataset.color);
  });
}

F.$("#kindseg").addEventListener("click", e => { const b = e.target.closest("button"); if (b) setKind(b.dataset.k); });
F.$("#back").addEventListener("click", () => show(step - 1));
F.$("#next").addEventListener("click", async () => {
  const err = validate();
  if (err) return F.toast(err, "err");
  if (step < 4) return show(step + 1);
  const btn = F.$("#next"); btn.disabled = true; btn.textContent = "Submitting…";
  try {
    const fd = new FormData(form);
    fd.set("kind", kind); fd.delete("image");
    if (photoBlob && !sensitive.has(val("category"))) fd.append("image", photoBlob, "photo.jpg");
    const it = await F.api("/api/items", {method: "POST", form: fd});
    F.saveItem({id: it.id, token: it.manage_token, kind: it.kind, title: it.title});
    finish(it);
  } catch (e) { F.toast(e.message, "err"); btn.disabled = false; btn.innerHTML = `Submit report ${F.icon("check", 17)}`; }
});

function finish(it) {
  F.$("#formview").classList.add("hidden");
  const d = F.$("#done"); d.classList.remove("hidden");
  d.innerHTML = `<div class="card center"><div class="success-mark">${F.icon("party-popper", 36)}</div><h1>Report submitted</h1>
    <p class="muted">We are already looking for matches ${it.kind === "lost" ? "among found items" : "among lost reports"}.</p>
    ${it.image_ignored ? `<div class="notice info" style="text-align:left">${F.icon("lock", 18)}<span>Photos of ID cards and documents are not stored. Matching will use your description.</span></div>` : ""}
    <div class="notice warn" style="text-align:left">${F.icon("key-round", 18)}<span><strong>Your private manage key.</strong> It is saved in this browser. Copy it somewhere safe: it lets you edit, close or delete this report from another device, and we cannot recover it.</span></div>
    <div class="tokenbox">${F.esc(it.manage_token)}</div>
    <div class="row mt-lg" style="justify-content:center"><a class="btn lg" href="/item.html?id=${it.id}">${F.icon("sparkles", 19)} See smart matches</a>
      <button class="btn lg secondary" id="copy" type="button">${F.icon("copy", 18)} Copy key</button><a class="btn lg ghost" href="/my.html">My reports</a></div></div>`;
  F.$("#copy").addEventListener("click", () => F.copyText(it.manage_token));
  window.scrollTo({top: 0});
}

(async () => {
  const META = await F.meta();
  ZONES = META.zones; sensitive = new Set(META.sensitive_categories);
  buildPickers(META);
  F.fillSelect(form.elements.zone_id, ZONES.map(z => ({value: z.id, label: z.name})), {all: "Choose a place…"});
  form.elements.event_date.max = today(); form.elements.event_date.value = today();
  F.$("#quickdates").innerHTML = [["Today", 0], ["Yesterday", 1], ["2 days ago", 2], ["Last week", 7]].map(([t, n]) => `<button type="button" class="pill" data-d="${n}" style="border:0;cursor:pointer">${t}</button>`).join("");
  F.$("#quickdates").addEventListener("click", e => { const b = e.target.closest("[data-d]"); if (b) { setVal("event_date", shiftDay(Number(b.dataset.d))); preview(); } });
  F.$("#exp").textContent = META.expiry_days;
  setKind(kind); show(1); preview();
})();
