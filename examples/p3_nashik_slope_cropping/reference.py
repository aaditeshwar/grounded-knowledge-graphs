"""P3 (data only). Cropping intensity on steeper versus gentler terrain, with a permutation test."""
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd

# [S1] slope share and cropping intensity per micro-watershed
t = cd.table("Nashik")
cd.need(t, "f_sloping", "ci_mean", "ctx_terrain")
t = t.drop_nulls(["f_sloping", "ci_mean"])

# [S2] groups: top and bottom thirds of the sloping-land share
lo, hi = t["f_sloping"].quantile(1 / 3), t["f_sloping"].quantile(2 / 3)
g = t.with_columns(pl.when(pl.col("f_sloping") >= hi).then(pl.lit("steeper")).when(pl.col("f_sloping") <= lo)
                   .then(pl.lit("gentler")).otherwise(None).alias("slope_group")).drop_nulls("slope_group")
print(f"sloping-land share: gentler <= {lo:.2f}, steeper >= {hi:.2f}")
print(g.group_by("slope_group").agg(pl.len().alias("n"), pl.col("ci_mean").mean().alias("mean_ci"),
                                    pl.col("ci_mean").median().alias("median_ci")).sort("slope_group"))

# [S3] two-sided permutation test of the difference in means (standard library only)
a = g.filter(pl.col("slope_group") == "steeper")["ci_mean"].to_list()
b = g.filter(pl.col("slope_group") == "gentler")["ci_mean"].to_list()
obs = sum(a) / len(a) - sum(b) / len(b)
pool, rng, n_perm, extreme = a + b, random.Random(0), 5000, 0
for _ in range(n_perm):
    rng.shuffle(pool)
    d = sum(pool[:len(a)]) / len(a) - sum(pool[len(a):]) / len(b)
    extreme += abs(d) >= abs(obs)
print(f"difference in mean cropping intensity (steeper - gentler): {obs:.3f}; permutation p = {(extreme + 1) / (n_perm + 1):.4f}")
print("By SEFT's terrain context as a check:")
print(t.group_by("ctx_terrain").agg(pl.len().alias("n"), pl.col("ci_mean").mean().alias("mean_ci")).sort("ctx_terrain"))
