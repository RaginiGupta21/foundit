F.nav("browse");
const ID = Number(F.qs.get("id")); let IT, META;

const STEPS = [["open", "Reported"], ["claim_pending", "Claim made"], ["matched", "Verified match"], ["returned", "Returned"]];
function tracker(status) {
  if (status === "closed" || status === "expired") return `<p>${F.statusBadge(status)} <span class="muted small">This report is no longer active.</span></p>`;
  const idx = STEPS.findIndex(s => s[0] === status);
  return `<div class="track">${STEPS.map((s, i) => `<div class="${i <= idx ? "done" : ""}">${s[1]}</div>`).join("")}</div>`;
}

async function load() {
  try { IT = await F.api(`/api/items/${ID}`, {headers: F.authHeaders(ID)}); }
  catch (e) { F.$("#view").innerHTML = `<div class="card center"><h2>Report not found</h2><p class="muted">${F.esc(e.message)}</p></div>`; return; }
  document.title = IT.title + " - FoundIt";
  const row = (k, v) => v ? `<dt>${k}</dt><dd>${F.esc(v)}</dd>` : "";
  F.$("#view").innerHTML = `<div class="detail">
    <div class="photo">${IT.image_url ? `<img alt="Photo of the item" src="${F.esc(IT.image_url)}">` : (F.EMOJI[IT.category] || "📦")}</div>
    <div>
      <div>${F.kindBadge(IT.kind)} ${F.statusBadge(IT.status)} ${IT.is_demo ? '<span class="badge c-low">demo data</span>' : ""}</div>
      <h1 class="mt">${F.esc(IT.title)}</h1>
      <p>${F.esc(IT.description) || '<span class="muted">No description.</span>'}</p>
      <dl class="facts">${row("Category", IT.category)}${row("Colour", IT.color)}${row("Brand", IT.brand)}
        ${row(IT.kind === "lost" ? "Lost at" : "Found at", IT.zone_name)}${row("Date", F.fmtDate(IT.event_date))}
        ${row("Reported", F.ago(IT.created_at))}${row("Expires", F.fmtDate(IT.expires_at))}</dl>
      ${tracker(IT.status)}
      ${IT.sensitive && !IT.is_owner ? '<div class="notice info">🔒 Details of ID cards and documents are hidden to protect the owner.</div>' : ""}
      <p class="small muted"><a href="#" id="flag">Report this listing</a></p>
    </div></div>`;
  F.$("#flag").addEventListener("click", async e => {
    e.preventDefault();
    const reason = prompt("What is wrong with this listing? (spam, inappropriate, sensitive information…)");
    if (reason && reason.trim().length >= 3) { try { await F.api(`/api/items/${ID}/flag`, {method: "POST", json: {reason}}); F.toast("Thanks - an admin will review it.", "ok"); } catch (er) { F.toast(er.message, "err"); } }
  });
  renderOwner(); renderClaimForm(); renderClaimsForFinder(); renderMatches();
}

// ---------------------------------------------------------------- owner tools
function renderOwner() {
  const box = F.$("#ownerbox");
  if (!IT.is_owner) { box.innerHTML = ""; return; }
  const active = ["open", "claim_pending"].includes(IT.status);
  box.innerHTML = `<div class="card mt"><h3>🔑 This is your report</h3>
    <dl class="facts">${IT.reporter_contact ? `<dt>Your contact</dt><dd>${F.esc(IT.reporter_contact)} <span class="muted small">(private)</span></dd>` : ""}
      ${IT.verification_answer ? `<dt>Secret answer</dt><dd>${F.esc(IT.verification_answer)} <span class="muted small">(only you see this)</span></dd>` : ""}</dl>
    <div class="row">
      ${active ? `<button class="btn ghost small" id="edit">✏️ Edit</button><button class="btn ghost small" id="close">Close report</button>` : ""}
      ${IT.status === "matched" ? `<button class="btn ok small" id="returned">✅ Mark as returned</button>` : ""}
      <button class="btn danger small" id="del">🗑 Delete my report</button></div></div>`;
  const act = async (fn, msg) => { try { await fn(); F.toast(msg, "ok"); load(); } catch (e) { F.toast(e.message, "err"); } };
  const H = F.authHeaders(ID);
  F.$("#edit")?.addEventListener("click", openEdit);
  F.$("#close")?.addEventListener("click", () => confirm("Close this report? It will stop appearing in matches.") && act(() => F.api(`/api/items/${ID}/close`, {method: "POST", headers: H}), "Report closed"));
  F.$("#returned")?.addEventListener("click", () => act(() => F.api(`/api/items/${ID}/returned`, {method: "POST", headers: H}), "Marked as returned 🎉"));
  F.$("#del").addEventListener("click", async () => {
    if (!confirm("Permanently delete this report and its photo? This cannot be undone.")) return;
    try { await F.api(`/api/items/${ID}`, {method: "DELETE", headers: H}); F.forgetItem(ID); location.href = "/my.html"; } catch (e) { F.toast(e.message, "err"); }
  });
}

