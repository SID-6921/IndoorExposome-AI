import sys, os, pickle, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lbnl_pipeline"))
import numpy as np
from evaluate import consolidate_alerts, event_level_eval

MODEL_PKL = sys.argv[1]
HOME100_PKL = sys.argv[2]
OUT_JSON = sys.argv[3]

EVAL_WINDOW_DAYS = 30
BUDGETS = [7, 14, 30, 60, 90]
HORIZON = 3
COOLDOWN = 3
TARGET_FA_PER_DAY = 2.0
SHRINK_K = 30.0  # stabilizing constant (days) for the shrinkage variant

with open(MODEL_PKL, "rb") as f:
    mstate = pickle.load(f)
imputer, scaler, model, feat_cols, GLOBAL_THR = (
    mstate["imputer"], mstate["scaler"], mstate["model"], mstate["feature_cols"], mstate["threshold"])

with open(HOME100_PKL, "rb") as f:
    hstate = pickle.load(f)
home_data = hstate["home_data"]

raw_prob = {}
for h, d in home_data.items():
    X = d[feat_cols].values
    raw_prob[h] = model.predict_proba(scaler.transform(imputer.transform(X)))[:, 1]

def find_home_threshold(adapt_d, adapt_prob, target_fa, lo=0.0, hi=1.0, iters=16):
    """binary search for the threshold on this home's own adaptation window hitting target FA/home-day"""
    best, best_diff = GLOBAL_THR, float("inf")
    for _ in range(iters):
        mid = (lo + hi) / 2.0
        alert = consolidate_alerts(adapt_prob, mid, cooldown=COOLDOWN)
        res = event_level_eval(adapt_d, alert, horizon_min=HORIZON)
        fa = res["n_false"] / (res["n_minutes"] / 24.0) if res["n_minutes"] else np.nan
        diff = abs(fa - target_fa) if not np.isnan(fa) else float("inf")
        if diff < best_diff:
            best_diff, best = diff, mid
        if np.isnan(fa) or fa > target_fa:
            lo = mid
        else:
            hi = mid
    return best

results = {}
for budget in BUDGETS:
    adapt_hours = budget * 24
    eval_hours = EVAL_WINDOW_DAYS * 24
    tot_ep = tot_hit = tot_false = tot_min = 0
    n_eligible = 0
    n_fallback = 0

    for h, d in home_data.items():
        n = len(d)
        if n < adapt_hours + eval_hours:
            continue
        n_eligible += 1
        adapt_d = d.iloc[0:adapt_hours].reset_index(drop=True)
        adapt_prob = raw_prob[h][0:adapt_hours]
        eval_d = d.iloc[adapt_hours: adapt_hours + eval_hours].reset_index(drop=True)
        eval_prob = raw_prob[h][adapt_hours: adapt_hours + eval_hours]

        home_thr = find_home_threshold(adapt_d, adapt_prob, TARGET_FA_PER_DAY)
        # shrinkage: blend home threshold toward global as adaptation data is scarce
        w = budget / (budget + SHRINK_K)
        blended_thr = w * home_thr + (1 - w) * GLOBAL_THR
        if abs(home_thr - GLOBAL_THR) < 1e-9:
            n_fallback += 1  # search collapsed to the initialized default, likely degenerate adaptation window

        alert = consolidate_alerts(eval_prob, blended_thr, cooldown=COOLDOWN)
        res = event_level_eval(eval_d, alert, horizon_min=HORIZON)
        tot_ep += res["n_episodes"]; tot_hit += res["n_hits"]
        tot_false += res["n_false"]; tot_min += res["n_minutes"]

    sens = tot_hit / tot_ep if tot_ep else float("nan")
    fa = tot_false / (tot_min / 24.0) if tot_min else float("nan")
    results[budget] = dict(n_eligible_homes=n_eligible, n_fallback_to_global=n_fallback,
                            detection_sensitivity=sens, fa_per_homeday=fa, n_episodes=tot_ep, n_hits=tot_hit)
    print(f"budget={budget}d: {results[budget]}", flush=True)

with open(OUT_JSON, "w") as f:
    json.dump(results, f, indent=2, default=float)
print("saved", OUT_JSON)
