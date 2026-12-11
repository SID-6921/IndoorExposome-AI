import sys, os, pickle
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np

PKL = sys.argv[1]
with open(PKL, "rb") as f:
    state = pickle.load(f)
home_data = state["home_data"]
cv_pool = state["cv_pool"]
holdout = state["holdout"]
usable = sorted(cv_pool + holdout)

THRESHOLD = 35.0
regime = {}
regime_episodes = {}
excluded_from_regime = []
for h in usable:
    d = home_data[h]
    pm = d["pm_in"]
    nvalid = pm.notna().sum()
    if nvalid < 1000:  # House 021-style: too few readings for a stable p90
        excluded_from_regime.append((h, int(nvalid)))
        continue
    p90 = pm.quantile(0.90)
    regime[h] = "high" if p90 > THRESHOLD else "low"
    regime_episodes[h] = int(d["onset"].sum())

n_high = sum(1 for v in regime.values() if v == "high")
n_low = sum(1 for v in regime.values() if v == "low")
ep_high = sum(regime_episodes[h] for h in regime if regime[h] == "high")
ep_low = sum(regime_episodes[h] for h in regime if regime[h] == "low")

print("Total homes in LBNL release: 70")
print("Usable homes (indoor PM2.5 channel present and non-empty): 68")
print(f"Development (CV-pool) homes: {len(cv_pool)}")
print(f"Holdout homes: {len(holdout)}")
print(f"Homes classified for regime (p90 estimable): {len(regime)}")
print(f"Homes excluded from regime classification only: {excluded_from_regime}")
print(f"High-baseline homes: {n_high}, qualifying episodes: {ep_high}")
print(f"Low-baseline homes: {n_low}, qualifying episodes: {ep_low}")
