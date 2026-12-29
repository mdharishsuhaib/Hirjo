# Hirjo research comparison

This report compares the three additional research deliverables. Detector V1 remains the live checker. These results do not close real-world fraud-detection validation or the 32 independent reviewer labels.

## GraphRAG edge quality

V1 scored visualization-subgraph edges against the reviewed gold set and measured edge precision 0.147.

V2 predicts only case-supported documented edges, selects the confidence and citation policy on development cases g01-g10, and scores holdout cases g11-g18 once against the same reviewed `gold_edges`.

| Split | Edge precision | Edge recall | Edge F1 |
| --- | --- | --- | --- |
| Development | 0.6325 | 0.9000 | 0.7229 |
| Holdout | 0.5292 | 0.7500 | 0.5821 |

Selected settings: minimum confidence 0.50, anchor-only typologies, primary-retrieved citation policy.

Holdout meets the project target of precision at least 0.50 and recall at least 0.45. That target is a project acceptance bar, not an industry benchmark.

Holdout retrieval:

| Mode | Recall@5 | MRR | p50 latency |
| --- | --- | --- | --- |
| hybrid | 0.8125 | 0.6875 | 1.64 ms |
| graph only | 0.5000 | 0.5625 | 0.00 ms |
| hybrid-graph | 0.8125 | 0.7292 | 1.76 ms |

The V1 audit found 154 false-positive edges on the 18 reviewed cases, of which 134 were visualization edges. Remaining V2 false-positive edges are mostly extra `CITES` and `INDICATES` links, especially fee-request advance-fee edges and primary typology citations that the sparse gold set did not list. Holdout `CITES` precision is 0.25. The graph is still a signal-typology-advisory graph. Shared identifiers are recorded only as inferred contact-case clues.

Details: `results/graph_evaluation_v2.json`.

## Generative RAG

The live guidance path remains extractive. The research generator is local `google/flan-t5-small`.

| System | Answer quality | p50 latency |
| --- | --- | --- |
| Extractive hybrid RAG | extractive accuracy 0.960 | 2.28 ms |
| FLAN-T5-small draft | automatic correctness 0.12 | included in pipeline latency |
| Completed presented answer | automatic correctness 1.00 | 1291 ms |

The 1.00 score is the completed pipeline, not the model's independent generation quality. Final citation precision is 1.00. Base citation precision is 0.24. Abstention accuracy is 1.00 on the six policy questions. Human review is pending. Details: `RAG_GENERATION_EVALUATION.md`.

## Cost

Paid API cost is $0.00 because no paid API was called. Local compute is not free.

| Measurement | Result |
| --- | --- |
| Paid API cost | $0.00 |
| Billed infrastructure | $0.00, local only |
| GPU | unavailable |
| Indexing CPU / wall time | 0.1250 s / 0.0590 s |
| Extractive 50-query CPU time | 0.5312 s |
| Extractive peak RAM | 450.0 MiB |
| Extractive p50 / p95 | 2.81 ms / 4.83 ms |
| Generation model-load wall time | 12.67 s |
| Generation 50-query CPU time | 123.67 s |
| Generation peak RAM | 737.8 MiB |
| Generation p50 / p95 | 1251.64 ms / 2584.71 ms |
| Estimated generation energy | 0.000515 kWh, ₹0.004122, about $0.0000485 |

Energy uses 15 W, ₹8/kWh and ₹85/USD. These are labelled estimates, not meter readings or cloud invoices. Details: `results/rag_cost_benchmark.json`.

## What remains open

- Independent human scoring of generated answers
- 32 independent reviewer labels on the 16 public cases
- Real-world Hirjo fraud-detection accuracy
- Campaign-separated GraphRAG evaluation
- Detector V1 remains unchanged
