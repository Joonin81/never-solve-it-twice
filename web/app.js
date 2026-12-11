"use strict";

const byId = (id) => document.getElementById(id);
const preset = byId("preset");
const subject = byId("subject");
const message = byId("message");
const seedButton = byId("seed-button");
const triageButton = byId("triage-button");
const saveFixButton = byId("save-fix-button");
const approveFixButton = byId("approve-fix-button");
const seedStatus = byId("seed-status");
const ticketStatus = byId("ticket-status");
const resolveStatus = byId("resolve-status");
const connection = byId("connection");
const sourceId = byId("source-id");
const evidenceList = byId("evidence-list");
const issueList = byId("issue-list");
const tracePanel = byId("trace-panel");
const traceBadges = byId("trace-badges");
const traceList = byId("trace-list");
let examples = [];
let staticSnapshot = null;
let lastSavedMemoryIds = [];

const labels = {
  scheduled_csv_wrong_timezone: "Scheduled export uses the wrong time zone",
  manual_csv_correct_timezone: "Manual export uses the correct time zone",
  workspace_timezone_recently_changed: "Workspace time zone recently changed",
  slack_alert_delivered: "Slack alert reached the expected channel",
  slack_assignee_mentioned: "Alert mentions an assignee",
  routing_rule_owner_empty: "Routing rule has no owner",
};

function factLabel(key) {
  const words = key.replaceAll("_", " ");
  return labels[key] || words[0].toUpperCase() + words.slice(1);
}

const reasonText = {
  no_candidate_matches_facts: "The saved Learnings require conditions the message does not support.",
  no_approved_candidates: "No approved Learning matched this ticket.",
  pending_learning_approval: "A matching fix exists in memory, but it has not been promoted to Learnings yet.",
  conflicting_facts: "The message gives conflicting evidence. A support agent needs to verify it.",
  multiple_matching_fixes: "More than one approved Learning fits. A support agent needs to choose one.",
};

async function api(route, payload) {
  const options = payload === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  };
  const response = await fetch(route, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "The demo could not complete the request.");
  return result;
}

function connectionStatus(state, content) {
  connection.dataset.state = state;
  connection.textContent = content;
}

function changePreset() {
  const selection = examples.find((item) => item.id === preset.value);
  subject.value = selection?.subject ?? "";
  message.value = selection?.message ?? "";
  resetResult();
  if (!selection) subject.focus();
}

function setSummary(state, title, detail) {
  byId("result-summary").dataset.state = state;
  byId("result-icon").textContent = {
    reuse_fix: "✓", solve_from_docs: "📘", escalate: "↗", error: "!", empty: "·",
  }[state] || "·";
  byId("decision-title").textContent = title;
  byId("decision-detail").textContent = detail;
}

function appendText(list, text, className = "") {
  const item = document.createElement("li");
  item.textContent = text;
  item.className = className;
  list.append(item);
}

function resetResult() {
  if (triageButton.disabled) return;
  setSummary("empty", "Ready for a ticket", "Review an example to see the decision, evidence, and Meko Trace.");
  sourceId.hidden = true;
  sourceId.textContent = "";
  tracePanel.hidden = true;
  traceBadges.replaceChildren();
  traceList.replaceChildren();
  evidenceList.replaceChildren();
  appendText(evidenceList, "Extracted facts will appear here.", "empty-state");
  issueList.replaceChildren();
  byId("review-notes").hidden = true;
  ticketStatus.textContent = "Uses context_search + Learnings";
}

