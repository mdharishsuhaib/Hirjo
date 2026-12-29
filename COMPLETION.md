# Hirjo completion status

Hirjo is not 100% complete. Engineering progress and independent validation are separate.

The four original PayPal technical skill requirements are covered: PyTorch/Hugging Face, RAG evaluation, transformers/NLP, and Knowledge Graphs/GraphRAG. That 4/4 skill coverage does not complete independent validation, production hosting, or publication.

## Locked records

These values and rules stay unchanged unless a documented review replaces them:

- 1,000 synthetic cases: 800 development + 200 holdout
- Synthetic precision/recall of 1.00, labelled synthetic-only
- 16 publicly documented cases and 15 campaigns
- 0 scored real-world cases; real-world performance not measured
- Employer, recruiter and vacancy assessed independently
- Suspicious is not confirmed fraud; Insufficient Evidence remains valid
- Shared identifiers are clues, not proof
- Two independent reviewer labels, hidden detector scores, and unresolved disagreements stay unresolved

## Frozen detector

Detector rules are frozen. Detector V1 is the live detector. Detector V2 is non-live and currently matches V1 decisions. V1/V2 agreement on the synthetic corpus is compatibility, not improved real-world detection.

## Open for development

Interface, backend, security, evidence workflows, monitoring, backups, hosting preparation and documentation may continue. V2 stays non-live until regression and independent evaluation gates are met.

## Milestone A — production-ready product

Local engineering is in place: checker, privacy controls, evidence review, reviewer sign-in, status page, health endpoint, audit store, backups, campaign-overlap check, security headers, rate limiting and documentation. Detector rules are frozen and V1 remains the live detector. The current unit suite is 65 tests, with 1 skipped unless local model artifacts are checked.

Still required for a public production release:

- Production hosting, HTTPS, monitoring and recovery have not been deployed.
- This repository is not a Git remote and has not been published.
- Independent human review is not required to finish local product engineering.

## Milestone B — independently validated product

Not complete.

| Step | Status |
| --- | --- |
| Reviewer A: 16 cases | Pending |
| Reviewer B: 16 cases | Pending |
| Independent adjudication | Pending |
| Campaign-overlap checks | Implemented; current collected campaigns stay together |
| Scored real-world corpus | 0 cases |
| Real-world performance | Not measured |
| Separate real-world report | Pending |

Reviewer labels will not be manufactured. Synthetic precision/recall of 1.00 remain synthetic-only.

## Independent validation still required

Reviewer labels, adjudication and a separate real-world report are still required. Sixteen collected cases cannot support broad real-world performance claims.

## Release sprint status

A local release audit preserved V1, the synthetic corpus and the 16 collected cases. The live checker is running. Reviewer labels remain 0 / 32. GitHub publication, public hosting and HTTPS are still blocked by missing publication access and hosting credentials. Hirjo is not 100% complete.

## Additional research deliverables

GraphRAG v2, local generative RAG and the cost benchmark are documented in `RESEARCH_COMPARISON.md`. Final generative scores and base FLAN-T5-small draft scores are reported separately. They do not replace independent real-world validation. Generated-answer human review is pending. Detector V1 remains unchanged.

## Four remaining release blockers

These four items were rechecked on 29 December 2026. None of them can be closed without people or access that are not available on this computer.

1. Human validation remains pending. All 16 collected cases still have empty review lists. The only local reviewer account is `local-ui-check`, which is not two independent human reviewers. Labels were not manufactured.
2. AI/ML sign-off is local and synthetic only. Detector V1 is unchanged. V1/V2 synthetic agreement still holds on 800 development and 200 holdout cases. Saved model artifacts reproduced their validation ranking. Real-world performance remains unmeasured, so production ML sign-off is not granted.
3. Public infrastructure is not deployed. No hosting, domain, HTTPS, production database, production monitoring or disaster-recovery host is available. The app remains loopback-only.
4. Publication is not complete. This folder is still not a Git repository. GitHub CLI is not logged in, and the GitHub sign-in page is not authenticated. Public source publication was not performed.
