F.nav("report");
const form = F.$("#f"), steps = F.$$("[data-step]"), bars = F.$$("#progress i");
let step = 1, kind = F.qs.get("kind") === "found" ? "found" : "lost", photoBlob = null, sensitive = new Set();
const COLOURS = ["black", "white", "grey", "silver", "blue", "red", "green", "yellow", "orange", "pink", "purple", "brown", "gold", "multicolour"];

function setKind(k) {
  kind = k;
  F.$$("#kindseg button").forEach(b => b.classList.toggle("on", b.dataset.k === k));
  F.$("#h").textContent = k === "lost" ? "Report a lost item" : "Report a found item";
  F.$("#foundfields").classList.toggle("hidden", k !== "found");
  F.$("#lostfields").classList.toggle("hidden", k === "found");
  F.$("#foundhint").classList.toggle("hidden", k !== "found");
  F.$("#lostphoto").classList.toggle("hidden", k !== "lost");
  // two inputs share the name "reporter_contact": only the visible one is submitted
  F.$$("#foundfields input, #lostfields input").forEach(i => { i.disabled = i.closest("#foundfields") ? k !== "found" : k === "found"; });
  F.$("#datehint").textContent = k === "lost" ? "Roughly when did you last have it?" : "When did you find it?";
}

function show(n) {
  step = n;
  steps.forEach(s => s.classList.toggle("hidden", Number(s.dataset.step) !== n));
  bars.forEach((b, i) => b.classList.toggle("on", i < n));
  F.$("#back").style.visibility = n === 1 ? "hidden" : "visible";
  F.$("#next").textContent = n === 4 ? "Submit report ✓" : "Next →";
  window.scrollTo({top: 0, behavior: "smooth"});
}

function validate() {
  const v = n => { const e = form.querySelector(`[name="${n}"]:not(:disabled)`); return e ? e.value.trim() : ""; };
  if (step === 1 && v("title").length < 3) return "Please give a short title (at least 3 characters).";
  if (step === 3) {
    if (!v("zone_id")) return "Please choose a place.";
    if (!v("event_date")) return "Please choose a date.";
    if (v("event_date") > new Date().toISOString().slice(0, 10)) return "The date cannot be in the future.";
  }
  if (step === 4) {
    if (kind === "found") {
      if (v("verification_question").length < 5) return "Add a verification question only the owner could answer.";
      if (v("verification_answer").length < 2) return "Add the correct answer to your question.";
      if (v("reporter_contact").length < 3) return "Add a hand-over contact or location.";
    }
    if (!F.$("#consent").checked) return "Please accept the privacy notice to continue.";
  }
  return null;
}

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

F.$("#file").addEventListener("change", async e => {
  const f = e.target.files[0], prev = F.$("#prev");
  if (!f) { photoBlob = null; prev.classList.add("hidden"); return; }
  if (!/^image\/(jpeg|png|webp)$/.test(f.type)) { F.toast("Please choose a JPEG, PNG or WebP image.", "err"); e.target.value = ""; return; }
  photoBlob = await downscale(f);
  prev.src = URL.createObjectURL(photoBlob); prev.classList.remove("hidden");
});

form.elements.category.addEventListener("change", () => {
  const s = sensitive.has(form.elements.category.value);
  F.$("#sensnote").classList.toggle("hidden", !s);
  F.$("#file").disabled = s;
  if (s) { photoBlob = null; F.$("#file").value = ""; F.$("#prev").classList.add("hidden"); }
});

F.$("#kindseg").addEventListener("click", e => { const b = e.target.closest("button"); if (b) setKind(b.dataset.k); });
F.$("#back").addEventListener("click", () => show(step - 1));
F.$("#next").addEventListener("click", async () => {
  const err = validate();
  if (err) return F.toast(err, "err");
  if (step < 4) return show(step + 1);
  const btn = F.$("#next"); btn.disabled = true; btn.textContent = "Submitting…";
  try {
    const fd = new FormData(form);
    fd.set("kind", kind);
    fd.delete("image");
    if (photoBlob && !sensitive.has(form.elements.category.value)) fd.append("image", photoBlob, "photo.jpg");
    const it = await F.api("/api/items", {method: "POST", form: fd});
    F.saveItem({id: it.id, token: it.manage_token, kind: it.kind, title: it.title});
    finish(it);
  } catch (e) { F.toast(e.message, "err"); btn.disabled = false; btn.textContent = "Submit report ✓"; }
});

function finish(it) {
  F.$("#formview").classList.add("hidden");
  const d = F.$("#done"); d.classList.remove("hidden");
  d.innerHTML = `<div class="card center"><div style="font-size:3rem">🎉</div><h1>Report submitted</h1>
    <p class="muted">We're already searching for matches${it.kind === "lost" ? " among found items" : " among lost reports"}.</p>
    ${it.image_ignored ? `<div class="notice info">🔒 Photos of ID cards/documents are not stored - matching will use your description.</div>` : ""}
    <div class="notice warn" style="text-align:left"><b>Your private manage key</b> (saved in this browser automatically). Copy it somewhere safe - it lets you edit, close or delete this report from another device, and we cannot recover it.
      <div class="tokenbox mt">${F.esc(it.manage_token)}</div></div>
    <div class="row" style="justify-content:center"><a class="btn big" href="/item.html?id=${it.id}">See smart matches →</a>
      <button class="btn ghost" id="copy">Copy key</button><a class="btn ghost" href="/my.html">My reports</a></div></div>`;
  F.$("#copy").addEventListener("click", () => navigator.clipboard.writeText(it.manage_token).then(() => F.toast("Copied", "ok")).catch(() => F.toast("Select and copy the key manually")));
}

(async () => {
  const META = await F.meta();
  sensitive = new Set(META.sensitive_categories);
  F.fillSelect(form.elements.category, META.categories.map(c => ({value: c, label: `${F.EMOJI[c] || ""} ${c}`.trim()})));
  // option values must be the plain category name, labels carry the emoji
  F.$$("option", form.elements.category).forEach((o, i) => { o.value = META.categories[i]; });
  F.fillSelect(form.elements.color, COLOURS.map(c => ({value: c, label: c})), {all: "— not sure —"});
  F.fillSelect(form.elements.zone_id, META.zones.map(z => ({value: z.id, label: z.name})), {all: "Choose a place…"});
  form.elements.event_date.max = new Date().toISOString().slice(0, 10);
  form.elements.event_date.value = form.elements.event_date.max;
  F.$("#exp").textContent = META.expiry_days;
  setKind(kind); show(1);
})();
