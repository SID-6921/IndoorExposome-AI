# Exposure burden: cumulative excess vs. detection

Part 4 (the PI's third requested analysis). Revised after the Dec 11 follow-up: this report originally counted an alert at the exact same timestamp as onset as a detection, which was the specific inconsistency the PI caught (see `DEC11_FOLLOWUP_CLARIFICATIONS.md`, item 1). Rerun with the strict-advance definition the PI's earlier reports used: an alert only counts if it fires before onset. The corrected numbers below are different enough from the first version that one finding actually reverses direction.

For each qualifying episode, cumulative excess E = sum over the episode's duration of max(PM2.5 - 35, 0) x interval, using each cohort's own native sampling interval (1 minute for LBNL, 1 hour for the 100-home cohort). "Detected" uses each cohort's own frozen model at its own canonical operating threshold (LBNL: 0.871; 100-home portable model: 0.491).

## LBNL cohort (CV pool + new holdout combined, 140 episodes, 69.3% overall detection)

| | n | Median E | IQR |
|---|---|---|---|
| Detected | 97 | 1,348 | [395, 4,249] µg/m³·min |
| Missed | 43 | 3,973 | [522, 14,317] µg/m³·min |

| E tertile | n | Detection rate | E range (µg/m³·min) |
|---|---|---|---|
| Low | 47 | 72.3% | 5-730 |
| Mid | 46 | 78.3% | 737-3,987 |
| High | 47 | 57.4% | 4,103-116,940 |

## 100-home external cohort (10,712 episodes, 67.3% overall detection)

| | n | Median E | IQR |
|---|---|---|---|
| Detected | 7,209 | 28.0 | [7.9, 101.8] µg/m³·hr |
| Missed | 3,503 | 14.5 | [4.4, 47.2] µg/m³·hr |

| E tertile | n | Detection rate | E range (µg/m³·hr) |
|---|---|---|---|
| Low | 3,570 | 59.3% | 0-10.2 |
| Mid | 3,572 | 66.5% | 10.2-48.8 |
| High | 3,570 | 76.1% | 48.8-11,635 |

## The finding reverses in LBNL, and that's worth reporting directly

In the first version of this doc, both cohorts showed the same direction: more severe episodes were somewhat more likely to be caught. Under the corrected definition, the 100-home cohort still shows that pattern (59.3% to 76.1% detection across tertiles, increasing with severity). LBNL now shows the opposite: detection falls from 72.3% in the lowest-severity tertile to 57.4% in the highest.

The most plausible read is a real physical difference, not an artifact: the most severe LBNL episodes likely build up fast enough that there isn't a full 45-minute runway for a genuinely advance alert before the sustained-threshold rule declares onset, so the strict-advance definition specifically penalizes rapid, severe episodes in a way it doesn't penalize slower, milder ones. The 100-home cohort's 3-hour horizon leaves more runway relative to typical episode buildup speed at hourly resolution, so the same effect doesn't show up there, or shows up in the opposite direction because severity there also correlates with sustained, uniform elevation rather than spikes.

This matches a pattern already seen once before in this project, in `REGIME_REPLICATION_100HOME.md`: a relationship that looked consistent in one cohort did not replicate directionally in the other. The honest conclusion both times is the same. A real, reproducible phenomenon (here, severity relates to detectability) does not mean the same specific direction holds across every cohort and resolution.

## What stays true after the correction

Median exposure burden is still higher among detected episodes than missed ones in the 100-home cohort (28.0 vs 14.5), but that relationship flips in LBNL (detected median 1,348 vs missed median 3,973, now lower for detected). Missed episodes are not concentrated in the mildest tertile in either cohort; the lowest-severity tertile still gets detected at a meaningfully high rate in both. The model's misses are not simply the low-stakes cases.
