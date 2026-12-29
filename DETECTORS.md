# Hirjo detector versions

Hirjo now keeps two detector versions.

## Detector V1

Historical baseline. Classification rules, thresholds and the preserved synthetic results live with this version.

- Source snapshot: `recruitshield/detector_v1.py`
- Live checker default: V1
- Synthetic corpus: 1,000 cases (800 development + 200 holdout)
- Reported synthetic precision/recall: 1.00, synthetic-only
- Preserved results: `results/detector_v1/`

## Detector V2

Separate development path. V2 currently preserves V1 classification decisions and adds an explicit three-question investigation record. It is not the live checker default.

V2 must not be promoted until it passes regression and independent evaluation gates. The 200-case holdout must not become a tuning dataset. V1/V2 agreement is synthetic compatibility, not real-world performance.

## Reproduction

```powershell
python -m recruitshield.detector_compare
python -m unittest tests.test_detector_versions -v
```
