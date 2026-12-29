# Hirjo transformer and NLP guide

This note explains the existing Hugging Face BERT experiment. It does not replace Detector V1, and it does not claim that the transformer is the live ranker.

## What the model is

- Checkpoint: `google/bert_uncased_L-2_H-128_A-2`
- Revision: `30b0a37ccaaa32f332884b96992754e246e48c5f`
- Framework: PyTorch + Hugging Face Transformers
- Task: binary ranking of historical EMSCAD job descriptions
- Saved artifacts: `artifacts/bert/` and `artifacts/bert_tuned/`

This is a small 2-layer BERT with hidden size 128 and 2 attention heads. It is a legitimate BERT fine-tune. It is not DistilBERT, and DistilBERT is not required to demonstrate the skill.

## Pipeline

1. **Text.** Only the job `description` is used. Text is NFKC-normalized, case-folded and whitespace-collapsed.
2. **Tokenization.** `BertTokenizerFast` converts text to WordPiece token IDs, including `[CLS]` and `[SEP]`.
3. **Embeddings.** Token IDs become vectors. BERT adds absolute positional embeddings so word order is available to the encoder.
4. **Transformer encoder.** Each layer applies multi-head self-attention, a feed-forward network, residual connections and layer normalization. Self-attention lets each token use context from the rest of the truncated description.
5. **Classification head.** The pooled `[CLS]` representation is passed to a linear layer that outputs two logits: not-fraud and fraud.
6. **Loss and optimization.** Training uses class-weighted cross-entropy, AdamW, gradient clipping and a fixed seed.
7. **Inference.** Softmax converts logits to an uncalibrated fraud-class score. A validation-selected threshold decides whether the ad is flagged for review.

A score is not a fraud probability. It does not verify an employer, vacancy or sender.

## Two BERT training setups

| Arm | Sequence handling | Trainable layers | Epochs | Notes |
| --- | --- | --- | --- | --- |
| `bert` | 64 tokens | encoder + head; embeddings frozen | 2 | Compute-limited baseline |
| `bert_tuned` | 256-token head+tail | embeddings unfrozen with a lower learning rate | 5 | Validation AP checkpoint selection |

`bert_tuned` keeps both the opening context and the closing requirements of a long description.

## Measured EMSCAD results

These figures come from the frozen grouped split. They are historical 2012–14 Workable ads, not modern Indian recruitment messages.

| Model | Validation AP | Test precision | Test recall | Test macro-F1 | Test AP |
| --- | --- | --- | --- | --- | --- |
| TF-IDF unigram | 0.620 | 0.500 | 0.583 | 0.756 | 0.619 |
| TF-IDF bigram | 0.686 | 0.608 | 0.553 | 0.779 | 0.616 |
| BERT | 0.276 | 0.227 | 0.379 | 0.616 | 0.264 |
| BERT tuned | 0.539 | 0.563 | 0.545 | 0.765 | 0.589 |

The live ranker selects the model with the highest **validation** average precision. That is currently **bigram**, not BERT. Choosing the simpler model after comparison is the correct experimental outcome.

## Reproduction

```powershell
python -m recruitshield.inference --arm bert_tuned --text "Pay a refundable onboarding fee today."
python -m unittest tests.test_artifacts tests.test_research_portfolio -v
```

Retraining is optional and is not required to reproduce inference from the saved artifacts:

```powershell
python -m recruitshield.train bert_tuned
```

Do not mix these EMSCAD scores with the 1,000-case synthetic checker benchmark or with unmeasured real-world performance.
