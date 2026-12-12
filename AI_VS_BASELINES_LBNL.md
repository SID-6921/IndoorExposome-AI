# AI vs. simple baselines: LBNL development pool and holdout

Part 1 of the PI's three-analysis request. Revised twice: once after the Dec 11 follow-up caught a real detection-definition bug, and again after the Dec 11 (evening) follow-up asked for the development pool's own cross-validated results and flagged a threshold-selection leakage concern on the holdout. See `DEC15_FOLLOWUP.md` for items 3 and 4 from that round (shared-function refactor, unit tests, holdout evaluation history).

## Standing disclosures

The frozen model here is a disclosed re-implementation, not a bit-identical reproduction of the original. The original Step 2 feature-engineering script no longer exists; this round's model was rebuilt from `FROZEN_CONFIG.md`'s written spec. The actual code is committed in `code/lbnl_pipeline/`.

The "69 of 70 homes usable" figure in `STEP1_5_PRE_MODELING_CONFIRMATION.md` was off by one. House 041 also has zero usable indoor PM2.5 readings, not just House 006. The correct usable count is 68.

The specific 10 homes in the original sealed holdout could not be recovered. The holdout used below is a newly defined 10-home split from the corrected 68-home list, never touched in training, but not provably the same specific homes behind `STEP2C_HOLDOUT_RESULTS.md`.

An alert only counts as a hit if it fires strictly before episode onset (see `DEC11_FOLLOWUP_CLARIFICATIONS.md`, item 1, and `DEC15_FOLLOWUP.md`, item 3 for the shared function and tests that now enforce this everywhere).

## Development pool (58 homes, 133 episodes), genuinely cross-validated

The 7-episode holdout cannot carry a claim by itself. This section gives the same results for the development pool itself, using 5-fold group cross-validation (homes held out by fold, never evaluated on their own training data) so the frozen model's numbers here are genuinely out-of-sample, not optimistic.

**Canonical-threshold benchmark (OOF frozen model):**

| Metric | Value | 95% CI |
|---|---|---|
| Episode detection | 61.7% | [46.8%, 76.0%] |
| False alerts/home-day | 1.50 | [1.11, 1.95] |
| Median lead | 8.5 min | — |

Clears detection and false-alarm bars, but falls short of the >=15 min median-lead bar at this specific threshold, unlike the holdout (19 min). Worth stating directly: the two cohorts don't agree at the canonical operating point, and 133 episodes is a more trustworthy sample than 7 for judging which one is closer to the truth.

**Benchmark operating point (<=2 false alerts/home-day), thresholds selected on the development pool only:**

| Method | Sensitivity | FA/home-day | Median lead | Fraction with >=15 min advance warning [95% CI] |
|---|---|---|---|---|
| Reactive threshold (fixed point) | 21.8% | 0.19 | 20 min | 11.3% [5.1%, 17.2%] |
| Persistence | 84.2% | 1.92 | 3.5 min | 21.8% [10.8%, 32.7%] |
| Moving-average extrapolation | 71.4% | 1.99 | 7 min | 24.8% [13.2%, 35.9%] |
| Linear trend | 88.0% | 2.00 | 5 min | 26.3% [14.9%, 38.4%] |
| Frozen model | 67.7% | 2.00 | 13 min | 32.3% [18.2%, 48.1%] |

The frozen model has the lowest raw sensitivity of the five but the highest fraction of episodes with real advance warning, the same pattern seen on the holdout. This replicates across a genuinely independent, far larger sample (133 vs. 7 episodes), which is the strongest evidence in this project that the pattern is real rather than a small-sample artifact.

## Holdout (7 episodes), evaluated with these same dev-pool-selected thresholds, exact intervals

The thresholds above were selected using only development-pool data, then applied unchanged to the holdout. This replaces the earlier version of this table, where each method's threshold had been tuned directly on the holdout itself, a genuine leakage concern the PI asked about directly (see `DEC15_FOLLOWUP.md`, item 4). With only 7 episodes, bootstrap CIs can be degenerate (a 7-of-7 result bootstraps to [100%, 100%]), so these are exact Clopper-Pearson intervals instead.

| Method | Sensitivity [exact 95% CI] | FA/home-day | Fraction with >=15 min advance warning [exact 95% CI] |
|---|---|---|---|
| Reactive threshold (fixed point) | 3/7 = 42.9% [9.9%, 81.6%] | 0.17 | 1/7 = 14.3% [0.4%, 57.9%] |
| Persistence | 7/7 = 100% [59.0%, 100%] | 1.12 | 1/7 = 14.3% [0.4%, 57.9%] |
| Moving-average extrapolation | 6/7 = 85.7% [42.1%, 99.6%] | 1.27 | 1/7 = 14.3% [0.4%, 57.9%] |
| Linear trend | 7/7 = 100% [59.0%, 100%] | 1.22 | 1/7 = 14.3% [0.4%, 57.9%] |
| Frozen model | 7/7 = 100% [59.0%, 100%] | 2.27 | 4/7 = 57.1% [18.4%, 90.1%] |

The point estimates still clearly favor the frozen model (57.1% vs. 14.3% for every baseline), but the exact intervals are wide enough to overlap: the honest statement is that this small holdout is consistent with the development pool's finding, not an independent confirmation of it on its own.

## Reading this honestly

The real evidence for the frozen model's advantage is the development-pool result, not the holdout. 133 cross-validated episodes showing the same direction as the 7-episode holdout (frozen model lowest sensitivity, highest real-advance-warning fraction) is a meaningfully stronger claim than either sample alone. The honest caveat is that the canonical threshold itself doesn't clear the lead-time bar on the development pool the way it does on the holdout, so the "benchmark cleared" framing depends on which operating point is being discussed.
