import sys, os, pickle
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lbnl_pipeline"))
import pandas as pd
from features_hourly import build_hourly_features_and_labels

PKL_IN = sys.argv[1]
PKL_OUT = sys.argv[2]

with open(PKL_IN, "rb") as f:
    state = pickle.load(f)
home_data = state["home_data"]
cv_pool = state["cv_pool"]

hourly_home_data = {}
feat_cols = None
for h in cv_pool:
    d = home_data[h][["time", "pm_in", "temp", "rh"]].copy()
    d = d.set_index("time").resample("1h").mean().reset_index()
    built, feat_cols = build_hourly_features_and_labels(d, threshold=35.0, sustain_hours=1, horizon_hours=3)
    hourly_home_data[h] = built
    print(f"home {h}: {len(built)} hourly rows, {int(built['onset'].sum())} episodes", flush=True)

with open(PKL_OUT, "wb") as f:
    pickle.dump({"hourly_home_data": hourly_home_data, "feature_cols": feat_cols, "cv_pool": cv_pool}, f)
print("total episodes:", sum(int(hourly_home_data[h]["onset"].sum()) for h in cv_pool))
