import sys, os, pickle
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

from features import load_home, build_features_and_labels
from evaluate import consolidate_alerts, event_level_eval

IAQ_DIR = sys.argv[1]
STATE_DIR = sys.argv[2]
OUT_PKL = sys.argv[3]

ALL_HOMES = [1,3,4,5,6,7,8,9,10,11,13,15,16,17,19,21,24,25,26,27,28,29,30,31,32,34,37,38,39,40,41,42,44,45,46,47,48,49,50,52,53,55,58,59,63,65,66,68,101,102,104,105,106,107,109,110,112,113,114,115,116,117,121,122,123,124,125,127,128,130]
USABLE = sorted([h for h in ALL_HOMES if h not in (6, 41)])
HOLDOUT = sorted([7, 8, 13, 17, 25, 40, 59, 101, 116, 122])
CV_POOL = sorted([h for h in USABLE if h not in HOLDOUT])
assert len(USABLE) == 68 and len(HOLDOUT) == 10 and len(CV_POOL) == 58

print("Building features for all 68 usable homes...", flush=True)
home_data = {}
feat_cols = None
for h in USABLE:
    raw = load_home(h, IAQ_DIR, STATE_DIR)
    built, feat_cols = build_features_and_labels(raw, threshold=35.0, sustain_min=15, horizon_min=45)
    home_data[h] = built
    print(f"  home {h}: {len(built)} rows, {int(built['onset'].sum())} episodes", flush=True)

print("\nTotal episodes, CV pool (58 homes):", sum(int(home_data[h]["onset"].sum()) for h in CV_POOL))
print("Total episodes, holdout (10 homes):", sum(int(home_data[h]["onset"].sum()) for h in HOLDOUT))

train_df = pd.concat([home_data[h] for h in CV_POOL], ignore_index=True)
X_train = train_df[feat_cols].values
y_train = train_df["label"].values

imputer = SimpleImputer(strategy="median")
scaler = StandardScaler()
X_train_imp = imputer.fit_transform(X_train)
X_train_scaled = scaler.fit_transform(X_train_imp)

model = LogisticRegression(max_iter=2000, class_weight="balanced")
model.fit(X_train_scaled, y_train)
print("Model fit done. n_train_rows:", len(train_df), "positive rate:", y_train.mean())

with open(OUT_PKL, "wb") as f:
    pickle.dump({
        "home_data": home_data, "feature_cols": feat_cols,
        "cv_pool": CV_POOL, "holdout": HOLDOUT,
        "imputer": imputer, "scaler": scaler, "model": model,
    }, f)
print("Saved pipeline state to", OUT_PKL)

THRESHOLD = 0.8711552648952829
COOLDOWN = 30
HORIZON = 45

def eval_cohort(homes):
    total_episodes = total_hits = total_false = total_minutes = 0
    all_leads = []
    for h in homes:
        d = home_data[h]
        X = d[feat_cols].values
        X_imp = imputer.transform(X)
        X_scaled = scaler.transform(X_imp)
        prob = model.predict_proba(X_scaled)[:, 1]
        alert_bool = consolidate_alerts(prob, THRESHOLD, cooldown=COOLDOWN)
        res = event_level_eval(d, alert_bool, horizon_min=HORIZON)
        total_episodes += res["n_episodes"]; total_hits += res["n_hits"]
        total_false += res["n_false"]; total_minutes += res["n_minutes"]
        all_leads.extend(res["lead_times"])
    sensitivity = total_hits / total_episodes if total_episodes else float("nan")
    fa_per_homeday = total_false / (total_minutes / 1440.0)
    median_lead = np.median(all_leads) if all_leads else float("nan")
    return dict(sensitivity=round(sensitivity*100,1), fa_per_homeday=round(fa_per_homeday,2),
                median_lead=median_lead, n_episodes=total_episodes, n_hits=total_hits, n_false=total_false)

print("\n--- NEW HOLDOUT (10 homes) [not identical to original sealed holdout] ---")
print(eval_cohort(HOLDOUT))
print("\n--- CV POOL (58 homes) ---")
print(eval_cohort(CV_POOL))
