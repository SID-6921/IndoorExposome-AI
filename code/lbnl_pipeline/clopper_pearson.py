import sys, json
from scipy.stats import beta

def cp_interval(k, n, alpha=0.05):
    if n == 0:
        return (float("nan"), float("nan"))
    lo = 0.0 if k == 0 else beta.ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k == n else beta.ppf(1 - alpha / 2, k + 1, n - k)
    return (float(lo), float(hi))

with open(sys.argv[1]) as f:
    data = json.load(f)

n = 7  # holdout episode count
print("=== Clopper-Pearson exact 95% CIs, 7-episode holdout ===\n")

if "canonical_benchmark_holdout_frozen_model" in data:
    print("-- canonical threshold (frozen_model) --")
    k_sens = data["canonical_benchmark_holdout_frozen_model"]["n_hits"]
    lo, hi = cp_interval(k_sens, n)
    print(f"sensitivity {k_sens}/{n} = {k_sens/n:.3f}, CP 95% CI [{lo:.3f}, {hi:.3f}]")

if "holdout_benchmark_operating_point_devpool_thresholds" in data:
    print("\n-- benchmark operating point, dev-pool-selected thresholds --")
    table = data["holdout_benchmark_operating_point_devpool_thresholds"]
    for method, r in table.items():
        k_sens = r["n_hits"]
        lo, hi = cp_interval(k_sens, n)
        print(f"{method}: sensitivity {k_sens}/{n} = {k_sens/n:.3f}, CP 95% CI [{lo:.3f}, {hi:.3f}]")
        if "frac_advance_ge_minlead" in r:
            k_adv = round(r["frac_advance_ge_minlead"] * r["n_episodes"])
            lo2, hi2 = cp_interval(k_adv, n)
            print(f"  >=15min advance {k_adv}/{n} = {k_adv/n:.3f}, CP 95% CI [{lo2:.3f}, {hi2:.3f}]")
