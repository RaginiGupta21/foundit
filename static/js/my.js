F.nav("my");
async function load() {
  const items = F.myItems(), box = F.$("#items"), attn = [];
  if (!items.length) box.innerHTML = F.empty("clipboard-check", "No reports saved in this browser yet", "Report a lost or found item and it will appear here.",
    `<div class="row" style="justify-content:center"><a class="btn sm" href="/report.html?kind=lost">Report lost</a><a class="btn secondary sm" href="/report.html?kind=found">Report found</a><a class="btn ghost sm" href="/guide.html#demo">Try the 2-minute demo</a></div>`);
  else box.innerHTML = F.skeletonCards(Math.min(items.length, 4));
  const cards = await Promise.all(items.map(async rec => {
    try {
      const it = await F.api(`/api/items/${rec.id}`, {headers: {"X-Manage-Token": rec.token}});
      let extra = "";
      if (["open", "claim_pending"].includes(it.status)) {
        const m = await F.api(`/api/items/${rec.id}/matches`);
        extra = m.matches.length ? `<div class="icard-extra">${F.icon("sparkles", 15)} <strong>${m.matches.length}</strong> possible match${m.matches.length > 1 ? "es" : ""}, best ${Math.round(m.matches[0].score_total * 100)}%</div>`
          : `<div class="icard-extra muted">No matches yet</div>`;
        if (it.kind === "found") {
          const cl = await F.api(`/api/items/${rec.id}/claims`, {headers: {"X-Manage-Token": rec.token}});
          const p = cl.filter(c => c.status === "pending").length;
          if (p) { extra += `<div class="icard-extra" style="color:var(--warn)">${F.icon("inbox", 15)} <strong>${p}</strong> claim${p > 1 ? "s" : ""} waiting for your review</div>`; attn.push({id: it.id, title: it.title, p}); }
        }
      }
      return `<div>${F.itemCard(it)}${extra}</div>`;
    } catch (e) {
      return `<div class="card"><strong>#${rec.id} ${F.esc(rec.title)}</strong><p class="small muted">${F.esc(e.message)}</p><button class="btn secondary sm" data-forget="${rec.id}" type="button">Remove from this browser</button></div>`;
    }
  }));
  if (items.length) box.innerHTML = cards.join("");
  F.$("#attention").innerHTML = attn.length ? `<div class="notice warn">${F.icon("inbox", 18)}<span><strong>Needs your attention:</strong> ${attn.map(a => `<a href="/item.html?id=${a.id}">${F.esc(a.title)}</a> (${a.p} claim${a.p > 1 ? "s" : ""})`).join(", ")}</span></div>` : "";
  F.$$("[data-forget]").forEach(b => b.addEventListener("click", () => { F.forgetItem(Number(b.dataset.forget)); load(); }));

  const claims = F.myClaims(), cbox = F.$("#claims");
  if (!claims.length) { cbox.innerHTML = `<p class="muted">You have not claimed any item.</p>`; return; }
  const rows = await Promise.all(claims.map(async c => {
    let st = "unknown"; try { st = (await F.api(`/api/claims/${c.id}`, {headers: {"X-Claim-Token": c.token}})).status; } catch {}
    const cls = {approved: "s-returned", rejected: "s-closed", pending: "s-claim_pending"}[st] || "s-closed";
    return `<tr><td>${F.esc(c.title)}</td><td><span class="badge ${cls}">${st}</span></td><td><a href="/claim.html?id=${c.id}">Open ${F.icon("arrow-right", 14)}</a></td></tr>`;
  }));
  cbox.innerHTML = `<div class="card flat table-wrap" style="padding:0"><table><thead><tr><th>Item</th><th>Status</th><th><span class="sr-only">Open</span></th></tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
}
F.$("#add").addEventListener("click", async () => {
  const id = Number(F.$("#a_id").value), token = F.$("#a_tok").value.trim();
  try {
    const it = await F.api(`/api/items/${id}`, {headers: {"X-Manage-Token": token}});
    if (!it.is_owner) throw new Error("That manage key does not match this report.");
    F.saveItem({id, token, kind: it.kind, title: it.title}); F.toast("Added to this browser", "ok"); load();
  } catch (e) { F.toast(e.message, "err"); }
});
load();

Tour.register("my", [
  {target: "#items", title: "Your reports", body: "Everything you posted in <strong>this browser</strong>, with the number of possible matches and any claims waiting for you."},
  {target: "#claims", title: "Your claims", body: "Items you claimed as an owner. Open one to see whether the finder approved it and, if so, how to arrange the hand-over."},
  {target: "#add", title: "Using another device?", body: "Enter a report number and the manage key you were given when you submitted it to bring that report here."},
]);
