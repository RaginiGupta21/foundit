F.nav("browse");
const form = F.$("#f"), LIMIT = 12; let offset = 0, timer, seq = 0, ZONES = [];
const filtersActive = () => ["q", "kind", "category", "zone_id", "date_from", "date_to"].filter(n => form.elements[n].value).concat(form.elements.status.value !== "active" ? ["status"] : []).concat(form.elements.practice.checked ? ["practice"] : []);

function chips() {
  const lab = {q: v => `“${v}”`, kind: v => v, category: v => v, zone_id: v => (ZONES.find(z => String(z.id) === v) || {}).name, date_from: v => "from " + v, date_to: v => "to " + v, status: v => v, practice: () => "practice hidden"};
  F.$("#active").innerHTML = filtersActive().map(n => `<span class="pill">${F.esc(lab[n](form.elements[n].value))}</span>`).join("") +
    (filtersActive().length ? `<button class="btn ghost sm" id="resetbtn" type="button">${F.icon("rotate-ccw", 15)} Reset filters</button>` : "");
  const r = F.$("#resetbtn"); if (r) r.addEventListener("click", reset);
}
function reset() {
  form.reset(); form.elements.kind.value = ""; F.$$("#kindseg button").forEach(b => b.setAttribute("aria-pressed", b.dataset.kind === "")); refresh();
}
async function load() {
  const my = ++seq, p = new URLSearchParams({limit: LIMIT, offset});
  for (const [k, v] of new FormData(form)) if (v) p.set(k, v);
  F.$("#grid").innerHTML = F.skeletonCards(6); chips();
  try {
    const r = await F.api("/api/items?" + p);
    if (my !== seq) return;                                   // a newer request superseded this one
    F.$("#count").textContent = `${r.total} report${r.total === 1 ? "" : "s"}`;
    F.$("#grid").innerHTML = r.items.length ? r.items.map(F.itemCard).join("")
      : F.empty("search", "Nothing matches these filters", "Try a broader search, or be the first to report it.", `<a class="btn sm" href="/report.html?kind=lost">Report an item</a>`);
    const pages = Math.max(1, Math.ceil(r.total / LIMIT));
    F.$("#pg").textContent = `Page ${offset / LIMIT + 1} of ${pages}`;
    F.$("#prev").disabled = offset === 0; F.$("#nextp").disabled = offset + LIMIT >= r.total;
  } catch (e) { F.$("#grid").innerHTML = F.empty("triangle-alert", "Could not load reports", F.esc(e.message)); }
}
const refresh = () => { offset = 0; load(); };
form.addEventListener("input", e => { clearTimeout(timer); timer = setTimeout(refresh, e.target.name === "q" ? 300 : 0); });
form.addEventListener("submit", e => e.preventDefault());
F.$("#kindseg").addEventListener("click", e => {
  const b = e.target.closest("button"); if (!b) return;
  F.$$("#kindseg button").forEach(x => x.setAttribute("aria-pressed", x === b)); form.elements.kind.value = b.dataset.kind; refresh();
});
F.$("#datetoggle").addEventListener("click", () => { const o = F.$("#datefields").classList.toggle("show"); F.$("#datetoggle").setAttribute("aria-expanded", o); });
F.$("#prev").addEventListener("click", () => { offset = Math.max(0, offset - LIMIT); load(); window.scrollTo({top: 0, behavior: "smooth"}); });
F.$("#nextp").addEventListener("click", () => { offset += LIMIT; load(); window.scrollTo({top: 0, behavior: "smooth"}); });
(async () => {
  const m = await F.meta(); ZONES = m.zones;
  F.fillSelect(form.elements.category, m.categories.map(c => ({value: c, label: c})), {all: "All categories"});
  F.fillSelect(form.elements.zone_id, m.zones.map(z => ({value: z.id, label: z.name})), {all: "All places"});
  const k = F.qs.get("kind");
  if (k === "lost" || k === "found") { form.elements.kind.value = k; F.$$("#kindseg button").forEach(b => b.setAttribute("aria-pressed", b.dataset.kind === k)); }
  load();
})();

Tour.register("browse", [
  {target: "#q", title: "Search by keyword", body: "Try words like <em>black wallet</em>, a brand or a colour. Results update as you type."},
  {target: "#kindseg", title: "Lost, found, or both", body: "Looking for your item? Switch to <strong>Found</strong>. Found something? Check <strong>Lost</strong> to see if its owner already posted."},
  {target: ".toolbar-filters", title: "Narrow it down", body: "Filter by category, place, status and date. Active filters appear as chips you can reset in one click."},
  {target: "#grid .icard", optional: true, title: "Open a report", body: "Click a card to see details, smart matches and, for found items, the claim form."},
]);
