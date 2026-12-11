# Minimal-data adaptation curve (100-home external cohort, fixed evaluation window)

Part 3 of the PI's three-analysis request. This redoes `RECALIBRATION_DATA_REQUIREMENT.md`'s first-pass simulation with the exact methodological fix that doc itself flagged as missing: a fixed-size, non-overlapping evaluation window at every adaptation budget, instead of "all remaining data" (which confounded budget with test-window size and composition).

## Method

Per home, chronologically: the first N days are the adaptation window (N = 0, 7, 14, 30, 60, 90), and the 30 days immediately following — never overlapping the adaptation window, same fixed size at every budget — are the evaluation window. Home eligibility for this design (enough data for every budget plus a disjoint 30-day evaluation window after it) was already checked directly in `EXTERNAL_100HOME_REGIME_AND_ELIGIBILITY.md`: all 100 homes qualify at every checkpoint tested there, and the same holds at the fixed 30-day window used here.

At N=0, no recalibration is attempted; the shared, globally-trained portable model's raw probability is evaluated as-is. At N>0, a per-home Platt scaler (one-feature logistic regression of the true label on the raw model's logit, fit only on that home's own adaptation-window data) is applied to that home's evaluation-window probabilities. The same global decision threshold (0.478, the one already locked for the frozen portable model) is applied throughout, so the only thing changing between rows is the calibration transform, not the alerting threshold.

| Adaptation budget | Homes with valid Platt fit | Calibration slope | Calibration intercept | Brier score | Detection sensitivity | FA/home-day |
|---|---|---|---|---|---|---|
| None (raw model) | 0/100 | 0.870 | -2.873 | 0.111 | 84.8% | 0.91 |
| 7 days | 48/100 | 0.032 | -3.341 | 0.064 | 19.2% | 0.22 |
| 14 days | 60/100 | 0.143 | -3.096 | 0.049 | 8.4% | 0.08 |
| 30 days | 71/100 | 0.319 | -2.610 | 0.041 | 2.8% | 0.03 |
| 60 days | 79/100 | 0.395 | -2.371 | 0.036 | 3.4% | 0.02 |
| 90 days | 82/100 | 0.355 | -2.227 | 0.044 | 1.5% | 0.03 |

## This is not what per-home recalibration is supposed to do, and that itself is the finding

Brier score does improve monotonically with more adaptation data (0.111 down to 0.036 at 60 days), which looks like a calibration win at first glance. But the calibration slope tells a different story: it should approach 1.0 as recalibration gets better, and instead it collapses to near 0 at 7 days (0.032) and only partially recovers by 90 days (0.355, still far from ideal). Detection sensitivity collapses in step, from 84.8% with no recalibration at all down to 1.5-3.4% once any per-home Platt scaler is applied, regardless of how much adaptation data that scaler had.

The honest read: a per-home Platt scaler fit on so few positive examples (most homes see only a handful of qualifying episodes even across 90 days) is itself unstable, and that instability systematically compresses the calibrated probabilities downward relative to the scale the global decision threshold was tuned for. The Brier-score improvement is partly a real effect (the compressed, lower probabilities simply match the low 1% base rate better in squared-error terms) and partly an artifact of comparing against a threshold that no longer means what it meant before recalibration. Both the compression and the threshold mismatch are real, interacting problems a deployed system would face together, not two separate issues one could cleanly isolate.

This result does not contradict the first-pass simulation in `RECALIBRATION_DATA_REQUIREMENT.md`; it sharpens the same concern that first pass already flagged as a likely methodological artifact, now under the fixed-window design that first pass called for. It is also direct empirical support for the design already written into `RESEARCH_STRATEGY_DRAFT.md`'s Aim 2: new deployments should start on the shared model's raw discriminative ranking, not a literal per-home calibrated probability, until there is a validated, data-sufficient gate for switching over. This adaptation curve is evidence that naive per-home Platt recalibration, on its own, is not that gate — not even at 90 days.

Also worth noting plainly: even at 90 days, only 82 of 100 homes had enough class variation (at least one positive and one negative example) in their adaptation window to attempt a per-home fit at all. The other 18 fell back to the raw, uncalibrated model for their evaluation window, which means the pooled numbers above mix homes that got a (poor) recalibration with homes that got none.
