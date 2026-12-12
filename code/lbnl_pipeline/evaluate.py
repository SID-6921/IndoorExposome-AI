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


def match_alerts_to_onsets(onset_idx, alert_idx, horizon):
    """Shared matching core, used by every report in this project.

    An alert counts for an onset only if it fires strictly before that onset
    (alert_time < onset_time), within `horizon` steps of look-back, and only
    if that alert has not already been credited to an earlier onset.

    Returns: dict {onset_idx -> credited_alert_idx}, set of used alert indices.
    """
    onset_idx = np.asarray(onset_idx)
    alert_idx = np.asarray(alert_idx)  # must be sorted ascending
    used = np.zeros(len(alert_idx), dtype=bool)
    credited = {}
    for o in onset_idx:
        lo = o - horizon
        left = np.searchsorted(alert_idx, lo, side="left")
        right = np.searchsorted(alert_idx, o, side="left")  # strict: before onset, not at it
        found = None
        for j in range(left, right):
            if not used[j]:
                found = j
                break
        if found is not None:
            used[found] = True
            credited[int(o)] = int(alert_idx[found])
    used_alert_values = set(alert_idx[used].tolist())
    return credited, used_alert_values


def event_level_eval(df, alert_bool, horizon_min=45):
    n = len(df)
    onset_idx = np.where(df["onset"].values)[0]
    alert_idx = np.where(alert_bool)[0]
    qualifying = df["is_qualifying_run"].values

    credited, used_alert_values = match_alerts_to_onsets(onset_idx, alert_idx, horizon_min)

    n_hits = len(credited)
    lead_times = [int(o - a) for o, a in credited.items()]
    n_false = int(sum(1 for a in alert_idx if a not in used_alert_values and not qualifying[a]))

    return dict(n_episodes=len(onset_idx), n_hits=n_hits, lead_times=lead_times,
                n_false=n_false, n_minutes=n)
