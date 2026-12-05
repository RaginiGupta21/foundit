F.nav("dashboard");
const charts = {}; let DATA = null;
Tour.register("dashboard", [
  {target: "#kpis", title: "Key numbers", body: "How many items were reported, how many came home, and how quickly. Tap the <strong>?</strong> icons for definitions."},
  {target: "label.switch", title: "Demo data switch", body: "Sample reports are included by default so the charts are not empty. Turn this off to see only real data."},
  {target: ".charts", title: "Trends and hotspots", body: "See what gets lost, where, and how well matching works. Hover a chart for details."},
]);
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const hrs = h => h === null ? "-" : h >= 48 ? (h / 24).toFixed(1) + " d" : h.toFixed(0) + " h";
function draw(id, cfg) {
  if (typeof Chart === "undefined") return;
  if (charts[id]) charts[id].destroy();
  cfg.options = {responsive: true, maintainAspectRatio: false, ...cfg.options};
  cfg.options.plugins = {legend: {position: "bottom", labels: {usePointStyle: true, boxWidth: 8, padding: 14}}, ...(cfg.options.plugins || {})};
  charts[id] = new Chart(F.$("#" + id), cfg);
}
let hid = 0;
function kpi(ic, v, l, tip) { return `<div class="kpi"><div class="ico">${F.icon(ic, 20)}</div><b>${v}</b><span>${l}${tip ? " " + F.help("kh" + (hid++), tip) : ""}</span></div>`; }

function render() {
  if (!DATA) return;
  const {s, ts, cats, spots, mq} = DATA;
  const C = {lost: "#f97316", found: "#22c55e", acc: css("--accent") || "#4f46e5", soft: "#a5b4fc", grey: "#94a3b8", text: css("--muted"), grid: css("--line")};
  const axes = (extra = {}) => ({x: {grid: {color: C.grid}, ticks: {color: C.text}, ...(extra.x || {})}, y: {beginAtZero: true, grid: {color: C.grid}, ticks: {color: C.text, precision: 0}, ...(extra.y || {})}});
  if (typeof Chart === "undefined") { F.$("#fallback").textContent = "Charts could not load. The key numbers above are still live."; return; }
  Chart.defaults.font.family = getComputedStyle(document.body).fontFamily; Chart.defaults.color = C.text;
  draw("c_time", {type: "line", data: {labels: ts.map(d => d.date.slice(5)), datasets: [
    {label: "Lost", data: ts.map(d => d.lost), borderColor: C.lost, backgroundColor: C.lost + "33", fill: true, tension: .35, pointRadius: 0, borderWidth: 2},
    {label: "Found", data: ts.map(d => d.found), borderColor: C.found, backgroundColor: C.found + "33", fill: true, tension: .35, pointRadius: 0, borderWidth: 2}]},
    options: {interaction: {mode: "index", intersect: false}, scales: axes({x: {ticks: {maxTicksLimit: 8, color: C.text}}})}});
  draw("c_cat", {type: "bar", data: {labels: cats.map(c => c.category.replace("Books/Stationery", "Books").replace("ID/Documents", "ID/Docs")), datasets: [
    {label: "Lost", data: cats.map(c => c.lost), backgroundColor: C.lost, borderRadius: 4}, {label: "Found", data: cats.map(c => c.found), backgroundColor: C.found, borderRadius: 4},
    {label: "Resolved", data: cats.map(c => c.resolved), backgroundColor: C.acc, borderRadius: 4}]}, options: {scales: axes({x: {ticks: {font: {size: 10}, color: C.text}}})}});
  const maxT = Math.max(1, ...spots.map(h => h.total));
  draw("c_map", {type: "bubble", data: {datasets: [{label: "Reports", data: spots.map(h => ({x: h.x, y: -h.y, r: 5 + 20 * h.total / maxT, name: h.zone, n: h.total})), backgroundColor: C.acc + "99", borderColor: C.acc}]},
    options: {plugins: {legend: {display: false}, tooltip: {callbacks: {label: c => `${c.raw.name}: ${c.raw.n} reports`}}}, scales: {x: {display: false}, y: {display: false}}}});
  const top = spots.slice(0, 8);
  draw("c_spots", {type: "bar", data: {labels: top.map(h => h.zone), datasets: [{label: "Lost", data: top.map(h => h.lost), backgroundColor: C.lost}, {label: "Found", data: top.map(h => h.found), backgroundColor: C.found}]},
    options: {indexAxis: "y", scales: {x: {stacked: true, grid: {color: C.grid}, ticks: {precision: 0, color: C.text}}, y: {stacked: true, grid: {display: false}, ticks: {color: C.text}}}}});
  draw("c_hist", {type: "bar", data: {labels: mq.top_score_histogram.map((_, i) => `${i * 10}-${i * 10 + 10}%`), datasets: [{label: "Lost reports", data: mq.top_score_histogram, backgroundColor: C.acc, borderRadius: 4}]},
    options: {plugins: {legend: {display: false}}, scales: axes({x: {ticks: {font: {size: 10}, color: C.text}}})}});
  draw("c_out", {type: "doughnut", data: {labels: ["Claims approved", "Claims rejected", "Suggestion rated good", "Suggestion rated bad"],
    datasets: [{data: [s.claims_approved, s.claims_rejected, mq.feedback_good, mq.feedback_bad], backgroundColor: [C.found, C.grey, C.acc, C.lost], borderColor: css("--surface"), borderWidth: 3}]}, options: {cutout: "62%"}});
}

async function load() {
  const inc = F.$("#demo").checked, q = `include_demo=${inc}`;
  const [s, ts, cats, spots, mq] = await Promise.all([F.api(`/api/analytics/summary?${q}`), F.api(`/api/analytics/timeseries?days=45&${q}`),
    F.api(`/api/analytics/by-category?${q}`), F.api(`/api/analytics/hotspots?${q}`), F.api(`/api/analytics/match-quality?${q}`)]);
  DATA = {s, ts, cats, spots, mq};
  F.$("#demobanner").classList.toggle("hidden", !(inc && s.demo_items > 0)); F.$("#demon").textContent = s.demo_items;
  F.$("#kpis").innerHTML = kpi("search", s.lost, "lost reports") + kpi("hand-heart", s.found, "found reports") +
    kpi("trending-up", s.recovery_rate === null ? "-" : F.pct(s.recovery_rate), "lost items recovered", "Lost reports that were matched or returned, divided by all lost reports.") +
    kpi("timer", hrs(s.median_hours_to_match), "median time to a verified match") + kpi("clock", hrs(s.median_hours_to_return), "median time to return") +
    kpi("scan-search", s.hit_at_3_confirmed === null ? "-" : F.pct(s.hit_at_3_confirmed), `true item in top-3 suggestions (n=${s.confirmed_with_rank_n})`, "For items that really came home, how often the right found item was among the top 3 suggestions. This is the real-world version of the Hit@3 metric.") +
    kpi("thumbs-up", s.match_feedback_good_pct === null ? "-" : F.pct(s.match_feedback_good_pct), `suggestions rated good (n=${s.match_feedback_n})`) +
    kpi("badge-check", s.claim_approval_rate === null ? "-" : F.pct(s.claim_approval_rate), `claims approved (${s.claims_rejected} rejected)`);
  render();
}
F.$("#demo").addEventListener("change", load);
window.addEventListener("foundit:theme", () => setTimeout(render, 30));
load().catch(e => F.toast(e.message, "err"));
