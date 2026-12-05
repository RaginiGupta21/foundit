F.nav("home");
F.$("#mockthumb").innerHTML = F.catTile("Phone", 30);
F.$("#mockring").innerHTML = F.ring(0.92, 64);
F.animate();

const TOUR = [
  {target: ".hero .row", title: "Start here", body: "Tap <strong>I lost something</strong> to report a loss and see likely matches, or <strong>I found something</strong> to help an item get home. No account needed."},
  {target: ".hero .mock", optional: true, title: "Matches you can understand", body: "Every match shows a score <em>and</em> why: how the description, photo, place and date compare, plus plain-English reasons."},
  {target: "#stats", title: "Live community numbers", body: "These update as people report items and get them back."},
  {target: ".how", title: "Four simple steps", body: "Report, review smart matches, verify the owner with a private question, then hand over safely. Each card links to more detail."},
  {target: "#found", title: "Recently found items", body: "Click any card to open it. If something looks like yours, you can claim it by answering the finder's private question."},
  {target: "#nav-links", title: "Find your way around", body: "<strong>Browse</strong> searches every report. <strong>My reports</strong> lists what you posted in this browser. <strong>Analytics</strong> shows community trends. <strong>Guide</strong> explains everything."},
  {target: "#help-btn", title: "Help is always here", body: "Press this button on any page to replay its tour. Prefer to read? The <a href=\"/guide.html\">Guide</a> has step-by-step instructions and a 2-minute demo."},
];
Tour.register("home", TOUR, {banner: false});
Tour.welcome({onTour: () => Tour.start(TOUR, {id: "home"})});
F.meta().then(m => {
  if (m.demo_mode) F.$("#demo-banner").innerHTML = `<div class="demo-banner"><span>${F.icon("sparkles", 18)} <strong>You are exploring FoundIt with sample data.</strong> Try the whole flow in about two minutes.</span><span class="row" style="gap:8px"><a class="btn sm" href="/guide.html#demo">Start the 2-minute demo</a><button class="btn secondary sm" id="tourbtn" type="button">Take the tour</button></span></div>`,
    F.$("#tourbtn").addEventListener("click", () => Tour.start(TOUR, {id: "home"}));
}).catch(() => {});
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
