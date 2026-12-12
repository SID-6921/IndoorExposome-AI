# Dec 11 (evening) follow-up: items 3 and 4, plus confirmations

Items 1, 2, and 5 are reflected directly in the updated `AI_VS_BASELINES_LBNL.md` and `AI_VS_BASELINES_100HOME.md`. This doc covers the two items that are about process rather than new numbers.

## 3. Tests, and a second copy of the same bug

The PI was right that the bug existed in two places. `evaluate.py`'s `event_level_eval` had it, and `exposure_burden.py` had an independent reimplementation of the same alert-to-onset matching logic, written separately, with the identical mistake. Both are now refactored to call one shared function, `match_alerts_to_onsets`, in `evaluate.py`. `exposure_burden.py` no longer has its own matching code at all.

Seven unit tests in `code/lbnl_pipeline/test_evaluate.py`, covering exactly the scenarios asked for:

- an alert fired before onset (counts as a hit, correct lead time)
- an alert fired in the same timestamp as onset (does not count, the exact original bug)
- an alert fired after onset (does not count)
- an alert fired inside the cooldown window of a prior alert (suppressed, never fires)
- an alert outside the horizon window (does not count)
- an alert cannot be credited to two different onsets
- an end-to-end check that `event_level_eval` itself produces the same result as calling the shared matcher directly

All seven pass. Committed alongside the refactor.

## 4. Holdout evaluation history, stated plainly

The new 10-home holdout has been scored four separate times since it was created:

1. A sanity-check print right after the model was first fit (original, buggy detection definition, canonical threshold only, no threshold search involved).
2. The first baseline comparison (matched-to-reactive-threshold framing), original buggy definition. Per-method thresholds for persistence, moving-average extrapolation, linear trend, and the frozen model were selected by searching directly on the holdout's own data.
3. The benchmark-operating-point comparison after the detection-definition fix. Per-method thresholds were again selected by searching directly on the holdout's own data.
4. This round: per-method thresholds are now selected using the development pool only, then applied to the holdout unchanged. The holdout itself was not used for any threshold search this time.

Direct answers to what was asked:

The canonical decision threshold (0.871) was never changed after seeing holdout results, at any point. It has been the same fixed value, inherited from the original frozen spec, across all four passes.

The feature set was never changed after seeing holdout results either. `FROZEN_CONFIG.md`'s Full+ feature groups have been used unmodified throughout.

The per-method benchmark-operating-point thresholds (not the canonical threshold) were selected directly on the holdout's own data in passes 2 and 3, which is a real leakage concern, now fixed in pass 4 by selecting those thresholds on the development pool only. The numbers in the current version of `AI_VS_BASELINES_LBNL.md` are from pass 4, the clean one.

One code change happened between passes: the detection-definition fix. It was motivated by the PI's catch comparing the 100-home cohort's exposure-burden number against its ROUND2 published figure, not by anything seen in the LBNL holdout's own results. The holdout's canonical-threshold sensitivity was 100% under both the old and new definitions, so there was no result on the holdout itself that this fix was reacting to.

## Episode counts use the corrected definition, confirmed directly

The 7 holdout episodes, and the 59 high-baseline and 81 low-baseline episode counts in the final counts table, are all defined purely from the raw PM2.5 time series and the sustained-threshold rule (PM2.5 >= 35 for the required duration). None of them involve any alert or detection logic at all, so the detection-definition bug does not touch them. These counts are the same under both the old and new definitions, by construction.
