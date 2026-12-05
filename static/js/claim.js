F.nav("my");
const ID = Number(F.qs.get("id")), TOKEN = F.claimTokenFor(ID) || F.qs.get("t");
const STEPS = ["Claim sent", "Finder reviews", "Approved", "Returned"];
async function load() {
  const v = F.$("#view");
  if (!TOKEN) { v.innerHTML = F.empty("key-round", "Claim key missing", "Open this page in the browser you used to make the claim, or add <code>&amp;t=YOUR_CLAIM_KEY</code> to the link.", `<a class="btn sm" href="/my.html">My reports</a>`); return; }
  let c;
  try { c = await F.api(`/api/claims/${ID}`, {headers: {"X-Claim-Token": TOKEN}}); }
  catch (e) { v.innerHTML = F.empty("circle-x", "Cannot open this claim", F.esc(e.message), `<a class="btn sm" href="/my.html">My reports</a>`); return; }
  const returned = c.item_status === "returned";
  if (returned) F.mission.mark("returned");
  const idx = returned ? 3 : c.status === "approved" ? 2 : 1;
  const copy = returned ? ["party-popper", "ok", "Item returned", "Glad it found its way home. Thank you for using FoundIt!"]
    : {pending: ["clock", "warn", "Waiting for the finder", "The finder has been asked to review your answer. Check back here; there is nothing more to do right now."],
       approved: ["circle-check", "ok", "Claim approved!", "The finder verified you. Use the contact below to arrange the hand-over, then confirm once you have your item back."],
       rejected: ["circle-x", "bad", "Claim not approved", "The finder could not verify your answer. If this is a mistake, double-check the details or try another found item."]}[c.status];
  v.innerHTML = `<div class="card center"><div class="success-mark" style="background:var(--${copy[1] === "warn" ? "warn" : copy[1]}-bg);color:var(--${copy[1]})">${F.icon(copy[0], 36)}</div>
    <h1>${copy[2]}</h1><p class="muted" style="max-width:520px;margin:0 auto 18px">${copy[3]}</p>
    ${c.status !== "rejected" ? `<ol class="tracker" aria-label="Claim progress" style="text-align:center">${STEPS.map((s, i) => `<li class="${i <= idx ? "done" : ""}"${i === idx ? ' aria-current="step"' : ""}>${s}</li>`).join("")}</ol>` : ""}
    <div class="notice info" style="text-align:left;margin-top:22px">${F.icon("package", 18)}<span><strong>Item:</strong> <a href="/item.html?id=${c.found_id}">${F.esc(c.item.title)}</a> &middot; ${F.esc(c.item.zone_name)}<br><span class="small muted">Claim sent ${F.ago(c.created_at)}</span></span></div>
    ${c.status === "approved" ? `<div class="notice ok" style="text-align:left">${F.icon("phone", 18)}<span><strong>Finder's hand-over contact</strong><br><span style="font-size:1.15rem;font-weight:650">${F.esc(c.finder_contact)}</span>${c.finder_name ? `<br><span class="muted small">${F.esc(c.finder_name)}</span>` : ""}<br><span class="small muted">Meet in a public place or at a security desk. Never share OTPs or bank details.</span></span></div>` : ""}
    ${c.status === "approved" && !returned ? `<button class="btn success lg" id="got" type="button">${F.icon("circle-check", 19)} I got my item back</button>` : ""}
    <p class="small muted mt"><a href="/my.html">${F.icon("arrow-left", 14)} Back to my reports</a></p></div>`;
  F.$("#got")?.addEventListener("click", async () => {
    try { await F.api(`/api/claims/${ID}/received`, {method: "POST", headers: {"X-Claim-Token": TOKEN}}); F.toast("Marked as returned", "ok"); load(); }
    catch (e) { F.toast(e.message, "err"); }
  });
}
load();
setInterval(() => { if (document.visibilityState === "visible") load(); }, 30000);
