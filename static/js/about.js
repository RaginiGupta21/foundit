F.nav("about");
let rating = 0;
(async () => {
  const m = await F.meta();
  F.$("#exp").textContent = m.expiry_days;
  const label = {text: "Description", image: "Photo", category: "Category", location: "Place", date: "Date"};
  F.$("#weights").innerHTML = `<div class="bars">` + Object.entries(m.weights).map(([k, v]) =>
    `<div class="bar"><span>${label[k]}</span><div class="track2"><div class="fill" style="width:${v * 100 / 0.4}%"></div></div><span>${Math.round(v * 100)}%</span></div>`).join("") + `</div>`;
})();
F.$$("#stars button").forEach(b => b.addEventListener("click", () => { rating = Number(b.dataset.v); F.$$("#stars button").forEach(x => x.classList.toggle("on", Number(x.dataset.v) <= rating)); }));
F.$("#send").addEventListener("click", async () => {
  if (!rating) return F.toast("Please choose a star rating.", "err");
  try { await F.api("/api/feedback", {method: "POST", json: {rating, comment: F.$("#comment").value || null}}); F.$("#fb").innerHTML = "<p>🙏 Thank you - your feedback was recorded.</p>"; }
  catch (e) { F.toast(e.message, "err"); }
});
