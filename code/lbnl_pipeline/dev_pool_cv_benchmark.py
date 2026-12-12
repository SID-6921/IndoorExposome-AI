import sys, os, pickle, json
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score
from evaluate import consolidate_alerts, event_level_eval
from baselines import (score_reactive_threshold, score_persistence,
                        score_moving_average_extrapolation, score_linear_trend_per_home)

PKL = sys.argv[1]
OUT_JSON = sys.argv[2]
HORIZON = 45
COOLDOWN = 30
MIN_LEAD = 15
CANONICAL_THRESHOLD = 0.8711552648952829
N_BOOT = 2000
N_FOLDS = 5
RNG = np.random.default_rng(42)

with open(PKL, "rb") as f:
    state = pickle.load(f)
home_data = state["home_data"]
feat_cols = state["feature_cols"]
cv_pool = state["cv_pool"]
holdout = state["holdout"]

full_df = pd.concat([home_data[h].assign(home_id=h) for h in cv_pool], ignore_index=True)
X_all = full_df[feat_cols].values
y_all = full_df["label"].values
groups = full_df["home_id"].values

gkf = GroupKFold(n_splits=N_FOLDS)
oof_prob = np.zeros(len(full_df))
for train_idx, test_idx in gkf.split(X_all, y_all, groups):
    imp = SimpleImputer(strategy="median").fit(X_all[train_idx])
    sc = StandardScaler().fit(imp.transform(X_all[train_idx]))
    m = LogisticRegression(max_iter=2000, class_weight="balanced").fit(
        sc.transform(imp.transform(X_all[train_idx])), y_all[train_idx])
    oof_prob[test_idx] = m.predict_proba(sc.transform(imp.transform(X_all[test_idx])))[:, 1]
full_df["oof_prob"] = oof_prob

oof_by_home = {}
for h in cv_pool:
    oof_by_home[h] = full_df.loc[full_df["home_id"] == h, "oof_prob"].values

print("Dev-pool OOF AUROC (home-held-out, 5-fold):", roc_auc_score(y_all, oof_prob), flush=True)

def baseline_scores_for_home(d):
    return {
        "reactive_threshold": score_reactive_threshold(d)[0],
        "persistence": score_persistence(d)[0],
        "moving_average_extrapolation": score_moving_average_extrapolation(d, horizon_min=HORIZON)[0],
        "linear_trend": score_linear_trend_per_home(d["pm_in"].values, horizon_min=HORIZON)[0],
    }

dev_scores = {h: baseline_scores_for_home(home_data[h]) for h in cv_pool}
for h in cv_pool:
    dev_scores[h]["frozen_model"] = oof_by_home[h]

holdout_scores = {h: baseline_scores_for_home(home_data[h]) for h in holdout}
imputer, scaler, model = state["imputer"], state["scaler"], state["model"]
for h in holdout:
    d = home_data[h]
    X = d[feat_cols].values
    holdout_scores[h]["frozen_model"] = model.predict_proba(scaler.transform(imputer.transform(X)))[:, 1]

def per_home_stats(homes, scores_dict, method, thr):
    out = {}
    for h in homes:
        d = home_data[h]
        alert = consolidate_alerts(scores_dict[h][method], thr, cooldown=COOLDOWN)
        out[h] = event_level_eval(d, alert, horizon_min=HORIZON)
    return out

def aggregate(stats_subset, min_lead=None):
    tot_ep = sum(s["n_episodes"] for s in stats_subset)
    tot_false = sum(s["n_false"] for s in stats_subset)
    tot_min = sum(s["n_minutes"] for s in stats_subset)
    tot_hit = sum(s["n_hits"] for s in stats_subset)
    all_leads = [l for s in stats_subset for l in s["lead_times"]]
    sens = tot_hit / tot_ep if tot_ep else np.nan
    fa = tot_false / (tot_min / 1440.0) if tot_min else np.nan
    frac_advance = (sum(1 for l in all_leads if l >= min_lead) / tot_ep) if (min_lead is not None and tot_ep) else None
    med_lead = float(np.median(all_leads)) if all_leads else np.nan
    return sens, fa, med_lead, frac_advance

def bootstrap(homes, scores_dict, method, thr, min_lead=None):
    stats = per_home_stats(homes, scores_dict, method, thr)
    hh = list(stats.keys())
    n = len(hh)
    sens_s, fa_s, lead_s, adv_s = (np.empty(N_BOOT) for _ in range(4))
    for b in range(N_BOOT):
        pick = RNG.choice(hh, size=n, replace=True)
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

def eval_at_threshold(homes, scores_dict, method, thr):
    stats = per_home_stats(homes, scores_dict, method, thr)
    sens, fa, lead, _ = aggregate(list(stats.values()))
    return sens, fa, lead

def find_threshold_for_fa_budget(homes, scores_dict, method, lo, hi, target_fa=2.0, iters=18):
    best, best_diff = None, float("inf")
    for _ in range(iters):
        mid = (lo + hi) / 2.0
        sens, fa, lead = eval_at_threshold(homes, scores_dict, method, mid)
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

print("\n=== Dev pool, canonical threshold, OOF frozen model ===", flush=True)
r = bootstrap(cv_pool, dev_scores, "frozen_model", CANONICAL_THRESHOLD)
print(r, flush=True)
results["dev_pool_canonical_threshold"] = r

print("\n=== Dev pool, benchmark operating point (<=2 FA/day), thresholds selected ON DEV POOL ONLY ===", flush=True)
results["dev_pool_benchmark_operating_point"] = {}
results["holdout_benchmark_operating_point_devpool_thresholds"] = {}

r = bootstrap(cv_pool, dev_scores, "reactive_threshold", 35.0, min_lead=MIN_LEAD)
print("reactive_threshold (dev):", r, flush=True)
results["dev_pool_benchmark_operating_point"]["reactive_threshold"] = r
r_h = bootstrap(holdout, holdout_scores, "reactive_threshold", 35.0, min_lead=MIN_LEAD)
results["holdout_benchmark_operating_point_devpool_thresholds"]["reactive_threshold"] = r_h

for method in ["persistence", "moving_average_extrapolation", "linear_trend", "frozen_model"]:
    lo, hi = THRESH_RANGE[method]
    thr = find_threshold_for_fa_budget(cv_pool, dev_scores, method, lo, hi, target_fa=2.0)
    r = bootstrap(cv_pool, dev_scores, method, thr, min_lead=MIN_LEAD)
    print(method, "dev thr=", thr, r, flush=True)
    results["dev_pool_benchmark_operating_point"][method] = r

    r_h = bootstrap(holdout, holdout_scores, method, thr, min_lead=MIN_LEAD)
    print(method, "holdout @ dev-selected thr:", r_h, flush=True)
    results["holdout_benchmark_operating_point_devpool_thresholds"][method] = r_h

results["dev_pool_auroc"] = float(roc_auc_score(y_all, oof_prob))

with open(OUT_JSON, "w") as f:
    json.dump(results, f, indent=2, default=float)
print("saved", OUT_JSON)
