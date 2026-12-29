# Hirjo limitations

- Hirjo never declares an offer safe.
- A `SUSPICIOUS` investigation signal is not a confirmed scam finding.
- Employer, recruiter and vacancy remain unverified on a local check.
- Shared phone numbers, emails and UPI IDs are investigative clues, not proof.
- Unverified reports cannot blacklist an employer.
- New threat-intelligence rules require human approval.
- The 1,000-case corpus is synthetic. Precision and recall of 1.00 are synthetic-only.
- The 200-case holdout uses unseen wording from related templates, not independent fraud campaigns.
- 16 collected public cases are a starting sample only.
- Real-world performance has not been measured.
- The local checker does not open links in submitted messages and does not verify live employer records.
- Hirjo currently runs on this computer only. Public hosting, HTTPS and live monitoring are not deployed.
- Reviewer labels remain empty until two independent people complete the review workflow.
- GraphRAG v2 improves research edge scoring on the 18 reviewed cases. The holdout is case-separated, not campaign-separated. It is not a live employer-identity graph, and holdout citation precision remains limited.
- Generative RAG is a local research path. The FLAN-T5-small draft and the completed presented answer are scored separately. The 1.00 automatic scores measure the completed pipeline, not independent model quality. Human answer review is pending.
- Neural BERT retrieval is a research ablation. The live checker still uses extractive SVD/TF-IDF retrieval.
- Paid API cost of $0 does not mean local compute is free. Energy figures are labelled estimates.
- BERT remains an experimental ranker. The live checker still uses the frozen V1 rules and the bigram model selection result.
