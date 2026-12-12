# AI vs. simple baselines: 100-home external cohort

Part 2 of the PI's three-analysis request. Revised after the Dec 11 follow-up (see `DEC11_FOLLOWUP_CLARIFICATIONS.md`, item 1 for the detection-definition fix) and replaced the matched-to-reactive-threshold comparison with a benchmark-operating-point comparison.

Same disclosure as the LBNL doc applies: this uses the portable frozen model rebuilt from `FROZEN_CONFIG_PORTABLE.md`'s written spec, trained on the corrected 58-home LBNL CV pool aggregated to hourly. The operating threshold was re-selected after the definition fix and now lands at 0.491 (previously 0.478 under the buggy definition; originally published value was 0.412).

All 100 external homes, 10,712 qualifying episodes (matches the figure already reported in `ROUND2_EXTERNAL_VALIDATION_AND_SENSITIVITY.md`, independently recomputed here as a cross-check). Episode definition unchanged: PM2.5 >= 35 ug/m3 sustained >=1 hour, 3-hour horizon, 3-hour alert cooldown.

## The detection-definition fix

An alert only counts as a hit now if it fires strictly before episode onset, matching the definition the PI's earlier reports used. The first version of this doc let an alert fired in the exact same hour as onset count as a hit, which inflated detection. At the canonical threshold, this drops sensitivity from 91.8% to 67.3% for the same cohort and same threshold, which is exactly the gap the PI flagged.

## Canonical-threshold benchmark (portable model, corrected definition)

| Metric | Value | 95% CI |
|---|---|---|
| Episode detection | 67.3% | [59.4%, 73.5%] |
| False alerts/home-day | 1.20 | [1.01, 1.41] |
| Median lead | 2 hr | — |

Clears the published benchmark (>=50% detection, <=2 FA/day) with a median lead of 2 of the 3 nominal horizon hours.

## Benchmark operating point: all five methods at <=2 false alerts/home-day

| Method | Sensitivity | FA/home-day | Median lead | Fraction with >=1 hr advance warning [95% CI] |
|---|---|---|---|---|
| Reactive threshold (fixed point) | 16.0% | 0.0 | 3 hr | 16.0% [12.8%, 18.8%] |
| Persistence | 81.9% | 2.00 | 2 hr | 81.9% [78.1%, 85.4%] |
| Moving-average extrapolation | 76.6% | 2.00 | 2 hr | 76.6% [73.0%, 80.2%] |
| Linear trend | 76.7% | 2.00 | 2 hr | 76.7% [73.1%, 80.6%] |
| Frozen model | 76.9% | 2.00 | 2 hr | 76.9% [70.5%, 81.2%] |

Note on the reactive-threshold row: its median lead of 3 hr looks high, but this reflects the small number of episodes it manages to catch (16%) rather than genuine advance warning; at hourly resolution an episode lasting several hours gets flagged on a later qualifying hour sometimes before an even-later onset-defining hour in a multi-peak run, which is a labeling edge case, not a real forecast.

## AUROC and calibration at the canonical setting

Requested directly since earlier project text cites AUROC 0.786. Computed fresh on this round's rebuilt model, pooled across all 100 homes and 2000 home-cluster bootstrap iterations:

| Metric | Value | 95% CI |
|---|---|---|
| AUROC | 0.772 | [0.736, 0.800] |
| Calibration slope | 0.837 | — |
| Calibration intercept | -3.148 | — |

Close to the earlier published 0.786 [0.752, 0.810], the closest match between this round's rebuild and the original published numbers anywhere in this project. A calibration slope of 0.837 (versus the ideal 1.0) means the raw model is mildly overconfident at the high end, consistent with the adaptation-curve finding that this model's probabilities are not safe to read as literal percentages without further work.

## Reading this honestly

Unlike the LBNL holdout, there is no clear separation between methods here. All four non-reactive methods land within a few points of each other (76.6% to 81.9%), with overlapping confidence intervals. Persistence is nominally highest, not the frozen model. This should be reported plainly: on this larger, more statistically solid cohort, a sophisticated model does not demonstrate a clear advantage over simple forecasting baselines once compared at a shared, non-degenerate false-alarm budget. The earlier framing (matched to reactive threshold's near-zero false-alarm rate) made every method look weak in a way that obscured this; the corrected framing shows the methods are each catching a solid majority of episodes with real advance warning, they just aren't meaningfully different from each other in how they do it.
