import pandas as pd
import numpy as np
import glob, os, re

IAQ_DIR = None
STATE_DIR = None

def load_home(home_id, iaq_dir, state_dir):
    iaq_path = os.path.join(iaq_dir, f"DataTable{home_id:03d}.csv")
    df = pd.read_csv(iaq_path)
    df["Time"] = pd.to_datetime(df["Time"])
    df = df.sort_values("Time").reset_index(drop=True)

    cols = df.columns
    in1_col = [c for c in cols if c.startswith("PM_") and c.endswith("_IN1")][0]
    out_col = [c for c in cols if c.startswith("PM_") and c.endswith("_OUT")][0]
    co2_col_candidates = [c for c in cols if c.startswith("CO2_") and c.endswith("_IN1")]
    co2_col = co2_col_candidates[0] if co2_col_candidates else None
    t_col_candidates = [c for c in cols if c.startswith("T_") and c.endswith("_IN1")]
    t_col = t_col_candidates[0] if t_col_candidates else None
    rh_col_candidates = [c for c in cols if c.startswith("RH_") and c.endswith("_IN1")]
    rh_col = rh_col_candidates[0] if rh_col_candidates else None

    out = pd.DataFrame(index=df.index)
    out["time"] = df["Time"]
    out["pm_in"] = df[in1_col]
    out["pm_out"] = df[out_col]
    out["co2"] = df[co2_col] if co2_col else np.nan
    out["temp"] = df[t_col] if t_col else np.nan
    out["rh"] = df[rh_col] if rh_col else np.nan

    # cooktop burner max temp, aligned from State_Monitoring (merge_asof backward, 10-min tolerance)
    state_path = os.path.join(state_dir, f"StateTable{home_id:03d}.csv")
    if os.path.exists(state_path):
        sdf = pd.read_csv(state_path)
        sdf["Time"] = pd.to_datetime(sdf["Time"])
        sdf = sdf.sort_values("Time").reset_index(drop=True)
        ibu_cols = [c for c in sdf.columns if c.startswith("IBU_C")]  # cooktop burners only (CLB/CLF/CRB/CRF/CCB)
        if ibu_cols:
            sdf["cooktop_max"] = sdf[ibu_cols].max(axis=1)
            merged = pd.merge_asof(out[["time"]], sdf[["Time", "cooktop_max"]].rename(columns={"Time": "time"}),
                                    on="time", direction="backward", tolerance=pd.Timedelta("10min"))
            out["cooktop_max"] = merged["cooktop_max"]
        else:
            out["cooktop_max"] = np.nan
    else:
        out["cooktop_max"] = np.nan

    out["home_id"] = home_id
    return out


def build_features_and_labels(raw, threshold=35.0, sustain_min=15, horizon_min=45):
    df = raw.copy().reset_index(drop=True)
    pm = df["pm_in"]

    # --- Group A: indoor PM history ---
    df["A_current"] = pm
    for lag in [5, 10, 15, 30, 60]:
        df[f"A_lag{lag}"] = pm.shift(lag)
    for w in [15, 30, 60]:
        df[f"A_rollmean{w}"] = pm.rolling(w, min_periods=1).mean()
        df[f"A_rollmax{w}"] = pm.rolling(w, min_periods=1).max()
        df[f"A_rollstd{w}"] = pm.rolling(w, min_periods=2).std()
    df["A_roc15"] = (pm - pm.shift(15)) / 15.0

    above = (pm >= threshold).fillna(False)
    last_cross_idx = pd.Series(np.where(above, np.arange(len(df)), np.nan)).ffill()
    mins_since = (np.arange(len(df)) - last_cross_idx)
    mins_since = mins_since.fillna(999)
    df["A_mins_since_cross"] = mins_since.clip(upper=180).values

    # --- Group B: outdoor ---
    pm_out_smooth = df["pm_out"].rolling(10, min_periods=5).mean()
    df["B_out_smooth"] = pm_out_smooth
    df["B_out_smooth_lag15"] = pm_out_smooth.shift(15)
    df["B_out_smooth_roll30"] = pm_out_smooth.rolling(30, min_periods=1).mean()
    df["B_in_minus_out"] = pm - pm_out_smooth

    # --- Group C: environmental ---
    df["C_co2"] = df["co2"]
    df["C_co2_roll30"] = df["co2"].rolling(30, min_periods=1).mean()
    df["C_temp"] = df["temp"]
    df["C_rh"] = df["rh"]

    # --- Group D: activity ---
    df["D_cooktop_max"] = df["cooktop_max"]
    df["D_cooktop_roll30max"] = df["cooktop_max"].rolling(30, min_periods=1).max()

    # --- Group E: hypothesis-driven ---
    slope15 = (pm - pm.shift(15)) / 15.0
    df["E_slope30"] = (pm - pm.shift(30)) / 30.0
    df["E_pm_accel"] = slope15 - slope15.shift(15)
    df["E_co2_slope15"] = (df["co2"] - df["co2"].shift(15)) / 15.0
    df["E_rh_change15"] = df["rh"] - df["rh"].shift(15)
    df["E_cooktop_change15"] = df["cooktop_max"] - df["cooktop_max"].shift(15)

    cooktop_med60 = df["cooktop_max"].rolling(60, min_periods=1).median()
    burner_active = (df["cooktop_max"] > (cooktop_med60 + 5)).fillna(False)
    last_active_idx = pd.Series(np.where(burner_active, np.arange(len(df)), np.nan)).ffill()
    mins_since_burner = (np.arange(len(df)) - last_active_idx)
    df["E_mins_since_burner"] = mins_since_burner.fillna(999).clip(upper=180).values
    df["E_cook_x_co2"] = burner_active.astype(float) * df["co2"].fillna(0)
    co2_running_median = df["co2"].expanding(min_periods=1).median()
    low_vent_proxy = (df["co2"] - co2_running_median).clip(lower=0)
    df["E_cook_x_lowvent"] = burner_active.astype(float) * low_vent_proxy.fillna(0)

    # --- label: onset of a qualifying episode within (t, t+horizon] ---
    run_id = (above != above.shift(fill_value=False)).cumsum()
    run_len = above.groupby(run_id).transform("size")
    is_qualifying_run = above & (run_len >= sustain_min)
    run_start = (is_qualifying_run & ~is_qualifying_run.shift(fill_value=False))
    onset_positions = np.where(run_start.values)[0]

    n = len(df)
    label = np.zeros(n, dtype=int)
    onset_ptr = 0
    for t in range(n):
        while onset_ptr < len(onset_positions) and onset_positions[onset_ptr] <= t:
            onset_ptr += 1
        if onset_ptr < len(onset_positions) and onset_positions[onset_ptr] <= t + horizon_min:
            label[t] = 1
    # exclude minutes already inside a qualifying episode (not a "prediction" at that point)
    label[is_qualifying_run.values] = 0
    df["label"] = label
    df["is_qualifying_run"] = is_qualifying_run.values
    df["onset"] = run_start.values

    feature_cols = [c for c in df.columns if c.startswith(("A_", "B_", "C_", "D_", "E_"))]
    return df, feature_cols
