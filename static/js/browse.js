F.nav("browse");
const form = F.$("#f"), LIMIT = 12; let offset = 0, timer;
async function load() {
  const p = new URLSearchParams({limit: LIMIT, offset});
  for (const [k, v] of new FormData(form)) if (v) p.set(k, v);
  try {
    const r = await F.api("/api/items?" + p);
    F.$("#count").textContent = `${r.total} report${r.total === 1 ? "" : "s"}`;
    F.$("#grid").innerHTML = r.items.length ? r.items.map(F.itemCard).join("")
      : `<div class="card center muted" style="grid-column:1/-1">Nothing matches these filters. <a href="/report.html?kind=lost">Report an item</a></div>`;
    const pages = Math.max(1, Math.ceil(r.total / LIMIT));
    F.$("#pg").textContent = `Page ${offset / LIMIT + 1} of ${pages}`;
    F.$("#prev").disabled = offset === 0; F.$("#nextp").disabled = offset + LIMIT >= r.total;
  } catch (e) { F.toast(e.message, "err"); }
}
const refresh = () => { offset = 0; load(); };
form.addEventListener("input", e => { clearTimeout(timer); timer = setTimeout(refresh, e.target.name === "q" ? 300 : 0); });
form.addEventListener("submit", e => e.preventDefault());
F.$("#resetbtn").addEventListener("click", () => { form.reset(); refresh(); });
F.$("#prev").addEventListener("click", () => { offset = Math.max(0, offset - LIMIT); load(); window.scrollTo(0, 0); });
F.$("#nextp").addEventListener("click", () => { offset += LIMIT; load(); window.scrollTo(0, 0); });
(async () => {
  const m = await F.meta();
  F.fillSelect(form.elements.category, m.categories.map(c => ({value: c, label: c})), {all: "All categories"});
  F.fillSelect(form.elements.zone_id, m.zones.map(z => ({value: z.id, label: z.name})), {all: "All places"});
  if (F.qs.get("kind")) form.elements.kind.value = F.qs.get("kind");
  load();
})();
