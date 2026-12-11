import sys, os, pickle, json, time
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from evaluate import consolidate_alerts, event_level_eval
from baselines import (score_reactive_threshold, score_persistence,
                        score_moving_average_extrapolation, score_linear_trend_per_home)

PKL = sys.argv[1]
OUT_JSON = sys.argv[2]
HORIZON = 45
COOLDOWN = 30

with open(PKL, "rb") as f:
    state = pickle.load(f)

home_data = state["home_data"]
feat_cols = state["feature_cols"]
imputer, scaler, model = state["imputer"], state["scaler"], state["model"]
COHORTS = {"cv_pool": state["cv_pool"], "holdout": state["holdout"]}

def compute_scores_for_home(d):
    scores = {}
    scores["reactive_threshold"] = score_reactive_threshold(d)[0]
    scores["persistence"] = score_persistence(d)[0]
    scores["moving_average_extrapolation"] = score_moving_average_extrapolation(d, horizon_min=HORIZON)[0]
    scores["linear_trend"] = score_linear_trend_per_home(d["pm_in"].values, horizon_min=HORIZON)[0]
    X = d[feat_cols].values
    X_imp = imputer.transform(X)
    X_scaled = scaler.transform(X_imp)
    scores["frozen_model"] = model.predict_proba(X_scaled)[:, 1]
    return scores

print("Computing scores for all homes...", flush=True)
t0 = time.time()
all_scores = {h: compute_scores_for_home(d) for h, d in home_data.items()}
print(f"done in {time.time()-t0:.1f}s", flush=True)

def eval_at_threshold(homes, method, thr):
    total_episodes = total_hits = total_false = total_minutes = 0
    leads = []
    for h in homes:
        d = home_data[h]
        score = all_scores[h][method]
        alert_bool = consolidate_alerts(score, thr, cooldown=COOLDOWN)
        res = event_level_eval(d, alert_bool, horizon_min=HORIZON)
        total_episodes += res["n_episodes"]; total_hits += res["n_hits"]
        total_false += res["n_false"]; total_minutes += res["n_minutes"]
        leads.extend(res["lead_times"])
    sens = total_hits / total_episodes if total_episodes else np.nan
    fa = total_false / (total_minutes / 1440.0)
    med_lead = float(np.median(leads)) if leads else np.nan
    return dict(threshold=float(thr), sensitivity=sens, fa_per_homeday=fa,
                median_lead=med_lead, n_episodes=total_episodes, n_hits=total_hits, n_false=total_false)

def binary_search_match(homes, method, key, target, lo, hi, iters=16):
    """key='fa_per_homeday' is DECREASING in threshold; key='sensitivity' is also
    (weakly) decreasing in threshold. So: raise threshold -> lower fa/sensitivity."""
    best = None
    best_diff = float("inf")
    for _ in range(iters):
        mid = (lo + hi) / 2.0
        r = eval_at_threshold(homes, method, mid)
        val = r[key]
        diff = abs(val - target) if not np.isnan(val) else float("inf")
        if diff < best_diff:
            best_diff = diff; best = r
        if np.isnan(val):
            hi = mid
            continue
        if val > target:
            lo = mid
        else:
            hi = mid
    return best

THRESH_RANGE = {
    "persistence": (0.0, 400.0),
    "moving_average_extrapolation": (0.0, 400.0),
    "linear_trend": (-200.0, 400.0),
    "frozen_model": (0.0, 1.0),
}

results = {}
for cname, homes in COHORTS.items():
    print(f"\n=== Cohort: {cname} ({len(homes)} homes) ===", flush=True)
    results[cname] = {}

    rt_point = eval_at_threshold(homes, "reactive_threshold", 35.0)
    results[cname]["reactive_threshold"] = rt_point
    print("reactive_threshold fixed point:", rt_point, flush=True)
    target_fa = rt_point["fa_per_homeday"]
    target_sens = rt_point["sensitivity"]

    for method in ["persistence", "moving_average_extrapolation", "linear_trend", "frozen_model"]:
        lo, hi = THRESH_RANGE[method]
        t0 = time.time()
        matched_fa = binary_search_match(homes, method, "fa_per_homeday", target_fa, lo, hi)
        matched_sens = binary_search_match(homes, method, "sensitivity", target_sens, lo, hi)
        print(f"{method} ({time.time()-t0:.1f}s): matched_fa={matched_fa}", flush=True)
        print(f"{method}: matched_sensitivity={matched_sens}", flush=True)
        results[cname][method] = {"matched_fa": matched_fa, "matched_sensitivity": matched_sens}

with open(OUT_JSON, "w") as f:
    json.dump(results, f, indent=2, default=float)
print("\nSaved to", OUT_JSON)
