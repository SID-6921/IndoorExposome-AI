# Follow-up clarifications (Dec 11 email, items 1, 5, 6, 7)

## 1. Detection definition: the bug, and the fix

The PI caught a real inconsistency. The exposure-burden report counted an alert fired at the exact same minute (or hour) as episode onset as a hit. The earlier Step 2B/2C/ROUND2 reports required an alert strictly before onset to count. These are different definitions, and they give very different numbers: 91.8% detection under the first definition versus 67.3% under the second, for the same 100-home cohort and the same canonical threshold.

This was a bug in this round's rebuilt code, not a deliberate redefinition. The alert-matching function allowed an alert at time `a` to count for an onset at time `o` whenever `a <= o`. It should have required `a < o`. Fixed in `code/lbnl_pipeline/evaluate.py` and in the separate matching logic inside `code/exposure_burden/exposure_burden.py`, which had the same bug written independently. Every report below uses the corrected, strict-advance definition: an alert only counts if it fires before the episode starts.

This changes real numbers across every doc from this round. All three analyses and the exposure-burden report are corrected and reposted alongside this note.

## 5. Final counts table

| | Count |
|---|---|
| Total homes in the LBNL release | 70 |
| Usable homes (indoor PM2.5 channel present, non-empty) | 68 |
| Development (CV-pool) homes | 58 |
| Holdout homes | 10 |
| Homes classified for regime (own p90 estimable) | 67 |
| High-baseline homes | 6 |
| High-baseline qualifying episodes | 59 |
| Low-baseline homes | 61 |
| Low-baseline qualifying episodes | 81 |

House 021 (316 valid readings) is excluded from regime classification only. It stays in the development pool for model training and evaluation. Its own 90th percentile just can't be estimated reliably from that few readings, so it has no regime label, not a data-quality exclusion from the pool itself.

Regime counts here cover all 68 usable homes, not only the 58-home development pool, since the PI's question didn't specify a scope and the full usable set is the more complete answer.

## 6. Are original prediction files saved?

No. Checked every file in the repo: only markdown reports and this round's code exist. No CSV, pickle, or notebook with saved predictions from Step 2B, Step 2C, or the ROUND2 external validation. Those numbers can't be recomputed from saved predictions. They would need to be re-derived from raw data with new code, the same approach taken this round, and the same approach that produces numbers close to but not identical to the original ones.

## 7. Dataset licenses and sensors, stated plainly

LBNL (Dryad, DOI 10.7941/D1ZS7X): license is public domain. Sensors are named directly in the dataset's own README: Thermo pDR-1500 and MetOne photometers, both light-scattering instruments, not the reference gravimetric method.

100-home cohort (Figshare, DOI 10.6084/m9.figshare.24278101): license is CC BY 4.0. The dataset's documentation does not name a specific sensor model. It states only that the measurements come from sensors built into the air purifier units themselves. No more specific part number or instrument name is given anywhere in the Figshare record.
