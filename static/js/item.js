F.nav("browse");
const ID = Number(F.qs.get("id")); let IT, META;
const STEPS = [["open", "Reported"], ["claim_pending", "Claim made"], ["matched", "Verified match"], ["returned", "Returned"]];
const ACTIVE = ["open", "claim_pending"];

function tracker(status) {
  if (status === "closed" || status === "expired")
    return `<div class="notice info">${F.icon("info", 18)}<span>${F.statusBadge(status)} This report is no longer active.</span></div>`;
  const idx = STEPS.findIndex(s => s[0] === status);
  return `<ol class="tracker" aria-label="Status">${STEPS.map((s, i) => `<li class="${i <= idx ? "done" : ""}"${i === idx ? ' aria-current="step"' : ""}>${s[1]}</li>`).join("")}</ol>`;
}

async function load() {
  try { IT = await F.api(`/api/items/${ID}`, {headers: F.authHeaders(ID)}); }
  catch (e) { F.$("#view").innerHTML = F.empty("circle-x", "Report not found", F.esc(e.message), `<a class="btn sm" href="/browse.html">Browse reports</a>`); return; }
  document.title = IT.title + " - FoundIt";
  F.$("#crumb").textContent = IT.title;
  const row = (ic, k, v) => v ? `<dt>${F.icon(ic, 16)}${k}</dt><dd>${F.esc(v)}</dd>` : "";
  F.$("#view").innerHTML = `<div class="detail">
    <div class="media">${IT.image_url ? `<img alt="Photo of ${F.esc(IT.title)}" src="${F.esc(IT.image_url)}">` : F.catTile(IT.category, 96)}</div>
    <div>
      <div class="row" style="gap:8px">${F.kindBadge(IT.kind)}${F.statusBadge(IT.status)}${IT.is_demo ? '<span class="pill">demo data</span>' : ""}</div>
      <h1 class="mt">${F.esc(IT.title)}</h1>
      <p style="color:var(--text-2);font-size:1.04rem">${F.esc(IT.description) || '<span class="muted">No description provided.</span>'}</p>
      <dl class="facts">${row("tag", "Category", IT.category)}${row("palette", "Colour", IT.color)}${row("tag", "Brand", IT.brand)}
        ${row("map-pin", IT.kind === "lost" ? "Lost at" : "Found at", IT.zone_name)}${row("calendar", "Date", F.fmtDate(IT.event_date))}
        ${row("clock", "Reported", F.ago(IT.created_at))}${row("timer", "Expires", F.fmtDate(IT.expires_at))}</dl>
      ${tracker(IT.status)}
      ${IT.sensitive && !IT.is_owner ? `<div class="notice info">${F.icon("lock", 18)}<span>Details of ID cards and documents are hidden to protect the owner.</span></div>` : ""}
      <div class="row mt"><button class="btn secondary sm" id="share" type="button">${F.icon("share-2", 15)} Copy link</button><button class="btn ghost sm" id="flag" type="button">${F.icon("flag", 15)} Report this listing</button></div>
    </div></div>`;
  F.$("#share").addEventListener("click", () => F.copyText(location.href));
  F.$("#flag").addEventListener("click", async () => {
    const reason = prompt("What is wrong with this listing? (spam, inappropriate, sensitive information…)");
    if (reason && reason.trim().length >= 3) { try { await F.api(`/api/items/${ID}/flag`, {method: "POST", json: {reason}}); F.toast("Thanks - an admin will review it.", "ok"); } catch (er) { F.toast(er.message, "err"); } }
  });
  renderOwner(); renderClaimForm(); renderClaimsForFinder(); renderMatches();
}