async function openEdit() {
  META = META || await F.meta();
  const dlg = F.$("#editdlg"), f = F.$("#editform");
  f.innerHTML = `<h2>Edit report</h2>
    <label>Title</label><input name="title" value="${F.esc(IT.title)}" maxlength="80">
    <label>Description</label><textarea name="description" maxlength="1000">${F.esc(IT.description)}</textarea>
    <div class="two"><div><label>Colour</label><input name="color" value="${F.esc(IT.color || "")}"></div><div><label>Brand</label><input name="brand" value="${F.esc(IT.brand || "")}"></div></div>
    <div class="two"><div><label>Place</label><select name="zone_id"></select></div><div><label>Date</label><input type="date" name="event_date" value="${IT.event_date}" max="${new Date().toISOString().slice(0, 10)}"></div></div>
    <label>Contact</label><input name="reporter_contact" value="${F.esc(IT.reporter_contact || "")}">
    ${IT.kind === "found" ? `<label>Verification question</label><input name="verification_question" value="${F.esc(IT.verification_question || "")}">
      <label>Correct answer</label><input name="verification_answer" value="${F.esc(IT.verification_answer || "")}">` : ""}
    <div class="row mt"><span class="grow"></span><button type="button" class="btn ghost" id="cancel">Cancel</button><button type="button" class="btn" id="save">Save changes</button></div>`;
  F.fillSelect(f.elements.zone_id, META.zones.map(z => ({value: z.id, label: z.name})), {selected: IT.zone_id});
  F.$("#cancel").addEventListener("click", () => dlg.close());
  F.$("#save").addEventListener("click", async () => {
    const body = {}; for (const el of f.elements) if (el.name && el.value !== "") body[el.name] = el.name === "zone_id" ? Number(el.value) : el.value;
    try { await F.api(`/api/items/${ID}`, {method: "PATCH", json: body, headers: F.authHeaders(ID)}); dlg.close(); F.toast("Saved - matches are being refreshed", "ok"); setTimeout(load, 600); }
    catch (e) { F.toast(e.message, "err"); }
  });
  dlg.showModal();
}

// ---------------------------------------------------------------- finder: manage claims
async function renderClaimsForFinder() {
  const box = F.$("#claimsbox"); box.innerHTML = "";
  if (!(IT.is_owner && IT.kind === "found")) return;
  let claims = [];
  try { claims = await F.api(`/api/items/${ID}/claims`, {headers: F.authHeaders(ID)}); } catch { return; }
  if (!claims.length) { box.innerHTML = `<div class="card mt"><h3>🙋 Claims</h3><p class="muted small">No one has claimed this item yet.</p></div>`; return; }
  box.innerHTML = `<div class="card mt"><h3>🙋 Claims to review</h3><div class="notice info small">Compare the claimant's answer with your secret answer. The similarity score is only a hint - <b>you decide</b>.</div>` +
    claims.map(c => `<div class="claimrow" data-id="${c.id}">
      <div class="row"><b>${F.esc(c.claimant_name || "Claimant")}</b><span class="badge ${c.status === "approved" ? "s-returned" : c.status === "rejected" ? "s-closed" : "s-claim_pending"}">${c.status}</span><span class="muted small">${F.ago(c.created_at)}</span></div>
      <p class="small" style="margin:6px 0">Their answer: <b>${F.esc(c.claimant_answer)}</b><br>Your answer: <b>${F.esc(IT.verification_answer || "")}</b> · text similarity <b>${F.pct(c.answer_similarity)}</b></p>
      <p class="small muted" style="margin:0 0 8px">Contact (revealed to you for hand-over): ${F.esc(c.claimant_contact)}</p>
      ${c.status === "pending" ? `<div class="row"><button class="btn ok small" data-d="approve">✓ Approve - reveal my contact</button><button class="btn danger small" data-d="reject">✗ Reject</button></div>` : ""}</div>`).join("") + `</div>`;
  F.$$("[data-d]", box).forEach(b => b.addEventListener("click", async () => {
    const id = b.closest(".claimrow").dataset.id;
    if (b.dataset.d === "approve" && !confirm("Approve this claim? Your hand-over contact will be shown to the claimant.")) return;
    try { await F.api(`/api/claims/${id}/decide`, {method: "POST", json: {decision: b.dataset.d}, headers: F.authHeaders(ID)}); F.toast("Decision saved", "ok"); load(); }
    catch (e) { F.toast(e.message, "err"); }
  }));
}

