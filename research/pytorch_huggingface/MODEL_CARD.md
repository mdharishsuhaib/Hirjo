# Model card: Hirjo BERT ranker

## Model details

- Name: `bert_tuned`
- Architecture: `BertForSequenceClassification`
- Base checkpoint: `google/bert_uncased_L-2_H-128_A-2`
- Hidden size / layers / heads: 128 / 2 / 2
- Training code: `recruitshield/bert.py`, `recruitshield/train.py`
- Inference code: `recruitshield/inference.py`

## Intended use

Research ranking of historical English job descriptions for recruitment-fraud warning patterns. The score can prompt a closer look. It must not be used to declare an offer safe, confirm fraud, or verify an employer.

## Training data

EMSCAD / Kaggle mirror of Vidros et al., 2017. 17,880 ads from 2012–14, 866 labelled fraudulent. Hirjo uses description text only and a template-grouped split with seed 42.

## Evaluation

See `results/bert_tuned.json` and `TRANSFORMER_GUIDE.md`. Test macro-F1 is 0.765 and test average precision is 0.589. The TF-IDF bigram baseline has higher validation average precision and remains the live ranker.

## Limitations

- Historical dataset, class imbalance, noisy platform labels
- Not evaluated as independent real-world Hirjo performance
- Uncalibrated scores
- CPU-sized model, not a production DistilBERT or larger transformer
- English descriptions only

## How to load

```powershell
python -m recruitshield.inference --arm bert_tuned --text "Job description here"
```
