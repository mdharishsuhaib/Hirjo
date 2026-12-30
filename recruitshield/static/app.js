"use strict";

const byId = id => document.getElementById(id);
const offer = byId("offer");
const check = byId("analysis");
const submit = byId("submit");
const menu = byId("nav-toggle");
let currentReport = null;

function toggleMenu(open) {
  byId("links").classList.toggle("open", open);
  menu.setAttribute("aria-expanded", String(open));
}
menu.onclick = () => toggleMenu(menu.getAttribute("aria-expanded") === "false");
document.addEventListener("click", event => {
  if (!menu.contains(event.target) && !byId("links").contains(event.target)) toggleMenu(false);
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
    toggleMenu(false);
    menu.focus();
  }
});
for (const dialog of document.querySelectorAll("dialog")) {
  dialog.prepend(byId("dismiss").content.cloneNode(true));
  dialog.querySelector(".close").onclick = () => dialog.close();
}
for (const button of document.querySelectorAll("[data-open]")) {
  button.onclick = () => {
    button.closest("dialog")?.close();
    if (button.closest("nav.open")) menu.focus();
    byId(button.dataset.open).showModal();
  };
}

function refresh() {
  byId("count").textContent = `${offer.value.length.toLocaleString("en-US")} / 30,000`;
  byId("paste").hidden = Boolean(offer.value);
  byId("clear").hidden = !offer.value;
  byId("error").textContent = "";
}
function setText(text) {
  offer.value = text;
  refresh();
  offer.focus();
}
offer.oninput = refresh;
offer.onkeydown = event => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) check.requestSubmit();
};
byId("clear").onclick = () => setText("");
byId("paste").onclick = async () => {
  try {
    const text = await navigator.clipboard.readText();
    if (offer.value || offer.readOnly) return;
    if (text.length > offer.maxLength) {
      byId("error").textContent = "That text exceeds 30,000 characters. Paste a shorter excerpt.";
    } else if (text.trim()) {
      setText(text);
    } else {
      byId("error").textContent = "Your clipboard has no text. Copy an offer first.";
    }
  } catch {
    byId("error").textContent = "Paste directly in the text box using Ctrl+V, ⌘V or your device’s Paste option.";
    offer.focus();
  }
};
offer.addEventListener("paste", event => {
  const length = offer.value.length - (offer.selectionEnd - offer.selectionStart);
  if (length + event.clipboardData.getData("text").length > offer.maxLength) {
    event.preventDefault();
    byId("error").textContent = "That text exceeds 30,000 characters. Paste a shorter excerpt.";
  }
});

function modelExplanation(report) {
  if (!report.ranking) return report.ranking_skipped;
  return report.ranking.flagged_for_review
    ? "The historical job-ad model suggests closer review. That alone does not establish fraud."
    : "The historical job-ad model did not flag this text. That does not make the offer safe.";
}

function verificationRows(report) {
  const investigation = report.investigation || {};
  const questions = investigation.three_questions || [];
  const questionsById = Object.fromEntries(questions.map(item => [item.id, item]));
  const statusFor = (id, verified) => {
    const item = questionsById[id] || {};
    const status = item.status || (verified ? "Verified" : "Unverified");
    return item.detail ? `${status}. ${item.detail}` : status;
  };
  return [
    ["Employer authenticity", statusFor("employer", investigation.employer_verified)],
    ["Recruiter authority", statusFor("recruiter", investigation.recruiter_verified)],
    ["Vacancy authenticity", statusFor("opportunity", investigation.opportunity_verified)],
  ];
}

