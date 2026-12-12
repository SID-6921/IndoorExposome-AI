import sys, os, pickle, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "lbnl_pipeline"))
import numpy as np
from sklearn.metrics import roc_auc_score
from sklearn.linear_model import LogisticRegression
from multiprocessing import Pool, cpu_count

MODEL_PKL = sys.argv[1]
HOME100_PKL = sys.argv[2]
N_BOOT = 2000
N_WORKERS = min(28, cpu_count())

_PER_HOME_PROB = None
_PER_HOME_LABEL = None
_HOMES = None

def _init_worker(per_home_prob, per_home_label, homes):
    global _PER_HOME_PROB, _PER_HOME_LABEL, _HOMES
    _PER_HOME_PROB = per_home_prob
    _PER_HOME_LABEL = per_home_label
    _HOMES = homes

def _one_bootstrap(seed):
    rng = np.random.default_rng(seed)
    pick = rng.choice(_HOMES, size=len(_HOMES), replace=True)
    p = np.concatenate([_PER_HOME_PROB[h] for h in pick])
    y = np.concatenate([_PER_HOME_LABEL[h] for h in pick])
    if len(np.unique(y)) < 2:
        return float("nan")
    return roc_auc_score(y, p)

def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

if __name__ == "__main__":
    with open(MODEL_PKL, "rb") as f:
        mstate = pickle.load(f)
    imputer, scaler, model, feat_cols, THRESHOLD = (
        mstate["imputer"], mstate["scaler"], mstate["model"], mstate["feature_cols"], mstate["threshold"])

    with open(HOME100_PKL, "rb") as f:
        hstate = pickle.load(f)
    home_data = hstate["home_data"]

    per_home_prob = {}
    per_home_label = {}
    for h, d in home_data.items():
        X = d[feat_cols].values
        prob = model.predict_proba(scaler.transform(imputer.transform(X)))[:, 1]
        per_home_prob[h] = prob
        per_home_label[h] = d["label"].values

    all_prob = np.concatenate(list(per_home_prob.values()))
    all_label = np.concatenate(list(per_home_label.values()))
    point_auroc = roc_auc_score(all_label, all_prob)

    homes = list(home_data.keys())
    seeds = list(range(N_BOOT))

    print(f"Running {N_BOOT} bootstrap iterations across {N_WORKERS} workers...", flush=True)
    with Pool(N_WORKERS, initializer=_init_worker, initargs=(per_home_prob, per_home_label, homes)) as pool:
        boot_auroc = np.array(pool.map(_one_bootstrap, seeds, chunksize=20))

    slope_lr = LogisticRegression()
    slope_lr.fit(logit(all_prob).reshape(-1, 1), all_label)

    out = dict(
        auroc=float(point_auroc),
        auroc_ci=[float(np.nanpercentile(boot_auroc, 2.5)), float(np.nanpercentile(boot_auroc, 97.5))],
        calibration_slope=float(slope_lr.coef_[0][0]),
        calibration_intercept=float(slope_lr.intercept_[0]),
        canonical_threshold=THRESHOLD,
    )
    print(json.dumps(out, indent=2))
    with open(sys.argv[3], "w") as f:
        json.dump(out, f, indent=2)
