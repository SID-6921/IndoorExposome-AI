import sys, os, pickle, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "lbnl_pipeline"))
import numpy as np
from evaluate import consolidate_alerts

C0 = 35.0

def per_episode_exposure(d, alert_bool, interval, horizon):
    """d: home_data df with 'onset','is_qualifying_run','pm_in' columns.
    Returns list of dicts: {E, detected}"""
    pm = d["pm_in"].values
    above_excess = np.clip(pm - C0, 0, None)
    qualifying = d["is_qualifying_run"].values
    onset_idx = np.where(d["onset"].values)[0]
    alert_idx = np.where(alert_bool)[0]

    # identify each qualifying run's [start, end] span for integration
    n = len(d)
    run_id = np.cumsum(qualifying != np.r_[False, qualifying[:-1]])
    episodes = []
    used_alerts = set()
    for o in onset_idx:
        rid = run_id[o]
        span = np.where((run_id == rid) & qualifying)[0]
        start, end = span.min(), span.max()
        E = above_excess[start:end+1].sum() * interval

        lo = o - horizon
        cand = alert_idx[(alert_idx >= lo) & (alert_idx < o)]
        cand = [a for a in cand if a not in used_alerts]
        detected = len(cand) > 0
        if detected:
            used_alerts.add(min(cand))
        episodes.append({"E": float(E), "detected": bool(detected)})
    return episodes

def summarize(all_episodes, unit_label):
    Es = np.array([e["E"] for e in all_episodes])
    det = np.array([e["detected"] for e in all_episodes])
    out = {}
    out["n_episodes"] = len(Es)
    out["n_detected"] = int(det.sum())
    out["overall_detection_rate"] = float(det.mean())
    for label, mask in [("detected", det), ("missed", ~det)]:
        sub = Es[mask]
        if len(sub) == 0:
            out[label] = None
            continue
        out[label] = dict(n=len(sub), median=float(np.median(sub)),
                           q1=float(np.percentile(sub, 25)), q3=float(np.percentile(sub, 75)))
    # tertiles by E (low/mid/high), detection rate within each
    terts = np.percentile(Es, [33.33, 66.67])
    tert_labels = np.where(Es <= terts[0], "low", np.where(Es <= terts[1], "mid", "high"))
    out["by_tertile"] = {}
    for t in ["low", "mid", "high"]:
        m = tert_labels == t
        out["by_tertile"][t] = dict(n=int(m.sum()), detection_rate=float(det[m].mean()) if m.sum() else None,
                                     E_range=[float(Es[m].min()), float(Es[m].max())] if m.sum() else None)
    out["unit"] = unit_label
    return out

if __name__ == "__main__":
    mode = sys.argv[1]  # "lbnl" or "home100"
    if mode == "lbnl":
        with open(sys.argv[2], "rb") as f:
            state = pickle.load(f)
        home_data, feat_cols = state["home_data"], state["feature_cols"]
        imputer, scaler, model = state["imputer"], state["scaler"], state["model"]
        homes = state["cv_pool"] + state["holdout"]
        THRESHOLD, COOLDOWN, HORIZON, INTERVAL = 0.8711552648952829, 30, 45, 1.0  # minutes
        all_ep = []
        for h in homes:
            d = home_data[h]
            prob = model.predict_proba(scaler.transform(imputer.transform(d[feat_cols].values)))[:, 1]
            alert = consolidate_alerts(prob, THRESHOLD, cooldown=COOLDOWN)
            all_ep.extend(per_episode_exposure(d, alert, INTERVAL, HORIZON))
        summary = summarize(all_ep, "ug/m3 * minutes")
    else:
        with open(sys.argv[2], "rb") as f:
            mstate = pickle.load(f)
        imputer, scaler, model, feat_cols, THRESHOLD = (mstate["imputer"], mstate["scaler"], mstate["model"],
                                                          mstate["feature_cols"], mstate["threshold"])
        with open(sys.argv[3], "rb") as f:
            hstate = pickle.load(f)
        home_data = hstate["home_data"]
        COOLDOWN, HORIZON, INTERVAL = 3, 3, 1.0  # hours
        all_ep = []
        for h, d in home_data.items():
            prob = model.predict_proba(scaler.transform(imputer.transform(d[feat_cols].values)))[:, 1]
            alert = consolidate_alerts(prob, THRESHOLD, cooldown=COOLDOWN)
            all_ep.extend(per_episode_exposure(d, alert, INTERVAL, HORIZON))
        summary = summarize(all_ep, "ug/m3 * hours")

    out_path = sys.argv[-1]
    with open(out_path, "w") as f:
        json.dump(summary, f, indent=2, default=float)
    print(json.dumps(summary, indent=2, default=float))