function showTrace(result) {
  const trace = result.trace;
  if (!trace) {
    tracePanel.hidden = true;
    return;
  }
  traceBadges.replaceChildren();
  traceList.replaceChildren();

  const addBadge = (text, kind = "info") => {
    const span = document.createElement("span");
    span.className = "trace-badge";
    span.dataset.kind = kind;
    span.textContent = text;
    traceBadges.append(span);
  };

  if (trace.agent_a) addBadge(`Saved by Agent A: ${trace.agent_a}`, "agent");
  if (trace.approver) addBadge(`Approved Learning: ${trace.approver}`, "info");
  if (trace.agent_b) addBadge(`Searched/Reused by Agent B: ${trace.agent_b}`, "agent");
  if (trace.reused_fix_id) addBadge(`Reused Fix: ${trace.reused_fix_id}`, "info");

  const counts = trace.search_counts || {};
  appendText(
    traceList,
    `1. Conversation saved: ${trace.conversation_id || "local"}` +
      (trace.message_id ? ` (msg ${trace.message_id.slice(0, 10)}…)` : "")
  );
  appendText(
    traceList,
    `2. context_search (${trace.search_ms ?? 0} ms): KB=${counts.knowledge_base ?? 0}, ` +
      `Memory=${counts.memory ?? 0}, Conversation=${counts.conversation ?? 0}, Learnings=${counts.learnings ?? 0}`
  );
  if (result.decision === "reuse_fix") {
    appendText(
      traceList,
      `3. Learning verified (${trace.learning_id || trace.reused_fix_id}): facts matched -> reused fix from ${trace.agent_a}`
    );
  } else if (result.decision === "solve_from_docs") {
    appendText(traceList, "3. No Learning matched -> solved from Knowledge Base docs.");
  } else {
    appendText(traceList, `3. Escalated (${result.reason}) -> awaiting human resolution & Learning promotion.`);
  }
  if (trace.token_savings != null) {
    appendText(traceList, `4. Meko token_savings: ${JSON.stringify(trace.token_savings)}`);
  }
  tracePanel.hidden = false;
}

function showEvidence(result) {
  evidenceList.replaceChildren();
  const entries = Object.entries(result.evidence || {});
  if (!entries.length) {
    appendText(evidenceList, "No usable evidence was extracted.", "empty-state");
    return;
  }
  for (const [key, excerpts] of entries) {
    const item = document.createElement("li");
    const name = document.createElement("strong");
    const value = result.facts[key];
    const status = value === undefined ? "Conflicting" : ({ true: "Yes", false: "No" }[String(value)] ?? value);
    name.textContent = `${factLabel(key)} · ${status}`;
    item.append(name);
    for (const excerpt of excerpts) {
      const quotation = document.createElement("q");
      quotation.textContent = excerpt;
      item.append(quotation);
    }
    evidenceList.append(item);
  }
}

function showIssues(result) {
  issueList.replaceChildren();
  if (result.decision === "escalate") {
    const closest = (result.candidates || [])[0];
    if (closest) {
      for (const key of closest.missing_facts || []) {
        appendText(issueList, `${closest.id} · Missing: ${factLabel(key)}`);
      }
      for (const key of closest.mismatched_facts || []) {
        appendText(issueList, `${closest.id} · Mismatch: ${factLabel(key)}`);
      }
    }
    for (const pid of result.pending_candidate_ids || []) {
      appendText(issueList, `${pid} · Pending human approval (not yet promoted to Learnings)`);
    }
  } else if (result.decision === "solve_from_docs") {
    for (const doc of result.doc_passages || []) {
      appendText(issueList, `KB Doc: ${doc.excerpt}`);
    }
  }
  byId("review-notes").hidden = !issueList.childElementCount;
}

function showResult(result) {
  const titles = {
    reuse_fix: "Reuse approved Learning",
    solve_from_docs: "Solved from Knowledge Base",
    escalate: "Escalate to human support",
  };
  const detail = result.decision === "escalate"
    ? (reasonText[result.reason] || result.reason)
    : result.resolution;
  setSummary(result.decision, titles[result.decision] || "Triage result", detail);

  if (result.decision === "reuse_fix") {
    sourceId.hidden = false;
    sourceId.textContent = `Learning ${result.source_ticket}`;
  } else if (result.decision === "solve_from_docs") {
    sourceId.hidden = false;
    sourceId.textContent = "Knowledge Base";
  } else {
    sourceId.hidden = true;
    sourceId.textContent = "";
  }
  showTrace(result);
  showEvidence(result);
  showIssues(result);
  if (result.resolution && !byId("resolve-steps").value.trim()) {
    byId("resolve-steps").value = result.resolution;
  }
}

preset.addEventListener("change", changePreset);
subject.addEventListener("input", resetResult);
message.addEventListener("input", resetResult);

seedButton.addEventListener("click", async () => {
  seedButton.disabled = true;
  seedStatus.textContent = "Loading KB & Learnings into Meko…";
  try {
    const result = await api("/api/seed", {});
    seedStatus.textContent = `KB indexed · ${result.written.length} Learnings added · ${result.already_found.length} existing`;
    connectionStatus("connected", "Meko connected");
  } catch (error) {
    seedStatus.textContent = error.message;
    connectionStatus("unavailable", "Meko unavailable");
  } finally {
    seedButton.disabled = false;
  }
});

