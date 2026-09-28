# External 100-home regime table and Aim 2 longitudinal eligibility

Two numbers requested directly by the PI before Approach freeze: the regime-split episode table for the external 100-home cohort (matching LBNL's format), and how many of those 100 homes actually have enough clean sequential data to support each Aim 2 adaptation checkpoint plus a disjoint evaluation window after it.

The 100-home Figshare archive (10.6084/m9.figshare.24278101) was re-downloaded and re-extracted for this check rather than reused from memory, since the local working copy from earlier rounds had already been cleaned up. Both numbers below are new computations, not restatements.

## Regime table (frozen definition: own-home p90 PM2.5 vs. 35 µg/m³; episode = ≥1 consecutive hour ≥35 µg/m³, the hourly-resolution adaptation already locked in `FROZEN_CONFIG_PORTABLE.md`)

| | Low-baseline homes | Low-baseline episodes | High-baseline homes | High-baseline episodes |
|---|---|---|---|---|
| LBNL (already reported) | 52 | 191 | 6 | 59 |
| External 100-home cohort | 87 | 5,486 | 13 | 5,226 |

The 13/87 home split matches what was already reported in `REGIME_REPLICATION_100HOME.md`; the episode counts are new. The grand total (5,486 + 5,226 = 10,712) matches the total qualifying-episode count already reported in `ROUND2_EXTERNAL_VALIDATION_AND_SENSITIVITY.md`, computed independently here from the raw archive rather than carried over, so it serves as a check that this pass and the earlier one agree.

The episode counts are far larger than LBNL's for a reason that matters for how reviewers should read this table: the external cohort ran for a full year per home versus roughly a week for LBNL. Raw episode count isn't a fair comparison across cohorts for that reason; it's the same point already made in `POWER_CALCULATION_NOTE.md` about building-weeks being the real design quantity, not building count or episode count alone.

## Aim 2 longitudinal eligibility

Checked directly rather than assumed: every home's timestamps were scanned for missing hours, duplicate hours, and missing PM2.5 values, since a home advertised as having a year of data on paper doesn't automatically mean that year is clean and contiguous. Result: zero missing PM2.5 values, zero gaps in the hourly timestamp sequence for any of the 100 homes, and only 3 homes with a single duplicate timestamp each (consistent with a daylight-saving artifact, removed before computing span length). Every home's usable span runs 364 to 365 days.

Because of that near-total completeness, the eligible count equals the nominal count at every checkpoint: all 100 homes have enough sequential data to support each adaptation checkpoint (7, 14, 30, 60, 90 days) plus a subsequent, non-overlapping evaluation window, checked across three different evaluation-window lengths (14, 30, 60 days) so the answer isn't reported for one arbitrarily chosen window:

| Checkpoint | Eligible homes (14-day eval window) | Eligible homes (30-day eval window) | Eligible homes (60-day eval window) |
|---|---|---|---|
| 7 days | 100/100 | 100/100 | 100/100 |
| 14 days | 100/100 | 100/100 | 100/100 |
| 30 days | 100/100 | 100/100 | 100/100 |
| 60 days | 100/100 | 100/100 | 100/100 |
| 90 days | 100/100 | 100/100 | 100/100 |

This is a genuine, checked result, not an assumed one, but it's specific to this dataset: the 100-home cohort happens to have unusually clean, gap-free logging. It says the external cohort itself is fully eligible for the checkpoint schedule as designed; it doesn't say anything about how complete a future CleanStay AI pilot deployment's data will be, since that depends on hardware and connectivity this analysis has no visibility into.
