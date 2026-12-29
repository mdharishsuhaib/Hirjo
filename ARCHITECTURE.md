# Hirjo Architecture & System Design

Hirjo is a local-first job offer checker. The served page is the coastal checker. Behind that page, Hirjo combines deterministic triage rules, statistical/transformer text ranking, a NetworkX fraud knowledge graph, and a hybrid FAISS + TF-IDF Retrieval-Augmented Generation (RAG) advisory engine.

Detector classification rules are temporarily frozen so the current synthetic baseline stays intact. Product development, evidence collection, two-person review, documentation and evaluation may continue.

## High-Level Pipeline

```mermaid
flowchart LR
    U["User Offer Input"] --> P["1. Local PII Redactor<br/>(privacy.py)"]
    P --> R["2. Deterministic Rule Engine<br/>(detector.py)"]
    P --> M["3. Advisory Classifier<br/>(TF-IDF / BERT Tuned)"]
    P --> G["4. Signal Extractor &<br/>Knowledge Graph (graph.py)"]
    R --> G
    M --> G
    G -->|"Personalized PageRank<br/>Document Boosts"| RAG["5. Hybrid FAISS + TF-IDF<br/>RAG Retriever (rag.py)"]
    P --> RAG
    R --> UI["6. Job offer checker<br/>& Dossier Export (web.py / report.py)"]
    M --> UI
    G --> UI
    RAG --> UI
```

## Module Responsibilities

| Module | Responsibility | Key Guarantees |
| :--- | :--- | :--- |
| `recruitshield/privacy.py` | Detects & masks emails, phones, UPI IDs, PAN/Aadhaar-like IDs, bank accounts, URLs, and inline OTP/passwords while extracting non-identifying forensic tags (`free_webmail_contact`, `off_platform_messaging_link`). | Zero raw PII echoed in API responses, RAG queries, graph nodes, or exported dossiers. |
| `recruitshield/detector.py` | Line-level fee/deposit & credential-sharing rule engine, model selector (`select_model`), and top-level `inspect()` orchestrator. | Strict separation between evidence (`High Risk`) and advisory classifier scores (`Insufficient Evidence`). |
| `recruitshield/threats.py` & `knowledge/threat_catalogue.json` | Catalogue of 22 recruitment-fraud scenarios, review signals, and investigation unknowns for employer, recruiter and opportunity identity. | A genuine-looking process is never treated as proof. Local outcomes stay unverified unless a harmful demand is present. |
| `recruitshield/corpus.py` & `threat_eval.py` | Synthetic adversarial corpus and evaluation harness covering catalogue cases, ADV-01–ADV-15, and legitimate false-positive checks. | 1,000 synthetic cases: 800 development and 200 holdout. Holdout is unseen wording from related templates. Metrics are synthetic-only. |
| `recruitshield/evidence_collection.py` & `evidence_review.py` | Collects publicly documented cases and records two independent reviewer labels. Reviewers do not see Hirjo output. | Collected cases stay pending until two labels exist. Detector rules are not changed during collection. |
| `recruitshield/evidence_validation.py` | Independent real-world evidence gate. Cases need a source URL, publication date, redacted text, two reviewer labels and a campaign identifier. | The scored real-world corpus stays empty until independently reviewed cases exist. Real-world performance is not measured. |
| `recruitshield/bert.py` & `train.py` | Reproducible training & evaluation on template-grouped EMSCAD splits (`unigram`, `bigram`, `bert`, `bert_tuned`). | `bert_tuned` uses 256-token head+tail truncation, unfrozen embeddings, differential LRs, cosine warmup, and validation-AP checkpointing. |
| `recruitshield/graph.py` | NetworkX directed fraud knowledge graph linking 14 signals, 6 scam typologies, 14 official advisories, and 6 verification/reporting nodes. | Personalized PageRank propagation + multi-hop reasoning path extraction + interactive SVG subgraph JSON. |
| `recruitshield/rag.py` | Hybrid sparse (`TfidfVectorizer`) + dense (`FAISS IndexFlatIP` over SVD-projected char n-grams) retriever with Reciprocal Rank Fusion and graph boosts. Research modes can also use mean-pooled BERT embeddings. | Deterministic inline citation verifier (`citation_precision` and `citation_coverage`). |
| `recruitshield/report.py` | Generates redaction-safe investigation dossiers in `.pdf` (ReportLab), `.md`, `.txt`, and `.json` with India reporting channels (1930, NCRP, Chakshu, eMigrate). | Re-runs PII redaction over checklist labels and excerpts prior to serialization. |
| `recruitshield/benchmark.py` | Reproducible benchmark & ablation study comparing classifiers on EMSCAD and 4 retrieval modes (`sparse`, `dense`, `hybrid`, `hybrid_graph`). | Outputs deterministic `results/ablation_study.json`. |
| `recruitshield/web.py` & `static/` | Loopback-only Flask checker (`127.0.0.1:8765`) with CSP, `no-store` caching, Origin validation, evidence review, status page and health endpoint. | No external network calls during inference; submitted offer text is not stored. |
| `recruitshield/store.py` | Local SQLite reviewer accounts, audit events, backups and restore. | Reviewer passphrases are hashed. Connections close after each write. Offer text is not stored. |
| `recruitshield/campaign_check.py` | Confirms related real-world campaigns stay in one evaluation split. | Does not score Hirjo and does not create reviewer labels. |

## Security & Privacy Controls

1. **Loopback-only binding (`127.0.0.1`)** and `TRUSTED_HOSTS` restriction.
2. **Strict Content Security Policy**: `default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'`.
3. **Zero URL fetching**: links inside suspicious messages are counted/classified by hostname only and never requested.
4. **No history retention**: submitted messages remain transient in browser memory and are cleared via "New case".
5. **Reviewer sign-in**: evidence labels require a local reviewer session. Passphrases are stored as salted hashes.
6. **Frame and rate controls**: `X-Frame-Options: DENY` and a local inspect rate limit.
