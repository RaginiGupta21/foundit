F.nav("home");
(async () => {
  try {
    const s = await F.api("/api/analytics/summary");
    const cell = (v, l) => `<div class="stat"><b>${v}</b><span>${l}</span></div>`;
    F.$("#stats").innerHTML = cell(s.lost, "lost reports") + cell(s.found, "found reports") +
      cell(s.matched + s.returned, "items matched or returned") +
      cell(s.recovery_rate === null ? "-" : F.pct(s.recovery_rate), "recovery rate");
  } catch (e) { /* stats are optional */ }
  for (const kind of ["found", "lost"]) {
    try {
      const r = await F.api(`/api/items?kind=${kind}&limit=4`);
      F.$("#" + kind).innerHTML = r.items.length ? r.items.map(F.itemCard).join("")
        : `<p class="muted">No ${kind} reports yet. <a href="/report.html?kind=${kind}">Be the first →</a></p>`;
    } catch (e) { F.$("#" + kind).innerHTML = `<p class="muted">${F.esc(e.message)}</p>`; }
  }
})();
