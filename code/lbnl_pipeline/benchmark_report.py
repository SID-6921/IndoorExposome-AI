import sys, os, pickle, json
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from evaluate import consolidate_alerts, event_level_eval
from baselines import (score_reactive_threshold, score_persistence,
                        score_moving_average_extrapolation, score_linear_trend_per_home)

PKL = sys.argv[1]
OUT_JSON = sys.argv[2]
HORIZON = 45
COOLDOWN = 30
MIN_LEAD = 15  # minutes, LBNL benchmark bar
CANONICAL_THRESHOLD = 0.8711552648952829
N_BOOT = 2000
RNG = np.random.default_rng(42)

with open(PKL, "rb") as f:
    state = pickle.load(f)
home_data = state["home_data"]
feat_cols = state["feature_cols"]
imputer, scaler, model = state["imputer"], state["scaler"], state["model"]
holdout = state["holdout"]
cv_pool = state["cv_pool"]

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
    out = {}
    for h in homes:
        d = home_data[h]
        alert = consolidate_alerts(all_scores[h][method], thr, cooldown=COOLDOWN)
        out[h] = event_level_eval(d, alert, horizon_min=HORIZON)
    return out

def aggregate(stats_subset, min_lead=None):
    tot_ep = sum(s["n_episodes"] for s in stats_subset)
    tot_false = sum(s["n_false"] for s in stats_subset)
    tot_min = sum(s["n_minutes"] for s in stats_subset)
    all_leads = [l for s in stats_subset for l in s["lead_times"]]
    tot_hit = sum(s["n_hits"] for s in stats_subset)
    sens = tot_hit / tot_ep if tot_ep else np.nan
    fa = tot_false / (tot_min / 1440.0) if tot_min else np.nan
    if min_lead is not None:
        n_advance = sum(1 for l in all_leads if l >= min_lead)
        frac_advance = n_advance / tot_ep if tot_ep else np.nan
    else:
        frac_advance = None
    med_lead = float(np.median(all_leads)) if all_leads else np.nan
    return sens, fa, med_lead, frac_advance

def bootstrap(homes, method, thr, min_lead=None):
    stats = per_home_stats(homes, method, thr)
    hh = list(stats.keys())
    n = len(hh)
    sens_s, fa_s, lead_s, adv_s = (np.empty(N_BOOT) for _ in range(4))
    for b in range(N_BOOT):
        pick = RNG.choice(hh, size=n, replace=True)
        subset = [stats[h] for h in pick]
        sens_s[b], fa_s[b], lead_s[b], adv = aggregate(subset, min_lead)
        adv_s[b] = adv if adv is not None else np.nan
    p_sens, p_fa, p_lead, p_adv = aggregate(list(stats.values()), min_lead)
    out = dict(
        sensitivity=p_sens, sensitivity_ci=[float(np.nanpercentile(sens_s,2.5)), float(np.nanpercentile(sens_s,97.5))],
        fa_per_homeday=p_fa, fa_per_homeday_ci=[float(np.nanpercentile(fa_s,2.5)), float(np.nanpercentile(fa_s,97.5))],
        median_lead=p_lead,
        n_episodes=sum(s["n_episodes"] for s in stats.values()),
        n_hits=sum(s["n_hits"] for s in stats.values()),
    )
    if min_lead is not None:
        out["frac_advance_ge_minlead"] = p_adv
        out["frac_advance_ge_minlead_ci"] = [float(np.nanpercentile(adv_s,2.5)), float(np.nanpercentile(adv_s,97.5))]
    return out

def eval_at_threshold(homes, method, thr):
    stats = per_home_stats(homes, method, thr)
    sens, fa, lead, _ = aggregate(list(stats.values()))
    return sens, fa, lead

def find_threshold_for_fa_budget(homes, method, lo, hi, target_fa=2.0, iters=18):
    best, best_diff = None, float("inf")
    for _ in range(iters):
        mid = (lo + hi) / 2.0
        sens, fa, lead = eval_at_threshold(homes, method, mid)
        diff = abs(fa - target_fa) if not np.isnan(fa) else float("inf")
        if diff < best_diff:
            best_diff, best = diff, mid
        if np.isnan(fa) or fa > target_fa:
            lo = mid
        else:
            hi = mid
    return best

THRESH_RANGE = {
    "persistence": (0.0, 400.0), "moving_average_extrapolation": (0.0, 400.0),
    "linear_trend": (-200.0, 400.0), "frozen_model": (0.0, 1.0),
}

results = {}

# --- item 2: canonical-threshold benchmark metrics on holdout ---
print("=== Item 2: canonical-threshold benchmark (holdout, frozen_model) ===", flush=True)
r = bootstrap(holdout, "frozen_model", CANONICAL_THRESHOLD)
print(r, flush=True)
results["canonical_benchmark_holdout_frozen_model"] = r

# --- item 3: all 5 methods, each at its own <=2 FA/day threshold, frac advance>=15min ---
print("\n=== Item 3: benchmark operating point (<=2 FA/day), holdout ===", flush=True)
results["benchmark_operating_point_holdout"] = {}
# reactive threshold has no free parameter; report it at its fixed point directly too
r = bootstrap(holdout, "reactive_threshold", 35.0, min_lead=MIN_LEAD)
print("reactive_threshold:", r, flush=True)
results["benchmark_operating_point_holdout"]["reactive_threshold"] = r
for method in ["persistence", "moving_average_extrapolation", "linear_trend", "frozen_model"]:
    lo, hi = THRESH_RANGE[method]
    thr = find_threshold_for_fa_budget(holdout, method, lo, hi, target_fa=2.0)
    r = bootstrap(holdout, method, thr, min_lead=MIN_LEAD)
    print(method, "thr=", thr, r, flush=True)
    results["benchmark_operating_point_holdout"][method] = r

with open(OUT_JSON, "w") as f:
    json.dump(results, f, indent=2, default=float)
print("saved", OUT_JSON)
