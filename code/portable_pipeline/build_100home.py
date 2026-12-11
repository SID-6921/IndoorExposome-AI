import sys, os, pickle, glob
sys.path.insert(0, os.path.dirname(__file__))
import pandas as pd
from features_hourly import build_hourly_features_and_labels

DATA_DIR = sys.argv[1]
PKL_OUT = sys.argv[2]

files = sorted(glob.glob(os.path.join(DATA_DIR, "*.csv")))
assert len(files) == 100, len(files)

home_data = {}
feat_cols = None
for f in files:
    df = pd.read_csv(f, usecols=["date_time", "pm25", "temperature", "humidity"])
    df["time"] = pd.to_datetime(df["date_time"])
    df = df.drop_duplicates(subset="time").sort_values("time").reset_index(drop=True)
    d = pd.DataFrame({"time": df["time"], "pm_in": df["pm25"], "temp": df["temperature"], "rh": df["humidity"]})
    built, feat_cols = build_hourly_features_and_labels(d, threshold=35.0, sustain_hours=1, horizon_hours=3)
    home_id = os.path.splitext(os.path.basename(f))[0]
    home_data[home_id] = built

with open(PKL_OUT, "wb") as f:
    pickle.dump({"home_data": home_data, "feature_cols": feat_cols}, f)
print("homes:", len(home_data))
print("total episodes:", sum(int(home_data[h]["onset"].sum()) for h in home_data))
