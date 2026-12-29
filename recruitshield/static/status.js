const root = document.getElementById("status");

function row(label, value) {
  const p = document.createElement("p");
  p.textContent = `${label}: ${value}`;
  return p;
}

async function loadStatus() {
  const [statusRes, monitorRes] = await Promise.all([fetch("/api/status"), fetch("/api/monitor")]);
  const data = await statusRes.json();
  const monitor = await monitorRes.json();
  root.replaceChildren(
    row("Synthetic cases", data.synthetic_cases),
    row("Public cases collected", data.collected_count),
    row("Reviewer labels", `${data.reviewer_labels_completed} / ${data.reviewer_labels_required}`),
    row("Scored real-world cases", data.scored_realworld_cases),
    row("Real-world performance", data.realworld_performance),
    row("Detector rules", data.detector_rules),
    row("Live detector", data.live_detector),
    row("Detector V2", data.detector_v2),
    row("Priority 2 investigation signals", data.priority2_signals || "Not live"),
    row("Campaign overlap check", data.campaign_overlap_ready ? "Related campaigns stay together" : "Overlap found"),
    row("Local service", monitor.status),
    row("Offer text stored", monitor.stores_offer_text ? "Yes" : "No"),
    row("Completion", data.completion_note),
  );
}

loadStatus();
