# Minimal-data adaptation curve (100-home external cohort, fixed evaluation window)

Part 3 of the PI's three-analysis request. Revised after the Dec 11 follow-up for the detection-definition fix (see `DEC11_FOLLOWUP_CLARIFICATIONS.md`, item 1) and extended with the per-home threshold-reset variant the PI asked for, since the Platt-recalibration result alone was a negative finding that needed a fix attempt alongside it.

## Method

Per home, chronologically: the first N days are the adaptation window (N = 7, 14, 30, 60, 90), and the 30 days immediately following, never overlapping, are the fixed evaluation window. All 100 homes qualify at every budget (checked directly in `EXTERNAL_100HOME_REGIME_AND_ELIGIBILITY.md`).

Two variants, both using the corrected strict-advance detection definition:

- **Platt variant**: a per-home Platt scaler, fit on that home's own adaptation-window data, recalibrates the raw model probability. The same global decision threshold (0.491) is applied throughout, so only the calibration transform changes between rows.
- **Threshold-reset variant** (new, requested this round): no recalibration of the probabilities themselves. Instead, each home's own alert threshold is reset by sweeping that home's adaptation-window data to find the threshold hitting 2 false alerts/home-day, then blended with the global threshold using a shrinkage weight that grows with adaptation data (so a 7-day estimate leans heavily on the global threshold, and a 90-day estimate leans more on the home's own).

## Platt-recalibration variant

| Adaptation budget | Homes with valid Platt fit | Calibration slope | Calibration intercept | Brier score | Detection sensitivity | FA/home-day |
|---|---|---|---|---|---|---|
| None (raw model) | 0/100 | 0.870 | -2.873 | 0.111 | 59.2% | 0.86 |
| 7 days | 48/100 | 0.032 | -3.341 | 0.064 | 11.3% | 0.21 |
| 14 days | 60/100 | 0.143 | -3.096 | 0.049 | 4.8% | 0.07 |
| 30 days | 71/100 | 0.319 | -2.610 | 0.041 | 1.7% | 0.03 |
| 60 days | 79/100 | 0.395 | -2.371 | 0.036 | 2.4% | 0.02 |
| 90 days | 82/100 | 0.355 | -2.227 | 0.044 | 0.9% | 0.03 |

Still a collapse, and still worse than doing nothing at all. The corrected detection numbers are lower across the board than the first version of this doc (59.2% baseline instead of 84.8%, since the earlier version counted same-hour alerts as hits), but the shape of the finding is unchanged: per-home Platt recalibration makes detection worse at every budget tested, not better.

## Threshold-reset variant (no probability recalibration, just a per-home alert threshold)

| Adaptation budget | Detection sensitivity | FA/home-day |
|---|---|---|
| 7 days | 60.7% | 0.95 |
| 14 days | 62.1% | 0.98 |
| 30 days | 60.5% | 1.07 |
| 60 days | 57.4% | 1.08 |
| 90 days | 71.9% | 1.84 |

This is a real fix. Detection stays close to or above the no-recalibration baseline (59.2%) at every budget, instead of collapsing. It even improves at 90 days (71.9%), at the cost of a false-alert rate that climbs toward the 2/day ceiling as the threshold leans more on the home's own (still fairly sparse) data. None of the 100 homes fell back to the global threshold by default at any budget, meaning every home's adaptation window had enough variation to attempt its own threshold search.

## Reading this honestly

The two variants tell a clear, coherent story. Recalibrating the probability values themselves, per home, from a handful of positive examples, is unstable and actively harmful, confirmed again under the corrected definition. Resetting just the alert threshold, without touching the probabilities, is far more robust and roughly preserves or improves detection as adaptation data accumulates. The practical implication for Aim 2: a new deployment's break-in protocol should adjust where it draws the alert line, not attempt to recalibrate what the model's raw scores mean, until there is enough data to do that safely. This matches and sharpens the design already written into `RESEARCH_STRATEGY_DRAFT.md`'s Aim 2, and gives it a concrete, validated alternative rather than only a caution against the naive approach.

The remaining open question is whether the rising false-alert rate in the threshold-reset variant (0.95/day at 7 days to 1.84/day at 90 days) is an acceptable cost for the detection gain, or whether a less aggressive shrinkage weight would trade some of that detection back for a flatter false-alarm curve. That tradeoff wasn't tuned this round and would be a reasonable next step if this direction gets picked up for Aim 2.
