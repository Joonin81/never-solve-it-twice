"use strict";

const byId = (id) => document.getElementById(id);
const preset = byId("preset");
const subject = byId("subject");
const message = byId("message");
const seedButton = byId("seed-button");
const triageButton = byId("triage-button");
const seedStatus = byId("seed-status");
const ticketStatus = byId("ticket-status");
const connection = byId("connection");
const sourceId = byId("source-id");
const evidenceList = byId("evidence-list");
const issueList = byId("issue-list");
let examples = [];
let staticSnapshot = null;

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
  no_candidate_matches_facts: "The saved fixes require conditions the message does not support.",
  no_approved_candidates: "Meko did not return an approved fix for this ticket.",
  conflicting_facts: "The message gives conflicting evidence. A support agent needs to verify it.",
  multiple_matching_fixes: "More than one approved fix fits. A support agent needs to choose one.",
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
    reuse_fix: "✓", escalate: "↗", error: "!", empty: "·",
  }[state];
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
  setSummary("empty", "Ready for a ticket", "Review an example to see the decision and the evidence behind it.");
  sourceId.hidden = true;
  sourceId.textContent = "";
  evidenceList.replaceChildren();
  appendText(evidenceList, "Extracted facts will appear here.", "empty-state");
  issueList.replaceChildren();
  byId("review-notes").hidden = true;
  ticketStatus.textContent = "Uses the subject and message";
}

function showEvidence(result) {
  evidenceList.replaceChildren();
  const entries = Object.entries(result.evidence);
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
    const closest = result.candidates.find((item) => item.id === result.ranked_candidate_ids?.[0]);
    if (closest) {
      for (const key of closest.missing_facts) {
        appendText(issueList, `${closest.id} · Missing: ${factLabel(key)}`);
      }
      for (const key of closest.mismatched_facts) {
        appendText(issueList, `${closest.id} · Mismatch: ${factLabel(key)}`);
      }
    }
  }
  byId("review-notes").hidden = !issueList.childElementCount;
}

function showResult(result) {
  const reuse = result.decision === "reuse_fix";
  setSummary(result.decision, reuse ? "Reuse approved fix" : "Escalate to support",
    reuse ? result.resolution : reasonText[result.reason]);
  sourceId.hidden = !reuse;
  sourceId.textContent = reuse ? `Source ${result.source_ticket}` : "";
  showEvidence(result);
  showIssues(result);
}

preset.addEventListener("change", changePreset);
subject.addEventListener("input", resetResult);
message.addEventListener("input", resetResult);
seedButton.addEventListener("click", async () => {
  seedButton.disabled = true;
  seedStatus.textContent = "Loading into Meko…";
  try {
    const result = await api("/api/seed", {});
    seedStatus.textContent = `${result.written.length} loaded · ${result.already_found.length} already stored`;
    connectionStatus("connected", "Meko connected");
  } catch (error) {
    seedStatus.textContent = error.message;
    connectionStatus("unavailable", "Meko unavailable");
  } finally {
    seedButton.disabled = false;
  }
});

byId("ticket-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  triageButton.disabled = true;
  preset.disabled = true;
  subject.readOnly = message.readOnly = true;
  ticketStatus.textContent = "Reviewing ticket…";
  try {
    if (staticSnapshot) {
      const sub = subject.value.trim();
      const msg = message.value.trim();
      const match = examples.find((item) => item.subject === sub && item.message === msg);
      if (!match) {
        throw new Error("Static demo replays the 5 Meko Cloud presets. Run demo_server.py locally for custom tickets.");
      }
      showResult(staticSnapshot.results[match.id]);
      connectionStatus("connected", "Meko Cloud snapshot");
      ticketStatus.textContent = "Meko Cloud verified result";
      return;
    }
    const result = await api("/api/review", { subject: subject.value.trim(), message: message.value.trim() });
    showResult(result);
    connectionStatus("connected", "Meko connected");
    ticketStatus.textContent = "Review complete";
  } catch (error) {
    setSummary("error", "Review unavailable", error.message);
    sourceId.hidden = true;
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
