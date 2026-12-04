F.nav("about");
let rating = 0;
(async () => {
  const m = await F.meta();
  F.$("#exp").textContent = m.expiry_days;
  for (const [k, v] of Object.entries(m.weights)) { const el = F.$("#w_" + k); if (el) el.textContent = Math.round(v * 100) + "%"; }
})();
F.$$("#stars button").forEach(b => b.addEventListener("click", () => { rating = Number(b.dataset.v); F.$$("#stars button").forEach(x => x.classList.toggle("on", Number(x.dataset.v) <= rating)); }));
F.$("#send").addEventListener("click", async () => {
  if (!rating) return F.toast("Please choose a star rating.", "err");
  try { await F.api("/api/feedback", {method: "POST", json: {rating, comment: F.$("#comment").value || null}});
    F.$("#fb").innerHTML = `<div class="center">${F.icon("circle-check", 34)}<p><strong>Thank you!</strong> Your feedback was recorded.</p></div>`; }
  catch (e) { F.toast(e.message, "err"); }
});
