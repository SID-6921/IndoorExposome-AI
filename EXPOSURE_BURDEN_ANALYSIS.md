# Exposure burden: cumulative excess vs. detection

Part 4 (the PI's third requested analysis). For each qualifying episode, cumulative excess E = sum over the episode's duration of max(PM2.5 - 35, 0) x interval, using each cohort's own native sampling interval (1 minute for LBNL, 1 hour for the 100-home cohort — units differ between the two tables below for that reason, not converted to a common unit to avoid introducing a new assumption). "Detected" uses each cohort's own frozen model at its own canonical operating threshold (LBNL: 0.871; 100-home portable model: 0.478), not the baseline methods from the other two analyses.

## LBNL cohort (CV pool + new holdout combined, 140 episodes, 85.0% overall detection)

| | n | Median E | IQR |
|---|---|---|---|
| Detected | 119 | 1,654 | [489, 6,841] µg/m³·min |
| Missed | 21 | 643 | [327, 3,973] µg/m³·min |

| E tertile | n | Detection rate | E range (µg/m³·min) |
|---|---|---|---|
| Low | 47 | 76.6% | 5-730 |
| Mid | 46 | 89.1% | 737-3,987 |
| High | 47 | 89.4% | 4,103-116,940 |

## 100-home external cohort (10,712 episodes, 91.8% overall detection)

| | n | Median E | IQR |
|---|---|---|---|
| Detected | 9,829 | 22.4 | [6.5, 81.4] µg/m³·hr |
| Missed | 883 | 19.2 | [4.9, 61.9] µg/m³·hr |

| E tertile | n | Detection rate | E range (µg/m³·hr) |
|---|---|---|---|
| Low | 3,570 | 91.2% | 0-10.2 |
| Mid | 3,572 | 91.3% | 10.2-48.8 |
| High | 3,570 | 92.7% | 48.8-11,635 |

## Reading this

Both cohorts show the same direction, which is reassuring given how different their scale and resolution are: more severe episodes (higher cumulative excess) are somewhat more likely to be caught, and detected episodes skew toward higher exposure burden than missed ones. The effect is clearer in the LBNL cohort (76.6% to 89.4% across tertiles, a real gap) than in the 100-home cohort (91.2% to 92.7%, a much narrower spread). That difference in effect size is plausible rather than contradictory: the 100-home model is already operating at a high overall detection rate (91.8%, versus LBNL's 85.0%), so there is less room for severity to separate detected from missed cases.

The missed episodes are not concentrated among the mildest, lowest-burden cases in either cohort — the lowest tertile still gets detected at a meaningfully high rate in both. That means the model's misses are not simply "the borderline cases nobody would worry about anyway"; some real exposure burden is going undetected even among the episodes that look severe by this measure, which is worth stating plainly rather than implying the model's failures are all low-stakes.
