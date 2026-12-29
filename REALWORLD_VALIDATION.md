# Hirjo independent evidence-validation protocol

This protocol is the next evaluation milestone. Detector classification rules stay frozen until the first independent evaluation. Other Hirjo development may continue. Synthetic scores remain a separate benchmark.

## Current synthetic baseline

- 1,000 synthetic cases in total
- 800 development
- 200 holdout
- Holdout tests unseen wording from related templates, not independent fraud campaigns
- Reported synthetic metrics are not real-world performance

A `SUSPICIOUS` investigation signal is not a confirmed scam finding. Employer, recruiter and vacancy remain unverified unless independent evidence exists. Hirjo must never confuse a suspicious signal with a confirmed fraudulent finding.

## Goal

Collect evidence that Hirjo can identify previously unseen real-world recruitment fraud without unfairly accusing legitimate employers.

## Collection rules

1. Collect independently documented recruitment-fraud incidents and legitimate recruitment examples from credible public sources.
2. Preserve original source URLs, publication dates and the evidence used for the label.
3. Remove personal information and sensitive identifiers before a case enters the corpus. Keep the original URL in the provenance field only.
4. Have each case independently reviewed and labelled by two reviewers who do not see Hirjo output or the other reviewer's label. Each reviewer records reasoning and supporting evidence. Disagreements go to an independent adjudicator.
5. Separate related campaigns during evaluation. Cases from the same campaign share a `campaign_id` and must not be split across development and holdout.
6. Report real-world performance separately from the synthetic benchmark.

## Required case fields

Each case must include:

- `case_id`
- `is_synthetic`: must be `false`
- `campaign_id`
- `source_url`
- `publication_date`
- `retrieved_date`
- `redacted_text`
- `pii_removed`: must be `true`
- `reviewers`: two distinct reviewer identifiers
- `reviewer_labels`: one label per reviewer
- `adjudicated_label`: `high_risk`, `suspicious`, `legitimate`, or `unresolved`
- `split`: `development` or `holdout`

Allowed reviewer labels: `high_risk`, `suspicious`, `legitimate`, `unresolved`.

If the two reviewers disagree, `adjudicated_label` must be `unresolved` unless a documented adjudication is recorded.

## Rejection rules

A case is rejected if:

- it is marked synthetic
- a source URL or publication date is missing
- personal identifiers remain in `redacted_text`
- fewer than two independent reviewers are recorded
- related campaigns are split across development and holdout
- a synthetic case is mixed into this corpus

## Scoring rules

- Do not score this corpus until every case passes validation.
- Do not write real-world metrics into `results/adversarial_eval.json`.
- Report campaign-grouped metrics, not message-level scores alone.
- Measure high-risk recall on documented harmful demands, false High Risk on legitimate cases, and abstention on unresolved cases.
- A `SUSPICIOUS` or `UNVERIFIED` signal is not a confirmed fraud finding and must not be scored as one.
- Do not claim employer, recruiter or vacancy verification from this evaluation.

## Current status

Public cases are stored in `recruitshield/knowledge/evidence_inbox.json` and wait for two independent reviewer labels. Reviewers must not see Hirjo output. Use the local review page at `http://127.0.0.1:8765/evidence-review` or:

```powershell
python -m recruitshield.evidence_review --list
python -m recruitshield.evidence_review --reviewer REVIEWER_ID --case RW-P-0001 --label suspicious --reasoning "..." --evidence "..."
python -m recruitshield.evidence_review --adjudicate --reviewer ADJUDICATOR_ID --case RW-P-0001 --label unresolved --reasoning "..."
python -m recruitshield.evidence_review --promote
python -m recruitshield.evidence_validation
```

`recruitshield/knowledge/realworld_corpus.json` stays empty until cases have two reviewer labels. Until then, the report must say that real-world performance has not been measured. Sixteen collected cases are a starting sample only and cannot support broad real-world performance claims.
