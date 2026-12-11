import numpy as np
import pandas as pd

def consolidate_alerts(score, threshold, cooldown=30):
    n = len(score)
    score = np.asarray(score, dtype=float)
    candidates = np.where(~np.isnan(score) & (score >= threshold))[0]
    alert = np.zeros(n, dtype=bool)
    last_alert = -10**9
    for t in candidates:
        if (t - last_alert) >= cooldown:
            alert[t] = True
            last_alert = t
    return alert


def event_level_eval(df, alert_bool, horizon_min=45):
    n = len(df)
    onset_idx = np.where(df["onset"].values)[0]
    alert_idx = np.where(alert_bool)[0]  # sorted ascending
    qualifying = df["is_qualifying_run"].values
    used = np.zeros(len(alert_idx), dtype=bool)

    n_hits = 0
    lead_times = []
    for o in onset_idx:
        lo = o - horizon_min
        left = np.searchsorted(alert_idx, lo, side="left")
        right = np.searchsorted(alert_idx, o, side="left")  # strict: alert must fire BEFORE onset, not at it
        found = None
        for j in range(left, right):
            if not used[j]:
                found = j
                break
        if found is not None:
            used[found] = True
            n_hits += 1
            lead_times.append(int(o - alert_idx[found]))

    n_false = int(np.sum((~used) & (~qualifying[alert_idx])))

    return dict(n_episodes=len(onset_idx), n_hits=n_hits, lead_times=lead_times,
                n_false=n_false, n_minutes=n)