function showResult(report) {
  const outcome = report.user_outcome
    || (report.risk === "High Risk"
      ? "High Risk"
      : report.status_label === "Elevated review signals"
        ? "Verification Needed"
        : "Unable to Verify");
  const action = report.recommended_action
    || (outcome === "High Risk"
      ? "Stop. Do not pay, share credentials or follow the requested harmful instruction."
      : outcome === "Verification Needed"
        ? "Independently verify the employer, recruiter and vacancy before proceeding."
        : "Obtain additional information and verify the offer through official company channels.");
  const risk = byId("risk");
  risk.textContent = outcome;
  risk.classList.toggle("high", outcome === "High Risk");
  risk.classList.toggle("review", outcome === "Verification Needed");
  risk.classList.toggle("unknown", outcome === "Unable to Verify");
  byId("status-label").textContent = action;
  const investigation = report.investigation || {};
  const unverified = [
    investigation.employer_verified ? "" : "employer",
    investigation.recruiter_verified ? "" : "recruiter",
    investigation.opportunity_verified ? "" : "vacancy",
  ].filter(Boolean);
  const unverifiedText = unverified.length
    ? ` Unconfirmed checks: ${unverified.join(", ")}.`
    : "";
  byId("signal").textContent = outcome === "High Risk"
    ? `A harmful demand was found in the submitted communication.${unverifiedText}`
    : outcome === "Verification Needed"
      ? `Suspicious recruitment signals were found, but High Risk was not established.${unverifiedText}`
      : `There is not enough information to assess this offer reliably.${unverifiedText}`;
  const findings = report.evidence.map(item => `Line ${item.line}: ${item.reason}`);
  if (!findings.length) {
    findings.push("No explicit harmful demand was established.");
  }
  const signals = (report.review_signals || []).map(item => `Line ${item.line}: ${item.reason}`);
  for (const item of report.investigation?.v2_review_signals || []) {
    const label = item.excerpt ? `${item.reason} Evidence: ${item.excerpt}` : item.reason;
    if (label && !signals.includes(label)) signals.push(label);
  }
  if (report.investigation && report.investigation.unknowns) {
    signals.push(...report.investigation.unknowns);
  }
  for (const clue of report.investigation?.relationship_clues || []) {
    signals.push(clue.note);
  }
  if (!signals.length) {
    signals.push("Employer identity is not independently established. Additional vacancy verification is recommended.");
  }
  byId("categories").replaceChildren();
  byId("verification").replaceChildren();
  byId("evidence").replaceChildren();
  byId("signals").replaceChildren();
  byId("advice").replaceChildren();
  const categories = report.investigation?.categories || [];
  byId("category-note").textContent = report.investigation?.category_note
    || "Each name describes the type of concern found in the message. These names do not change the main result.";
  if (!categories.length) {
    const empty = document.createElement("p");
    empty.textContent = "No named concern was identified from the submitted communication.";
    byId("categories").append(empty);
  }
  for (const item of categories) {
    const article = document.createElement("article");
    const heading = document.createElement("h3");
    heading.textContent = item.name;
    const found = document.createElement("p");
    found.textContent = `What this covers: ${item.found || item.recognises || item.name}.`;
    const how = document.createElement("p");
    const howText = (item.how || []).join(" ");
    how.textContent = howText
      ? `How it was found: ${howText}`
      : (item.note || "");
    const meaning = document.createElement("p");
    meaning.textContent = item.treatment === "finding"
      ? "A harmful demand was found."
      : "This needs review. It does not by itself change the main result.";
    article.append(heading, found, how, meaning);
    byId("categories").append(article);
  }
  for (const [label, status] of verificationRows(report)) {
    const article = document.createElement("article");
    const heading = document.createElement("h3");
    heading.textContent = label;
    const value = document.createElement("p");
    value.textContent = status.startsWith("Verified") || status.startsWith("Unverified")
      ? status
      : `Verification: ${status}`;
    article.append(heading, value);
    byId("verification").append(article);
  }
  if (report.investigation?.independence_note) {
    const note = document.createElement("p");
    note.className = "independence-note";
    note.textContent = report.investigation.independence_note;
    byId("verification").append(note);
  }
  for (const finding of findings) {
    const p = document.createElement("p");
    p.textContent = finding;
    byId("evidence").append(p);
  }
  for (const signal of signals) {
    const p = document.createElement("p");
    p.textContent = signal;
    byId("signals").append(p);
  }
  for (const action of report.actions) {
    const li = document.createElement("li");
    li.textContent = action;
    byId("advice").append(li);
  }
  const counts = report.contact_counts;
  byId("rank").textContent = modelExplanation(report);
  byId("contacts").textContent = `Estimated contacts: ${counts.email} email addresses, ${counts.url} links, ${counts.phone_like} phone numbers.`;
  byId("limitation").textContent = report.limitation;
  byId("breakdown").open = false;
  currentReport = report;
  byId("checker").hidden = true;
  byId("result").hidden = false;
  risk.focus({ preventScroll: true });
  window.scrollTo(0, 0);
}

check.onsubmit = async event => {
  event.preventDefault();
  if (submit.disabled) return;
  if (!offer.value.trim()) {
    byId("error").textContent = "Paste an offer to get started.";
    offer.focus();
    return;
  }
  byId("error").textContent = "";
  byId("clear").disabled = offer.readOnly = submit.disabled = true;
  submit.querySelector("span").textContent = "Analyzing…";
  try {
    const response = await fetch("/api/inspect", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: offer.value })
    });
    if (!response.ok) throw new Error();
    showResult(await response.json());
  } catch {
    byId("error").textContent = "Couldn’t complete the check. Try again in a moment.";
  } finally {
    byId("clear").disabled = offer.readOnly = submit.disabled = false;
    submit.querySelector("span").textContent = "Analyze offer";
  }
};
byId("edit").onclick = () => {
  byId("result").hidden = true;
  byId("checker").hidden = false;
  offer.focus({ preventScroll: true });
  window.scrollTo(0, 0);
};
async function downloadExport(format) {
  if (!currentReport) return;
  const response = await fetch("/api/report/export", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ report: currentReport, format })
  });
  if (!response.ok) {
    byId("error").textContent = "Couldn’t export the report. Try again in a moment.";
    return;
  }
  const blob = await response.blob();
  const link = document.createElement("a");
  const names = { txt: "hirjo-report.txt", md: "hirjo-report.md", pdf: "hirjo-report.pdf" };
  link.href = URL.createObjectURL(blob);
  link.download = names[format] || "hirjo-report.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
byId("save").onclick = () => downloadExport("txt");
byId("save-md").onclick = () => downloadExport("md");
byId("save-pdf").onclick = () => downloadExport("pdf");
byId("restart").onclick = () => {
  byId("edit").click();
  setText("");
  currentReport = null;
};
refresh();
