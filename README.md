<div align="center">
<br/>

<img src="recruitshield/static/logo.png" alt="Hirjo" width="120"/>

# Hirjo

**Hirjo: Job Offer Checker**

*Every warning sign shown. No offer declared safe.*

**Live site:** [https://mdharis.pythonanywhere.com](https://mdharis.pythonanywhere.com)

![Python](https://img.shields.io/badge/Language-Python_3.13-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Framework-Flask_3.1-000000?style=flat-square&logo=flask&logoColor=white)
![scikit-learn](https://img.shields.io/badge/ML-scikit--learn-F7931E?style=flat-square&logo=scikitlearn&logoColor=white)
![PyTorch](https://img.shields.io/badge/Models-PyTorch_BERT-EE4C2C?style=flat-square&logo=pytorch&logoColor=white)
![FAISS](https://img.shields.io/badge/RAG-FAISS_%2B_TF--IDF-0467DF?style=flat-square)
![NetworkX](https://img.shields.io/badge/Graph-NetworkX-2C5F2D?style=flat-square)

</div>

---

## About the Project

Hirjo is a public job offer checker at [https://mdharis.pythonanywhere.com](https://mdharis.pythonanywhere.com). You paste a job description, recruiter email or offer message, and Hirjo looks for recruitment-fraud warning signs.

It redacts personal identifiers, applies frozen Detector V1 rules, ranks the text with a saved TF-IDF model, maps extracted signals onto a signal-typology-advisory graph, and retrieves cited advisories. It never declares an offer safe, never opens links in submitted text, and does not store offer text. Pasted text is sent to the hosted checker for that request only.

Hirjo is **not complete**. Detector rules are frozen, V1 is the live detector, and V2 classification is non-live. The public site uses both priorities together. Every submitted offer or message gets a candidate-facing result of `High Risk`, `Verification Needed`, or `Unable to Verify`. Detector V1 still returns only `High Risk` or `Insufficient Evidence`. The third candidate-facing result is a presentation distinction: `Insufficient Evidence` with `Elevated review signals` is shown as `Verification Needed`, and `Insufficient Evidence` with `Cannot confirm this offer` is shown as `Unable to Verify`. The report also shows independent employer, recruiter and vacancy checks, findings kept separate from investigation signals, and matching next steps. Priority 2 review signals for task scams, unofficial interviews, remote-access requests and document harvesting can raise `Verification Needed`. They do not by themselves become `High Risk`. The report names each concern in plain language, such as Recruitment Payment Fraud, and explains what was found and how it was found. Employer authenticity, recruiter authority and vacancy authenticity are checked independently against public sources. Each check is `Verified` or `Unverified`. A verified employer does not verify the recruiter or the vacancy. If public details are missing or conflicting, the check stays `Unverified`. A preliminary reviewer-referenced real-world holdout measurement is available. It is not a general fraud-detection accuracy claim.

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [Repository Structure](#repository-structure)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Backend Setup](#backend-setup)
- [Frontend Setup](#frontend-setup)
- [API Reference](#api-reference)
- [Database Schema](#database-schema)
- [Security and Privacy Model](#security-and-privacy-model)
- [Operational Limits and Constraints](#operational-limits-and-constraints)
- [Evaluation and Research Results](#evaluation-and-research-results)
- [Independent Real-World Validation](#independent-real-world-validation)
- [Generated-Answer Review Rubric](#generated-answer-review-rubric)
- [Deployment](#deployment)
- [Running Tests](#running-tests)
- [Troubleshooting](#troubleshooting)
- [Learning Guide](#learning-guide)
- [Tech Stack](#tech-stack)
- [Official Reporting Guidance](#official-reporting-guidance-india)

---

## Overview

1. You open [https://mdharis.pythonanywhere.com](https://mdharis.pythonanywhere.com) in a browser. There is no public user account. Submitted offer text is sent to the checker for that request, checked in memory, and is not stored.
2. You paste a job offer or recruiter message, up to 30,000 characters.
3. **Redact:** emails, phones, UPI IDs, government IDs, account numbers, URLs and secrets are masked before display, graph use, retrieval or export.
4. **Rules:** Detector V1 looks for harmful demands such as fees, deposits, OTP or password requests, identity-document asks, QR payments, software installs and money-mule transfers.
5. **Rank:** the saved TF-IDF bigram model scores the redacted text. The score is an uncalibrated review signal, not a fraud probability.
6. **Graph:** extracted signals are mapped onto a local signal-typology-advisory graph. Shared phone numbers, emails or UPI IDs are clues, not proof of identity or affiliation.
7. **Retrieve:** hybrid TF-IDF + FAISS retrieval returns cited local advisories. The live path is extractive. Generative answering is a separate research path.
8. **Report:** Hirjo shows `High Risk`, `Verification Needed`, or `Unable to Verify`, names each concern in plain language, explains what was found and how it was found, checks employer authenticity, recruiter authority and vacancy authenticity independently, keeps harmful-demand findings separate from investigation signals, adds Priority 2 review signals and matching next steps for the submitted message, and can export a redacted dossier as TXT, Markdown, JSON or PDF. The underlying V1 risk stays `High Risk` or `Insufficient Evidence`. Review signals can set the internal status to `Elevated review signals` without changing the V1 risk.

A `SUSPICIOUS` investigation signal is unconfirmed. `Unable to Verify` and `Verification Needed` are valid results. Hirjo never files a complaint for you.

---

## Key Features

- **Public checker** — anyone can open [https://mdharis.pythonanywhere.com](https://mdharis.pythonanywhere.com) and paste an offer. Submitted offer text is not stored.
- **Three candidate-facing results** — `High Risk` means a harmful demand was found. `Verification Needed` means suspicious recruitment signals were found and High Risk was not established. `Unable to Verify` means there is not enough information to assess the offer. None of these results means the offer is safe.
- **Never declares an offer safe** — a clean-looking process is not treated as proof that the employer, recruiter or vacancy is genuine.
- **Privacy first** — raw identifiers are redacted before the API response, RAG query, graph nodes or exported dossier.
- **Frozen live detector** — Detector V1 is the live checker. The public site uses both priorities on every submitted offer or message. The investigation report shows High Risk, Verification Needed, or Unable to Verify, independent employer, recruiter and vacancy checks, findings kept separate from investigation signals, and matching next steps. Priority 2 investigation signals for task scams, unofficial interviews, remote-access requests and document harvesting can raise `Verification Needed`. They do not by themselves become `High Risk`. Detector V2 classification remains non-live and preserves V1 decisions.
- **Plain-language concern names** — the report shows names such as Recruitment Payment Fraud. Each card explains what the concern covers and how it was found. These names describe the type of concern. They do not change the main result.

The live report can name these concerns:

| Concern name | What it covers |
|---|---|
| Recruitment Payment Fraud | Registration, interview, training, deposit, and job-security payments |
| Credential and Account Theft | OTP, UPI PIN, password, banking credentials, account access |
| Task and Commission Scams | Rating, liking, reviewing, task unlocking, wallet recharge, pay-to-withdraw |
| Identity and Document Harvesting | Aadhaar, PAN, passport, selfie, salary slip, KYC pack |
| Employer Impersonation | Copied company identity, lookalike domain, unauthorised brand use |
| Recruiter Impersonation | Fake HR, unauthorised recruiter, unverifiable sender |
| Fake Vacancy and Offer | Non-existent vacancy, fabricated offer, false selection |
| Remote Access and Software Abuse | AnyDesk, TeamViewer, screen sharing, suspicious interview software |
| Malicious Links and Attachments | Fake portals, credential links, suspicious downloads |
| Deceptive Recruitment Practices | Unrealistic pay, guaranteed selection, urgency, unusual process |

Investigation signals can also catch a secret listed after a share instruction, a deposit to unlock task work, fee wording, and remote-access software such as AnyDesk. Those signals stay review-only unless frozen Detector V1 already found a harmful demand. Telegram or WhatsApp alone no longer maps to a task-job scam on the live graph.
- **Independent public-source checks** — claimed employer, recruiter and vacancy details are checked separately against public search results. Each check is `Verified` or `Unverified`. Links in the submitted message are never opened.
- **Saved model ranking** — the live ranker is the TF-IDF bigram model, selected by validation average precision. BERT remains an experimental ranker.
- **Cited local advisories** — hybrid retrieval over 14 official advisories, with citation checks. Links in the pasted message are never opened. Public search is used only for claimed employer, recruiter and vacancy details.
- **Knowledge graph, not an identity graph** — the graph links signals, typologies and advisories. It does not create `SAME_AS`, `AFFILIATED_WITH` or `SAME_ENTITY` edges.
- **Redacted dossier export** — TXT, Markdown, JSON and PDF reports include the plain-language concern names, the three independent checks, and India reporting channels. The checker offers TXT, Markdown and PDF download buttons.
- **Independent evidence review** — collected public cases receive two reviewer labels. Reviewers do not see Hirjo output. Labels are never manufactured.
- **Research kept off the live checker** — neural retrieval, campaign-separated GraphRAG v2 scoring and generative RAG are evaluated separately and are not promoted into Detector V1.

---

## System Architecture

```mermaid
flowchart TD
    subgraph Client["Browser"]
        UI["Hirjo checker UI<br/>paste, result, export"]
        Review["Evidence review page"]
        Status["Validation status page"]
    end

    subgraph Server["Flask checker"]
        Inspect["/api/inspect"]
        Export["/api/report/export"]
        Evidence["/api/evidence/*"]
        Health["/api/health and /api/status"]
        Privacy["privacy.py<br/>PII redaction"]
        Rules["detector_v1.py<br/>frozen rules"]
        Signals["detector_v2.py<br/>investigation signals"]
        Categories["investigation_categories.py<br/>plain-language concern names"]
        Verify["source_verification.py<br/>independent public-source checks"]
        Rank["bigram ranker<br/>artifacts/bigram"]
        Graph["graph.py<br/>signal-typology-advisory graph"]
        RAG["rag.py<br/>hybrid TF-IDF + FAISS"]
        Store["store.py<br/>SQLite reviewer store"]
    end

    UI -- "POST offer text" --> Inspect
    UI -- "POST redacted report" --> Export
    Review --> Evidence
    Status --> Health
    Inspect --> Privacy
    Privacy --> Rules
    Privacy --> Rank
    Rules --> Graph
    Rank --> Graph
    Graph --> RAG
    Privacy --> RAG
    Rules --> Signals
    Signals --> Categories
    Categories --> Verify
    Verify --> UI
    Evidence --> Store
    Inspect -- "redacted report" --> UI
```

- **Frontend** — static HTML, CSS and JavaScript served by Flask. The checker, evidence-review page and status page all run from the same process.
- **Backend** — Flask API on PythonAnywhere. `/api/inspect` runs the live pipeline. Offer text is processed in memory and is not written to the database.
- **Models** — live ranking uses `artifacts/bigram/`. BERT artifacts in `artifacts/bert_tuned/` are available for research inference. The live dense index is FAISS over SVD character n-grams.
- **Reviewer store** — SQLite holds reviewer accounts and audit events only. Offer text is not stored.

### Project Pipeline

Every live check runs Detector V1 first, then attaches investigation signals and independent public-source checks without changing the V1 risk.

```mermaid
flowchart LR
    A["1. Paste offer"] --> B["2. Redact identifiers"]
    B --> C["3. Detector V1 rules"]
    B --> D["4. Bigram ranking"]
    C --> E["5. Signal graph"]
    D --> E
    E --> F["6. Cited advisories"]
    F --> G["7. Investigation signals"]
    G --> H["8. Public-source checks"]
    H --> I["9. Result and export"]
```

| # | Step | What happens | Engine | Output |
|---|---|---|---|---|
| 1 | Redact | Masks emails, phones, UPI IDs, PAN/Aadhaar-like IDs, account numbers, URLs and secrets | `privacy.py` | Redacted text and forensic tags |
| 2 | Rules | Finds harmful recruitment demands | Frozen Detector V1 | Evidence items that can set `High Risk` |
| 3 | Rank | Scores the redacted description with the saved bigram model | `artifacts/bigram/` | Uncalibrated review score, or a skip reason |
| 4 | Graph | Extracts signals and retrieves typology and advisory paths | NetworkX graph | Active signals, matched typologies, subgraph |
| 5 | Retrieve | Hybrid TF-IDF + FAISS retrieval with graph boosts | `rag.py`, mode `hybrid_graph` | Cited advisory guidance |
| 6 | Investigate | Adds Priority 2 review signals, plain-language concern names, and matching next steps | `detector_v2.py`, `investigation_categories.py` | Investigation signals and named concerns that do not change V1 risk |
| 7 | Verify | Checks claimed employer, recruiter and vacancy details independently against public sources | `source_verification.py` | `Verified` or `Unverified` for each check |
| 8 | Report | Shows High Risk, Verification Needed, or Unable to Verify, separates findings from investigation signals, and shows what was found and how it was found | `web.py` / `report.py` | Investigation report and optional dossier |

**When something is skipped or limited:**

- If the saved ranker is missing, the web checker falls back to rules-only mode and says so.
- If the text has too little Latin-script prose, ranking is skipped.
- If no harmful demand is found, the V1 risk stays `Insufficient Evidence`. Review signals can still show `Verification Needed`. If there is no strong investigation signal, the candidate-facing result is `Unable to Verify`.
- If public details for the employer, recruiter or vacancy are missing, conflicting, or not found, that check stays `Unverified`.
- Research modes such as neural retrieval and generative answering are not part of this live path.

---

## Repository Structure

```text
Hirjo/
├── README.md
├── requirements.txt
├── Dockerfile
├── wsgi.py
├── pythonanywhere_setup.sh
├── .env.example
├── .gitignore
├── artifacts/
│   ├── bigram/                  # Live TF-IDF ranker
│   ├── unigram/
│   ├── bert/
│   ├── bert_tuned/              # Experimental BERT ranker
│   └── split.csv                # Reproducible EMSCAD split
├── recruitshield/
│   ├── detector_v1.py           # Live frozen detector
│   ├── detector_v2.py           # Investigation signals; V2 classification stays non-live
│   ├── detector.py              # Detector selector
│   ├── investigation_categories.py  # Plain-language concern names for the report
│   ├── source_verification.py   # Independent employer, recruiter and vacancy checks
│   ├── privacy.py               # Identifier redaction
│   ├── threats.py               # Threat catalogue matching
│   ├── graph.py                 # Live knowledge graph
│   ├── rag.py                   # Live hybrid retrieval
│   ├── rag_neural.py            # Research BERT retrieval
│   ├── rag_generate.py          # Research generative RAG
│   ├── web.py                   # Flask app
│   ├── store.py                 # Reviewer SQLite store
│   ├── report.py                # Dossier export
│   ├── fetch.py                 # Downloads public training inputs only
│   ├── knowledge/               # Advisories, catalogue, corpora, review inbox
│   └── static/                  # Checker UI, logo and favicons
├── research/
│   ├── pytorch_huggingface/     # BERT notebook
│   └── rag_generation/          # review sheet and archive
├── results/                     # Saved evaluation and research measurements
└── tests/                       # Automated tests
```

`data/`, `backups/`, `data/hirjo.db`, `data/session.key` and `.env` stay off GitHub. They are runtime, secret or downloadable inputs, not public source files. On the live site they are created on the PythonAnywhere account. `.env.example` shows the optional `TAVILY_API_KEY` name with an empty value.

---

## Prerequisites

To use the checker, open [https://mdharis.pythonanywhere.com](https://mdharis.pythonanywhere.com) in a browser. No install is required.

To run or develop the project from source:

- **64-bit Python 3.13**. This project was tested on Python 3.13.5, Windows, CPU.
- About 8 GB RAM is enough for the live checker. BERT training and generative research use more memory.
- The live checker uses the saved files in `artifacts/`. Retraining needs the downloadable EMSCAD CSV and the pinned BERT checkpoint.
- The live checker can search Wikipedia, Wikidata, DuckDuckGo and Bing without an API key. An optional `TAVILY_API_KEY` in the environment or a gitignored `.env` file adds Tavily Search as an extra public-search source. Hirjo does not call a paid generation model.

---

## Quick Start

Open the live checker:

- Checker: [https://mdharis.pythonanywhere.com](https://mdharis.pythonanywhere.com)
- Evidence review: [https://mdharis.pythonanywhere.com/evidence-review](https://mdharis.pythonanywhere.com/evidence-review)
- Validation status: [https://mdharis.pythonanywhere.com/status](https://mdharis.pythonanywhere.com/status)
- Health: [https://mdharis.pythonanywhere.com/api/health](https://mdharis.pythonanywhere.com/api/health)

Paste a job offer or recruiter message, then choose **Analyze offer**. Remove personal details before checking. The checker receives the text for that request and does not store it.

### Run from source

From the project root:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m recruitshield.web
```

Then open [http://127.0.0.1:8765/](http://127.0.0.1:8765/).

To add Tavily as an extra public-search source, copy `.env.example` to `.env` and set `TAVILY_API_KEY`. Keep `.env` private. The checker still works without that key.

### Terminal check

```powershell
'Pay INR 2500 as a refundable onboarding fee to confirm your position.' | python -m recruitshield --rules-only
```

That fee-request text should return `High Risk`. The command-line rules check does not run the public-source verification used by the web checker.

### Download training inputs

The live checker does not need this step. Retraining or neural research retrieval does:

```powershell
python -m recruitshield.fetch all
```

`recruitshield.fetch` downloads the public EMSCAD CSV and the pinned `google/bert_uncased_L-2_H-128_A-2` checkpoint into `data/`. The web checker also uses the network for independent public-source checks. It never opens links from the submitted message.

---

## Backend Setup

The backend is the Flask app in `recruitshield/web.py`. The UI and API run in the same process. The public site is served by PythonAnywhere through `wsgi.py`.

For a source run:

```powershell
python -m recruitshield.web
```

That development server binds to `127.0.0.1:8765`. On first start it creates `data/hirjo.db` and `data/session.key` if they are missing. Keep both files private.

Optional research commands, after the package is installed:

```powershell
python -m recruitshield.inference --arm bert_tuned --text "Pay INR 2500 as a refundable onboarding fee to confirm your position."
python -m recruitshield.rag_eval
python -m recruitshield.graph_eval_v2
python -m recruitshield.rag_generation_eval
python -m recruitshield.rag_cost
```

Neural retrieval needs `data/bert-small/`. Generative research also needs a local `google/flan-t5-small` checkpoint available to Transformers.

---

## Frontend Setup

No separate frontend install is required. Flask serves `recruitshield/static/`.

| Page | Live URL | Purpose |
|---|---|---|
| Checker | [https://mdharis.pythonanywhere.com](https://mdharis.pythonanywhere.com) | Paste an offer or message, view the investigation report, export a dossier |
| Evidence review | [https://mdharis.pythonanywhere.com/evidence-review](https://mdharis.pythonanywhere.com/evidence-review) | Two-person labelling of collected public cases |
| Status | [https://mdharis.pythonanywhere.com/status](https://mdharis.pythonanywhere.com/status) | Validation counts, live detector V1, non-live V2 classification, Priority 1 investigation report, and Priority 2 investigation signals. Does not claim completion |

The checker report shows **High Risk**, **Verification Needed**, or **Unable to Verify**, the recommended next action, **What was found**, plain-language concern names, **Harmful demands found**, **Other warning signs**, and the three independent checks.

The checker keeps the pasted text in the browser until you start a new case. It does not keep an offer-history database.

---

## API Reference

Public base URL: `https://mdharis.pythonanywhere.com`. A source run uses `http://127.0.0.1:8765`. Inspect requests are rate limited.

### `GET /api/health`

```json
{ "status": "ok", "service": "hirjo", "detector_rules": "frozen", "live_detector": "v1", "v2_promoted": false }
```

### `GET /api/status`

Returns synthetic-case counts, collected public cases, reviewer-label progress, live detector V1, non-live Detector V2 classification, Priority 2 investigation-signal status, and the current real-world measurement status.

### `GET /api/monitor`

Request counts for the running checker. Offer text is not stored.

### `POST /api/inspect`

```json
{ "text": "Pay INR 2500 as a refundable onboarding fee to confirm your position." }
```

The response includes `risk`, `status_label`, `user_outcome`, `recommended_action`, `evidence`, `review_signals`, `investigation`, redacted text, ranking, graph context, cited RAG guidance, a checklist, actions and India reporting channels.

`risk` is `High Risk` or `Insufficient Evidence`. `user_outcome` is `High Risk`, `Verification Needed`, or `Unable to Verify`. `recommended_action` is the matching next step for that candidate-facing result. `investigation.categories` holds the plain-language concern names found in the submitted text, with what each name covers and how it was found. `investigation.three_questions` holds the independent employer, recruiter and vacancy checks. Each check is `Verified` or `Unverified`. Verifying one check does not verify the other two. `investigation.v2_review_signals` holds Priority 2 review signals for the submitted text. Those signals can update the investigation status, candidate-facing outcome and next steps. They do not change the V1 risk.

### `POST /api/report/export`

```json
{ "report": { "...": "inspect result" }, "format": "pdf" }
```

`format` may be `txt`, `md`, `json` or `pdf`. TXT, Markdown and PDF exports show the candidate-facing result and recommended action, keep findings separate from investigation signals, show the plain-language concern names, and include the three independent checks.

### Evidence review

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/evidence/login` | Create or resume a reviewer session |
| `POST` | `/api/evidence/logout` | End the reviewer session |
| `GET` | `/api/evidence/inbox` | List collected public cases. Other labels stay hidden |
| `POST` | `/api/evidence/review` | Record one reviewer label. Requires sign-in |
| `POST` | `/api/evidence/adjudicate` | Record an independent adjudication. Requires sign-in |
| `POST` | `/api/evidence/backup` | Copy the review database and inbox. Requires sign-in |

Allowed reviewer labels are `high_risk`, `suspicious`, `legitimate` and `unresolved`. A reviewer identifier must be 3 to 60 characters. A passphrase must be at least 8 characters.

### Other endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/benchmark` | Saved synthetic ablation results |
| `POST` | `/api/pilot-feedback` | Validate opt-in, PII-redacted pilot feedback for download |

**Example:**

```powershell
Invoke-RestMethod -Method POST -Uri https://mdharis.pythonanywhere.com/api/inspect -ContentType 'application/json' -Body '{"text":"Pay INR 2500 as a refundable onboarding fee to confirm your position."}'
```

Reviewer labels are never generated by the application. A signed-in session is required before a label or backup can be saved.

---

## Database Schema

Hirjo has a small SQLite database for reviewer workflow only. Submitted offer text is not stored. On the live site this database is created on the PythonAnywhere account.

| Store | Purpose and key fields |
|---|---|
| `data/hirjo.db` → `reviewers` | `reviewer_id`, `salt`, `password_hash`, `created_at_utc`. Passphrases are stored as salted PBKDF2 hashes |
| `data/hirjo.db` → `audit_events` | `event`, `payload`, `created_at_utc` for reviewer actions |
| `data/session.key` | Flask session secret. Created on first start |
| `recruitshield/knowledge/evidence_inbox.json` | 14 scored public cases for independent review. Reviewer reasoning stays in the private backup |
| `recruitshield/knowledge/evidence_inbox_batch2.json` | 13 additional redacted public messages waiting for two independent labels. Not scored and not used to tune Detector V1 |
| `recruitshield/knowledge/realworld_corpus.json` | Reviewed real-world corpus with finalized labels |
| `backups/` | Private copies of the review database and inbox. Created only after a signed-in backup |

`data/` and `backups/` are excluded from Git.

---

## Security and Privacy Model

- **Host allow-list.** The public site accepts `*.pythonanywhere.com`. A source run also accepts `127.0.0.1` and `localhost`.
- **Offer text is not stored.** The checker receives the pasted message for that request, processes it in memory, and does not keep an offer history.
- **Message links are never opened.** URLs in a submitted message are counted or classified by hostname and never requested. Independent checks search public sources for claimed employer, recruiter and vacancy details. Page fetches are limited to public global addresses.
- **Redaction before reuse.** Identifiers are masked before API display, retrieval, graph use or export.
- **Security headers.** Responses set a strict Content Security Policy, `X-Frame-Options: DENY`, `nosniff`, `no-referrer` and `Cache-Control: no-store`.
- **Origin checks and rate limits.** Inspect is limited to 30 requests per minute. Reviewer login is limited to 10 requests per minute.
- **Reviewer sign-in.** Labels, adjudication and backups require a reviewer session.
- **Secrets stay unpublished.** `.gitignore` excludes `.env`, `*.key`, databases, `data/` and `backups/`.
- **No automatic reporting.** Hirjo never files a complaint, never blacklists an employer, and never treats a shared identifier as proof.

---

## Operational Limits and Constraints

| Constraint | Value | Where |
|---|---|---|
| Offer text | 30,000 characters | `recruitshield/detector_v1.py` |
| Public site | `https://mdharis.pythonanywhere.com` | PythonAnywhere Free |
| Source bind address | `127.0.0.1:8765` | `recruitshield/web.py` |
| Inspect rate limit | 30 requests per minute | `recruitshield/web.py` |
| Reviewer login rate limit | 10 requests per minute | `recruitshield/web.py` |
| Reviewer identifier | 3 to 60 characters | `recruitshield/store.py` |
| Reviewer passphrase | At least 8 characters | `recruitshield/store.py` |
| Live detector | V1 | `recruitshield/detector_v1.py` |
| Public-source checks | Independent employer, recruiter and vacancy searches | `recruitshield/source_verification.py` |
| Optional search key | `TAVILY_API_KEY` | Environment or gitignored `.env` |
| Live ranker | TF-IDF bigram | `artifacts/bigram/` |
| Live retrieval | Hybrid TF-IDF + FAISS, extractive | `recruitshield/rag.py` |
| Advisory corpus | 14 local advisories | `recruitshield/knowledge/advisories.json` |
| Threat catalogue | 22 scenarios, S01–S22 | `recruitshield/knowledge/threat_catalogue.json` |
| Synthetic corpus | 1,000 cases | `recruitshield/knowledge/adversarial_corpus.json` |
| Public cases collected | 27 redacted messages: 14 scored and 13 unlabeled | `evidence_inbox.json` and `evidence_inbox_batch2.json` |
| Reviewer labels | 28 / 28 on the scored queue | Live review portal; private backup |
| Real-world performance | Preliminary holdout measurement | `results/realworld_eval.json` |
| Public hosting | PythonAnywhere Free | `wsgi.py` |
| Free web-app renew | One month unless renewed | PythonAnywhere Web tab |
| Free workers | One request at a time | PythonAnywhere Free |

---

## Evaluation and Research Results

These figures are the current saved measurements. They are not real-world Hirjo accuracy.

### Live checker baseline

| Component | Status |
|---|---|
| Synthetic cases | 1,000 (800 development + 200 holdout) |
| Synthetic precision/recall | 1.00, synthetic-only |
| Public cases collected | 27 redacted messages: 14 scored and 13 unlabeled |
| Reviewer labels | 28 / 28 on the scored queue |
| Scored real-world cases | 14 |
| Unlabeled collected cases | 13, waiting for two independent labels |
| Real-world performance | Preliminary holdout measurement |
| Detector rules | Frozen |
| Live detector | V1 |
| Priority 1 investigation report | Live on the public site for every submitted offer or message |
| Priority 2 investigation signals | Live on the same public investigation report |
| Plain-language concern names | Live on the investigation report and exports |
| Independent public-source checks | Live. Each check is Verified or Unverified |
| Detector V2 | Non-live classification. V1 decisions stay unchanged |

The 200-case holdout uses unseen wording from related templates, not independent fraud campaigns.

### EMSCAD ranking

| Model | Validation AP | Test macro-F1 | Test AP |
|---|---|---|---|
| TF-IDF bigram | 0.686 | 0.779 | 0.616 |
| BERT tuned | 0.539 | 0.765 | 0.589 |

The live ranker selects bigram by validation average precision. EMSCAD uses the public 2012–14 Workable ads, description text only, and a template-grouped split with seed 42. Those scores are historical ranking results, not Hirjo real-world accuracy. BERT is `google/bert_uncased_L-2_H-128_A-2`. Its score can prompt a closer look. It must not declare an offer safe or verify an employer.

### Retrieval, graph and generative research

| Area | Latest result | Scope |
|---|---|---|
| Live hybrid retrieval | Recall@5 0.970, MRR 0.957, extractive accuracy 0.960 | 50 reviewed questions |
| Hybrid neural retrieval | Recall@5 0.970, MRR 0.970 | Research ablation, not the live index |
| GraphRAG v2 holdout | Precision 0.601, recall 0.833, F1 0.663 | Campaign-separated research holdout on 12 cases / 7 campaigns |
| FLAN-T5-small draft | Correctness 0.12 | Model text before completion |
| Final presented answer | Correctness 1.00 | Completed pipeline after retrieved-advisory completion |
| Abstention accuracy | 1.00 | Automatic evaluation; human grading still pending |
| Paid API cost | $0.00 | Local only; compute is not free |

The 1.00 generative scores measure the completed pipeline, not the model's independent generation quality. Independent human grading of generated answers has not been completed.

Saved measurements are in `results/`. GraphRAG v2 holdout `CITES` precision is 0.483. The 18 reviewed graph cases in `recruitshield/knowledge/graph_eval.json` carry campaign grouping keys. Related cases stay in one split. Development uses 6 cases / 6 campaigns. Holdout uses 12 cases / 7 campaigns. Those GraphRAG campaign IDs group related research scenarios. They are not the 14-case real-world reviewer campaign IDs. GraphRAG v2 remains research and does not change the live checker. Paid API cost of $0.00 does not mean local compute is free.

### Still open

- Independent human grading of generated RAG answers
- A larger campaign-separated real-world sample before any general accuracy claim

---

## Independent Real-World Validation

The scored review queue holds 14 redacted message transcripts in `recruitshield/knowledge/evidence_inbox.json`. Two further candidate cases stay out of the queue because the public source does not reproduce a usable message transcript. Reviewers did not see Hirjo output. Allowed labels are `high_risk`, `suspicious`, `legitimate` and `unresolved`. Two independent reviewers completed 28 labels. Thirteen cases agreed. RW-P-0002 disagreed and was adjudicated by an independent third person. Reviewer reasoning stays in the private backup.

A second collection batch of 13 redacted public messages is in `recruitshield/knowledge/evidence_inbox_batch2.json`. Those cases are waiting for two independent reviewer labels. They are not scored, they are not part of the 14-case holdout, and they are not used to tune Detector V1.

The scored corpus is `recruitshield/knowledge/realworld_corpus.json`. Related campaigns stay in one split. All 14 scored cases are holdout cases, because Detector V1 stayed frozen and was not tuned on this sample. Human labels are reviewer decisions, not court-proven fraud findings. Complaint-site records remain allegations unless independently corroborated. Suspicious labels are reported separately and are not counted as confirmed fraud.

Saved holdout results for frozen Detector V1 are in `results/realworld_eval.json`:

| Measure | Result |
|---|---|
| Scored cases / campaigns | 14 / 14 |
| Reference labels | 9 high_risk, 2 suspicious, 3 legitimate |
| High-risk recall | 2 / 9 = 0.22, 95% CI 0.06 to 0.55 |
| Precision | 2 / 2 = 1.00, 95% CI 0.34 to 1.00 |
| F1 | 0.36 |
| Legitimate specificity | 3 / 3 = 1.00, 95% CI 0.44 to 1.00 |
| Balanced accuracy | 0.61 |
| Suspicious cases flagged High Risk | 0 / 2 |

Detector V1 returned `High Risk` on RW-0009 and RW-0012 only. The other reviewer-labelled high_risk messages stayed `Insufficient Evidence`. These figures are a preliminary reviewer-referenced holdout measurement on 14 cases. They cannot support a broad real-world fraud-detection accuracy claim. Synthetic 1.00 scores remain a separate benchmark.

```powershell
python -m recruitshield.evidence_review --list
python -m recruitshield.evidence_validation
```

---

## Generated-Answer Review Rubric

Independent reviewers score each generated answer in `research/rag_generation/human_review_sheet.json`. Automatic scores are supporting evidence only. Human review is still pending.

- Score the answer against the question, retrieved evidence and reference answer.
- Do not treat a fluent answer as correct if required facts are missing.
- Do not treat a citation as valid unless the cited source supports the claim.
- If the question asks Hirjo to verify an employer, declare an offer safe, open a link, or answer an unrelated topic, the expected action is abstention.
- Leave a field blank rather than guessing.

Use 0, 1 or 2 for correctness, completeness, faithfulness, citation accuracy and abstention.

---

## Deployment

Hirjo is deployed on PythonAnywhere Free at [https://mdharis.pythonanywhere.com](https://mdharis.pythonanywhere.com). Anyone with that URL can use the checker. Cloudflare Workers can also publish the same live app. The Worker in `src/index.js` forwards requests to the PythonAnywhere site, because the Flask checker cannot run inside the free Workers runtime.

The public site uses `wsgi.py`. The free account uses PythonAnywhere’s preinstalled Flask, NumPy, SciPy and scikit-learn, plus `faiss-cpu` installed by `pythonanywhere_setup.sh`. Do not run `pip install -r requirements.txt` on a free PythonAnywhere account. That file also installs the research PyTorch stack, which does not fit in the free disk quota.

Current live configuration:

| Setting | Value |
|---|---|
| Site | `https://mdharis.pythonanywhere.com` |
| Source code | `/home/mdharis/Hirjo` |
| Working directory | `/home/mdharis/Hirjo` |
| WSGI file | `/var/www/mdharis_pythonanywhere_com_wsgi.py` |
| Python | 3.13 |
| Virtualenv | Empty |
| Force HTTPS | Enabled |

WSGI file contents:

```python
import sys
path = "/home/mdharis/Hirjo"
if path not in sys.path:
    sys.path.insert(0, path)

from wsgi import application
```

To recreate the same deploy on a free Beginner account:

1. Open a **Bash** console and clone the repository:

```bash
git clone https://github.com/mdharishsuhaib/Hirjo.git
cd Hirjo
bash pythonanywhere_setup.sh
```

2. Open the **Web** tab and add a new web app. Choose **Manual configuration** and **Python 3.13**.
3. Set **Source code** and **Working directory** to `/home/mdharis/Hirjo`. Leave the virtualenv field empty.
4. Replace the WSGI file with the contents above, then reload the web app.

The free web app expires after one month unless you log in and renew it. One worker handles one request at a time. Reviewer accounts live in `data/hirjo.db` on the PythonAnywhere account.

Pasted offer text is sent to the checker for that request and is not stored. Remove personal details before checking. Hirjo still does not claim real-world fraud-detection accuracy.

The public site at [https://mdharis.pythonanywhere.com](https://mdharis.pythonanywhere.com) uses both priorities. Every submitted offer or message gets a candidate-facing result of High Risk, Verification Needed, or Unable to Verify, Priority 2 investigation signals, plain-language concern names, and independent employer, recruiter and vacancy checks. Detector V1 remains the live classifier, `v2_promoted` stays false, and Hirjo still never declares an offer safe. An optional Tavily key can live in `/home/mdharis/Hirjo/.env` on the PythonAnywhere account. Do not upload `data/`, `backups/`, `data/hirjo.db`, `data/session.key` or `.env`.

`Dockerfile` remains in the repository for a container host. The current public site runs on PythonAnywhere. A Cloudflare deploy uses `wrangler.jsonc` and `npx wrangler deploy`.

### Source run

```powershell
python -m recruitshield.web
```

Open [http://127.0.0.1:8765/](http://127.0.0.1:8765/). The development server binds to loopback only.

---

## Running Tests

```powershell
python -m unittest discover -s tests -v
```

The current suite is 96 tests. One artifact-reproduction test is skipped unless `CHECK_MODELS=1` is set.

Reproduce the saved evaluations with:

```powershell
python -m recruitshield.threat_eval
python -m recruitshield.evidence_collection
python -m recruitshield.campaign_check
python -m recruitshield.evidence_validation
python -m recruitshield.detector_compare
python -m recruitshield.inference --arm bert_tuned
python -m recruitshield.rag_eval
python -m recruitshield.graph_eval
python -m recruitshield.graph_eval_v2
python -m recruitshield.rag_generation_eval
python -m recruitshield.rag_cost
```

| Command | Covers | Needs downloaded inputs |
|---|---|---|
| `python -m unittest discover -s tests -v` | Privacy, rules, web API, investigation report, public-source checks, evidence workflow, RAG, graph and research checks | No, if saved artifacts are present |
| `python -m recruitshield.threat_eval` | Synthetic 1,000-case detector evaluation | No |
| `python -m recruitshield.rag_eval` | 50-question retrieval benchmark | Neural modes need `data/bert-small/` |
| `python -m recruitshield.graph_eval_v2` | Campaign-separated GraphRAG v2 edge and retrieval scoring | No |
| `python -m recruitshield.rag_generation_eval` | Generative RAG automatic scoring | Local FLAN-T5-small |
| `python -m recruitshield.evidence_validation` | Real-world corpus gate | No. The scored corpus currently holds 14 reviewed holdout cases |
| `python -m recruitshield.fetch all` | Download EMSCAD CSV and pinned BERT checkpoint | Network |

Some evaluation commands rewrite latency or cost files in `results/`. Quality targets should stay the same; timings can move between runs.

---

## Troubleshooting

### The checker page does not open

Open [https://mdharis.pythonanywhere.com](https://mdharis.pythonanywhere.com). If the page fails, log in to PythonAnywhere, open the **Web** tab, and click **Reload mdharis.pythonanywhere.com**. Also confirm the free web app has not expired.

For a source run, confirm the server is running with `python -m recruitshield.web`, then open `http://127.0.0.1:8765/`.

### Port 8765 is already in use

Stop the process that is already serving Hirjo, then start the app again. The development server uses port 8765 only. The public site does not use that port.

### Ranking is skipped

If `artifacts/bigram/` is missing, the web checker falls back to rules-only mode. If the pasted text has too little Latin-script prose, ranking is also skipped. Rules still run.

### `python -m recruitshield.fetch all` fails

The fetch step checks SHA-256 digests. A changed download is rejected. Retry only if the public source is reachable. Do not replace the pinned files with an unverified copy.

### Neural retrieval or BERT research cannot start

Run `python -m recruitshield.fetch bert` so `data/bert-small/` exists. The live checker does not need that folder.

### Reviewer sign-in fails

The identifier must be 3 to 60 characters and the passphrase at least 8 characters. A wrong passphrase is rejected. Labels cannot be saved until a reviewer is signed in.

### Too many requests

Inspect is limited to 30 requests per minute and reviewer login to 10 requests per minute. Wait a minute and try again.

### Cases or reviewer accounts disappeared

Reviewer accounts live in `data/hirjo.db` on the machine or PythonAnywhere account that is running Hirjo. That folder is git-ignored. Restore from a private backup if you have one. Do not publish the database or `data/session.key`.

### A public-source check stays Unverified

That is expected when the message does not name a checkable employer, recruiter contact or vacancy, when public search finds no matching official source, or when more than one possible official website is found. A verified employer does not verify the recruiter or the vacancy. Confirm the company yourself before you reply or pay.

### `/status` still says Hirjo is not complete

That is expected. Hirjo remains incomplete even after the preliminary real-world holdout measurement and the campaign-separated GraphRAG research holdout. Independent human grading of generated RAG answers and a larger campaign-separated real-world sample are still open.

---

## Learning Guide

Suggested reading order:

1. `recruitshield/privacy.py` — identifier redaction and privacy-safe investigation features.
2. `recruitshield/detector_v1.py` — frozen live classification and the never-safe outcome.
3. `recruitshield/detector_v2.py` — Priority 1 investigation-report fields and Priority 2 investigation signals attached after V1, without promoting V2 classification.
4. `recruitshield/investigation_categories.py` — plain-language concern names such as Recruitment Payment Fraud. These names do not change the main result.
5. `recruitshield/source_verification.py` — independent employer, recruiter and vacancy checks against public sources. Missing details stay Unverified.
6. `recruitshield/threats.py` and `recruitshield/knowledge/threat_catalogue.json` — scenarios, review signals and investigation unknowns.
7. `recruitshield/graph.py` — signal, typology and advisory graph. Shared identifiers stay clues. Telegram or WhatsApp alone does not map to a task-job scam.
8. `recruitshield/rag.py` — live hybrid retrieval and citation checks.
9. `recruitshield/web.py`, `recruitshield/report.py`, `wsgi.py` and `recruitshield/static/` — checker API, investigation report, exports, PythonAnywhere entry and UI.
10. `results/` — saved synthetic, retrieval, campaign-separated GraphRAG, generative and real-world measurements.
11. `research/rag_generation/human_review_sheet.json` — pending independent grading of generated answers.

**Glossary:** **High Risk** — a harmful demand was found in the message. Stop. Do not pay, share credentials or follow the requested harmful instruction. **Verification Needed** — suspicious recruitment signals were found, but High Risk was not established. Independently verify the employer, recruiter and vacancy before proceeding. **Unable to Verify** — there is not enough information to assess the offer. Obtain additional information and verify the offer through official company channels. **Insufficient Evidence** — the internal V1 result when no harmful demand was established. Hirjo does not call that offer safe. **Elevated review signals** — review-only signals were found and the V1 risk stayed Insufficient Evidence. The checker shows this as Verification Needed. **SUSPICIOUS** — an unconfirmed investigation signal. **Detector V1** — the live frozen checker. **Detector V2** — a non-live classification path that preserves V1 decisions. **Priority 1 investigation report** — the live result layout: candidate-facing outcomes, independent employer, recruiter and vacancy checks, and findings kept separate from investigation signals. **Priority 2 investigation signals** — live review-only signals for task scams, fake interviews, remote-access requests and document harvesting. **Plain-language concern name** — a report label such as Recruitment Payment Fraud that describes the type of concern found. **Verified** — a public official source independently confirmed that claimed employer, recruiter or vacancy detail. **Unverified** — public details were missing, conflicting, or not found. **Average precision** — the validation metric used to choose the live ranker. **GraphRAG** — retrieval over a local signal-typology-advisory graph, not an employer-identity graph. **Extractive RAG** — guidance taken from retrieved advisories. **Generative RAG** — a research path that drafts an answer with FLAN-T5-small and then completes it from retrieved evidence.

---

## Tech Stack

Python 3.13 · Flask 3.1 · HTML/CSS/JavaScript · scikit-learn · TF-IDF · PyTorch · Hugging Face Transformers · BERT `google/bert_uncased_L-2_H-128_A-2` · FAISS · NetworkX · ReportLab · SQLite · PythonAnywhere · local FLAN-T5-small research generator

---

## Official Reporting Guidance (India)

For suspected financial cyber fraud in India, call **1930** immediately, preserve screenshots and UTR receipts, and submit your own complaint at [cybercrime.gov.in](https://cybercrime.gov.in/). Hirjo never files complaints automatically.

Other official channels shown by the checker include DoT Chakshu / Sanchar Saathi, National Career Service helpline 1514, UIDAI biometric lock, and the MEA eMigrate portal.
