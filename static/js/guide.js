F.nav("guide");
const TASKS = [
  {k: "found_posted", t: "Post a sample found item", h: "You are the finder. We fill in the form for you, so just click through.", a: ["Start", "/report.html?kind=found&sample=found"]},
  {k: "lost_posted", t: "Post the matching lost report", h: "Now you are the owner who lost that phone.", a: ["Start", "/report.html?kind=lost&sample=lost"]},
  {k: "saw_match", t: "See your smart match", h: "Open your lost report and look at the score ring, the bars and the reasons.", a: ["Open My reports", "/my.html"]},
  {k: "claimed", t: "Claim the found phone", h: "Open the match, tap <em>This is mine</em> and answer the question. Hint: the answer is <strong>mountain lake</strong>.", a: ["Open My reports", "/my.html"]},
  {k: "approved", t: "Approve the claim as the finder", h: "Open your found report, then <em>Claims to review</em> and press <em>Approve</em>.", a: ["Open My reports", "/my.html"]},
  {k: "returned", t: "Confirm you got it back", h: "Open your claim and press <em>I got my item back</em>. Then see it in Analytics.", a: ["Open My reports", "/my.html"]},
];
function renderMission() {
  const m = F.mission.get(), done = TASKS.filter(t => m[t.k]).length, next = TASKS.find(t => !m[t.k]);
  F.$("#tasks").innerHTML = TASKS.map(t => `<li class="task${m[t.k] ? " done" : ""}${next && next.k === t.k ? " next" : ""}">
      <span class="chk" aria-hidden="true">${F.icon("check", 17)}</span>
      <div><div class="tt">${t.t}${m[t.k] ? '<span class="sr-only"> (done)</span>' : ""}</div><p class="hint small muted">${t.h}</p></div>
      ${m[t.k] ? "" : `<a class="btn ${next && next.k === t.k ? "" : "secondary"} sm" href="${t.a[1]}">${t.a[0]}</a>`}</li>`).join("");
  const bar = F.$("#pbar"); bar.setAttribute("aria-valuenow", done); F.$("i", bar).style.width = (done / TASKS.length * 100) + "%";
  F.$("#ptext").innerHTML = done === TASKS.length
    ? `${F.icon("party-popper", 16)} <strong>Mission complete!</strong> You have used the whole flow. <a href="/dashboard.html">See it in Analytics</a>.`
    : `${done} of ${TASKS.length} done${next ? ` &middot; next: <strong>${next.t}</strong>` : ""}`;
}
F.$("#resetm").addEventListener("click", () => { F.mission.reset(); renderMission(); F.toast("Progress reset", "ok"); });
renderMission();
F.$("#ring-demo").innerHTML = F.ring(0.78, 120); F.animate();
F.meta().then(m => { F.$("#exp").textContent = m.expiry_days; for (const [k, v] of Object.entries(m.weights)) { const e = F.$("#g_" + k); if (e) e.textContent = Math.round(v * 100); } });
if (location.hash) setTimeout(() => { const t = document.getElementById(location.hash.slice(1)); if (t) t.scrollIntoView(); }, 50);
Tour.register("guide", [
  {target: "#demo", title: "Try it yourself", body: "The fastest way to learn is to do it. This checklist walks you through a full lost-to-returned journey using sample data."},
  {target: "#lost", title: "Step-by-step guides", body: "Separate guides for owners, finders and claimants, each with the exact steps to follow."},
  {target: "#scores", title: "Reading a match score", body: "See what each signal means and how confidence labels work."},
  {target: "#faq", title: "Quick answers", body: "Accounts, privacy, lost keys, practice reports and more."},
], {banner: false});
