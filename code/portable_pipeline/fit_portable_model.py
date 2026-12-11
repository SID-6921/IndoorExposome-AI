import sys, os, pickle
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lbnl_pipeline"))
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from evaluate import consolidate_alerts, event_level_eval

PKL_IN = sys.argv[1]
PKL_OUT = sys.argv[2]

with open(PKL_IN, "rb") as f:
    state = pickle.load(f)
hourly_home_data = state["hourly_home_data"]
feat_cols = state["feature_cols"]
cv_pool = state["cv_pool"]

full_df = pd.concat([hourly_home_data[h].assign(home_id=h) for h in cv_pool], ignore_index=True)
X_all = full_df[feat_cols].values
y_all = full_df["label"].values
groups = full_df["home_id"].values

# out-of-fold probabilities for threshold selection
gkf = GroupKFold(n_splits=5)
oof_prob = np.zeros(len(full_df))
for train_idx, test_idx in gkf.split(X_all, y_all, groups):
    imp = SimpleImputer(strategy="median").fit(X_all[train_idx])
    sc = StandardScaler().fit(imp.transform(X_all[train_idx]))
    m = LogisticRegression(max_iter=2000, class_weight="balanced").fit(sc.transform(imp.transform(X_all[train_idx])), y_all[train_idx])
    oof_prob[test_idx] = m.predict_proba(sc.transform(imp.transform(X_all[test_idx])))[:, 1]

full_df["oof_prob"] = oof_prob

def eval_at_threshold(thr):
    tot_ep = tot_hit = tot_false = tot_min = 0
    for h in cv_pool:
        d = hourly_home_data[h]
        prob = full_df.loc[full_df["home_id"] == h, "oof_prob"].values
        alert = consolidate_alerts(prob, thr, cooldown=3)
        res = event_level_eval(d, alert, horizon_min=3)
        tot_ep += res["n_episodes"]; tot_hit += res["n_hits"]
        tot_false += res["n_false"]; tot_min += res["n_minutes"]
    fa_per_homeday = tot_false / (tot_min / 24.0)
    sens = tot_hit / tot_ep if tot_ep else np.nan
    return fa_per_homeday, sens

lo, hi = 0.001, 0.999
best = None
for _ in range(20):
    mid = (lo + hi) / 2
    fa, sens = eval_at_threshold(mid)
    if best is None or abs(fa - 2.0) < abs(best[1] - 2.0):
        best = (mid, fa, sens)
    if fa > 2.0:
        lo = mid
    else:
        hi = mid
print("selected threshold, FA/day, sensitivity (OOF):", best)
THRESHOLD = best[0]

# final refit on full CV pool
imputer = SimpleImputer(strategy="median").fit(X_all)
scaler = StandardScaler().fit(imputer.transform(X_all))
model = LogisticRegression(max_iter=2000, class_weight="balanced").fit(scaler.transform(imputer.transform(X_all)), y_all)

with open(PKL_OUT, "wb") as f:
    pickle.dump({"imputer": imputer, "scaler": scaler, "model": model, "threshold": THRESHOLD, "feature_cols": feat_cols}, f)
print("saved portable model to", PKL_OUT)