// ---------------------------------------------------------------- claimant: claim form
function renderClaimForm() {
  const box = F.$("#claimform"); box.innerHTML = "";
  if (IT.kind === "lost" && !IT.is_owner && ["open", "claim_pending"].includes(IT.status)) {
    box.innerHTML = `<div class="card mt"><h3>Think you found this?</h3><p class="muted">Post a found report - FoundIt will connect you with the owner.</p><a class="btn" href="/report.html?kind=found">🙌 I found it</a></div>`; return;
  }
  if (IT.kind !== "found" || IT.is_owner || !["open", "claim_pending"].includes(IT.status)) return;
  const myLost = F.myItems().filter(i => i.kind === "lost");
  const pre = Number(F.qs.get("lost")) || "";
  box.innerHTML = `<div class="card mt" id="claimcard"><h3>🙋 Is this yours?</h3>
    <p class="muted small">The finder kept one detail private. Answer the question below - the finder will review your answer before sharing any contact details.</p>
    <div class="notice info"><b>${F.esc(IT.verification_question)}</b></div>
    <label>Your answer</label><input id="c_ans" maxlength="300">
    <label>How can the finder reach you?</label><input id="c_contact" maxlength="120" placeholder="Phone or email (shown only to the finder)">
    <label>Your name <span class="opt">(optional)</span></label><input id="c_name" maxlength="60">
    ${myLost.length ? `<label>Link to my lost report <span class="opt">(optional, improves matching statistics)</span></label>
      <select id="c_lost"><option value="">— none —</option>${myLost.map(l => `<option value="${l.id}" ${l.id === pre ? "selected" : ""}>#${l.id} ${F.esc(l.title)}</option>`).join("")}</select>` : ""}
    <div class="row mt"><button class="btn" id="c_go">Send claim</button></div></div>`;
  F.$("#c_go").addEventListener("click", async () => {
    const lostId = F.$("#c_lost") ? Number(F.$("#c_lost").value) || null : null;
    const btn = F.$("#c_go"); btn.disabled = true;
    try {
      const c = await F.api("/api/claims", {method: "POST", json: {found_id: ID, answer: F.$("#c_ans").value, contact: F.$("#c_contact").value,
        name: F.$("#c_name").value || null, lost_id: lostId, lost_token: lostId ? F.tokenFor(lostId) : null}});
      F.saveClaim({id: c.id, token: c.claim_token, found_id: ID, title: IT.title});
      location.href = `/claim.html?id=${c.id}`;
    } catch (e) { F.toast(e.message, "err"); btn.disabled = false; }
  });
}

// ---------------------------------------------------------------- smart matches
async function renderMatches() {
  const box = F.$("#matchbox");
  if (!["open", "claim_pending"].includes(IT.status)) { box.innerHTML = ""; return; }
  let r; try { r = await F.api(`/api/items/${ID}/matches`); } catch { return; }
  const title = IT.kind === "lost" ? "✨ Smart matches - found items that may be yours" : "✨ Smart matches - lost reports that may belong to this item";
  if (!r.matches.length) {
    box.innerHTML = `<div class="card mt"><h2>${title}</h2><p class="muted">No likely matches yet. New reports are checked automatically - check back soon${IT.kind === "lost" ? ", or <a href='/browse.html?kind=found'>browse found items</a>" : ""}.</p></div>`; return;
  }
  box.innerHTML = `<h2 class="mt">${title}</h2><p class="muted small">Scores combine description, photo, category, place and date. Hover a bar to see its weight. They are <b>similarity scores, not probabilities</b>.</p>` +
    r.matches.map(m => {
      const o = m.other, lostId = IT.kind === "lost" ? IT.id : o.id;
      return `<div class="match" data-m="${m.match_id}">
        <a class="mpic" href="/item.html?id=${o.id}">${F.pic(o)}</a>
        <div><div>${F.kindBadge(o.kind)} <span class="badge c-${m.confidence}">${m.confidence} confidence</span></div>
          <a href="/item.html?id=${o.id}"><b>${F.esc(o.title)}</b></a>
          <div class="small muted">📍 ${F.esc(o.zone_name)} · ${F.fmtDate(o.event_date)}</div>
          ${F.scoreBars(m.breakdown, m.weights_used)}
          <ul class="reasons">${m.reasons.map(x => `<li>${F.esc(x)}</li>`).join("")}</ul></div>
        <div class="score"><big>${Math.round(m.score_total * 100)}%</big><span class="small muted">match #${m.rank}</span>
          <div class="row mt" style="gap:6px">
            ${IT.kind === "lost" ? `<a class="btn small" href="/item.html?id=${o.id}&lost=${lostId}">This is mine</a>` : `<a class="btn small ghost" href="/item.html?id=${o.id}">View</a>`}
            ${IT.is_owner ? `<button class="btn ghost small" data-fb="good" title="Looks right">👍</button><button class="btn ghost small" data-fb="bad" title="Not a match">👎</button>` : ""}</div>
          ${m.feedback ? `<div class="small muted mt">You rated: ${m.feedback === "good" ? "👍" : "👎"}</div>` : ""}</div></div>`;
    }).join("");
  F.$$("[data-fb]", box).forEach(b => b.addEventListener("click", async () => {
    try { await F.api(`/api/matches/${b.closest(".match").dataset.m}/feedback`, {method: "POST", json: {feedback: b.dataset.fb}, headers: F.authHeaders(ID)}); F.toast("Thanks - this helps improve matching", "ok"); renderMatches(); }
    catch (e) { F.toast(e.message, "err"); }
  }));
}
load();
