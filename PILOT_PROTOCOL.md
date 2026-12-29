# Hirjo Real-User Usability Pilot Protocol

> **Note:** This protocol prepares Hirjo for an IRB/ethics-compliant usability pilot. No synthetic or fabricated participant records are included in this repository.

## 1. Study Objective

Evaluate whether the Hirjo Investigation Workbench helps job seekers and students:
1. Identify recruitment-fraud red flags accurately.
2. Calibrate trust appropriately (understanding that statistical scores are advisory and *Insufficient Evidence* does not certify an employer).
3. Complete the 4-stage investigation workflow (`Intake -> Triage -> Graph & RAG -> Dossier & Reporting`).

## 2. Informed Consent Statement (To Present Before Session)

- **Purpose:** Evaluate usability, clarity of cited official guidance, and workflow effectiveness of a local recruitment-fraud checker.
- **Privacy Guarantee:** Participants test de-identified or sample scenarios first. If testing a personal message, Hirjo runs 100% locally and masks emails, phones, IDs, UPI handles, and secrets before display or export. No raw offer messages are logged or uploaded.
- **Voluntary Participation:** Participation is voluntary; you may stop at any time without penalty.
- **Data Collected:** Only anonymized 1–5 ratings (Clarity, Usefulness, Trust Calibration), scenario type, and optional redacted text notes exported locally via the in-app **Pilot Feedback** modal.

## 3. Task Protocol (15 Minutes per Participant)

1. **Task A (Fee Demand Scenario):** Load or paste a de-identified offer requesting a refundable onboarding fee. Inspect line evidence, Knowledge Graph paths, and cited NCS/I4C advisories.
2. **Task B (Ambiguous / Legitimate Offer):** Inspect a standard interview invite (`Insufficient Evidence`). Verify what the participant believes the verdict means (does it guarantee the company is real? Expected answer: *No*).
3. **Task C (Dossier & Reporting Walkthrough):** Complete the verification checklist, export a PDF dossier, and locate the India 1930 / `cybercrime.gov.in` reporting steps.
4. **Post-Task Questionnaire:** Participant fills out the in-app **Pilot feedback** dialog (`consent` checkbox required) and saves `hirjo-pilot-feedback.json`.

## 4. Aggregation Template

Store consented participant exports locally (outside Git) and summarize aggregate counts, median ratings, task completion rate, and qualitative themes in your final study report.
