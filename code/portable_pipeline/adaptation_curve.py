import sys, os, pickle, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lbnl_pipeline"))
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from evaluate import consolidate_alerts, event_level_eval

MODEL_PKL = sys.argv[1]
HOME100_PKL = sys.argv[2]
OUT_JSON = sys.argv[3]

EVAL_WINDOW_DAYS = 30
BUDGETS = [0, 7, 14, 30, 60, 90]
HORIZON = 3
COOLDOWN = 3

with open(MODEL_PKL, "rb") as f:
    mstate = pickle.load(f)
imputer, scaler, model, feat_cols, DECISION_THR = (
    mstate["imputer"], mstate["scaler"], mstate["model"], mstate["feature_cols"], mstate["threshold"])

with open(HOME100_PKL, "rb") as f:
    hstate = pickle.load(f)
home_data = hstate["home_data"]

# precompute raw model probability for every home, every hour
raw_prob = {}
for h, d in home_data.items():
    X = d[feat_cols].values
    raw_prob[h] = model.predict_proba(scaler.transform(imputer.transform(X)))[:, 1]

def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def fit_platt(logits, labels):
    if len(np.unique(labels)) < 2:
        return None
    lr = LogisticRegression()
    lr.fit(logits.reshape(-1, 1), labels)
    return lr

results = {}
for budget in BUDGETS:
    adapt_hours = budget * 24
    eval_hours = EVAL_WINDOW_DAYS * 24

    all_eval_prob, all_eval_label = [], []
    n_valid_fit = 0
    n_eligible = 0
    tot_ep = tot_hit = tot_false = tot_min = 0

    for h, d in home_data.items():
        n = len(d)
        if n < adapt_hours + eval_hours:
            continue
        n_eligible += 1
        eval_d = d.iloc[adapt_hours: adapt_hours + eval_hours].reset_index(drop=True)
        eval_raw = raw_prob[h][adapt_hours: adapt_hours + eval_hours]

        if budget == 0:
            eval_calib = eval_raw
        else:
            adapt_d = d.iloc[0: adapt_hours]
            adapt_raw = raw_prob[h][0: adapt_hours]
            platt = fit_platt(logit(adapt_raw), adapt_d["label"].values)
            if platt is None:
                eval_calib = eval_raw  # fallback: no valid fit, use raw
            else:
                n_valid_fit += 1
                eval_calib = platt.predict_proba(logit(eval_raw).reshape(-1, 1))[:, 1]

        all_eval_prob.append(eval_calib)
        all_eval_label.append(eval_d["label"].values)

        alert = consolidate_alerts(eval_calib, DECISION_THR, cooldown=COOLDOWN)
        res = event_level_eval(eval_d, alert, horizon_min=HORIZON)
        tot_ep += res["n_episodes"]; tot_hit += res["n_hits"]
        tot_false += res["n_false"]; tot_min += res["n_minutes"]

    prob_cat = np.concatenate(all_eval_prob)
    label_cat = np.concatenate(all_eval_label)

    # calibration slope/intercept: logistic regression of label on logit(prob)
    slope_lr = LogisticRegression()
    try:
        slope_lr.fit(logit(prob_cat).reshape(-1, 1), label_cat)
        slope = float(slope_lr.coef_[0][0])
        intercept = float(slope_lr.intercept_[0])
    except Exception:
        slope, intercept = float("nan"), float("nan")

    brier = float(brier_score_loss(label_cat, prob_cat))
    sens = tot_hit / tot_ep if tot_ep else float("nan")
    fa = tot_false / (tot_min / 24.0) if tot_min else float("nan")

    results[budget] = dict(
        n_eligible_homes=n_eligible, n_valid_platt_fit=n_valid_fit,
        calibration_slope=slope, calibration_intercept=intercept, brier_score=brier,
        detection_sensitivity=sens, fa_per_homeday=fa,
        n_episodes=tot_ep, n_hits=tot_hit,
    )
    print(f"budget={budget}d: {results[budget]}", flush=True)

with open(OUT_JSON, "w") as f:
    json.dump(results, f, indent=2, default=float)
print("saved to", OUT_JSON)
