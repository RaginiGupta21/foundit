F.nav("my");
const ID = Number(F.qs.get("id"));
const TOKEN = F.claimTokenFor(ID) || F.qs.get("t");
async function load() {
  const v = F.$("#view");
  if (!TOKEN) { v.innerHTML = `<div class="card"><h2>Claim key missing</h2><p class="muted">Open this page in the browser you used to make the claim, or add <code>&amp;t=YOUR_CLAIM_KEY</code> to the link.</p></div>`; return; }
  let c;
  try { c = await F.api(`/api/claims/${ID}`, {headers: {"X-Claim-Token": TOKEN}}); }
  catch (e) { v.innerHTML = `<div class="card"><h2>Cannot open claim</h2><p class="muted">${F.esc(e.message)}</p></div>`; return; }
  const copy = {
    pending: ["⏳", "Waiting for the finder", "The finder has been asked to review your answer. Check back here - there is nothing more to do right now."],
    approved: ["🎉", "Claim approved!", "The finder verified you. Use the contact below to arrange the hand-over, then confirm once you have your item back."],
    rejected: ["😕", "Claim not approved", "The finder was not able to verify your answer. If you think this is a mistake, double-check the details and try another found item."],
  }[c.status];
  const returned = c.item_status === "returned";
  v.innerHTML = `<div class="card center"><div style="font-size:3rem">${returned ? "✅" : copy[0]}</div><h1>${returned ? "Item returned" : copy[1]}</h1>
    <p class="muted">${returned ? "Glad it found its way home. Thank you for using FoundIt!" : copy[2]}</p>
    <div class="notice info" style="text-align:left"><b>Item:</b> <a href="/item.html?id=${c.found_id}">${F.esc(c.item.title)}</a> · ${F.esc(c.item.zone_name)}<br><span class="small muted">Claim sent ${F.ago(c.created_at)} · status: ${c.status}</span></div>
    ${c.status === "approved" ? `<div class="notice ok" style="text-align:left"><b>Finder's hand-over contact</b><br><span style="font-size:1.15rem">${F.esc(c.finder_contact)}</span>${c.finder_name ? `<br><span class="muted small">${F.esc(c.finder_name)}</span>` : ""}</div>` : ""}
    ${c.status === "approved" && !returned ? `<button class="btn ok big" id="got">✅ I got my item back</button>` : ""}
    <p class="small muted mt"><a href="/my.html">← My reports</a></p></div>`;
  F.$("#got")?.addEventListener("click", async () => {
    try { await F.api(`/api/claims/${ID}/received`, {method: "POST", headers: {"X-Claim-Token": TOKEN}}); F.toast("Marked as returned 🎉", "ok"); load(); }
    catch (e) { F.toast(e.message, "err"); }
  });
}
load();
if (!F.qs.get("static")) setInterval(() => { if (document.visibilityState === "visible") load(); }, 30000);
