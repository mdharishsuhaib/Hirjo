# Generative RAG research path

This folder documents the isolated generative RAG experiment. It does not replace the live Hirjo checker.

- Generator: `google/flan-t5-small`, loaded locally
- Retrieval: hybrid TF-IDF + FAISS; GraphRAG enrichment is optional and off by default
- Code: `recruitshield/rag_generate.py` and `recruitshield/rag_generation_eval.py`
- Questions: the existing 50 reviewed questions plus 6 abstention questions
- Human review: pending

Run:

```powershell
python -m recruitshield.rag_generation_eval
python -m recruitshield.rag_cost
```

Automatic scores are not independent human answer grading. The current FLAN-T5-small draft scores correctness 0.12 and citation precision 0.24. The completed presented answer scores correctness 1.00 and citation precision 1.00. Those 1.00 scores measure the completed pipeline, not the model's independent generation quality. Human review uses `RUBRIC.md` and `human_review_sheet.json`. Reviewer scores have not been entered.

The first unconstrained run is preserved in `archive/` for historical comparison. Current results remain in `results/rag_generation_benchmark_v1.json`.
