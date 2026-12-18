"use strict";
let S = null;
const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const money = (v) => (v == null ? "-" : "$" + Number(v).toFixed(4));
const STAGE = {
  W1: "Problem and success",
  W2: "Options and decision",
  W3: "Future state",
  W4: "Prototype",
  W5: "Adoption",
};
function stageCode(id) { return String(id || "").replace(/^D([1-5])$/, "W$1"); }
function stageName(id) { const code = stageCode(id); return STAGE[code] || code; }
function stageList(ids) { return (ids || []).map(stageName).join(", "); }
function stageBranch(branch) {
  return String(branch || "").replace(/\/D([1-5])(?=\/|$)/g, (_, n) => "/W" + n);
}
const TITLES = { overview: "Overview", sdlc: "SDLC flow", tokens: "Token consumption", calls: "Model and agent calls",
  case_selection: "Case selection", functional: "Functional completeness", api_health: "API health" };
const SDLC_LABEL = { waiting: "Waiting", active: "Running", done: "Completed", failed: "Failed", blocked: "Stopped",
  running: "Running", completed: "Completed" };
let sdlcRun = null;
let hotFocus = "";
let hotMetric = "";
let hotPicked = false;
let hotPhase = "";
let hotView = localStorage.getItem("hotView") || "heatmap";
const HOT_VIEWS = [["heatmap", "Score heatmap"], ["landscape", "Opportunity landscape"], ["readiness", "W1–W5 readiness"]];
const CASE_LABEL = {
  "case-retail": "Retail",
  "case-air-travel": "Cruise",
  "case-banking": "Cards",
  "case-telecom": "Broadband",
  "case-insurance": "Motor",
  "case-domain-neutral": "Kitchen",
};
function caseLabel(row) {
  return (row && (CASE_LABEL[row.case_id] || row.title)) || "";
}
function publicText(value) {
  return String(value || "").replace(/case-[a-z0-9-]+/g, (id) => CASE_LABEL[id] || id);
}
let currentView = localStorage.getItem("view") || "";

