# HIRJO research deliverables

These three workstreams are research and engineering deliverables. They do not change Detector V1, and they do not complete real-world validation.

## 1. GraphRAG edge quality

V1 edge precision was 0.147 because the visualization subgraph dumped extra reachable edges. The audit found 154 false-positive edges on the 18 reviewed cases; 134 of those were typology visualization edges.

V2 predicts documented, evidence-backed edges and scores them against the original reviewed `gold_edges`.

| Split | Edge precision | Edge recall | Edge F1 |
| --- | --- | --- | --- |
| Development `g01`–`g10` | 0.633 | 0.900 | 0.723 |
| Holdout `g11`–`g18` | 0.529 | 0.750 | 0.582 |

Holdout retrieval:

| Mode | Recall@5 | MRR | p50 latency |
| --- | --- | --- | --- |
| hybrid | 0.813 | 0.688 | 1.64 ms |
| graph only | 0.500 | 0.563 | 0.00 ms |
| hybrid-graph | 0.813 | 0.729 | 1.76 ms |

The project acceptance target was holdout edge precision ≥ 0.50 and recall ≥ 0.45. The holdout meets that target. Holdout `CITES` precision remains low at 0.25. The 18 cases have no campaign IDs, so the holdout is case-separated rather than campaign-adjudicated.

Details: `GRAPH_EVALUATION_V2.md` and `results/graph_evaluation_v2.json`.

## 2. Generative RAG

A local generative stage now sits after hybrid retrieval. It is not the live checker.

| Metric | Base FLAN-T5-small draft | Final presented answer |
| --- | --- | --- |
| Answer correctness | 0.12 | 1.00 |
| Answer completeness | 0.27 | 1.00 |
| Faithfulness | 0.60 | 1.00 |
| Citation precision | 0.24 | 1.00 |
| Citation coverage | 0.24 | 1.00 |
| Abstention accuracy | — | 1.00 |

The base column is the model draft before retrieved-advisory completion. The final column is the presented answer. The 1.00 scores do not measure independent generation quality. Independent human scoring is pending.

Details: `RAG_GENERATION_EVALUATION.md` and `results/rag_generation_benchmark_v1.json`.

## 3. Compute and infrastructure cost

Paid API cost is `$0.00` because no paid API is called. That is not the total cost of running the system.

From `results/rag_cost_benchmark.json`:

| Measurement | Result |
| --- | --- |
| Paid API cost | $0.00 |
| Billed infrastructure | $0.00, local only, no invoice |
| GPU | CUDA unavailable; generation ran on CPU |
| Extractive RAG | 50 queries, p50 2.81 ms, p95 4.83 ms, peak RSS 450.0 MiB |
| Generative RAG | model load 12.7 s wall, 50 queries, 123.7 CPU-seconds, peak RSS 737.8 MiB, p50 1252 ms, p95 2585 ms |
| Energy | estimated, not metered: generation about 0.000515 kWh, ₹0.0041, using 15 W and ₹8/kWh |

Energy cost uses:

`Energy cost = Energy consumed (kWh) × Electricity rate per kWh`

## Still open

- 32 independent reviewer labels for the 16 public fraud cases
- Real-world fraud-detection accuracy
- Independent human grading of generated RAG answers
- Stronger holdout citation precision
- Detector V1 remains the live checker
