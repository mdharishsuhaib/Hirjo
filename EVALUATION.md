# Hirjo · protocol v1

Question: can the **description alone** rank historical Workable ads by the
EMSCAD fraud label? Neither this label nor a classifier score verifies an
employer. Do not transfer these results to short messages, India or current scams.

## Freeze before fitting

- Version 1 of the [Kaggle mirror](https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction)
  of [Vidros et al., 2017](https://doi.org/10.3390/fi9010006). The mirror
  lists CC0. Retain all 17,880 ads (2012–14, 866 positive). Labels reflect
  platform review and may be noisy. No synthetic training or test examples.
- Verify CSV SHA-256 in `recruitshield/fetch.py`. Use only `description`,
  NFKC, case folding and collapsed whitespace. Exclude ordering, IDs, location,
  employer profile, platform flags and all other fields from predictors.
- Group by first 32 alphabetic words after normalization, dropping punctuation
  and digits. Even conflicting labels stay together. Shuffle sorted groups
  100 times with seed 42; choose the assignment closest to 15% of rows and
  15% of positives in each holdout by summed squared deviations, rest train.
  Reject cross-split template overlap. Persist IDs locally and publish the
  manifest digest. This blocks exact description copies and some templates,
  not all paraphrases, employer overlap or repeated campaigns. Report per ad,
  so frequent templates still carry more weight.
- Keep full validation and test prevalence. Fit each vocabulary and all model
  parameters on train only. No sampling of either holdout.

## Fixed experiments

1. TF–IDF logistic regression on full descriptions, balanced class weights,
   min document frequency 3, sublinear TF, 30,000 features, C=1. Compare
   unigrams with unigrams + bigrams (feature ablation).
2. Google uncased BERT L-2 H-128 A-2, 64 WordPiece tokens including special
   tokens. Freeze embeddings for CPU memory; train both encoder layers and
   classification head. Two epochs, each using all training positives and a
   seeded draw of three negatives per positive. Batch 16, AdamW 0.0001,
   positive loss weight 3, gradient norm cap 1. Final epoch, no early stopping.
   This is a compute-limited comparison, **not** an isolated architecture
   ablation: sampling, truncation and training budgets differ.

For each experiment, use the highest threshold attaining maximal fraud F1 on
validation. Keep it fixed on test. Select the local ranker by validation
average precision only, with alphabetical model name as tie break. No tuning
against test scores. New experiments after reading these scores are exploratory
and need a fresh external holdout for confirmation.

Report positive precision, recall, macro-F1, average precision (stepwise
PR-AUC, not trapezoidal), confusion counts, prevalence and review fraction.
Prevalence is the no-skill AP reference. Record fit time, batch scoring time
and peak process memory where available. Single seed, no significance claim.
Scores are uncalibrated. These metrics **exclude** the triage rules and
abstention workflow; true negatives are not certified legitimate employers.

## Synthetic adversarial corpus

`python -m recruitshield.threat_eval` scores the local checker on the 1,000-case synthetic corpus in `recruitshield/knowledge/adversarial_corpus.json`. Report the 800 development cases and the 200 holdout cases separately. The holdout currently uses unseen wording from related templates; that is not the same as holding out entire independent fraud campaigns. Report high-risk recall, fraud recall and precision, macro-F1, legitimate false-high-risk rate, action correctness, unknown coverage and shared-identifier clues. Do not treat these figures as proof against unseen real campaigns.

## Independent real-world evidence validation

Detector classification rules stay frozen until the first independent evaluation. Follow [REALWORLD_VALIDATION.md](REALWORLD_VALIDATION.md). Public cases are collected in `recruitshield/knowledge/evidence_inbox.json` and need two independent reviewer labels before they enter `recruitshield/knowledge/realworld_corpus.json`. `python -m recruitshield.evidence_validation` scores that corpus only after every case has an original source URL, publication date, redacted text, two independent reviewer labels and a campaign identifier. Related campaigns stay in one split. Real-world metrics are written to `results/realworld_eval.json` and must not be mixed with the synthetic benchmark. The scored real-world corpus is still empty. Sixteen collected cases are a starting sample only. Report sample size and uncertainty with any later metric. A `SUSPICIOUS` signal is not a confirmed scam finding.

## Separate India evaluation (not collected)

Before deployment, obtain consent for de-identified, recent examples across
regions, languages (including Hindi and code switching), channels and roles.
Include legitimate ads, independently documented scams, fee-free disclaimers
and unresolved cases. Record collection period, sampling frame and channel;
do not solicit secrets or retain contact details. Two independent reviewers
blinded to model output record evidence, source date and label. Adjudicate
disagreements, measure agreement and retain unresolved as a separate class.
Hold out newer campaigns and employers as groups, exclude overlaps with
development material, and lock thresholds before opening this set.

Report the same binary metrics on resolved cases, by language/channel with
support and campaign-bootstrap intervals. Separately measure abstention,
false reassurance on unresolved cases and harmful missed demands. For later
milestones, annotate gold primary sources and relationships; measure Recall@K,
MRR, citation support, graph edge precision/recall, evidence coverage, task
completion and end-to-end p50/p95 latency. Compare with retrieval and graph
disabled independently. A consented usability pilot is separate from model
evaluation. No pilot, verification or reporting success is claimed here.
