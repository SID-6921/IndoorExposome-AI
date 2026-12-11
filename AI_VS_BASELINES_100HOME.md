# AI vs. simple baselines: 100-home external cohort

Part 2 of the PI's three-analysis request. Same disclosure as the LBNL doc applies: this uses the portable frozen model rebuilt from `FROZEN_CONFIG_PORTABLE.md`'s written spec (the original training script no longer exists), trained on the corrected 58-home LBNL CV pool aggregated to hourly, with the operating threshold re-selected via 5-fold group-CV to hit ≤2 false alerts/home-day (landed at 0.478, close to the originally published 0.412 — this model's rebuild tracks the original more closely than the primary LBNL model did).

All 100 external homes, 10,712 qualifying episodes (matches the figure already reported in `ROUND2_EXTERNAL_VALIDATION_AND_SENSITIVITY.md`, independently recomputed here as a cross-check). Episode definition unchanged: PM2.5 ≥ 35 µg/m³ sustained ≥1 hour (the finest resolvable duration at hourly resolution), 3-hour horizon, 3-hour alert cooldown.

## A structural wrinkle worth flagging up front

At hourly resolution, "sustained ≥1 hour" is the minimum possible duration, so every single hour at or above 35 µg/m³ automatically counts as a qualifying episode. That means a purely reactive rule (alert the instant PM2.5 ≥ 35) can structurally never produce a false alarm under this definition: every alert it fires is, by construction, inside a qualifying episode. Its false-alert rate here is exactly 0.0, not approximately zero. That makes "match everyone else to reactive threshold's false-alert rate" a degenerate target at this resolution: every method has to be pushed toward an almost-never-fires threshold to hit it, which produces near-meaningless sensitivity numbers across the board. The table is included for completeness but shouldn't be read as informative. The matched-sensitivity table is the real comparison here.

| Method | Matched to reactive threshold's FA rate (0.0/day, degenerate) |
|---|---|
| Persistence | 1.5% sensitivity [0.7%, 2.5%] |
| Moving-average extrapolation | 0.1% sensitivity [0.0%, 0.3%] |
| Linear trend | 13.6% sensitivity [9.8%, 17.2%] |
| Frozen model | 0.02% sensitivity [0.0%, 0.05%] |

## Matched to reactive threshold's sensitivity (94.7% [93.7%, 95.8%]) — the real comparison

| Method | FA/home-day [95% CI] | Median lead |
|---|---|---|
| Reactive threshold (reference) | 0.0 | 0 hr |
| Persistence | 0.00011/day [0.00003, 0.00022] | 0 hr |
| Moving-average extrapolation | 0.82/day [0.70, 0.94] | 1 hr |
| Linear trend | 0.39/day [0.34, 0.45] | 0 hr |
| Frozen model | 1.49/day [1.28, 1.73] | 1 hr |

## Reading this honestly

To catch essentially the same fraction of episodes as a purely reactive rule, every forward-looking method pays a false-alarm cost, and the frozen model pays the most (1.49/day) for only 1 hour of the nominal 3-hour horizon in real median lead time. Persistence's near-zero false-alert cost at the same sensitivity looks like a strong result at first glance, but that is itself close to the reactive-threshold degenerate case: persistence is essentially testing the same "is the current value already at or past 35" condition the reactive rule tests, just with a slightly lower threshold (34.96 vs 35.0), so it inherits almost the same near-zero-false-alarm structural property, not a real forecasting advantage. The frozen model and linear trend are the only two methods producing a positive, non-degenerate median lead at this resolution, and both do it by accepting materially more false alarms than a naive reactive rule. This is consistent with the LBNL finding: the headline value of the more sophisticated methods here is trading false-alarm budget for actual advance warning, not a clean superiority on detection rate alone.
