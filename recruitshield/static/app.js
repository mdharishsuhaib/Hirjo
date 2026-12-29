"use strict";

const byId = id => document.getElementById(id);
const offer = byId("offer");
const check = byId("analysis");
const submit = byId("submit");
const menu = byId("nav-toggle");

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

function showResult(report) {
  const risk = byId("risk");
  risk.textContent = report.risk;
  risk.classList.toggle("high", report.risk === "High Risk");
  risk.classList.toggle("unknown", report.risk !== "High Risk");
  const outcome = report.investigation && report.investigation.outcome
    ? report.investigation.outcome
    : "INSUFFICIENT EVIDENCE";
  byId("signal").textContent = report.risk === "High Risk"
    ? `Investigation signal: ${outcome}. A harmful demand was found. The employer, recruiter and vacancy are still unverified.`
    : `Investigation signal: ${outcome}. This is not a confirmed scam finding.`;
  const findings = report.evidence.map(item => `Line ${item.line}: ${item.reason}`);
  for (const item of report.review_signals || []) {
    findings.push(`Line ${item.line}: ${item.reason}`);
  }
  if (report.investigation && report.investigation.unknowns) {
    findings.push(...report.investigation.unknowns);
  }
  for (const clue of report.investigation?.relationship_clues || []) {
    findings.push(clue.note);
  }
  if (!report.evidence.length && !(report.review_signals || []).length) {
    findings.push("No direct harmful request was detected. Confirm the offer independently before acting.");
  }
  byId("evidence").replaceChildren();
  byId("advice").replaceChildren();
  for (const finding of findings) {
    const p = document.createElement("p");
    p.textContent = finding;
    byId("evidence").append(p);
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
  byId("save").onclick = () => {
    const lines = ["Hirjo — local offer check", report.risk, byId("signal").textContent, "", ...findings,
      "", modelExplanation(report), report.limitation, "", "Next steps", ...report.actions, "", report.india_guidance];
    const file = new Blob([lines.join("\n")], { type: "text/plain;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(file);
    link.download = "hirjo-report.txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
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
    byId("error").textContent = "Couldn’t complete the check. Make sure the local server is running and try again.";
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
byId("restart").onclick = () => {
  byId("edit").click();
  setText("");
  byId("save").onclick = null;
};
refresh();
