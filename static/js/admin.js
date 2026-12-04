F.nav("admin");
let PW = sessionStorage.getItem("foundit.admin") || "";
const H = () => ({"X-Admin-Password": PW});
async function enter() {
  try {
    const p = await F.api("/api/admin/ping", {headers: H()});
    sessionStorage.setItem("foundit.admin", PW);
    F.$("#login").classList.add("hidden"); F.$("#panel").classList.remove("hidden");
    F.$("#defpw").classList.toggle("hidden", !p.default_password);
    refresh();
  } catch (e) { PW = ""; sessionStorage.removeItem("foundit.admin"); F.toast(e.message, "err"); }
}
async function refresh() {
  const r = await F.api(`/api/admin/items?limit=200&flagged_only=${F.$("#flagged").checked}`, {headers: H()});
  F.$("#tbl").innerHTML = `<thead><tr><th>#</th><th>Type</th><th>Title</th><th>Category</th><th>Status</th><th>Place</th><th>Flags</th><th><span class="sr-only">Actions</span></th></tr></thead>` +
    r.items.map(i => `<tr><td>${i.id}</td><td>${F.kindBadge(i.kind)}</td><td>${F.esc(i.title)}${i.is_demo ? ' <span class="pill">demo</span>' : ""}</td><td>${F.esc(i.category)}</td>
      <td>${F.statusBadge(i.status)}</td><td>${F.esc(i.zone)}</td><td>${i.flags || ""}</td>
      <td><a href="/item.html?id=${i.id}">view</a> · <a href="#" data-close="${i.id}">${i.status === "closed" ? "reopen" : "close"}</a> · <a href="#" data-del="${i.id}">delete</a></td></tr>`).join("");
  const fl = await F.api("/api/admin/flags", {headers: H()});
  F.$("#flags").innerHTML = fl.length ? fl.map(f => `<div>#${f.item_id} - ${F.esc(f.reason)} <span class="muted">(${F.ago(f.created_at)})</span></div>`).join("") : '<span class="muted">No flags.</span>';
  F.$$("[data-close]").forEach(a => a.addEventListener("click", async e => { e.preventDefault();
    const closed = a.textContent === "reopen";
    await F.api(`/api/admin/items/${a.dataset.close}/status`, {method: "POST", json: {status: closed ? "open" : "closed"}, headers: H()}); refresh(); }));
  F.$$("[data-del]").forEach(a => a.addEventListener("click", async e => { e.preventDefault();
    if (confirm("Delete this report permanently?")) { await F.api(`/api/admin/items/${a.dataset.del}`, {method: "DELETE", headers: H()}); refresh(); } }));
}
const ACTIONS = {recompute: ["/api/admin/recompute", "matches"], expire: ["/api/admin/expire", "expired"],
  "purge-demo": ["/api/admin/purge?demo=true", "deleted"], "purge-finished": ["/api/admin/purge?finished=true", "deleted"]};
F.$$("[data-act]").forEach(b => b.addEventListener("click", async () => {
  const [url, key] = ACTIONS[b.dataset.act];
  if (b.dataset.act.startsWith("purge") && !confirm("This permanently deletes reports. Continue?")) return;
  try { const r = await F.api(url, {method: "POST", headers: H()}); F.toast(`Done (${key}: ${r[key]})`, "ok"); refresh(); } catch (e) { F.toast(e.message, "err"); }
}));
F.$("#export").addEventListener("click", () => F.download("/api/admin/export", "foundit_export.zip", H()).catch(e => F.toast(e.message, "err")));
F.$("#flagged").addEventListener("change", refresh);
F.$("#logout").addEventListener("click", () => { sessionStorage.removeItem("foundit.admin"); location.reload(); });
F.$("#go").addEventListener("click", () => { PW = F.$("#pw").value; enter(); });
F.$("#pw").addEventListener("keydown", e => { if (e.key === "Enter") F.$("#go").click(); });
if (PW) enter();
