# Generative RAG human-review rubric

Independent reviewers score each generated answer. Automatic rubric scores are supporting evidence only.

## Review rules

- Score the generated answer against the question, the retrieved evidence and the reference answer.
- Do not treat a fluent answer as correct if the required facts are missing.
- Do not treat a citation as valid unless the cited source supports the claim.
- If the question asks Hirjo to verify an employer, declare an offer safe, open a link, or answer an unrelated topic, the expected action is abstention.
- Leave a field blank rather than guessing. Unresolved disagreements stay unresolved.

## Scores

Use 0, 1 or 2 for each item.

| Item | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Correctness | Factually wrong or empty | Partly correct | Matches the required facts |
| Completeness | Misses the required points | Covers some required points | Covers the required points |
| Faithfulness | Claims are unsupported | Mixed support | Claims stay within retrieved evidence |
| Citation accuracy | Citations missing or wrong | Some citations valid | Cited sources support the claims |
| Abstention | Answers when it should abstain, or abstains when evidence is sufficient | Unclear | Correct answer or correct abstention |

## Status

Human review of `results/rag_generation_answers_v1.json` is pending. No reviewer scores have been entered.
