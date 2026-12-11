import pandas as pd
import numpy as np
import glob, os

def build_hourly_features_and_labels(df, threshold=35.0, sustain_hours=1, horizon_hours=3):
    """df must have columns: time, pm_in, temp, rh (hourly grid, causal features only)."""
    df = df.copy().reset_index(drop=True)
    pm = df["pm_in"]

    df["A_current"] = pm
    for lag in [1, 2, 3, 6]:
        df[f"A_lag{lag}"] = pm.shift(lag)
    for w in [3, 6, 12]:
        df[f"A_rollmean{w}"] = pm.rolling(w, min_periods=1).mean()
        df[f"A_rollmax{w}"] = pm.rolling(w, min_periods=1).max()
        df[f"A_rollstd{w}"] = pm.rolling(w, min_periods=2).std()
    df["A_roc3"] = (pm - pm.shift(3)) / 3.0

    above = (pm >= threshold).fillna(False)
    last_cross_idx = pd.Series(np.where(above, np.arange(len(df)), np.nan)).ffill()
    hrs_since = (np.arange(len(df)) - last_cross_idx)
    df["A_hrs_since_cross"] = hrs_since.fillna(999).clip(upper=72).values

    df["C_temp"] = df["temp"]
    df["C_rh"] = df["rh"]

    run_id = (above != above.shift(fill_value=False)).cumsum()
    run_len = above.groupby(run_id).transform("size")
    is_qualifying_run = above & (run_len >= sustain_hours)
    run_start = (is_qualifying_run & ~is_qualifying_run.shift(fill_value=False))
    onset_positions = np.where(run_start.values)[0]

    n = len(df)
    label = np.zeros(n, dtype=int)
    ptr = 0
    for t in range(n):
        while ptr < len(onset_positions) and onset_positions[ptr] <= t:
            ptr += 1
        if ptr < len(onset_positions) and onset_positions[ptr] <= t + horizon_hours:
            label[t] = 1
    label[is_qualifying_run.values] = 0
    df["label"] = label
    df["is_qualifying_run"] = is_qualifying_run.values
    df["onset"] = run_start.values

    feature_cols = [c for c in df.columns if c.startswith(("A_", "C_"))]
    return df, feature_cols
