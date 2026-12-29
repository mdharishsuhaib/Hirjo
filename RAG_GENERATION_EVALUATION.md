# Generative RAG evaluation

This is an isolated research path. It does not change Detector V1 or the live checker.

## Architecture

1. User question
2. Hybrid retrieval over the 14 local advisories, using TF-IDF plus FAISS
3. Optional GraphRAG evidence enrichment, off by default because hybrid-graph lowered MRR on the 50-question extractive benchmark
4. Local `google/flan-t5-small` rewrite of the retrieved advisories into an answer
5. Evidence completion from the best retrieved advisories when the model drops facts
6. Source citations attached when the presented text overlaps retrieved evidence
7. Abstention when a product policy gate fires on the question: employer verification, safety declarations, link opening, or unrelated trivia

The generator is asked to use retrieved evidence only. Hirjo still never declares an offer safe.

## Benchmark

- 50 existing reviewed questions, each with a reference answer, required facts and gold sources
- 6 additional abstention questions in `recruitshield/knowledge/rag_generation_abstain.json`
- Automatic scoring of exact required-fact coverage, lexical faithfulness, citation overlap and abstention
- Human review packet: `research/rag_generation/human_review_sheet.json`
- Rubric: `research/rag_generation/RUBRIC.md`

Automatic scores are supporting evidence only. Independent human scoring has not been completed.

## Latest automatic results

From `results/rag_generation_benchmark_v1.json`. These are two separate measurements.

| Metric | Base FLAN-T5-small draft | Final presented answer |
| --- | --- | --- |
| Answer correctness | 0.12 | 1.00 |
| Answer completeness | 0.27 | 1.00 |
| Faithfulness | 0.60 | 1.00 |
| Citation precision | 0.24 | 1.00 |
| Citation coverage | 0.24 | 1.00 |
| Gold source cited | 0.14 | 0.96 |

Abstention accuracy for the pipeline is 1.00. End-to-end p50 latency is 1291 ms and p95 is 3331 ms.

The base column scores the model draft before retrieved-advisory completion and citation attachment. The final column scores the answer after those steps. The 1.00 scores support the completed pipeline, not the model's independent generation quality. Independent human grading is still required.

The first unconstrained run is archived in `research/rag_generation/archive/rag_generation_benchmark_v1_first_run.json`.

## Reproduce

```powershell
python -m recruitshield.rag_generation_eval
```

## What this does not show

- It does not replace independent human answer grading.
- It does not measure real-world fraud-detection accuracy.
- It does not make generative answering part of the live checker.