async function act(body) {
  if (document.body.dataset.busy === "1") return;
  document.body.dataset.busy = "1";
  if (body.action === "start_selection") {
    hotPhase = "score";
    paintHotBar();
  }
  const status = $("action-status");
  if (status) {
    status.textContent = body.action === "review"
      ? "Quality review is running. This usually takes one to two minutes. Leave this page as it is until the score appears."
      : "Working. Leave this page as it is until the step finishes.";
  }
  try {
    const r = await fetch("/api/action", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json();
    if (!r.ok) alert(`${r.status}: ${j.error}`);
    hotPhase = "";
    await load();
    return j;
  } catch (e) {
    alert(String(e));
  } finally {
    hotPhase = "";
    document.body.dataset.busy = "";
    if (status) status.textContent = "";
  }
}

function table(head, rows) {
  return `<table><thead><tr>${head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${
    rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}

function tabs() {
  $("tabs").innerHTML = S.tabs.map((t) => `<button data-t="${t}">${TITLES[t]}</button>`).join("");
  $("tabs").querySelectorAll("button").forEach((b) => (b.onclick = () => show(b.dataset.t)));
}
function show(t) {
  document.querySelectorAll(".tab").forEach((s) => s.classList.toggle("active", s.id === "tab-" + t));
  $("tabs").querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.t === t));
  localStorage.setItem("tab", t);
}
function viewSubtitle() {
  if (!S) return "";
  if (currentView === "solution_engineering" || currentView === "sdlc_engineering") {
    const pack = S.studio[currentView] || {};
    const key = currentView === "solution_engineering" ? "solutionSection" : "sdlcSection";
    const sections = pack.sections || [];
    const section = sections.find((s) => s.id === currentSection(sections, key));
    return (section && section.detail) || "";
  }
  return {
    hotspot: "Choose a file, upload, then start. The top three, the score heatmap, and the opportunity landscape open the detail.",
    console: "Engineering intelligence, the decision register, and workforce planning join this console later today.",
    solution: "The built application opens in this view. Frozen W1–W3 copy into the repository.",
  }[currentView] || "";
}
function paintSubtitle() {
  const el = $("view-sub");
  if (el) el.textContent = viewSubtitle();
}
function showView(v) {
  currentView = v;
  document.querySelectorAll(".view").forEach((s) => s.classList.toggle("active", s.id === "view-" + v));
  $("views").querySelectorAll("button").forEach((b) => b.classList.toggle("active", b.dataset.v === v));
  localStorage.setItem("view", v);
  paintSubtitle();
}
function views() {
  $("views").innerHTML = S.studio.views.map((v) => `<button data-v="${v.id}">${esc(v.title)}</button>`).join("");
  $("views").querySelectorAll("button").forEach((b) => (b.onclick = () => showView(b.dataset.v)));
}

function overview() {
  const o = S.overview;
  const nextFor = {};
  const notes = [];
  (o.alerts || []).forEach((a) => {
    if (a && typeof a === "object" && a.kind === "do" && a.stage) nextFor[stageCode(a.stage)] = a.action;
    else notes.push(typeof a === "string" ? a : ((a && (a.action || a.title)) || ""));
  });
  const noteLine = notes.filter(Boolean).map(esc).join(" · ");
  $("alerts").innerHTML = `<p class="muted">Now: ${esc(stageName(o.stage))}</p>` +
    (noteLine ? `<p class="muted">${noteLine}</p>` : "");
  $("dtable").querySelector("thead").innerHTML = "<tr><th>Deliverable</th><th>Versions</th><th>Gate</th><th>Score</th><th>EQI</th><th>Frozen</th><th>Next</th></tr>";
  $("dtable").querySelector("tbody").innerHTML = Object.entries(o.deliverables).map(([d, x]) => {
    const r = x.review;
    const gate = x.frozen ? '<span class="ok">accepted</span>' : (d === "W4" ? "exempt" : r ? (r.passed ? '<span class="ok">PASS</span>' : '<span class="bad">FAIL</span>') : "-");
    const next = x.frozen ? "" : nextFor[stageCode(d)];
    return `<tr><td>${esc(stageName(d))}</td><td>${x.versions}</td><td>${gate}</td><td>${r && r.overall != null ? r.overall : "-"}</td><td>${r && r.eqi != null ? r.eqi : "-"}</td><td>${x.frozen ? "yes" : "no"}</td><td class="${next ? "next-step" : ""}">${esc(next || "—")}</td></tr>`;
  }).join("");
  if (!$("qr").contains(document.activeElement)) qualityReview();
  const br = Object.entries(o.code_changes || {});
  $("code").innerHTML = '<p class="muted">The SDLC tab shows branch, checkout, build, test, review, check-in, and merge for each change.</p>' +
    (br.length ? table(["Branch", "State", "Files", "R-ids", "Build", "Tests", "Conflicts", "Cost", ""],
    br.map(([k, b]) => [esc(stageBranch(b.branch)), esc(b.state), esc((b.files || []).join(", ")), esc((b.reqs || []).join(", ")),
      String(b.build_ok), String(b.test_ok), esc(b.conflicts), money(b.usd),
      b.state === "open" ? `<button class="act" onclick="act({action:'merge',run8:'${k}'})" ${b.merge_ready ? "" : "disabled"}>Merge to main</button>
       <button class="act" onclick="rejectBranch('${k}')">Reject</button>` : ""])) : '<p class="muted">No agent branches.</p>');
}

function sdlc() {
  const s = S.sdlc;
  const changes = s.changes || [];
  if (!changes.some((c) => c.run8 === sdlcRun)) sdlcRun = (changes.find((c) => c.state === "open") || changes[0] || {}).run8 || null;
  const change = changes.find((c) => c.run8 === sdlcRun);
  const steps = change ? change.steps : s.steps.map((step) => ({ ...step, state: "waiting" }));
  const rail = `<div class="flow">${steps.map((step, i) => `<article class="step ${esc(step.live || step.state)} ${change && change.current === step.id ? "current" : ""}">
    <small>0${i + 1} · ${esc(SDLC_LABEL[step.live || step.state] || step.state)}${change && change.current === step.id ? " · Active" : ""}</small><b>${esc(step.title)}</b><small>${esc(step.owner)}</small><small>${esc(step.detail)}</small></article>`).join("")}</div>`;
  const seats = `<div class="seats">${s.seats.map((seat) => `<article class="seat"><b>${esc(seat.agent)}</b><small>${esc(seat.role)}</small><small>${esc(seat.id)} · ${esc(seat.human_owner)}</small></article>`).join("")}</div>`;
  const picker = changes.length ? `<div class="changes">${changes.map((c) => `<button class="act ${c.run8 === sdlcRun ? "picked" : ""}" onclick="sdlcRun='${esc(c.run8)}';sdlc()">${esc(stageBranch(c.branch || c.run8))}</button>`).join("")}</div>` : "";
  let detail = "<p class=\"muted\">No code change is open. A turn opens a branch from main and checks it out in its own worktree.</p>";
  if (change) {
    const blockers = (change.merge_blockers || []).map((b) => `<li>${esc(b)}</li>`).join("");
    detail = `<p><b>${esc(stageBranch(change.branch))}</b> · ${esc(change.agent)} · ${esc(stageCode(change.deliverable))} · ${esc(change.state)}</p>
      <p>Checkout <span class="muted">${esc(change.worktree || "not checked out")}</span></p>
      <p>Build ${esc(change.build_ok)} · Test ${esc(change.test_ok)} · Review ${esc(change.conflicts || "not run")}</p>
      <p>Release note: ${change.release_note ? esc(change.release_note) : "Not committed on the branch yet."}</p>
      <p>Files ${esc((change.files || []).join(", ") || "none")} · Requirements ${esc((change.reqs || []).join(", ") || "none")} · ${money(change.usd)}</p>
      ${blockers ? `<p>Merge is waiting on:</p><ul>${blockers}</ul>` : ""}
      ${change.state === "open" ? `<button class="primary" onclick="act({action:'merge',run8:'${esc(change.run8)}'})" ${change.merge_ready ? "" : "disabled"}>Merge to main</button>
        <button class="act" onclick="rejectBranch('${esc(change.run8)}')">Reject</button>` : ""}
      ${change.merged_by ? `<p class="muted">Merged by ${esc(change.merged_by)} at ${esc(change.merged_at || "")}</p>` : ""}`;
  }
  $("sdlc").innerHTML = `<p>${esc(s.note)}</p>${rail}<h3>SDLC seats</h3>${seats}<h3>This change</h3>${picker}<div class="card">${detail}</div>`;
}
function rejectBranch(k) { const reason = prompt("Reason for rejecting this branch"); if (reason) act({ action: "reject", run8: k, reason }); }

function qualityReview() {
  if (document.body.dataset.busy === "1") return;
  const d = $("qr-d").value;
  const q = S.overview.quality_review[d];
  const last = q.versions[q.versions.length - 1];
  const rev = last && last.reviews && last.reviews.length ? last.reviews[last.reviews.length - 1] : null;
  const a9cycles = q.versions.filter((v) => v.disposition === "A9 remediation").length;
  document.body.dataset.a9cycle = a9cycles ? "1" : "";
  const versions = q.versions.map((v) => `<li>v${v.version} · ${esc(v.disposition)} · ${esc(v.created_at)} <a href="/files/${esc(v.path)}" target="_blank">open</a></li>`).join("");
  const blockedUpstream = q.missing_upstream.length > 0;
  const passed = !!(rev && rev.passed && rev.pdf_ok);
  const failed = !!(rev && !rev.passed);
  const needsReview = !!(last && !rev && d !== "W4");
  const gaps = (rev && rev.gaps) || [];
  const sevClass = (s) => (s === "critical" || s === "high" ? "red" : (s === "low" ? "" : "amber"));
  const counts = gaps.reduce((acc, g) => { const s = String(g.severity || "").toLowerCase(); acc[s] = (acc[s] || 0) + 1; return acc; }, {});
  const countLine = ["critical", "high", "medium", "low"].filter((s) => counts[s]).map((s) => `${counts[s]} ${s}`).join(" · ");
  const gapHtml = gaps.map((g) => {
    const sev = String(g.severity || "").toLowerCase();
    const fix = g.recommended_edit || g.issue || g.finding || "";
    return `<label class="gap-line"><input type="checkbox" class="gap" value="${esc(g.id)}" checked><span class="chip ${sevClass(sev)}">${esc(sev || "gap")}</span><b>${esc(g.id)}</b><span>${esc(fix)}</span></label>`;
  }).join("");
  const scoreLine = rev ? `<p>Score <b>${rev.summary.overall}</b> · ${esc(rev.summary.verdict)} · EQI ${rev.summary.eqi}</p>
    ${rev.pdf_path ? `<p><a href="/files/${esc(rev.pdf_path)}" target="_blank">Download the Overall Quality Report (PDF)</a></p>` : ""}
    <details><summary>Gate detail</summary><ul>${(rev.failures || []).map((f) => `<li>${esc(f)}</li>`).join("") || "<li>None.</li>"}</ul></details>` : "";
  let next = "";
  if (q.frozen) {
    next = `<div class="next"><h3>${stageName(d)} is frozen at v${q.frozen.version}</h3><p>This version is accepted. The next deliverable starts after you run the pipeline again.</p></div>`;
  } else if (d === "W4") {
    next = `<div class="next"><h3>Accept the prototype evidence</h3><p>Prototype is not scored. Accept and freeze records the proof-of-concept evidence.</p>
      <button class="primary" onclick="freeze('${d}')">Accept and freeze</button></div>`;
  } else if (needsReview) {
    next = `<div class="next"><h3>Next step: review version ${last.version}</h3>
      <p>Version ${last.version} has no review yet. The review calls A8 and spends Validate (${money(q.remaining.validate)} left). The page stays still for a minute or two, then shows the score.</p>
      ${blockedUpstream ? `<p class="bad">Upstream not frozen: ${esc(stageList(q.missing_upstream))}</p>` : ""}
      <button class="primary" id="run-review" ${blockedUpstream ? "disabled" : ""} onclick="act({action:'review',d:'${d}'})">Run quality review</button></div>`;
  } else if (failed) {
    next = `<div class="next"><h3>${stageName(d)} scored ${rev.summary.overall}. It needs 90.</h3>
      <p>Revise this draft from the gaps, then run the quality review on the new version.</p></div>
      <div class="card"><h3>Gaps${countLine ? " · " + esc(countLine) : ""}</h3>
      ${gapHtml || '<p class="muted">This review named no gaps. Edit the draft instead.</p>'}
      <p><button class="primary" id="send-gaps" ${gaps.length ? "" : "disabled"} onclick="send('${d}')">${a9cycles ? "Revise the draft again" : "Revise the draft from these gaps"}</button></p>
      <p class="muted">Writes the next version. Uses the Validate budget (${money(q.remaining.validate)} left).</p></div>`;
  } else if (passed) {
    next = `<div class="next"><h3>Next step: freeze version ${last.version}</h3>
      <p>The review passed (score ${rev.summary.overall}). Freeze accepts this version. Later deliverables stay blocked until you do.</p>
      <button class="primary" id="freeze-pass" onclick="freeze('${d}')">Accept and freeze</button></div>`;
  } else {
    next = `<div class="next"><h3>No draft yet</h3><p>Run the pipeline to draft ${stageName(d)}.</p></div>`;
  }
  const editBlock = q.frozen || d === "W4" ? "" : `<details class="card"><summary>${failed ? "Or edit version " + last.version + " yourself ($0)" : "Edit the draft yourself ($0)"}</summary>
    <p class="muted">Change the text, then save. Saving writes a new version. The review button stays off until that version exists.</p>
    <textarea id="edit" oninput="editDirty()"></textarea>
    <button class="act" id="save-edit" disabled onclick="act({action:'human_edit',d:'${d}',text:$('edit').value,expected_version:${q.index_version},note:'console edit'})">Save as human edit</button></details>`;
  const reviewLocked = failed ? `<p class="muted">The quality review stays off until a new version exists. Freeze stays off until that review reaches 90.</p>${scoreLine}` : "";
  const passedDetail = passed ? `<div class="card">${scoreLine}</div>` : "";
  $("qr").innerHTML = `${next}${reviewLocked}${passedDetail}${editBlock}
    <details class="card"><summary>Versions</summary><ul>${versions || "<li>none</li>"}</ul></details>`;
  const edit = $("edit");
  if (last && edit) {
    fetch(`/files/${last.path}`).then((r) => r.text()).then((t) => {
      if (!edit.value) { edit.value = t; edit.dataset.original = t; editDirty(); }
    });
  }
}
function editDirty() {
  const edit = $("edit");
  const btn = $("save-edit");
  if (!edit || !btn) return;
  btn.disabled = edit.value.trim() === (edit.dataset.original || "").trim();
}
function send(d) {
  const gaps = [...document.querySelectorAll(".gap:checked")].map((x) => x.value);
  if (!gaps.length) { alert("Select at least one gap to send."); return; }
  const again = document.body.dataset.a9cycle === "1";
  const question = again
    ? "A9 already edited this deliverable. Send the checked gaps again? This spends Validate and writes a new version."
    : "Send the checked gaps to A9? This spends Validate and writes a new version.";
  if (!confirm(question)) return;
  act({ action: "send_to_agents", d, note: $("note") ? $("note").value : "", gap_ids: gaps, confirm_cycle: again });
}
function freeze(d) {
  const reason = prompt("Typed reason for accept and freeze");
  if (!reason) return;
  const opt = d === "W2" ? prompt("Preferred option id (blank keeps the top-scoring option)") || null : null;
  act({ action: "freeze", d, reason, chosen_option: opt });
}

function tokens() {
  const t = S.tokens;
  $("tokens").innerHTML = Object.entries(t.envelopes).map(([p, e]) => {
    const pct = e.cap ? Math.min(100, (100 * e.spent) / e.cap) : 0;
    return `<div class="row"><b>${p}</b> ${money(e.spent)} of $${e.cap.toFixed(2)}${e.spendable ? "" : " (never spent)"}
      <div class="bar ${e.alert ? "alert" : ""}"><div style="width:${pct}%"></div></div></div>`;
  }).join("") + `<p>Key total (/key/info): ${t.key_total ?? "not available"} · mode ${esc(t.mode)}</p>` +
    table(["Model", "USD"], Object.entries(t.by_model).map(([k, v]) => [esc(k), money(v)])) +
    table(["Agent", "USD"], Object.entries(t.by_agent).map(([k, v]) => [esc(k), money(v)])) +
    table(["Deliverable", "USD"], Object.entries(t.by_deliverable).map(([k, v]) => [esc(k), money(v)]));
}

function calls() {
  const c = S.calls;
  const s = c.summary;
  $("strip").innerHTML = `<p>${s.calls} calls · ${money(s.usd)} · median ${s.latency_median_ms ?? "-"} ms · p95 ${s.latency_p95_ms ?? "-"} ms ·
    schema failures ${(100 * s.schema_failure_rate).toFixed(1)}% · retries ${(100 * s.retry_rate).toFixed(1)}%</p><p class="muted">${esc(s.note)}</p>`;
  $("calls").innerHTML = table(["Time", "Agent", "D", "Model / family", "Tokens in/out", "USD (source)", "Latency", "Tok/s", "Status", "Retries", "Parent", "Files"],
    c.rows.map((r) => [esc(r.started_at), esc(r.agent), esc(r.deliverable), `${esc(r.model_returned || r.model_requested)} / ${esc(r.family)}`,
      `${r.tokens_in ?? "-"} / ${r.tokens_out ?? "-"}`, `${money(r.usd)} (${esc(r.cost_source)})`, r.latency_ms ?? "-", r.tokens_per_s ?? "-",
      esc(r.status), r.retries ?? 0, esc((r.parent_run_id || "").slice(0, 8)),
      [r.prompt_path && `<a href="/files/${esc(r.prompt_path)}" target="_blank">prompt</a>`, r.response_path && `<a href="/files/${esc(r.response_path)}" target="_blank">response</a>`,
       r.langfuse_trace_id && `trace ${esc(r.langfuse_trace_id.slice(0, 8))}`].filter(Boolean).join(" ")]));
}

function cases() {
  const c = S.case_selection;
  const jump = '<p><button class="act" onclick="showView(\'hotspot\')">Open use case selection</button></p>';
  if (!c.selection) { $("cases").innerHTML = jump + '<p class="muted">No A1a scores yet. Upload a PDF on Use case selection, then start. A run waits until gate zero is recorded.</p>'; return; }
  const st = c.selection.stability;
  $("cases").innerHTML = jump + (st.stable === false ? `<div class="alert">Unstable across families: ${esc(publicText(st.reasons.join("; ")))}</div>` : "") +
    table(["Rank", "Case", "Weighted /100", "Feasibility", "Rationale", ""], c.selection.ranking.map((r, i) => [i + 1, esc(r.title), r.total, esc(r.feasibility), esc(r.rationale),
      c.lock ? (c.lock.case_id === r.case_id ? "<b>locked</b>" : "") : `<button class="act" onclick="pick('${r.case_id}', ${i})">Confirm this case</button>`])) +
    `<p>W1 ${c.d1_enabled ? "enabled" : "disabled until a case is confirmed"}.</p>`;
}
function pick(id, rank) {
  const reason = rank === 0 ? "" : prompt("This is not the top-ranked case. Typed reason for the override:");
  if (rank !== 0 && !reason) return;
  act({ action: "confirm_case", case_id: id, reason });
}

function functional() {
  const f = S.functional;
  $("functional").innerHTML = table(["Requirement", "Check", "Sign-off"], f.workbook.map((r) => [esc(r.req), esc(r.check),
    r.signoff ? `signed by ${esc(r.signoff.operator)}` : `<button class="act" onclick="act({action:'signoff',req:'${r.req}'})">Sign off</button>`])) +
    "<h3>Case requirements (A1b)</h3>" + table(["Id", "Text", "Tag", "Due now"], f.case_requirements.map((r) => [esc(r.id), esc(r.text), esc(r.tag), esc(JSON.stringify(r.due_now))]));
}

function health() {
  const h = S.api_health;
  $("health").innerHTML = table(["Probe", "Result"], [["GET /models", esc(h.models_status ?? "not probed")], ["GET /key/info", esc(h.key_info)],
    ["Spend mode", esc(h.spend_mode)], ["Local state", h.state_file ? "present" : "missing"], ["Langfuse", esc(h.langfuse)],
    ["Models offered", esc((h.models_available || []).join(", "))]]);
}

const TIMELINE_WORD = { done: "✓ Done", running: "● WIP", waiting: "○ Pending", failed: "✕ Failed", blocked: "⛔ Blocked" };
function progressTimeline(id, steps) {
  if (!steps.length) return "";
  const firstOpen = steps.findIndex((step) => step.state !== "done");
  const done = steps.filter((step) => step.state === "done").length;
  const width = firstOpen < 0 ? 100 : Math.round(((firstOpen + (steps[firstOpen].state === "waiting" ? 0 : 0.5)) / steps.length) * 100);
  const items = steps.map((step, index) => `<li class="${esc(step.state)}"><b>${step.n || index + 1}. ${esc(step.label)}</b><small>${esc(TIMELINE_WORD[step.state] || step.state)}</small></li>`).join("");
  const current = firstOpen >= 0 ? steps[firstOpen] : null;
  const subset = steps.some((step, index) => step.n && step.n !== index + 1);
  const hint = current && current.hint ? ` — ${current.hint.replace(/\.$/, "")}` : "";
  const note = current
    ? (subset
      ? `${current.label}${hint}.`
      : `Step ${firstOpen + 1} of ${steps.length} · ${current.label}${hint}.`)
    : (subset ? "All shown steps complete." : `All ${steps.length} steps complete.`);
  return `<div id="${esc(id)}" class="hot-progress" role="progressbar" aria-valuemin="0" aria-valuemax="${steps.length}" aria-valuenow="${done}" aria-valuetext="${esc(current ? current.label : "Completed")}">
    <div class="hot-progress-track"><div style="width:${width}%"></div></div>
    <ol class="hot-progress-steps">${items}</ol><p class="hot-progress-note">${esc(note)}</p></div>`;
}
function pipelineTimeline() {
  const map = { completed: "done", running: "running", waiting: "waiting" };
  return progressTimeline("eng-bar", (S.studio.pipeline || []).map((step) => ({
    label: step.title, hint: step.detail || "", state: map[step.live] || "waiting",
  })));
}
function sdlcSteps(flow, change) {
  const map = { done: "done", completed: "done", active: "running", running: "running", waiting: "waiting", failed: "failed", blocked: "blocked" };
  const raw = change ? change.steps : (flow.steps || []).map((step) => ({ ...step, state: "waiting" }));
  return raw.map((step, index) => ({
    id: step.id, n: index + 1, label: step.title,
    hint: [step.owner, step.detail].filter(Boolean).join(" — "),
    state: map[step.state] || map[step.live] || "waiting",
  }));
}
function alertCard(a) {
  if (!a) return "";
  if (typeof a === "string") return `<div class="alert">${esc(a)}</div>`;
  return `<div class="alert"><b>${esc(a.title || "Warning")}</b><p>${esc(a.detail || "")}</p><p class="alert-do">${esc(a.action || "")}</p></div>`;
}
function handoffAlert() {
  const bad = (S.studio.handoffs || []).filter((link) => link.broken);
  if (!bad.length) return "";
  return `<div class="alert">${bad.map((link) => esc(link.label + ": missing " + (link.missing || []).join(", "))).join("<br>")}</div>`;
}
function handoffCards(links) {
  return (links || []).map((link) => {
    const tone = link.broken ? "broken" : (link.live === "completed" ? "ok" : "");
    const label = link.broken ? "Broken handoff" : (SDLC_LABEL[link.live] || link.live);
    return `<article class="card handoff ${tone}"><small>${esc(label)}</small><h3>${esc(link.label)}</h3>
      <p class="muted">${esc(link.from)} → ${esc(link.to)}</p>
      <ul>${(link.carries || []).map((item) => {
        const mark = item.present ? '<span class="ok">carried</span>' : (link.broken ? '<span class="bad">missing</span>' : '<span class="muted">waiting</span>');
        return `<li>${mark} ${esc(item.name)}${item.preview ? " · " + esc(item.preview) : ""}</li>`;
      }).join("")}</ul></article>`;
  }).join("");
}
function bandColor(color) {
  return ["red", "amber", "green"].includes(color) ? color : "amber";
}
function bandChip(band) {
  if (!band) return "-";
  const score = band.score == null ? "" : `${band.score} · `;
  const pct = band.percent == null ? "" : ` · ${band.percent}%`;
  return `<span class="chip ${bandColor(band.color)}">${esc(score + band.label + pct)}</span>`;
}
function safeId(id) {
  return /^[A-Za-z0-9_-]+$/.test(String(id || "")) ? String(id) : "";
}
function focusHot(id, metric) {
  hotFocus = safeId(id);
  hotMetric = safeId(metric || "");
  hotspot();
}
async function uploadPdf() {
  const input = $("pdf-file");
  const file = input && input.files && input.files[0];
  if (!file) { alert("Choose a PDF first."); return; }
  if (document.body.dataset.busy === "1") return;
  document.body.dataset.busy = "1";
  hotPhase = "upload";
  paintHotBar();
  try {
    const r = await fetch("/api/upload", { method: "POST", headers: { "content-type": "application/pdf" }, body: await file.arrayBuffer() });
    const j = await r.json();
    if (!r.ok) alert(j.error || r.status);
    hotPhase = "";
    hotPicked = false;
    await load();
  } catch (e) {
    alert(String(e));
  } finally {
    hotPhase = "";
    document.body.dataset.busy = "";
    if ($("action-status")) $("action-status").textContent = "";
  }
}

function confirmControl(row, h) {
  const id = safeId(row.case_id);
  if (!id) return "";
  if (h.lock) return h.lock.case_id === id ? "<b>in the pipeline</b>" : "";
  return `<button class="act" onclick="pick('${id}', ${row.rank - 1})">${row.priority === "high" ? "Confirm high priority" : "Confirm"}</button>`;
}
function criterionLabels(scores) {
  return Object.fromEntries(((scores || {}).criteria || []).map((c) => [c.id, c.label]));
}
function drillHtml(row, h) {
  const labels = criterionLabels(h.scores);
  const name = (c) => labels[c.id] || c.id;
  const metric = (row.criteria || []).find((c) => c.id === hotMetric);
  const total = row.total == null ? "-" : Number(row.total).toFixed(2);
  return `<article class="card drill"><small>DETAIL · ${esc(caseLabel(row))}</small><h3>${esc(row.title)}</h3>
    <p class="hot-kpi">${total} <small>/100</small></p>
    <p>${bandChip(row.overall)} · Rank #${row.rank}${row.priority === "high" ? " · High priority" : ""}${row.feasibility ? " · Feasibility " + esc(row.feasibility) : ""}</p>
    ${(row.criteria || []).map((c) => `<div class="row hot-metric"><span>${esc(name(c))}<span class="meter ${bandColor(c.color)}"><i style="width:${c.score * 20}%"></i></span></span><b>${c.score}/5</b><span>${(c.score * c.weight / 5).toFixed(2)} pts</span></div>`).join("")}
    ${metric ? `<div class="hot-selected"><small>SELECTED HOTSPOT</small><p><b>${esc(name(metric))}</b> · ${metric.score}/5 · ${esc(metric.label)} · ${(metric.score * metric.weight / 5).toFixed(2)} weighted points</p><p class="muted">Evidence and rationale pending actual assessment. No source evidence is claimed.</p></div>` : ""}
    <p>${esc(row.rationale || "No rationale captured.")}</p>
    ${(row.risks || []).length ? `<p><small>RISK HOTSPOT</small><br>${esc(row.risks.join("; "))}</p>` : ""}
    ${row.prototype_vs_mock ? `<p><small>CORE MVP · PROTOTYPE VS MOCK</small><br>${esc(row.prototype_vs_mock)}</p>` : ""}
    <p>Constraints: ${esc((row.constraints || []).join("; ") || "None listed")}</p>
    <p>Assumptions: ${esc((row.assumptions || []).join("; ") || "None listed")}</p>
    <p>${confirmControl(row, h)}</p></article>`;
}
function setHotView(v) {
  hotView = v;
  localStorage.setItem("hotView", v);
  hotspot();
}
function heatCell(row, c, labels) {
  const id = safeId(row.case_id);
  const cid = safeId(c.id);
  const chosen = hotFocus === id && hotMetric === cid ? "chosen" : "";
  return `<td class="heat-cell"><button type="button" class="heat heat-${c.score} ${chosen}" aria-label="${esc(row.title)} ${esc((labels || {})[c.id] || c.id)} ${c.score} of 5, ${esc(c.label)}" onclick="focusHot('${id}','${cid}')">${c.score}</button></td>`;
}
function heatmapHtml(scores) {
  const labels = criterionLabels(scores);
  const head = ["Candidate", ...(scores.criteria || []).map((c) => `${esc(c.label)}<br><small>${esc(c.weight)}%</small>`), "Total"];
  const rows = scores.rows.map((row) => {
    const id = safeId(row.case_id);
    const cells = (row.criteria || []).map((c) => heatCell(row, c, labels)).join("");
    const total = row.total == null ? "-" : Number(row.total).toFixed(2);
    return `<td><button type="button" class="heat-name" onclick="focusHot('${id}')"><b>${esc(caseLabel(row))}</b><br>${esc(row.title)}</button></td>${cells}<td class="heat-total"><b>${total}</b><br>${bandChip(row.overall)}</td>`;
  });
  const legend = [[1, "Very poor"], [2, "Weak"], [3, "Moderate"], [4, "Strong"], [5, "Excellent"]]
    .map(([s, label]) => `<span><i class="dot heat-${s}"></i>${label}</span>`).join("");
  return `<div class="scroll"><table class="heat-table"><thead><tr>${head.map((h) => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r}</tr>`).join("")}</tbody></table></div>
    <div class="legend">${legend}</div><p class="muted">${esc((S.studio.hotspot || {}).legend_note || "")} Select a cell to explore its weighted contribution.</p>`;
}
function landscapeHtml(scores) {
  const points = scores.rows.filter((r) => r.landscape && r.landscape.x != null && r.landscape.y != null);
  if (!points.length) return '<p class="muted">The landscape needs a business-value and a demonstrability score for each candidate.</p>';
  const topId = safeId(scores.rows[0].case_id);
  const dots = points.map((row, i) => {
    const id = safeId(row.case_id);
    const jitterX = i % 3 === 1 ? 14 : (i % 3 === 2 ? -14 : 0);
    const jitterY = i % 2 ? 12 : 0;
    const x = 70 + (row.landscape.x - 1) * 125 + jitterX;
    const y = 258 - (row.landscape.y - 1) * 52 + jitterY;
    const selected = hotFocus === id;
    return `<g onclick="focusHot('${id}')" style="cursor:pointer"><circle cx="${x}" cy="${y}" r="${selected ? 14 : 10}" fill="${id === topId ? "#a6d73e" : "#2ad4c4"}" ${selected ? 'stroke="#eef8f9" stroke-width="3"' : ""}/><text x="${x}" y="${y + 28}" text-anchor="middle" font-size="11" fill="#eef8f9">${esc(caseLabel(row))}</text></g>`;
  }).join("");
  return `<div class="scroll"><svg class="landscape" viewBox="0 0 620 340" role="img" aria-label="Opportunity landscape: six-hour feasibility against business value">
    <rect x="310" y="25" width="270" height="125" fill="rgba(166,215,62,.14)"/><rect x="40" y="25" width="270" height="125" fill="rgba(255,199,90,.13)"/>
    <rect x="310" y="150" width="270" height="125" fill="rgba(42,212,196,.06)"/><rect x="40" y="150" width="270" height="125" fill="rgba(255,107,125,.05)"/>
    <path d="M40 25V275H580M310 25V275M40 150H580" fill="none" stroke="#3a5a61"/>
    <text x="325" y="45" font-size="12" fill="#eef8f9">Priority opportunities</text><text x="50" y="45" font-size="12" fill="#eef8f9">High value / delivery risk</text>
    <text x="325" y="170" font-size="12" fill="#93aeb3">Easier, lower value</text><text x="50" y="170" font-size="12" fill="#93aeb3">Defer</text>
    ${dots}
    <text x="310" y="307" text-anchor="middle" fill="#eef8f9">Six-hour feasibility →</text>
    <text transform="translate(15 150) rotate(-90)" text-anchor="middle" fill="#eef8f9">Business value →</text></svg></div>
    <p class="muted">Scores 1–5 on each axis; slight offsets distinguish overlapping candidates. The feasibility axis is the Demonstrability criterion — can the team demonstrate it end to end, with synthetic data, in the constraint. Select a point to open its detail.</p>`;
}
function readinessHtml(scores) {
  const rows = scores.rows.map((row) => {
    const id = safeId(row.case_id);
    const cells = (row.readiness || []).map((r) => `<td class="ready ready-${esc(r.level)}">${esc(r.id)}<br><b>${esc(r.label)}</b></td>`).join("");
    return `<td><button type="button" class="heat-name" onclick="focusHot('${id}')"><b>${esc(caseLabel(row))}</b><br>${esc(row.title)}</button></td>${cells}`;
  });
  return `<div class="scroll"><table class="heat-table"><thead><tr><th>Candidate</th>${["W1", "W2", "W3", "W4", "W5"].map((d) => `<th>${d}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r}</tr>`).join("")}</tbody></table></div>
    <p class="muted">Derived from the criterion scores that gate each deliverable — an estimate of deliverable feasibility, not actual completion. Only the confirmed case enters W1.</p>`;
}
function hotPanel(scores) {
  if (!HOT_VIEWS.some(([id]) => id === hotView)) hotView = "heatmap";
  const tabs = `<div class="hot-tabs" role="tablist" aria-label="Use case selection views">${HOT_VIEWS.map(([id, label]) =>
    `<button type="button" role="tab" aria-selected="${hotView === id}" class="${hotView === id ? "active" : ""}" onclick="setHotView('${id}')">${label}</button>`).join("")}</div>`;
  const body = hotView === "landscape" ? landscapeHtml(scores) : (hotView === "readiness" ? readinessHtml(scores) : heatmapHtml(scores));
  const stable = scores.stability && scores.stability.stable === false
    ? `<div class="alert">Recommendation stability · Weight-sensitive — unstable across families: ${esc(publicText((scores.stability.reasons || []).join("; ")))}</div>`
    : (scores.stability && scores.stability.stable ? '<p class="muted">Recommendation stability · Robust across model families.</p>' : "");
  return `<section class="hot-panel"><h3>Opportunity hotspot intelligence</h3><p class="muted">Select a cell or a point to explore its weighted contribution.</p>${tabs}${body}${stable}</section>`;
}
function markHotFile() {
  hotPicked = true;
  paintHotBar();
}
function oneCaseId(h) {
  return (h.lock && h.lock.case_id) || "case-retail";
}
function oneHot(h) {
  const id = oneCaseId(h);
  const scores = h.scores || { rows: [], criteria: [] };
  const rows = (scores.rows || []).filter((row) => row.case_id === id);
  const collab = h.collaboration || {};
  const kept = (collab.rows || []).filter((row) => row.case_id === id);
  return {
    ...h,
    scores: { ...scores, rows: rows.length ? rows : (scores.rows || []).slice(0, 1), stability: null },
    collaboration: {
      ...collab,
      rows: kept,
      combined: (collab.combined || []).filter((row) => row.case_id === id),
    },
  };
}
function caseTextHtml(h) {
  const title = (h.lock && h.lock.title) || "Returns-to-Resale & Circular Product Recovery";
  const text = h.case_text || "The use case text loads with the confirmed case.";
  return `<section class="card case-brief"><small>USE CASE TEXT · ONE INPUT</small><h3>${esc(title)}</h3>
    <p class="muted">This flow starts from this use case text. The text is scored on the criteria below, then the same case moves through product design and build. Your notes on each tab go with it.</p>
    <pre class="case-text">${esc(text)}</pre></section>`;
}
function saveKnowhow() {
  const entries = {};
  document.querySelectorAll("[data-kh-level]").forEach((sel) => {
    if (!sel.value) return;
    const id = sel.getAttribute("data-kh-level");
    const note = document.querySelector(`[data-kh-note="${id}"]`);
    entries[id] = { level: sel.value, note: note ? note.value : "" };
  });
  if (!Object.keys(entries).length) { alert("Say what you know about this use case first."); return; }
  act({ action: "save_knowhow", entries });
}
function knowhowHtml(h) {
  const c = h.collaboration || {};
  const locked = !!h.lock;
  const rows = (c.rows || []).map((row) => {
    const id = safeId(row.case_id);
    const level = (row.knowhow && row.knowhow.level) || "";
    const opts = ['<option value="">Not declared</option>']
      .concat((c.levels || []).map((l) => `<option value="${esc(l.id)}" ${l.id === level ? "selected" : ""}>${esc(l.label)}</option>`)).join("");
    return `<div class="kh-row"><div><b>${esc(row.title)}</b><br><small>Score ${row.ai_total == null ? "-" : Number(row.ai_total).toFixed(2)}/100</small></div>
      <label>What you bring<select data-kh-level="${id}" ${locked ? "disabled" : ""}>${opts}</select></label>
      <label>Background (optional)<input data-kh-note="${id}" type="text" maxlength="240" value="${esc((row.knowhow && row.knowhow.note) || "")}" placeholder="e.g. returns desk, product safety, store operations" ${locked ? "disabled" : ""}></label></div>`;
  }).join("");
  if (!rows) return "";
  return `<section class="hot-panel kh-panel"><h3>Your know-how on this use case</h3>
    <p class="muted">${esc(c.ask || "What background do you bring to this use case? The score stays the model's. Your know-how sits beside it.")}</p>
    <div class="kh-grid">${rows}</div>
    ${locked ? '<p class="muted">The case is already confirmed. This declaration is kept as saved.</p>' : `<p><button class="primary" onclick="saveKnowhow()">Save what I know</button></p>`}
    </section>`;
}
async function saveTeamInput(prefix = "hot", stage = "hotspot") {
  const source = $(prefix + "-src") ? $(prefix + "-src").value : "business_know_how";
  const title = $(prefix + "-title") ? $(prefix + "-title").value : "";
  const text = $(prefix + "-text") ? $(prefix + "-text").value : "";
  if (!text.trim()) { alert("Write or paste an input first."); return; }
  return act({ action: "add_team_input", source, title, text, stage });
}
const TEAM_SOURCES = [["business_know_how", "Business know-how"], ["chatgpt", "ChatGPT deep research"],
  ["perplexity", "Perplexity deep research"], ["our_thoughts", "Our thoughts"]];
function teamInputsHtml(h, stage = "hotspot", prefix = "hot") {
  const ti = h.team_inputs || { sources: [], entries: [], counts: {} };
  const sources = (ti.sources || []).length ? ti.sources : TEAM_SOURCES.map(([id, label]) => ({ id, label }));
  const opts = sources.map((s) => `<option value="${esc(s.id)}">${esc(s.label)}</option>`).join("");
  const where = stage === "hotspot" ? "Use case selection" : (stage === "W4" ? "Build" : "Product design");
  const log = (ti.entries || []).map((e) => `<article class="ti-entry"><p><span class="chip ti-src ti-src-${esc(e.source)}">${esc(e.source_label)}</span> <span class="chip">Entered at ${esc(e.stage_label || "Use case selection")}</span> <small class="muted">${esc(e.id)} · ${esc(e.at || "")}</small></p>${e.title ? `<p><b>${esc(e.title)}</b></p>` : ""}<p>${esc(e.text).replace(/\n/g, "<br>")}</p></article>`).join("");
  return `<section class="hot-panel ti-panel"><h3>Your inputs · ${esc(where)}</h3>
    <p class="muted">Business know-how, research you paste, and your own notes. Saved inputs stay with this use case and are carried into later stages. Research you paste is your input, not a new fact from the use case text.</p>
    <div class="ti-form">
      <label>Input type<select id="${prefix}-src">${opts}</select></label>
      <label>Title (optional)<input id="${prefix}-title" type="text" maxlength="180" placeholder="e.g. store visit notes, returns benchmarks"></label>
      <label class="ti-wide">Know-how, research, or your notes<textarea id="${prefix}-text" rows="6" placeholder="Write what you know, paste research, or add a note for this stage."></textarea></label>
    </div>
    <p><button class="primary" onclick="saveTeamInput('${prefix}', '${esc(stage)}')">Save input</button></p>
    ${ti.know_how ? `<div class="ti-knowhow"><small>CURRENT BUSINESS KNOW-HOW</small><p>${esc(ti.know_how).replace(/\n/g, "<br>")}</p></div>` : ""}
    <h4>Inputs saved for this use case</h4>
    <div class="ti-log">${log || '<p class="muted">Nothing saved yet. The first note you save appears here.</p>'}</div>
    ${h.team_inputs ? "" : '<p class="muted">Saving needs the console restarted on the current code.</p>'}</section>`;
}
function inputFocus(box) {
  const el = document.activeElement;
  if (!box || !el || !box.contains(el)) return false;
  return el.id === "pdf-file" || /-text$|-title$|-src$/.test(el.id) || el.hasAttribute("data-kh-note") || el.hasAttribute("data-kh-level");
}
function hotspot() {
  const box = $("hotspot");
  if (inputFocus(box)) return;
  const raw = S.studio.hotspot;
  const h = oneHot(raw);
  const scores = h.scores;
  const row = (scores.rows || [])[0];
  if (row) hotFocus = safeId(row.case_id);
  const total = row && row.total != null ? Number(row.total).toFixed(2) : "-";
  const scoreCard = row
    ? `<article class="card"><span class="top-score">${total}</span><small>SCORE / 100</small><h3>${esc(row.title)}</h3><p>${bandChip(row.overall)}${row.feasibility ? " · Feasibility " + esc(row.feasibility) : ""}</p><p>${esc(row.rationale || "")}</p></article>`
    : '<article class="card"><p class="muted">The score appears once this use case has been scored.</p></article>';
  const drill = row ? drillHtml(row, h) : "";
  box.innerHTML = handoffAlert() + pipelineTimeline() + caseTextHtml(raw) + scoreCard + knowhowHtml(h) +
    `<div class="hot-layout"><div>${hotPanel(scores)}</div>${drill}</div>` + teamInputsHtml(h);
}

function sectionNav(sections, current, key) {
  return `<div class="section-nav" role="tablist" aria-label="Sections">${sections.map((s) =>
    `<button type="button" role="tab" data-key="${key}" data-s="${esc(s.id)}" class="${s.id === current ? "picked" : ""}" aria-selected="${s.id === current ? "true" : "false"}">${esc(s.name)}</button>`).join("")}</div>`;
}
function bindSections(box, key, render) {
  box.querySelectorAll(`button[data-key="${key}"]`).forEach((b) => {
    b.onclick = () => {
      localStorage.setItem(key, b.dataset.s);
      render();
    };
  });
}
function currentSection(sections, key) {
  let current = localStorage.getItem(key);
  if (!sections.some((s) => s.id === current)) current = (sections[0] || {}).id || "";
  return current;
}
function engineeringView(sections, current, key, body, timeline) {
  paintSubtitle();
  return `<div class="studio">${sectionNav(sections, current, key)}<div class="pane"><div class="pane-body">${handoffAlert()}${timeline || ""}${body}</div></div></div>`;
}
function personCard(p) {
  return `<article class="card"><b>${esc(p.role)}</b><p>${esc(p.interest || "Interest not captured yet.")}</p>${p.concern ? `<p class="muted">Concern: ${esc(p.concern)}</p>` : ""}</article>`;
}
function workforceCap(w) {
  if (!w || !(w.roles || []).length) return "";
  return `<p><span class="chip ${w.enough ? "green" : "red"}">Coverage cap: ${w.enough ? "enough" : "not enough"}</span> <span class="chip ${w.measurable_move ? "green" : "amber"}">KPI improvement: ${w.measurable_move ? "demonstrated" : "not demonstrated"}</span></p>`;
}
function workforceBlock(w) {
  if (!w || !(w.roles || []).length) {
    return '<p class="muted">Roles, RACI, and the coverage cap appear when W1 runs against the workforce catalogue.</p>';
  }
  const humans = w.roles.filter((r) => r.kind === "human");
  const ai = w.roles.filter((r) => r.kind === "ai");
  const roleRow = (r) => [esc(r.id + " " + r.role), esc((r.teams || []).join(", ")), esc(r.selection)];
  const raciRow = (row) => [esc(row.activity), esc(row.accountable), esc((row.responsible || []).join(", ")), esc((row.consulted || []).join(", ") || "—")];
  const found = (w.discovery || []).map((row) => [esc(row.question), esc(row.status), esc(row.evidence)]);
  return `<section class="card"><h3>Workforce catalogue</h3><div class="legend">
    <span class="chip ${w.enough ? "green" : "red"}">Coverage cap: ${w.enough ? "enough" : "not enough"}</span>
    <span class="chip ${w.measurable_move ? "green" : "amber"}">KPI improvement: ${w.measurable_move ? "demonstrated" : "not demonstrated"}</span>
    </div>
    <p class="muted">Interviews ${esc(String(w.interviewed))} of cap ${esc(String(w.interview_cap))}. Decision-unit table: ${esc(String(w.decision_units))} synthetic rows, not a measured baseline.${(w.gaps || []).length ? " Open gaps: " + esc(w.gaps.join(", ")) + "." : ""}</p>
    <h3>Roles</h3>${table(["Role", "Teams", "Selection"], humans.map(roleRow))}
    <h3>AI personas on this case</h3>${table(["Persona", "Teams", "Selection"], ai.map(roleRow))}
    <h3>RACI</h3>${table(["Activity", "Accountable", "Responsible", "Consulted"], (w.raci || []).map(raciRow))}
    <h3>Discovery coverage</h3>${table(["Question", "Status", "Evidence"], found)}
    </section>`;
}

let openArtifact = null;
function interviewBoard(pack) {
  const meetings = (pack && pack.meetings) || [];
  if (!meetings.length) {
    return '<p class="muted">The roster and transcripts appear here after W1 writes the interviews. Each meeting is a file under context/interviews/.</p>';
  }
  const roster = pack.roster || [];
  const saved = localStorage.getItem("interviewLog");
  const picked = meetings.find((meeting) => meeting.id === saved) || meetings[0];
  const rosterTable = table(
    ["Name", "Role", "Side", "Call"],
    roster.map((person) => [esc(person.name), esc(person.role), esc(person.side_label || person.side), esc(person.call || "")]),
  );
  const nav = `<div class="section-nav" role="tablist" aria-label="Meetings">${meetings.map((meeting) =>
    `<button type="button" data-iv="${esc(meeting.id)}" class="${meeting.id === picked.id ? "picked" : ""}">${esc(meeting.title)}</button>`).join("")}</div>`;
  const attendees = (picked.attendees || []).map((seat) => `<li>${esc(seat.name)} — ${esc(seat.role)} (${esc(seat.side_label || seat.side)})</li>`).join("") || "<li>None.</li>";
  const lines = (picked.lines || []).map((line) => `<p><b>${esc(line.speaker)}</b> ${esc(line.text)}</p>`).join("") || "<p>No transcript.</p>";
  const artifacts = (pack.artifacts || []).map((item) =>
    `<button type="button" data-art="${esc(item.path)}">${esc(item.title)}</button>`).join("");
  const raw = openArtifact
    ? `<article class="card"><h3>${esc(openArtifact.path)}</h3><pre>${esc(openArtifact.text)}</pre></article>`
    : "";
  return `<p>${esc(pack.rule || "")}</p><h3>Roster</h3>${rosterTable}${nav}<article class="card"><h3>${esc(picked.title)}</h3><p class="muted">${esc(pack.label || "SYNTHETIC – HYPOTHESES ONLY")} · ${esc(picked.duration || "")} · ${esc(picked.status || "")} · ${esc(picked.path || "")}</p><p>${esc(picked.reason || "")}</p><h3>Attendees</h3><ul>${attendees}</ul><h3>Transcript</h3>${lines}</article><h3>Raw artifacts</h3><p class="muted">Open a file in this console. The text below is the file on disk.</p><div class="section-nav" role="tablist" aria-label="Raw artifacts">${artifacts}</div>${raw}`;
}
function bindInterviews(box) {
  box.querySelectorAll("button[data-iv]").forEach((b) => {
    b.onclick = () => {
      localStorage.setItem("interviewLog", b.dataset.iv);
      solutionEng();
    };
  });
  box.querySelectorAll("button[data-art]").forEach((b) => {
    b.onclick = () => {
      const path = b.dataset.art;
      fetch("/files/" + path).then(async (response) => {
        const text = response.ok ? await response.text() : "This file is not on disk yet.";
        openArtifact = { path, text: text.slice(0, 12000) };
        solutionEng();
      });
    };
  });
}
function solutionEng() {
  const box = $("solution-eng");
  if (inputFocus(box)) return;
  const e = S.studio.solution_engineering;
  const sections = e.sections || [];
  const current = currentSection(sections, "solutionSection");
  const business = (e.stakeholders || []).filter((p) => p.side !== "it");
  const it = (e.stakeholders || []).filter((p) => p.side === "it");
  const promptLine = (e.prompts || []).map((p) => `${p.present ? "ready" : "missing"} ${p.id}`).join(" · ");
  const domain = e.domain || { differentiators: [], boundary: "" };
  const diffs = (domain.differentiators || []).map((d) => `<article class="card"><b>${esc(d.title)}</b><p>${esc(d.text)}</p></article>`).join("");
  const dynamics = (e.org_dynamics || []).map((d) => `<span class="chip ${d.covered ? "green" : "amber"}">${esc(d.label)}</span>`).join("");
  const market = e.market || { questions: [], analysis: { sections: [] }, context: {} };
  const questions = (market.questions || []).map((q) => `<li><b>${esc(q.title)}</b><div class="muted">${esc(q.ask)}</div></li>`).join("");
  const written = market.analysis && market.analysis.present;
  const analysis = written
    ? (market.analysis.sections || []).map((s) => `<article class="card"><h3>${esc(s.title)}</h3><p>${esc(s.text || "This section is empty.")}</p></article>`).join("")
    : '<p class="muted">The analysis appears here when the external harness writes context/research/market_analysis.md. The four questions above are the prompt.</p>';
  const pains = (e.pains || []).length
    ? table(["Pain", "Need", "Source"], e.pains.map((p) => [esc(p.id), esc(p.need), esc(p.source)]))
    : '<p class="muted">Pain areas show here once W1 maps them.</p>';
  const options = (e.options || []).length
    ? table(["Option", "Name", "Decision path"], e.options.map((o) => [esc(o.id), esc(o.name), esc(o.decision_path)]))
    : '<p class="muted">W2 is waiting on at least two options from the selected case.</p>';
  const problem = e.problem || "The problem statement appears when W1 is drafted from the confirmed case.";
  const constraints = `<ul>${(e.constraints || []).map((c) => `<li>${esc(c)}</li>`).join("") || "<li>Key constraints appear in W1.</li>"}</ul>`;
  const tradeoff = `<section class="card"><h3>Business versus IT</h3><div class="legend">${dynamics}</div><p>${esc(e.tradeoffs || "W2 writes the balance of IT feasibility, ownership, resistance, adoption risk, and business value into Trade-offs and implications.")}</p></section>`;
  const bodies = {
    business_discovery: `${workforceCap(e.workforce)}<p>${esc(problem)}</p><p class="muted">${e.case ? "Confirmed case · " + esc(e.case.title) : "No case confirmed yet."}</p>`,
    interviews: interviewBoard(e.interviews),
    current_state: `<div class="split"><section class="card"><h3>Business</h3><p>${esc(e.business_context || problem)}</p></section><section class="card"><h3>IT</h3>${constraints}</section></div>`,
    pain_points: pains,
    root_cause: e.root_cause ? `<p>${esc(e.root_cause)}</p>` : '<p class="muted">Root cause appears once W1 names it.</p>',
    requirements: `${workforceBlock(e.workforce)}<div class="split"><section class="card"><h3>Business</h3><div class="stack">${business.map(personCard).join("") || '<p class="muted">No business stakeholders yet.</p>'}</div></section><section class="card"><h3>IT</h3>${constraints}<div class="stack">${it.map(personCard).join("") || '<p class="muted">No IT stakeholders yet.</p>'}</div></section></div>${tradeoff}`,
    innovation: `<div class="stack">${diffs}</div>${domain.boundary ? `<p class="muted">${esc(domain.boundary)}</p>` : ""}${options}<section class="card"><p>${esc(market.note || "")}</p><p class="muted">Prompt <code>${esc(market.prompt_path || "")}</code> · Analysis <code>${esc(market.analysis_path || "")}</code>${market.published ? " · prompt ready" : ""}</p><p>${esc((market.context || {}).problem_statement || "The problem statement is added to the prompt when W1 drafts it.")}</p><ol>${questions}</ol></section>${analysis}`,
    architecture: `${options}${tradeoff}`,
    future_state: `${handoffCards(S.studio.handoffs)}<p class="muted">${esc(promptLine)}</p>`,
    poc: `<p class="muted">${esc(e.d4 || "Out of scope until W1–W3 are in place.")}</p>`,
  };
  box.innerHTML = engineeringView(sections, current, "solutionSection", (bodies[current] || "") + teamInputsHtml(S.studio.hotspot || {}, "W2", "pd"), pipelineTimeline());
  bindSections(box, "solutionSection", solutionEng);
  bindInterviews(box);
}

function sdlcEng() {
  const box = $("sdlc-eng");
  if (inputFocus(box)) return;
  const sections = (S.studio.sdlc_engineering || {}).sections || [];
  const current = currentSection(sections, "sdlcSection");
  const flow = S.sdlc || { steps: [], seats: [], changes: [] };
  const changes = flow.changes || [];
  const change = changes.find((c) => c.state === "open") || changes[0];
  const steps = sdlcSteps(flow, change);
  const rail = (ids) => progressTimeline("sdlc-section-bar", steps.filter((step) => ids.includes(step.id)));
  const seats = `<div class="seats">${(flow.seats || []).map((seat) => `<article class="seat"><b>${esc(seat.agent)}</b><small>${esc(seat.role)}</small><small>${esc(seat.id)} · ${esc(seat.human_owner)}</small></article>`).join("")}</div>`;
  const bodies = {
    requirements: '<p class="muted">The confirmed case and W1 are on Product design, under Business requirements.</p>',
    architecture: '<p class="muted">Pros, cons, and the chosen option are on Product design, under Architecture studio.</p>',
    uiux: "",
    development: rail(["branch", "checkout", "build", "test"]),
    integration: "",
    quality: rail(["review"]),
    ai: seats,
    security: '<p class="muted">Safeguards stay on the hotspot score and on the W1 constraints.</p>',
    deployment: rail(["merge"]),
    documentation: rail(["checkin"]),
  };
  box.innerHTML = engineeringView(sections, current, "sdlcSection", (bodies[current] || "") + teamInputsHtml(S.studio.hotspot || {}, "W4", "bd"), progressTimeline("sdlc-top-bar", steps));
  bindSections(box, "sdlcSection", sdlcEng);
}

let solutionDocId = localStorage.getItem("solutionDoc") || "LIVE";
let solutionDocBody = null;

function built() {
  const b = S.studio.solution;
  if (!b.present) {
    $("built").innerHTML = "<p class=\"muted\">The solution repository is not beside this harness.</p>";
    return;
  }
  const docs = b.documents || [];
  const frozen = b.frozen_ready || [];
  const published = b.published || [];
  if (!solutionDocId || !docs.some((d) => d.id === solutionDocId)) {
    solutionDocId = docs.some((d) => d.id === "LIVE") ? "LIVE" : (docs[0] && docs[0].id) || "";
    localStorage.setItem("solutionDoc", solutionDocId);
  }
  const picked = docs.find((d) => d.id === solutionDocId) || null;
  const box = $("built");
  const existingFrame = box && box.querySelector("iframe.solution-frame");
  const keepLive = !!(picked && picked.id === "LIVE" && picked.kind === "html" && existingFrame &&
    existingFrame.getAttribute("src") === picked.href);
  const nav = docs.length
    ? `<div class="section-nav" role="tablist" aria-label="Solution documents">${docs.map((d) =>
      `<button type="button" data-sol="${esc(d.id)}" class="${d.id === solutionDocId ? "picked" : ""}">${esc(d.label)}</button>`).join("")}</div>`
    : "";
  const publish = frozen.length
    ? `<button class="primary" onclick="act({action:'publish_solution'})">Copy frozen W1–W3 into the solution repository</button><p class="muted">Frozen and waiting: ${esc(frozen.join(", "))}</p>`
    : '<p class="muted">Nothing is frozen yet, so the solution repository stays at this version.</p>';
  const liveHint = picked && picked.id === "LIVE"
    ? `<p class="muted">Built ReCircle application in the frame below · API <code>127.0.0.1:8010</code> · UI <code>127.0.0.1:3010</code>. Demo login: <code>ops.lead</code> / <code>Ops@2026</code> (or <code>admin</code> / <code>Admin@2026</code>). <a href="${esc(picked.href)}" target="_blank" rel="noopener">Open in a new tab</a></p>`
    : (published.length ? `<p class="muted">Already in the repository: ${esc(published.join(", "))}</p>` : "");
  if (keepLive) {
    const chrome = box.querySelector(".solution-chrome");
    if (chrome) {
      chrome.innerHTML =
        `<p>Repository <b>${esc(b.root_name)}</b> · version <b>${esc(b.version)}</b> · ReCircle AI</p>` +
        publish + liveHint + nav;
    }
  } else {
    let body = '<p class="muted">Pick a document above. Content loads inside this view.</p>';
    if (picked && picked.kind === "html") {
      body = `<iframe class="solution-frame" title="${esc(picked.label)}" src="${esc(picked.href)}"></iframe>`;
    } else if (picked && solutionDocBody && solutionDocBody.id === picked.id) {
      body = `<article class="card solution-doc"><h3>${esc(picked.label)}</h3><pre class="solution-pre">${esc(solutionDocBody.text)}</pre></article>`;
    } else if (picked) {
      body = `<p class="muted">Loading ${esc(picked.label)}…</p>`;
    }
    box.innerHTML =
      `<div class="solution-chrome"><p>Repository <b>${esc(b.root_name)}</b> · version <b>${esc(b.version)}</b> · ReCircle AI</p>` +
      publish + liveHint + nav + `</div><div id="solution-body">${body}</div>` +
      `<details class="solution-files"><summary>Repository file list (${(b.files || []).length})</summary>${table(["File"], (b.files || []).map((f) => [esc(f)]))}</details>`;
  }
  box.querySelectorAll("button[data-sol]").forEach((btn) => {
    btn.onclick = () => {
      solutionDocId = btn.dataset.sol;
      localStorage.setItem("solutionDoc", solutionDocId);
      solutionDocBody = null;
      const frame = box.querySelector("iframe.solution-frame");
      if (frame) frame.remove();
      built();
      loadSolutionDoc();
    };
  });
  if (picked && picked.kind !== "html" && !(solutionDocBody && solutionDocBody.id === picked.id)) {
    loadSolutionDoc();
  }
}

function loadSolutionDoc() {
  const b = S && S.studio && S.studio.solution;
  const docs = (b && b.documents) || [];
  const picked = docs.find((d) => d.id === solutionDocId);
  if (!picked || picked.kind === "html") return;
  fetch(picked.href).then(async (response) => {
    const text = response.ok ? await response.text() : "This file is not on disk yet.";
    if (solutionDocId !== picked.id) return;
    solutionDocBody = { id: picked.id, text: text.slice(0, 80000) };
    built();
  }).catch(() => {
    solutionDocBody = { id: picked.id, text: "Could not load this document." };
    built();
  });
}

async function load() {
  S = await (await fetch("/api/status")).json();
  if (!$("views").children.length) views();
  if (!$("tabs").children.length) tabs();
  $("pill").textContent = S.pill.text;
  $("pill").className = "pill " + S.pill.color;
  overview(); sdlc(); tokens(); calls(); cases(); functional(); health();
  hotspot(); solutionEng(); sdlcEng(); built();
  show(localStorage.getItem("tab") || (S.case_selection.lock ? "overview" : "case_selection"));
  showView(currentView || (S.case_selection.lock ? "console" : "hotspot"));
}
$("qr-d").onchange = qualityReview;
load();
setInterval(load, 15000);
