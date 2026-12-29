# Hirjo AI/ML experiments

This report records the PayPal-skill demonstrations that can be reproduced from the current repository. The four original PayPal technical skill requirements are covered. That coverage does not claim independent real-world Hirjo validation.

Detector V1 remains the live checker. The 1,000-case synthetic corpus and `results/detector_v1/` were not changed for these experiments.

## 1. PyTorch / Hugging Face

Saved BERT artifacts were loaded and scored without retraining.

```powershell
python -m recruitshield.inference --arm bert_tuned --text "Pay INR 2500 as a refundable onboarding fee to confirm your position."
```

On 29 December 2026, that fee-request text received an uncalibrated `bert_tuned` score of 0.974 and was flagged for review against threshold 0.903. The interview-invitation text scored 0.051 and was not flagged. These two examples are inference checks, not a new test-set evaluation.

Held-out EMSCAD results remain:

| Model | Validation AP | Test macro-F1 | Test AP |
| --- | --- | --- | --- |
| TF-IDF bigram | 0.686 | 0.779 | 0.616 |
| BERT tuned | 0.539 | 0.765 | 0.589 |

The live ranker still selects bigram by validation average precision.

## 2. RAG benchmark v2

`python -m recruitshield.rag_eval` scored 50 reviewed questions against the 14 local advisories. Results are in `results/rag_benchmark_v2.json`.

| Mode | Recall@5 | MRR | Extractive answer accuracy | Citation precision | p50 latency | Paid API cost |
| --- | --- | --- | --- | --- | --- | --- |
| sparse | 0.970 | 0.960 | 0.960 | 1.000 | 2.01 ms | $0.00 |
| dense | 0.980 | 0.925 | 0.980 | 1.000 | 1.94 ms | $0.00 |
| hybrid | 0.970 | 0.957 | 0.960 | 1.000 | 2.28 ms | $0.00 |
| hybrid-graph | 0.970 | 0.724 | 0.980 | 1.000 | 8.38 ms | $0.00 |
| dense-neural | 0.890 | 0.737 | 0.900 | 1.000 | 8.10 ms | $0.00 |
| hybrid-neural | 0.970 | 0.970 | 0.960 | 1.000 | 7.89 ms | $0.00 |

Answer accuracy is extractive: a gold source must be retrieved, citations must resolve, and required reference facts must appear in the retrieved text or grounded guidance. It is not LLM grading.

The live dense index is still FAISS over SVD character n-grams. A research ablation now also evaluates mean-pooled BERT embeddings. Neural-only retrieval was weaker. Hybrid neural retrieval matched hybrid Recall@5 and improved MRR, with higher latency. The live checker was not switched to the neural index. Paid API cost is $0 because no paid API is called. Compute and infrastructure cost are reported separately in `results/rag_cost_benchmark.json`.

On this 50-question set, hybrid-graph matched hybrid Recall@5 and slightly improved extractive answer accuracy, but MRR fell and latency rose. The earlier 16-query Recall@3 gain should not be generalized without this larger check.

## 3. GraphRAG evaluation

V1 results remain in `results/graph_evaluation.json`. That protocol scored visualization-subgraph edges and measured edge precision 0.147.

V2 results are in `results/graph_evaluation_v2.json`. Predicted edges are case-supported documented relationships. Development cases g01-g10 selected minimum confidence 0.50 and the primary-retrieved citation policy. Holdout cases g11-g18 were scored once against the reviewed `gold_edges`.

| Split | Edge precision | Edge recall | Edge F1 |
| --- | --- | --- | --- |
| Development | 0.6325 | 0.9000 | 0.7229 |
| Holdout | 0.5292 | 0.7500 | 0.5821 |

| Holdout retrieval | Recall@5 | MRR | p50 latency |
| --- | --- | --- | --- |
| hybrid | 0.8125 | 0.6875 | 1.64 ms |
| graph only | 0.5000 | 0.5625 | 0.00 ms |
| hybrid-graph | 0.8125 | 0.7292 | 1.76 ms |

Holdout false positives are mainly extra citation and indication edges. Shared identifiers still do not create affiliation edges. The graph is a signal-typology-advisory graph. It is not a live employer-recruiter-vacancy identity graph. The holdout is case-separated, not campaign-separated.

## 4. Generative RAG

`python -m recruitshield.rag_generation_eval` scores two stages separately. The FLAN-T5-small draft, before retrieved-advisory completion, has automatic correctness 0.12, completeness 0.27, faithfulness 0.60 and citation precision 0.24. The presented answer after completion has correctness 1.00, completeness 1.00, faithfulness 1.00 and citation precision 1.00. Abstention accuracy is 1.00. The 1.00 scores measure the completed pipeline, not the model's independent generation quality. Human review is pending. See `RAG_GENERATION_EVALUATION.md`.

## 5. Cost

`python -m recruitshield.rag_cost` records paid API cost, CPU time, peak RAM, latency and labelled energy estimates. Paid API cost is $0.00. The latest extractive measurement used 0.531 CPU seconds and peaked at 450.0 MiB RAM. Generation used 123.67 CPU seconds and peaked at 737.8 MiB RAM. Estimated generation energy is 0.000515 kWh. See `results/rag_cost_benchmark.json`, `RESEARCH_COMPARISON.md` and `RESEARCH_DELIVERABLES.md`.

## 6. What these experiments do not show

- They do not replace the 32 independent reviewer labels.
- They do not measure real-world Hirjo detection performance.
- They do not make Detector V2 live.
- They do not complete independent human scoring of generated answers.
- They do not justify claiming DistilBERT or paid-API RAG. Neural BERT retrieval is a research ablation, not the live index.
- They do not complete independent human grading of generated RAG answers.
- GraphRAG v2 does not turn the research graph into a live employer-identity graph, and the holdout is not campaign-separated.
