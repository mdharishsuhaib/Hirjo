const byId = (id) => document.getElementById(id);

function field(labelText, id) {
  const wrap = document.createElement("label");
  wrap.textContent = labelText;
  const area = document.createElement("textarea");
  area.id = id;
  area.rows = 3;
  area.maxLength = 2000;
  wrap.append(area);
  return wrap;
}

async function loadInbox() {
  const res = await fetch("/api/evidence/inbox");
  const data = await res.json();
  const status = data.status || {};
  byId("login").hidden = Boolean(data.signed_in_as);
  byId("session-actions").hidden = !data.signed_in_as;
  byId("signed-in").textContent = data.signed_in_as
    ? `Signed in as ${data.signed_in_as}. Other reviewer labels stay hidden.`
    : "Sign in before recording a label.";
  const pendingBatch = status.pending_batch_count || 0;
  byId("status").textContent = `${status.collected_count || 0} scored-queue cases. ${pendingBatch} new collected cases still need two independent labels. ${status.awaiting_adjudication_count || 0} await adjudication. Hirjo output stays hidden.`;
  const root = byId("cases");
  root.replaceChildren();
  for (const item of data.cases || []) {
    const card = document.createElement("article");
    card.className = "review-case";
    const title = document.createElement("h2");
    title.textContent = item.case_id;
    const meta = document.createElement("p");
    meta.textContent = `${item.source_authority || "Public source"} · ${item.publication_date} · ${item.campaign_id}`;
    const source = document.createElement("p");
    const link = document.createElement("a");
    link.href = item.source_url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = item.source_title || item.source_url;
    source.append(link);
    const text = document.createElement("p");
    text.textContent = item.redacted_text;
    const note = document.createElement("p");
    note.textContent = item.your_label
      ? `Your label: ${item.your_label}. Other reviewer labels stay hidden.`
      : `${item.review_count} of 2 labels recorded. Hirjo output is hidden.`;
    card.append(title, meta, source, text, note);
    if (data.signed_in_as && !item.your_label && item.review_state === "pending_review") {
      card.append(field("Reasoning", `reasoning-${item.case_id}`));
      card.append(field("Supporting evidence", `evidence-${item.case_id}`));
      const row = document.createElement("div");
      row.className = "row";
      for (const label of ["high_risk", "suspicious", "legitimate", "unresolved"]) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "outline";
        button.textContent = label.replace("_", " ");
        button.addEventListener("click", () => submitReview(item.case_id, label));
        row.append(button);
      }
      card.append(row);
    }
    if (data.signed_in_as && item.adjudication_packet) {
      const packet = document.createElement("p");
      packet.textContent = `Disagreement recorded. Labels: ${item.adjudication_packet.labels.join(" vs ")}. Hirjo output stays hidden.`;
      card.append(packet);
      card.append(field("Adjudication reasoning", `adjudication-${item.case_id}`));
      const row = document.createElement("div");
      row.className = "row";
      for (const label of ["high_risk", "suspicious", "legitimate", "unresolved"]) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "outline";
        button.textContent = `adjudicate ${label.replace("_", " ")}`;
        button.addEventListener("click", () => submitAdjudication(item.case_id, label));
        row.append(button);
      }
      card.append(row);
    }
    root.append(card);
  }
}

async function submitReview(caseId, label) {
  byId("error").textContent = "";
  const res = await fetch("/api/evidence/review", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      case_id: caseId,
      label,
      reasoning: byId(`reasoning-${caseId}`).value,
      supporting_evidence: byId(`evidence-${caseId}`).value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    byId("error").textContent = data.error || "The review could not be saved.";
    return;
  }
  await loadInbox();
}

async function submitAdjudication(caseId, label) {
  byId("error").textContent = "";
  const res = await fetch("/api/evidence/adjudicate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      case_id: caseId,
      label,
      reasoning: byId(`adjudication-${caseId}`).value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    byId("error").textContent = data.error || "The adjudication could not be saved.";
    return;
  }
  await loadInbox();
}

byId("login").addEventListener("submit", async (event) => {
  event.preventDefault();
  byId("error").textContent = "";
  const res = await fetch("/api/evidence/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      reviewer_id: byId("reviewer").value.trim(),
      passphrase: byId("passphrase").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    byId("error").textContent = data.error || "Sign-in failed.";
    return;
  }
  byId("passphrase").value = "";
  await loadInbox();
});

byId("logout").addEventListener("click", async () => {
  byId("error").textContent = "";
  const res = await fetch("/api/evidence/logout", { method: "POST" });
  if (!res.ok) {
    const data = await res.json();
    byId("error").textContent = data.error || "Sign-out failed.";
    return;
  }
  await loadInbox();
});

byId("backup").addEventListener("click", async () => {
  byId("error").textContent = "";
  const res = await fetch("/api/evidence/backup", { method: "POST" });
  const data = await res.json();
  if (!res.ok) {
    byId("error").textContent = data.error || "The backup could not be created.";
    return;
  }
  byId("status").textContent = "Review data backup created on this computer.";
});

loadInbox();
