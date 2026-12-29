# GraphRAG evaluation v2

This is a research evaluation. It does not change Detector V1 or the live checker.

## Why v1 edge precision was 0.147

`python -m recruitshield.graph_eval` scored the visualization subgraph against the sparse reviewed `gold_edges` in `recruitshield/knowledge/graph_eval.json`.

On the 18 reviewed cases, that produced 154 false-positive edges. 134 of them were typology visualization edges: extra `CITES`, `MITIGATED_BY`, `REPORTED_TO` and `ESCALATES_TO` neighbours that the UI draws, but that the reviewed labels did not mark as case relationships.

The remaining false positives were extra signal-to-typology edges.

## What v2 changes

- Predicted edges must be documented and supported by extracted signals.
- Each predicted edge records relationship type, evidence source, supporting text and confidence.
- A typology is kept only when an anchoring signal relationship is present.
- Citation edges follow the development-selected policy.
- Action, authority and escalation schema neighbours stay inferred and are not scored as case predictions.
- Shared phone numbers, UPI IDs or domains may create inferred `CONTACT_CASE_ASSOCIATION` clues. They never create `SAME_AS`, `AFFILIATED_WITH` or `SAME_ENTITY`.
- Documented edges are scored separately from inferred identifier clues.
- Gold labels are the original reviewed `gold_edges`. They are not regenerated from gold signals.

## Split and tuning

- Development: `g01`–`g10`
- Holdout: `g11`–`g18`, scored once after selection
- The 18 cases do not carry campaign IDs. The holdout is case-separated, not independent campaign adjudication.

Thresholds and citation policy are selected on development F1 only.

## Acceptance target

Holdout edge precision at least 0.50 and recall at least 0.45. This is a project target, not an industry benchmark.

Latest holdout result: edge precision 0.529, recall 0.750, F1 0.582. The target is met. Holdout `CITES` precision is 0.25. Development selected the primary-retrieved citation policy.

Reproduce with:

```powershell
python -m recruitshield.graph_eval_v2
```

Results are written to `results/graph_evaluation_v2.json`.
