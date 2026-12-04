F.nav("home");
F.$("#mockthumb").innerHTML = F.catTile("Phone", 30);
F.$("#mockring").innerHTML = F.ring(0.92, 64);
F.animate();
(async () => {
  try {
    const s = await F.api("/api/analytics/summary");
    const set = (k, v, o) => F.countUp(F.$(`[data-k="${k}"]`), v, o);
    set("lost", s.lost); set("found", s.found); set("resolved", s.matched + s.returned);
    set("rate", s.recovery_rate === null ? null : s.recovery_rate * 100, {suffix: "%"});
  } catch (e) { /* stats are decorative */ }
  for (const kind of ["found", "lost"]) {
    const box = F.$("#" + kind);
    box.innerHTML = F.skeletonCards(4);
    try {
      const r = await F.api(`/api/items?kind=${kind}&limit=4`);
      box.innerHTML = r.items.length ? r.items.map(F.itemCard).join("")
        : F.empty(kind === "found" ? "hand-heart" : "search", `No ${kind} reports yet`, "Be the first to post one.",
                  `<a class="btn sm" href="/report.html?kind=${kind}">Report a ${kind} item</a>`);
    } catch (e) { box.innerHTML = F.empty("triangle-alert", "Could not load reports", F.esc(e.message)); }
  }
})();