saveFixButton.addEventListener("click", async () => {
  const cause = byId("resolve-cause").value.trim();
  const resolution = byId("resolve-steps").value.trim();
  const approver = byId("resolve-approver").value.trim() || "support-lead@contextcon.dev";
  if (!subject.value.trim() || !message.value.trim() || !cause || !resolution) {
    resolveStatus.textContent = "Enter ticket subject/message, root cause, and fix steps first.";
    return;
  }
  saveFixButton.disabled = true;
  resolveStatus.textContent = "Saving full fix via memory_add (Agent A)…";
  try {
    const res = await api("/api/resolve", {
      subject: subject.value.trim(),
      message: message.value.trim(),
      cause,
      resolution,
      approver,
    });
    lastSavedMemoryIds = res.memory_ids || [];
    approveFixButton.disabled = !lastSavedMemoryIds.length;
    resolveStatus.textContent = `Saved ${res.fix_id} by ${res.saved_by_agent} (pending approval). Click "Approve → Learning".`;
  } catch (error) {
    resolveStatus.textContent = error.message;
  } finally {
    saveFixButton.disabled = false;
  }
});

approveFixButton.addEventListener("click", async () => {
  if (!lastSavedMemoryIds.length) return;
  const approver = byId("resolve-approver").value.trim() || "support-lead@contextcon.dev";
  approveFixButton.disabled = true;
  resolveStatus.textContent = "Promoting fix to Meko Learnings…";
  try {
    const res = await api("/api/approve", { memory_ids: lastSavedMemoryIds, approver });
    resolveStatus.textContent = `Promoted to Learning by ${res.approver}. Re-run Review ticket to see Agent B reuse it!`;
    lastSavedMemoryIds = [];
  } catch (error) {
    resolveStatus.textContent = error.message;
    approveFixButton.disabled = false;
  }
});

byId("ticket-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  triageButton.disabled = true;
  preset.disabled = true;
  subject.readOnly = message.readOnly = true;
  ticketStatus.textContent = "Running context_search…";
  try {
    if (staticSnapshot) {
      const sub = subject.value.trim();
      const msg = message.value.trim();
      const match = examples.find((item) => item.subject === sub && item.message === msg);
      if (!match) {
        throw new Error("Static demo replays presets. Run demo_server.py locally for live Meko.");
      }
      showResult(staticSnapshot.results[match.id]);
      connectionStatus("connected", "Meko Cloud snapshot");
      ticketStatus.textContent = "Meko Cloud verified result";
      return;
    }
    const result = await api("/api/review", { subject: subject.value.trim(), message: message.value.trim() });
    showResult(result);
    connectionStatus("connected", "Meko connected");
    ticketStatus.textContent = "Review complete & conversation logged";
  } catch (error) {
    setSummary("error", "Review unavailable", error.message);
    sourceId.hidden = true;
    tracePanel.hidden = true;
    byId("review-notes").hidden = true;
    evidenceList.replaceChildren();
    appendText(evidenceList, "No decision was made.", "empty-state");
    ticketStatus.textContent = "Check the message above";
  } finally {
    triageButton.disabled = false;
    preset.disabled = !examples.length;
    subject.readOnly = message.readOnly = false;
  }
});

async function start() {
  try {
    ({ presets: examples } = await api("/api/config"));
    for (const example of examples) preset.add(new Option(example.label, example.id));
    if (examples.length) {
      preset.value = examples[0].id;
      changePreset();
      preset.disabled = false;
    }
    await api("/api/status");
    connectionStatus("connected", "Meko connected");
  } catch (error) {
    try {
      const snapRes = await fetch("./cloud-snapshot.json");
      if (!snapRes.ok) throw error;
      staticSnapshot = await snapRes.json();
      examples = staticSnapshot.presets || [];
      preset.replaceChildren(new Option("Write a custom ticket", ""));
      for (const example of examples) preset.add(new Option(example.label, example.id));
      if (examples.length) {
        preset.value = examples[0].id;
        changePreset();
        preset.disabled = false;
      }
      seedButton.disabled = true;
      seedStatus.textContent = "Pre-seeded in Meko Cloud (demo-support)";
      connectionStatus("connected", "Meko Cloud snapshot");
    } catch {
      connectionStatus("unavailable", "Meko unavailable");
      seedStatus.textContent = error.message;
    }
  }
}

start();
