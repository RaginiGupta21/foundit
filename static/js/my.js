F.nav("my");
async function load() {
  const items = F.myItems(), box = F.$("#items");
  if (!items.length) box.innerHTML = `<div class="card center muted" style="grid-column:1/-1">No reports saved in this browser yet. <a href="/report.html?kind=lost">Report a lost item</a> or <a href="/report.html?kind=found">a found one</a>.</div>`;
  const cards = await Promise.all(items.map(async rec => {
    try {
      const it = await F.api(`/api/items/${rec.id}`, {headers: {"X-Manage-Token": rec.token}});
      let extra = "";
      if (["open", "claim_pending"].includes(it.status)) {
        const m = await F.api(`/api/items/${rec.id}/matches`);
        extra = m.matches.length ? `<div class="small" style="padding:0 14px 12px"><b>${m.matches.length}</b> possible match${m.matches.length > 1 ? "es" : ""} · best ${Math.round(m.matches[0].score_total * 100)}%</div>` : `<div class="small muted" style="padding:0 14px 12px">No matches yet</div>`;
        if (it.kind === "found") {
          const cl = await F.api(`/api/items/${rec.id}/claims`, {headers: {"X-Manage-Token": rec.token}});
          const p = cl.filter(c => c.status === "pending").length;
          if (p) extra += `<div class="small" style="padding:0 14px 12px;color:var(--warn)"><b>${p}</b> claim${p > 1 ? "s" : ""} waiting for your review</div>`;
        }
      }
      return `<div>${F.itemCard(it)}${extra}</div>`;
    } catch (e) {
      return `<div class="card"><b>#${rec.id} ${F.esc(rec.title)}</b><p class="small muted">${F.esc(e.message)}</p><button class="btn ghost small" data-forget="${rec.id}">Remove from this browser</button></div>`;
    }
  }));
  if (items.length) box.innerHTML = cards.join("");
  F.$$("[data-forget]").forEach(b => b.addEventListener("click", () => { F.forgetItem(Number(b.dataset.forget)); load(); }));

  const claims = F.myClaims();
  F.$("#claims").innerHTML = claims.length ? `<table><tr><th>Item</th><th>Status</th><th></th></tr>` + (await Promise.all(claims.map(async c => {
    let st = "?"; try { st = (await F.api(`/api/claims/${c.id}`, {headers: {"X-Claim-Token": c.token}})).status; } catch {}
    return `<tr><td>${F.esc(c.title)}</td><td><span class="badge ${st === "approved" ? "s-returned" : st === "rejected" ? "s-closed" : "s-claim_pending"}">${st}</span></td><td><a href="/claim.html?id=${c.id}">Open</a></td></tr>`;
  }))).join("") + `</table>` : `<p class="muted">You have not claimed any item.</p>`;
}
F.$("#add").addEventListener("click", async () => {
  const id = Number(F.$("#a_id").value), token = F.$("#a_tok").value.trim();
  try {
    const it = await F.api(`/api/items/${id}`, {headers: {"X-Manage-Token": token}});
    if (!it.is_owner) throw new Error("That manage key does not match this report.");
    F.saveItem({id, token, kind: it.kind, title: it.title}); F.toast("Added", "ok"); load();
  } catch (e) { F.toast(e.message, "err"); }
});
load();
