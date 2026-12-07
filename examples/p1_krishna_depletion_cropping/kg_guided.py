"""P1 (KG-guided). Groundwater depletion and cropping intensity across micro-watersheds of the Krishna basin:
strength and significance, with the KG's path and the context that switches it."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import numpy as np
import polars as pl
import coredata as cd
from kglens import KG

kg = KG(verbose=False)
QUERY = ("Is there a relationship between groundwater depletion and cropping intensity across microwatersheds in the "
         "Krishna basin? Report the strength and significance of the relationship.")

# [S1] the KG: how cropping intensity reaches storage, and how each is measured
for p in kg.paths("cropping_intensity", "groundwater_storage", max_hops=3)[:3]:
    print("path:", " -> ".join(f"{e['id']}({e['sign']})" for e in p), "sign", kg.path_sign(p))
kg.edge("e009", why="ET above rain draws on storage only without canal import: test by canal class")
print("measures: depletion = dg_share (o033: share of rainfall; negative = loss), dg_neg_frac; cropping = ci_mean (o020)")

# [S2] the data
t = cd.table("Krishna")
cd.need(t, "dg_share", "dg_neg_frac", "ci_mean", "ctx_canal", "ctx_aquifer")
d = t.select("mws_id", "dg_share", "dg_neg_frac", "ci_mean", "ctx_canal", "ctx_aquifer").drop_nulls(["dg_share", "ci_mean"])
print(f"{d.height} micro-watersheds")


def spearman(x: np.ndarray, y: np.ndarray, perms: int = 2000, seed: int = 0) -> tuple[float, float]:
    """Rank correlation and a two-sided permutation p-value (no scipy needed)."""
    rx, ry = np.argsort(np.argsort(x)), np.argsort(np.argsort(y))
    r = float(np.corrcoef(rx, ry)[0, 1])
    rng = np.random.default_rng(seed)
    null = np.array([np.corrcoef(rx, rng.permutation(ry))[0, 1] for _ in range(perms)])
    return r, float((np.sum(np.abs(null) >= abs(r)) + 1) / (perms + 1))


# [S3] strength and significance, overall and within the context classes that switch e009
rows = []
for name, g in [("all", d)] + [(f"canal={k}", d.filter(pl.col("ctx_canal") == k)) for k in d["ctx_canal"].drop_nulls().unique().sort()]:
    if g.height < 10:
        rows.append({"group": name, "n": g.height, "spearman": None, "p": None})
        continue
    r, pv = spearman(g["ci_mean"].to_numpy(), g["dg_share"].to_numpy())
    rows.append({"group": name, "n": g.height, "spearman": round(r, 3), "p": round(pv, 4)})
print("\nci_mean vs dg_share (expected sign: negative, more cropping -> more depletion):")
print(pl.DataFrame(rows))
print("Note: an association across micro-watersheds; terrain and rainfall drive both (KG confounders), so it is not a causal estimate.")