// ---------------------------------------------------------------- owner tools
function renderOwner() {
  const box = F.$("#ownerbox");
  if (!IT.is_owner) { box.innerHTML = ""; return; }
  const active = ACTIVE.includes(IT.status);
  box.innerHTML = `<div class="card mt"><h3>${F.icon("key-round", 19)} This is your report ${F.help("h-owner", "You can see this because your <strong>manage key</strong> is saved in this browser. On another device, use <a href=\"/my.html\">My reports</a> to add the key. Your contact details and secret answer are never shown to others.")}</h3>
    <dl class="facts" style="border:0;padding:0;background:none;margin:10px 0">${IT.reporter_contact ? `<dt>${F.icon("phone", 16)}Your contact</dt><dd>${F.esc(IT.reporter_contact)} <span class="muted small">(private)</span></dd>` : ""}
      ${IT.verification_answer ? `<dt>${F.icon("fingerprint", 16)}Secret answer</dt><dd>${F.esc(IT.verification_answer)} <span class="muted small">(only you see this)</span></dd>` : ""}</dl>
    <div class="row">
      ${active ? `<button class="btn secondary sm" id="edit" type="button">${F.icon("pencil", 15)} Edit</button><button class="btn secondary sm" id="close" type="button">Close report</button>` : ""}
      ${IT.status === "matched" ? `<button class="btn success sm" id="returned" type="button">${F.icon("circle-check", 15)} Mark as returned</button>` : ""}
      <button class="btn danger sm" id="del" type="button">${F.icon("trash-2", 15)} Delete my report</button></div></div>`;
  const act = async (fn, msg) => { try { await fn(); F.toast(msg, "ok"); load(); } catch (e) { F.toast(e.message, "err"); } };
  const H = F.authHeaders(ID);
  F.$("#edit")?.addEventListener("click", openEdit);
  F.$("#close")?.addEventListener("click", () => confirm("Close this report? It will stop appearing in matches.") && act(() => F.api(`/api/items/${ID}/close`, {method: "POST", headers: H}), "Report closed"));
  F.$("#returned")?.addEventListener("click", () => act(() => F.api(`/api/items/${ID}/returned`, {method: "POST", headers: H}), "Marked as returned"));
  F.$("#del").addEventListener("click", async () => {
    if (!confirm("Permanently delete this report and its photo? This cannot be undone.")) return;
    try { await F.api(`/api/items/${ID}`, {method: "DELETE", headers: H}); F.forgetItem(ID); location.href = "/my.html"; } catch (e) { F.toast(e.message, "err"); }
  });
}
async function openEdit() {
  META = META || await F.meta();
  const dlg = F.$("#editdlg"), f = F.$("#editform"), max = new Date().toISOString().slice(0, 10);
  f.innerHTML = `<h2 id="edit-h">Edit report</h2>
    <label for="e_title">Title</label><input id="e_title" name="title" value="${F.esc(IT.title)}" maxlength="80">
    <label for="e_desc">Description</label><textarea id="e_desc" name="description" maxlength="1000">${F.esc(IT.description)}</textarea>
    <div class="two"><div><label for="e_color">Colour</label><input id="e_color" name="color" value="${F.esc(IT.color || "")}"></div><div><label for="e_brand">Brand</label><input id="e_brand" name="brand" value="${F.esc(IT.brand || "")}"></div></div>
    <div class="two"><div><label for="e_zone">Place</label><select id="e_zone" name="zone_id"></select></div><div><label for="e_date">Date</label><input id="e_date" type="date" name="event_date" value="${IT.event_date}" max="${max}"></div></div>
    <label for="e_contact">Contact</label><input id="e_contact" name="reporter_contact" value="${F.esc(IT.reporter_contact || "")}">
    ${IT.kind === "found" ? `<label for="e_q">Verification question</label><input id="e_q" name="verification_question" value="${F.esc(IT.verification_question || "")}">
      <label for="e_a">Correct answer</label><input id="e_a" name="verification_answer" value="${F.esc(IT.verification_answer || "")}">` : ""}
    <div class="row mt-lg"><span class="grow"></span><button type="button" class="btn secondary" id="cancel">Cancel</button><button type="button" class="btn" id="save">Save changes</button></div>`;
  F.fillSelect(f.elements.zone_id, META.zones.map(z => ({value: z.id, label: z.name})), {selected: IT.zone_id});
  F.$("#cancel").addEventListener("click", () => dlg.close());
  F.$("#save").addEventListener("click", async () => {
    const body = {}; for (const el of f.elements) if (el.name && el.value !== "") body[el.name] = el.name === "zone_id" ? Number(el.value) : el.value;
    try { await F.api(`/api/items/${ID}`, {method: "PATCH", json: body, headers: F.authHeaders(ID)}); dlg.close(); F.toast("Saved. Matches are being refreshed.", "ok"); setTimeout(load, 600); }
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
  if (!claims.length) { box.innerHTML = `<div class="card mt"><h3>${F.icon("inbox", 19)} Claims</h3><p class="muted small" style="margin:0">No one has claimed this item yet. You will see claims here.</p></div>`; return; }
  const cls = {approved: "s-returned", rejected: "s-closed", pending: "s-claim_pending"};
  box.innerHTML = `<div class="card mt"><h3>${F.icon("inbox", 19)} Claims to review</h3>
    <div class="notice info">${F.icon("info", 18)}<span>Compare the claimant's answer with your secret answer. The similarity is only a hint: <strong>you decide</strong>.</span></div>` +
    claims.map(c => `<div class="claimrow" data-id="${c.id}">
      <div class="row" style="gap:10px"><strong>${F.esc(c.claimant_name || "Claimant")}</strong><span class="badge ${cls[c.status]}">${c.status}</span><span class="muted small">${F.ago(c.created_at)}</span><span class="grow"></span><span class="pill">${F.icon("sparkles", 14)} answer similarity ${F.pct(c.answer_similarity)}</span></div>
      <div class="answers"><div><small>Their answer</small><strong>${F.esc(c.claimant_answer)}</strong></div><div><small>Your answer</small><strong>${F.esc(IT.verification_answer || "")}</strong></div></div>
      <p class="small muted" style="margin:0 0 10px">${F.icon("phone", 14)} Their contact (shown to you for hand-over): ${F.esc(c.claimant_contact)}</p>
      ${c.status === "pending" ? `<div class="row"><button class="btn success sm" data-d="approve" type="button">${F.icon("check", 15)} Approve and reveal my contact</button><button class="btn danger sm" data-d="reject" type="button">${F.icon("x", 15)} Reject</button></div>` : ""}</div>`).join("") + `</div>`;
  F.$$("[data-d]", box).forEach(b => b.addEventListener("click", async () => {
    const id = b.closest(".claimrow").dataset.id;
    if (b.dataset.d === "approve" && !confirm("Approve this claim? Your hand-over contact will be shown to the claimant.")) return;
    try { await F.api(`/api/claims/${id}/decide`, {method: "POST", json: {decision: b.dataset.d}, headers: F.authHeaders(ID)}); F.toast("Decision saved", "ok"); if (b.dataset.d === "approve") F.mission.mark("approved"); load(); }
    catch (e) { F.toast(e.message, "err"); }
  }));
}

// ---------------------------------------------------------------- claimant: claim form
function renderClaimForm() {
  const box = F.$("#claimform"); box.innerHTML = "";
  if (IT.kind === "lost" && !IT.is_owner && ACTIVE.includes(IT.status)) {
    box.innerHTML = `<div class="card mt row" style="justify-content:space-between"><div><h3 style="margin:0">Think you found this?</h3><p class="muted" style="margin:4px 0 0">Post a found report and FoundIt will connect you with the owner.</p></div><a class="btn" href="/report.html?kind=found">${F.icon("hand-heart", 17)} I found it</a></div>`; return;
  }
  if (IT.kind !== "found" || IT.is_owner || !ACTIVE.includes(IT.status)) return;
  const myLost = F.myItems().filter(i => i.kind === "lost"), pre = Number(F.qs.get("lost")) || "";
  box.innerHTML = `<div class="card mt" id="claimcard"><h3>${F.icon("hand-heart", 19)} Is this yours?</h3>
    <p class="muted small">The finder kept one detail private. Answer the question below. The finder will review your answer before sharing any contact details.</p>
    <div class="notice info">${F.icon("fingerprint", 18)}<span><strong>${F.esc(IT.verification_question)}</strong> ${F.help("h-vq2", "The finder chose this question because only the real owner should know the answer. They will compare your answer with theirs before sharing any contact details.")}</span></div>
    <label for="c_ans">Your answer</label><input id="c_ans" maxlength="300">
    <label for="c_contact">How can the finder reach you?</label><input id="c_contact" maxlength="120" placeholder="Phone or email (shown only to the finder)">
    <label for="c_name">Your name <span class="opt">(optional)</span></label><input id="c_name" maxlength="60">
    ${myLost.length ? `<label for="c_lost">Link to my lost report <span class="opt">(optional, improves matching statistics)</span></label>
      <select id="c_lost"><option value="">None</option>${myLost.map(l => `<option value="${l.id}" ${l.id === pre ? "selected" : ""}>#${l.id} ${F.esc(l.title)}</option>`).join("")}</select>` : ""}
    <div class="row mt-lg"><button class="btn" id="c_go" type="button">${F.icon("send", 16)} Send claim</button></div></div>`;
  F.$("#c_go").addEventListener("click", async () => {
    const lostId = F.$("#c_lost") ? Number(F.$("#c_lost").value) || null : null, btn = F.$("#c_go"); btn.disabled = true;
    try {
      const c = await F.api("/api/claims", {method: "POST", json: {found_id: ID, answer: F.$("#c_ans").value, contact: F.$("#c_contact").value,
        name: F.$("#c_name").value || null, lost_id: lostId, lost_token: lostId ? F.tokenFor(lostId) : null}});
      F.saveClaim({id: c.id, token: c.claim_token, found_id: ID, title: IT.title});
      F.mission.mark("claimed");
      location.href = `/claim.html?id=${c.id}`;
    } catch (e) { F.toast(e.message, "err"); btn.disabled = false; }
  });
}

// ---------------------------------------------------------------- smart matches
async function renderMatches() {
  const box = F.$("#matchbox");
  if (!ACTIVE.includes(IT.status)) { box.innerHTML = ""; return; }
  box.innerHTML = `<div class="mt-lg">${F.skeletonCards(0)}<div class="skel" style="height:150px"></div></div>`;
  let r; try { r = await F.api(`/api/items/${ID}/matches`); } catch { box.innerHTML = ""; return; }
  const head = `<div class="section-head mt-lg"><div><span class="eyebrow">${F.icon("sparkles", 15)} Smart matches ${F.help("h-match", "Each bar compares one signal (description, photo, category, place, date) from 0 to 100%. They are combined into the match score. <strong>It is a similarity score, not a probability</strong>, so always verify with the finder. <a href=\"/about.html\">How it works</a>")}</span><h2>${IT.kind === "lost" ? "Found items that may be yours" : "Lost reports that may belong to this item"}</h2></div></div>`;
  if (!r.matches.length) {
    box.innerHTML = head + F.empty("scan-search", "No likely matches yet", `New reports are checked automatically, so check back soon.${IT.kind === "lost" ? " You can also browse found items." : ""}`,
      IT.kind === "lost" ? `<a class="btn secondary sm" href="/browse.html?kind=found">Browse found items</a>` : ""); return;
  }
  box.innerHTML = head + `<p class="muted small">Scores combine description, photo, category, place and date. Hover a bar to see its weight. These are <strong>similarity scores, not probabilities</strong>.</p>` +
    r.matches.map((m, i) => {
      const o = m.other, lostId = IT.kind === "lost" ? IT.id : o.id;
      return `<article class="match${i === 0 ? " top" : ""}" data-m="${m.match_id}">
        <a class="mpic" href="/item.html?id=${o.id}" aria-label="Open ${F.esc(o.title)}">${F.media(o, 40)}</a>
        <div><div class="row" style="gap:8px">${i === 0 ? '<span class="badge c-high">Best match</span>' : ""}${F.kindBadge(o.kind)}<span class="badge c-${m.confidence}">${m.confidence} confidence</span></div>
          <a class="match-title" href="/item.html?id=${o.id}">${F.esc(o.title)}</a>
          <div class="small muted" style="display:flex;gap:14px;flex-wrap:wrap"><span>${F.icon("map-pin", 14)} ${F.esc(o.zone_name)}</span><span>${F.icon("calendar", 14)} ${F.fmtDate(o.event_date)}</span></div>
          ${F.scoreBars(m.breakdown, m.weights_used)}
          <div class="chips">${m.reasons.map(x => `<span class="chip">${F.esc(x)}</span>`).join("")}</div></div>
        <div class="score">${F.ring(m.score_total)}<span class="small muted">match #${m.rank}</span>
          <div class="row" style="gap:6px;justify-content:center">
            ${IT.kind === "lost" ? `<a class="btn sm" href="/item.html?id=${o.id}&lost=${lostId}">This is mine</a>` : `<a class="btn sm secondary" href="/item.html?id=${o.id}">View</a>`}
            ${IT.is_owner ? `<button class="icon-btn" style="width:34px;height:34px" data-fb="good" type="button" aria-label="Looks right" title="Looks right">${F.icon("thumbs-up", 16)}</button><button class="icon-btn" style="width:34px;height:34px" data-fb="bad" type="button" aria-label="Not a match" title="Not a match">${F.icon("thumbs-down", 16)}</button>` : ""}</div>
          ${m.feedback ? `<div class="small muted">You rated: ${m.feedback === "good" ? "looks right" : "not a match"}</div>` : ""}</div></article>`;
    }).join("");
  F.animate(box);
  if (IT.kind === "lost" && IT.is_owner) F.mission.mark("saw_match");
  F.$$("[data-fb]", box).forEach(b => b.addEventListener("click", async () => {
    try { await F.api(`/api/matches/${b.closest(".match").dataset.m}/feedback`, {method: "POST", json: {feedback: b.dataset.fb}, headers: F.authHeaders(ID)}); F.toast("Thanks. This helps improve matching.", "ok"); renderMatches(); }
    catch (e) { F.toast(e.message, "err"); }
  }));
}
load();

Tour.register("item", [
  {target: ".detail .media", title: "The report", body: "Photo (or a category icon), description, place and date. Details of ID cards and documents are hidden to protect the owner."},
  {target: ".tracker", optional: true, title: "Status tracker", body: "Follow progress: <strong>Reported</strong>, <strong>Claim made</strong>, <strong>Verified match</strong>, <strong>Returned</strong>."},
  {target: "#ownerbox", optional: true, title: "Your private controls", body: "Only you see this panel. Edit the report, close it, delete it, or mark it returned once handed over."},
  {target: "#matchbox .match", optional: true, title: "A smart match", body: "The ring is the overall match score. The bars show each signal, and the chips explain why it matched. Use the thumbs to tell us if it looks right."},
  {target: "#claimcard", optional: true, title: "Is this yours?", body: "Answer the finder's private question. They review your answer and decide before any contact details are shared."},
  {target: "#claimsbox", optional: true, title: "Claims to review", body: "Compare each claimant's answer with your secret answer. Approve only when you are convinced."},
]);
