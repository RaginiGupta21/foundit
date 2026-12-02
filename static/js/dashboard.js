F.nav("dashboard");
const charts = {};
const COL = {lost: "#f97316", found: "#16a34a", acc: "#4f46e5", soft: "#a5b4fc", grey: "#94a3b8"};
function draw(id, cfg) {
  if (typeof Chart === "undefined") return;
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart(F.$("#" + id), cfg);
}
const kpi = (v, l) => `<div class="kpi"><b>${v}</b><span>${l}</span></div>`;
const hrs = h => h === null ? "-" : h >= 48 ? (h / 24).toFixed(1) + " d" : h.toFixed(0) + " h";

async function load() {
  const inc = F.$("#demo").checked, q = `include_demo=${inc}`;
  const [s, ts, cats, spots, mq] = await Promise.all([
    F.api(`/api/analytics/summary?${q}`), F.api(`/api/analytics/timeseries?days=45&${q}`), F.api(`/api/analytics/by-category?${q}`),
    F.api(`/api/analytics/hotspots?${q}`), F.api(`/api/analytics/match-quality?${q}`)]);
  F.$("#demobanner").classList.toggle("hidden", !(inc && s.demo_items > 0)); F.$("#demon").textContent = s.demo_items;
  F.$("#kpis").innerHTML = kpi(s.lost, "lost reports") + kpi(s.found, "found reports") +
    kpi(s.recovery_rate === null ? "-" : F.pct(s.recovery_rate), "lost items recovered") +
    kpi(hrs(s.median_hours_to_match), "median time to a verified match") + kpi(hrs(s.median_hours_to_return), "median time to return") +
    kpi(s.hit_at_3_confirmed === null ? "-" : F.pct(s.hit_at_3_confirmed), `true item in top-3 suggestions (n=${s.confirmed_with_rank_n})`) +
    kpi(s.match_feedback_good_pct === null ? "-" : F.pct(s.match_feedback_good_pct), `suggestions rated 👍 (n=${s.match_feedback_n})`) +
    kpi(s.claim_approval_rate === null ? "-" : F.pct(s.claim_approval_rate), `claims approved (${s.claims_rejected} rejected)`);

  if (typeof Chart === "undefined") { F.$("#fallback").textContent = "Charts could not load (Chart.js missing). The key numbers above are still live."; return; }
  Chart.defaults.font.family = "system-ui, sans-serif";
  draw("c_time", {type: "line", data: {labels: ts.map(d => d.date.slice(5)), datasets: [
    {label: "Lost", data: ts.map(d => d.lost), borderColor: COL.lost, backgroundColor: COL.lost + "33", fill: true, tension: .3},
    {label: "Found", data: ts.map(d => d.found), borderColor: COL.found, backgroundColor: COL.found + "33", fill: true, tension: .3}]},
    options: {scales: {y: {beginAtZero: true, ticks: {precision: 0}}, x: {ticks: {maxTicksLimit: 10}}}}});
  draw("c_cat", {type: "bar", data: {labels: cats.map(c => c.category), datasets: [
    {label: "Lost", data: cats.map(c => c.lost), backgroundColor: COL.lost}, {label: "Found", data: cats.map(c => c.found), backgroundColor: COL.found},
    {label: "Resolved", data: cats.map(c => c.resolved), backgroundColor: COL.acc}]},
    options: {scales: {y: {beginAtZero: true, ticks: {precision: 0}}, x: {ticks: {font: {size: 10}}}}}});
  const maxT = Math.max(1, ...spots.map(h => h.total));
  draw("c_map", {type: "bubble", data: {datasets: [{label: "Reports", data: spots.map(h => ({x: h.x, y: -h.y, r: 5 + 22 * h.total / maxT, name: h.zone, n: h.total})),
    backgroundColor: COL.acc + "88", borderColor: COL.acc}]},
    options: {plugins: {legend: {display: false}, tooltip: {callbacks: {label: c => `${c.raw.name}: ${c.raw.n} reports`}}},
      scales: {x: {display: false}, y: {display: false}}}});
  const top = spots.slice(0, 8);
  draw("c_spots", {type: "bar", data: {labels: top.map(h => h.zone), datasets: [{label: "Lost", data: top.map(h => h.lost), backgroundColor: COL.lost}, {label: "Found", data: top.map(h => h.found), backgroundColor: COL.found}]},
    options: {indexAxis: "y", scales: {x: {stacked: true, ticks: {precision: 0}}, y: {stacked: true}}}});
  draw("c_hist", {type: "bar", data: {labels: mq.top_score_histogram.map((_, i) => `${i * 10}-${i * 10 + 10}%`), datasets: [{label: "Lost reports", data: mq.top_score_histogram, backgroundColor: COL.acc}]},
    options: {plugins: {legend: {display: false}}, scales: {y: {beginAtZero: true, ticks: {precision: 0}}}}});
  draw("c_out", {type: "doughnut", data: {labels: ["Claims approved", "Claims rejected", "Suggestion 👍", "Suggestion 👎"],
    datasets: [{data: [s.claims_approved, s.claims_rejected, mq.feedback_good, mq.feedback_bad], backgroundColor: [COL.found, COL.grey, COL.acc, COL.lost]}]}});
}
F.$("#demo").addEventListener("change", load);
load().catch(e => F.toast(e.message, "err"));
