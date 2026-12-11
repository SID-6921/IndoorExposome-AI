# AI vs. simple baselines: LBNL development pool and holdout

Part 1 of the PI's three-analysis request (2026-12-11 email). This covers the LBNL cohort; the 100-home external cohort is a separate, forthcoming doc.

## Two things to read before the numbers

**The frozen model here is a disclosed re-implementation, not a bit-identical reproduction of the original.** The original Step 2 feature-engineering script no longer exists on disk; this round's model was rebuilt faithfully from `FROZEN_CONFIG.md`'s written spec (same feature groups, same model class, same threshold value, same cooldown rule). Rebuilding it this way does not reproduce the already-published numbers closely: this round's CV-pool run gets 84.2% sensitivity and a 5.5-minute median lead at the original operating threshold, versus the published 59.2% and 16.0 minutes. That gap is large enough that these should be read as a new, related model built to the same specification, not the same model. The actual code is committed to this repo now (`code/lbnl_pipeline/`), so this can't happen again.

**The "69 of 70 homes usable" figure in `STEP1_5_PRE_MODELING_CONFIRMATION.md` is off by one.** House 006 has no indoor PM2.5 column (already known). House 041 also has zero usable indoor PM2.5 readings — the column exists but is entirely blank — which was not previously caught. The correct usable count is 68, not 69.

**The specific 10 homes in the sealed holdout could not be recovered either.** The original train/holdout split depends on the exact home list it was run on, and reconstructing it from a 69-home list versus the corrected 68-home list produces almost entirely different holdouts (only 2 of 10 homes in common). So the "holdout" below is a newly defined 10-home split from the corrected 68-home list, never touched by any of this round's methods — a genuine held-out set, but not provably the same specific homes behind `STEP2C_HOLDOUT_RESULTS.md`.

Given both of these, the numbers below should be read as this round's own internally consistent comparison, not as directly commensurable with the already-published Step 2B/2C figures.

## Method

Same frozen episode definition (35 µg/m³, sustained ≥15 min, 1-min grid), same 45-min primary horizon, same 30-min alert cooldown. Five methods compared:

- **Reactive threshold**: alerts the instant current PM2.5 ≥ 35 µg/m³. No free parameter — this fixes one specific operating point (detection rate and false-alert rate), which the other four methods are then matched against.
- **Persistence**: alerts when current PM2.5 crosses a swept threshold (the "assume no change" forecast).
- **Moving-average extrapolation**: 15-minute trailing average, linearly extrapolated by its own recent slope to the 45-minute horizon, alert when the extrapolated value crosses a swept threshold.
- **Linear trend**: ordinary least-squares slope over the trailing 30 minutes, extrapolated to the 45-minute horizon, same swept-threshold alerting.
- **Frozen model**: this round's rebuilt logistic regression, probability threshold swept.

For each non-reactive method, two operating points are reported: the threshold that matches reactive threshold's false-alert rate, and separately the threshold that matches its detection rate. This answers two different questions: "at the same false-alarm cost as the simplest possible rule, how much real lead time do you get," and "to catch the same fraction of episodes as the simplest rule, how many more false alarms does it cost."

95% CIs are a 2000-resample home-level cluster bootstrap (homes resampled with replacement, not individual readings), since homes are the independent unit here.

## Development pool (58 homes, 133 qualifying episodes)

**Reactive threshold's own operating point:** 98.5% sensitivity [96.5%, 100%], 0.19 false alerts/home-day [0.11, 0.27], 0 min median lead.

This is close to definitionally true: a rule that only fires once a home is already at or above 35 µg/m³ will catch nearly every qualifying episode (since by definition the episode reaches that level), but by construction it cannot warn in advance.

| Method | Matched to reactive threshold's FA rate (≈0.19/day) | Matched to reactive threshold's sensitivity (≈98.5%) |
|---|---|---|
| | Sensitivity [95% CI] / lead | FA/home-day [95% CI] / lead |
| Persistence | 98.5% [96.5%, 100%], 0 min | 0.85/day [0.53, 1.22], 1 min |
| Moving-average extrapolation | 24.1% [16.1%, 32.4%], 3 min | 32.5/day [29.3, 35.3], 31 min |
| Linear trend | 79.7% [70.9%, 88.0%], 0 min | 44.6/day [42.7, 46.3], 30 min |
| Frozen model | 54.1% [39.5%, 70.6%], 1 min | 14.5/day [11.7, 17.6], 27 min |

## New 10-home holdout (7 qualifying episodes)

Very small episode count; CIs are correspondingly wide and this cohort should be read as supporting, not standalone, evidence.

**Reactive threshold's own operating point:** 100% sensitivity [100%, 100%], 0.17 false alerts/home-day [0.05, 0.30], 0 min median lead.

| Method | Matched to reactive threshold's FA rate (≈0.17/day) | Matched to reactive threshold's sensitivity (100%) |
|---|---|---|
| | Sensitivity [95% CI] / lead | FA/home-day [95% CI] / lead |
| Persistence | 100% [100%, 100%], 0 min | 0.53/day [0.21, 0.91], 3 min |
| Moving-average extrapolation | 42.9% [12.5%, 66.7%], 5 min | 0.68/day [0.27, 1.19], 4 min |
| Linear trend | 85.7% [50.0%, 100%], 1 min | 45.5/day [41.3, 47.8], 29 min |
| Frozen model | 57.1% [22.2%, 100%], 1.5 min | 9.8/day [5.1, 16.1], 21 min |

## Reading this honestly

The real story here is a genuine trade-off, not a clean win for the frozen model. Reactive threshold's near-100% sensitivity is not a meaningful achievement (it only "detects" an episode once already inside it, with zero lead time by construction), but it does set a very low false-alarm bar that is hard for any forward-looking method to match without giving up a lot of detections. The frozen model and linear trend both buy real lead time (21-30 minutes, actually inside the useful 15-20 min operational range this project has targeted throughout) only by accepting a much higher false-alarm rate than the naive rule. Moving-average extrapolation is the weakest performer at matched FA rate on the development pool (24.1% sensitivity, barely above a quarter of episodes caught) despite nominally being a more sophisticated method than plain persistence. Persistence itself tracks reactive threshold closely everywhere, which makes sense since both reduce to roughly the same decision rule, at this resolution.
