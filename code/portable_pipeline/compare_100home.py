import sys, os, pickle, json, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lbnl_pipeline"))
import numpy as np
from evaluate import consolidate_alerts, event_level_eval
from baselines import (score_reactive_threshold, score_persistence,
                        score_moving_average_extrapolation, score_linear_trend_per_home)

MODEL_PKL = sys.argv[1]
HOME100_PKL = sys.argv[2]
OUT_JSON = sys.argv[3]
HORIZON = 3     # hours
COOLDOWN = 3    # hours
N_BOOT = 2000
RNG = np.random.default_rng(42)

with open(MODEL_PKL, "rb") as f:
    mstate = pickle.load(f)
imputer, scaler, model, feat_cols = mstate["imputer"], mstate["scaler"], mstate["model"], mstate["feature_cols"]

with open(HOME100_PKL, "rb") as f:
    hstate = pickle.load(f)
home_data = hstate["home_data"]
homes = list(home_data.keys())

def compute_scores_for_home(d):
    return {
        "reactive_threshold": score_reactive_threshold(d)[0],
        "persistence": score_persistence(d)[0],
        "moving_average_extrapolation": score_moving_average_extrapolation(d, horizon_min=HORIZON, ma_window=3)[0],
        "linear_trend": score_linear_trend_per_home(d["pm_in"].values, horizon_min=HORIZON, window=6)[0],
        "frozen_model": model.predict_proba(scaler.transform(imputer.transform(d[feat_cols].values)))[:, 1],
    }

print("Computing scores for 100 homes...", flush=True)
t0 = time.time()
all_scores = {h: compute_scores_for_home(d) for h, d in home_data.items()}
print(f"done in {time.time()-t0:.1f}s", flush=True)

def eval_at_threshold(hh, method, thr):
    tot_ep = tot_hit = tot_false = tot_min = 0
    leads = []
    for h in hh:
        d = home_data[h]
        alert = consolidate_alerts(all_scores[h][method], thr, cooldown=COOLDOWN)
        res = event_level_eval(d, alert, horizon_min=HORIZON)
        tot_ep += res["n_episodes"]; tot_hit += res["n_hits"]
        tot_false += res["n_false"]; tot_min += res["n_minutes"]
        leads.extend(res["lead_times"])
    sens = tot_hit / tot_ep if tot_ep else np.nan
    fa = tot_false / (tot_min / 24.0)
    med_lead = float(np.median(leads)) if leads else np.nan
    return dict(threshold=float(thr), sensitivity=sens, fa_per_homeday=fa, median_lead=med_lead,
                n_episodes=tot_ep, n_hits=tot_hit, n_false=tot_false)

def binary_search_match(hh, method, key, target, lo, hi, iters=18):
    best, best_diff = None, float("inf")
    for _ in range(iters):
        mid = (lo + hi) / 2.0
        r = eval_at_threshold(hh, method, mid)
        val = r[key]
        diff = abs(val - target) if not np.isnan(val) else float("inf")
        if diff < best_diff:
            best_diff, best = diff, r
        if np.isnan(val):
            hi = mid; continue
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

rt_point = eval_at_threshold(homes, "reactive_threshold", 35.0)
print("reactive_threshold:", rt_point, flush=True)
target_fa, target_sens = rt_point["fa_per_homeday"], rt_point["sensitivity"]

results = {"reactive_threshold": rt_point}
for method in ["persistence", "moving_average_extrapolation", "linear_trend", "frozen_model"]:
    lo, hi = THRESH_RANGE[method]
    matched_fa = binary_search_match(homes, method, "fa_per_homeday", target_fa, lo, hi)
    matched_sens = binary_search_match(homes, method, "sensitivity", target_sens, lo, hi)
    print(method, "matched_fa:", matched_fa, flush=True)
    print(method, "matched_sensitivity:", matched_sens, flush=True)
    results[method] = {"matched_fa": matched_fa, "matched_sensitivity": matched_sens}

with open(OUT_JSON, "w") as f:
    json.dump(results, f, indent=2, default=float)

# --- bootstrap CIs at each selected point ---
def per_home_stats(hh, method, thr):
    out = {}
    for h in hh:
        d = home_data[h]
        alert = consolidate_alerts(all_scores[h][method], thr, cooldown=COOLDOWN)
        out[h] = event_level_eval(d, alert, horizon_min=HORIZON)
    return out

def aggregate(stats_subset):
    tot_ep = sum(s["n_episodes"] for s in stats_subset)
    tot_hit = sum(s["n_hits"] for s in stats_subset)
    tot_false = sum(s["n_false"] for s in stats_subset)
    tot_min = sum(s["n_minutes"] for s in stats_subset)
    sens = tot_hit / tot_ep if tot_ep else np.nan
    fa = tot_false / (tot_min / 24.0) if tot_min else np.nan
    return sens, fa

def bootstrap_ci(hh, method, thr):
    stats = per_home_stats(hh, method, thr)
    hh_arr = list(stats.keys())
    n = len(hh_arr)
    sens_s = np.empty(N_BOOT); fa_s = np.empty(N_BOOT)
    for b in range(N_BOOT):
        pick = RNG.choice(hh_arr, size=n, replace=True)
        subset = [stats[h] for h in pick]
        sens_s[b], fa_s[b] = aggregate(subset)
    p_sens, p_fa = aggregate(list(stats.values()))
    return dict(sensitivity=p_sens, sensitivity_ci=[float(np.nanpercentile(sens_s,2.5)), float(np.nanpercentile(sens_s,97.5))],
                fa_per_homeday=p_fa, fa_per_homeday_ci=[float(np.nanpercentile(fa_s,2.5)), float(np.nanpercentile(fa_s,97.5))])

ci_results = {"reactive_threshold": bootstrap_ci(homes, "reactive_threshold", 35.0)}
print("CI reactive_threshold:", ci_results["reactive_threshold"], flush=True)
for method in ["persistence", "moving_average_extrapolation", "linear_trend", "frozen_model"]:
    ci_results[method] = {}
    for mk in ["matched_fa", "matched_sensitivity"]:
        thr = results[method][mk]["threshold"]
        res = bootstrap_ci(homes, method, thr)
        ci_results[method][mk] = res
        print("CI", method, mk, res, flush=True)

with open(OUT_JSON.replace(".json", "_ci.json"), "w") as f:
    json.dump(ci_results, f, indent=2, default=float)
print("done")
