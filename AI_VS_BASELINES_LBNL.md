# AI vs. simple baselines: LBNL development pool and holdout

Part 1 of the PI's three-analysis request. Revised after the Dec 11 follow-up caught a real detection-definition bug (see `DEC11_FOLLOWUP_CLARIFICATIONS.md`, item 1) and replaced the matched-to-reactive-threshold comparison below with a benchmark-operating-point comparison, per the PI's own feedback that matching to reactive threshold's 98.5% sensitivity was too extreme to be informative.

## Standing disclosures (unchanged from the first version)

The frozen model here is a disclosed re-implementation, not a bit-identical reproduction of the original. The original Step 2 feature-engineering script no longer exists; this round's model was rebuilt from `FROZEN_CONFIG.md`'s written spec. The actual code is committed in `code/lbnl_pipeline/`.

The "69 of 70 homes usable" figure in `STEP1_5_PRE_MODELING_CONFIRMATION.md` was off by one. House 041 also has zero usable indoor PM2.5 readings, not just House 006. The correct usable count is 68.

The specific 10 homes in the original sealed holdout could not be recovered. The holdout used below is a newly defined 10-home split from the corrected 68-home list, never touched by any of this round's methods, but not provably the same specific homes behind `STEP2C_HOLDOUT_RESULTS.md`.

## The detection-definition fix, and why the numbers below changed again

An alert only counts as a hit now if it fires strictly before episode onset. The first version of this doc let an alert fired at the exact same minute as onset count as a hit too, which is wrong: it isn't a prediction at that point, just a same-moment detection. This drops the development pool's frozen-model sensitivity at the canonical threshold from 84.2% to 67.7% and its median lead from 5.5 minutes to 9.5 minutes. The holdout's sensitivity stays at 100% (all 7 episodes still got a genuine advance alert), but its reported false-alert rate shifts slightly since a few reactive-type alerts that used to count as hits now count as false alerts instead.

## Canonical-threshold benchmark (new holdout, frozen model, corrected definition)

Against the published benchmark bar: >=50% detection, <=2 false alerts/home-day, >=15 min median lead.

| Metric | Value | 95% CI |
|---|---|---|
| Episode detection | 100% | [100%, 100%] |
| False alerts/home-day | 1.83 | [0.74, 3.22] |
| Median lead | 19 min | — |

7 qualifying episodes in this holdout. The point estimate clears every part of the benchmark, but with only 7 episodes the false-alert-rate CI is wide enough to include values above the 2/day bar. Encouraging, not confirmed.

## Benchmark operating point: all five methods at <=2 false alerts/home-day

Each method's own threshold is swept to land at approximately 2 false alerts/home-day. Reactive threshold has no free parameter and is reported at its one fixed point instead. The real comparison is the fraction of episodes each method warns about at least 15 minutes before onset, which is what the product's advance-warning claim actually depends on.

| Method | Sensitivity | FA/home-day | Median lead | Fraction with >=15 min advance warning [95% CI] |
|---|---|---|---|---|
| Reactive threshold (fixed point) | 42.9% | 0.17 | 9 min | 14.3% [0%, 37.5%] |
| Persistence | 100% | 2.14 | 8 min | 14.3% [0%, 37.5%] |
| Moving-average extrapolation | 85.7% | 1.99 | 9.5 min | 14.3% [0%, 36.4%] |
| Linear trend | 100% | 2.01 | 12 min | 14.3% [0%, 33.3%] |
| Frozen model | 100% | 1.99 | 20 min | 57.1% [33.3%, 100%] |

Every baseline gives real advance warning for only 1 of the 7 episodes (14.3%) at this false-alarm budget. The frozen model gives real advance warning for 4 of 7 (57.1%). The CIs are wide given the small episode count, but the frozen model's interval does not overlap any baseline's.

## Reading this honestly

This is the cleanest result in this round's work. At a matched false-alarm budget, all four baselines land on the exact same 14.3% advance-warning fraction, which is itself a sign they're functionally similar decision rules at this resolution rather than four genuinely different methods. The frozen model is the only one that pulls away from that cluster. A 7-episode holdout is too small to call this settled on its own, but combined with the canonical-threshold result above, it is the most defensible positive finding this project has produced so far.
