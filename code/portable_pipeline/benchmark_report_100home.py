import sys, os, pickle, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lbnl_pipeline"))
import numpy as np
from evaluate import consolidate_alerts, event_level_eval
from baselines import (score_reactive_threshold, score_persistence,
                        score_moving_average_extrapolation, score_linear_trend_per_home)

MODEL_PKL = sys.argv[1]
HOME100_PKL = sys.argv[2]
OUT_JSON = sys.argv[3]
HORIZON = 3
COOLDOWN = 3
MIN_LEAD = 1  # hours, 100-home benchmark bar
N_BOOT = 2000
RNG = np.random.default_rng(42)

with open(MODEL_PKL, "rb") as f:
    mstate = pickle.load(f)
imputer, scaler, model, feat_cols, CANONICAL_THRESHOLD = (
    mstate["imputer"], mstate["scaler"], mstate["model"], mstate["feature_cols"], mstate["threshold"])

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

all_scores = {h: compute_scores_for_home(d) for h, d in home_data.items()}

def per_home_stats(hh, method, thr):
    out = {}
    for h in hh:
        d = home_data[h]
        alert = consolidate_alerts(all_scores[h][method], thr, cooldown=COOLDOWN)
        out[h] = event_level_eval(d, alert, horizon_min=HORIZON)
    return out

def aggregate(stats_subset, min_lead=None):
    tot_ep = sum(s["n_episodes"] for s in stats_subset)
    tot_false = sum(s["n_false"] for s in stats_subset)
    tot_min = sum(s["n_minutes"] for s in stats_subset)
    tot_hit = sum(s["n_hits"] for s in stats_subset)
    all_leads = [l for s in stats_subset for l in s["lead_times"]]
    sens = tot_hit / tot_ep if tot_ep else np.nan
    fa = tot_false / (tot_min / 24.0) if tot_min else np.nan
    frac_advance = (sum(1 for l in all_leads if l >= min_lead) / tot_ep) if (min_lead is not None and tot_ep) else None
    med_lead = float(np.median(all_leads)) if all_leads else np.nan
    return sens, fa, med_lead, frac_advance

def bootstrap(hh, method, thr, min_lead=None):
    stats = per_home_stats(hh, method, thr)
    hh_arr = list(stats.keys())
    n = len(hh_arr)
    sens_s, fa_s, lead_s, adv_s = (np.empty(N_BOOT) for _ in range(4))
    for b in range(N_BOOT):
        pick = RNG.choice(hh_arr, size=n, replace=True)
        subset = [stats[h] for h in pick]
        sens_s[b], fa_s[b], lead_s[b], adv = aggregate(subset, min_lead)
        adv_s[b] = adv if adv is not None else np.nan
    p_sens, p_fa, p_lead, p_adv = aggregate(list(stats.values()), min_lead)
    out = dict(sensitivity=p_sens, sensitivity_ci=[float(np.nanpercentile(sens_s,2.5)), float(np.nanpercentile(sens_s,97.5))],
               fa_per_homeday=p_fa, fa_per_homeday_ci=[float(np.nanpercentile(fa_s,2.5)), float(np.nanpercentile(fa_s,97.5))],
               median_lead=p_lead,
               n_episodes=sum(s["n_episodes"] for s in stats.values()), n_hits=sum(s["n_hits"] for s in stats.values()))
    if min_lead is not None:
        out["frac_advance_ge_minlead"] = p_adv
        out["frac_advance_ge_minlead_ci"] = [float(np.nanpercentile(adv_s,2.5)), float(np.nanpercentile(adv_s,97.5))]
    return out

def eval_at_threshold(hh, method, thr):
    stats = per_home_stats(hh, method, thr)
    sens, fa, lead, _ = aggregate(list(stats.values()))
    return sens, fa, lead

def find_threshold_for_fa_budget(hh, method, lo, hi, target_fa=2.0, iters=18):
    best, best_diff = None, float("inf")
    for _ in range(iters):
        mid = (lo + hi) / 2.0
        sens, fa, lead = eval_at_threshold(hh, method, mid)
        diff = abs(fa - target_fa) if not np.isnan(fa) else float("inf")
        if diff < best_diff:
            best_diff, best = diff, mid
        if np.isnan(fa) or fa > target_fa:
            lo = mid
        else:
            hi = mid
    return best

THRESH_RANGE = {"persistence": (0.0, 400.0), "moving_average_extrapolation": (0.0, 400.0),
                 "linear_trend": (-200.0, 400.0), "frozen_model": (0.0, 1.0)}

results = {}
print("=== Item 2: canonical-threshold benchmark (100-home, portable model) ===", flush=True)
r = bootstrap(homes, "frozen_model", CANONICAL_THRESHOLD)
print(r, flush=True)
results["canonical_benchmark_100home_frozen_model"] = r

print("\n=== Item 3: benchmark operating point (<=2 FA/day), 100-home ===", flush=True)
results["benchmark_operating_point_100home"] = {}
r = bootstrap(homes, "reactive_threshold", 35.0, min_lead=MIN_LEAD)
print("reactive_threshold:", r, flush=True)
results["benchmark_operating_point_100home"]["reactive_threshold"] = r
for method in ["persistence", "moving_average_extrapolation", "linear_trend", "frozen_model"]:
    lo, hi = THRESH_RANGE[method]
    thr = find_threshold_for_fa_budget(homes, method, lo, hi, target_fa=2.0)
    r = bootstrap(homes, method, thr, min_lead=MIN_LEAD)
    print(method, "thr=", thr, r, flush=True)
    results["benchmark_operating_point_100home"][method] = r

with open(OUT_JSON, "w") as f:
    json.dump(results, f, indent=2, default=float)
print("saved", OUT_JSON)
