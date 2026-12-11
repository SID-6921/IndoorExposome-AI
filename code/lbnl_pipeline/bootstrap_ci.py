import sys, os, pickle, json
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from evaluate import consolidate_alerts, event_level_eval
from baselines import (score_reactive_threshold, score_persistence,
                        score_moving_average_extrapolation, score_linear_trend_per_home)

PKL = sys.argv[1]
COMPARISON_JSON = sys.argv[2]
OUT_JSON = sys.argv[3]
HORIZON = 45
COOLDOWN = 30
N_BOOT = 2000
RNG = np.random.default_rng(42)

with open(PKL, "rb") as f:
    state = pickle.load(f)
home_data = state["home_data"]
feat_cols = state["feature_cols"]
imputer, scaler, model = state["imputer"], state["scaler"], state["model"]
COHORTS = {"cv_pool": state["cv_pool"], "holdout": state["holdout"]}

with open(COMPARISON_JSON) as f:
    comparison = json.load(f)

def compute_scores_for_home(d):
    return {
        "reactive_threshold": score_reactive_threshold(d)[0],
        "persistence": score_persistence(d)[0],
        "moving_average_extrapolation": score_moving_average_extrapolation(d, horizon_min=HORIZON)[0],
        "linear_trend": score_linear_trend_per_home(d["pm_in"].values, horizon_min=HORIZON)[0],
        "frozen_model": model.predict_proba(scaler.transform(imputer.transform(d[feat_cols].values)))[:, 1],
    }

all_scores = {h: compute_scores_for_home(d) for h, d in home_data.items()}

def per_home_stats(homes, method, thr):
    """Returns dict home_id -> (n_episodes, n_hits, n_false, n_minutes, [leads])"""
    out = {}
    for h in homes:
        d = home_data[h]
        alert_bool = consolidate_alerts(all_scores[h][method], thr, cooldown=COOLDOWN)
        res = event_level_eval(d, alert_bool, horizon_min=HORIZON)
        out[h] = res
    return out

def aggregate(stats_subset):
    tot_ep = sum(s["n_episodes"] for s in stats_subset)
    tot_hit = sum(s["n_hits"] for s in stats_subset)
    tot_false = sum(s["n_false"] for s in stats_subset)
    tot_min = sum(s["n_minutes"] for s in stats_subset)
    sens = tot_hit / tot_ep if tot_ep else np.nan
    fa = tot_false / (tot_min / 1440.0) if tot_min else np.nan
    return sens, fa

def bootstrap_ci(homes, method, thr):
    stats = per_home_stats(homes, method, thr)
    homes_arr = list(stats.keys())
    n = len(homes_arr)
    sens_samples = np.empty(N_BOOT)
    fa_samples = np.empty(N_BOOT)
    for b in range(N_BOOT):
        pick = RNG.choice(homes_arr, size=n, replace=True)
        subset = [stats[h] for h in pick]
        sens_samples[b], fa_samples[b] = aggregate(subset)
    point_sens, point_fa = aggregate(list(stats.values()))
    return dict(
        sensitivity=point_sens, sensitivity_ci=[float(np.nanpercentile(sens_samples, 2.5)), float(np.nanpercentile(sens_samples, 97.5))],
        fa_per_homeday=point_fa, fa_per_homeday_ci=[float(np.nanpercentile(fa_samples, 2.5)), float(np.nanpercentile(fa_samples, 97.5))],
    )

out = {}
for cname, homes in COHORTS.items():
    out[cname] = {}
    for method in ["reactive_threshold", "persistence", "moving_average_extrapolation", "linear_trend", "frozen_model"]:
        out[cname][method] = {}
        if method == "reactive_threshold":
            thr = 35.0
            out[cname][method]["point"] = bootstrap_ci(homes, method, thr)
            print(cname, method, out[cname][method]["point"], flush=True)
            continue
        for matchkey in ["matched_fa", "matched_sensitivity"]:
            thr = comparison[cname][method][matchkey]["threshold"]
            res = bootstrap_ci(homes, method, thr)
            out[cname][method][matchkey] = res
            print(cname, method, matchkey, res, flush=True)

with open(OUT_JSON, "w") as f:
    json.dump(out, f, indent=2, default=float)
print("saved to", OUT_JSON)
