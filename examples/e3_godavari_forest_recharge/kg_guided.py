"""E3 (KG-guided). In the Godavari basin, do microwatersheds with more forest cover show better
groundwater recharge? Has this relationship changed over the past decade?

The KG already holds this claim as edge e027 (tree cover -> groundwater recharge) with sign
UNCLEAR: plantations transpire, natural forest helps infiltration. So the code does not run one
correlation; it estimates the edge's sign separately in each context the KG says changes how
recharge works, controls for the other inflows and outflows of storage, and does so for two
periods. The output is evidence about e027, by context.
Run:  python kg_guided.py --data /path/to/core-lens/data
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import numpy as np
import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity

from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
ap.add_argument("--basin", default="Godavari")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()

# [S1] The question is an edge already in the KG, with unknown sign.
e027 = kg.edge("e027", why="'does more forest mean better recharge' is this edge")

# [S2] How each end is observed. Recharge has no indicator of its own; it reaches the data
#      through the storage it fills (e088), observed as storage change per unit rainfall (o033).
kg.observed_by("tree_cover")             # o042 f_forest, o043 net_tree_frac, o044 tree_slope_pp
kg.observed_by("groundwater_recharge")   # none: a gap
kg.edge("e088", why="recharge is seen through the storage it fills")
kg.edge("o033", why="storage change divided by rainfall removes rainfall's direct effect (e002)")

# [S3] Everything else that changes storage is a confounder to control or stratify on.
for e in kg.into("groundwater_storage") + kg.into("groundwater_recharge"):
    pass  # e007 extraction, e009 ET, e002 rainfall, e003 variability (hard rock), e015 canal seepage
kg.edge("e006", why="extraction is observed through cropping intensity, where no canal")
print("[not in KG] terrain -> recharge: forests sit on hills, so hill share is added as a control and flagged")

# [S4] Contexts named on those edges become strata: aquifer (e003, e010, e089) and canal (e006, e009, e015).
aoi = AoI(args.data, **kg.scope_kwargs(basin=args.basin))
static = aoi.mws.static.df()
annual = aoi.mws.between("2013-01-01", "2022-12-31").annual.df()
WINDOWS = {"2013-17": (2013, 2017), "2018-22": (2018, 2022)}
IND = ["f_forest", "dg_share", "ci_mean", "irr_share", "f_hill", "f_plain", "aquifer_class", "soge_class", "n_canals", "rain_norm"]

# [S5] The same KG indicators for each period.
tabs = {}
for w, (a, b) in WINDOWS.items():
    t = kg.indicator_table(annual.filter(pl.col("year").is_between(a, b)), static, IND, why=f"period {w}")
    tabs[w] = kg.add_contexts(t, dims=("aquifer", "canal", "rainfall", "terrain"))
kg.caveats("o033")


def partial_spearman(df: pl.DataFrame, x: str, y: str, controls: list[str]) -> tuple[float | None, int]:
    """Spearman correlation of x and y after removing a linear effect of the controls (on ranks)."""
    d = df.select([x, y, *controls]).drop_nulls().drop_nans()
    if d.height < 8:
        return None, d.height
    r = {c: d[c].rank().to_numpy().astype(float) for c in d.columns}
    Z = np.column_stack([np.ones(d.height)] + [r[c] for c in controls])
    res = lambda v: v - Z @ np.linalg.lstsq(Z, v, rcond=None)[0]
    rx, ry = res(r[x]), res(r[y])
    return float(np.corrcoef(rx, ry)[0, 1]), d.height


# [S6] Estimate e027 in each stratum: forest share vs rainfall-normalised storage change,
#      controlling for cropping intensity (extraction, e006) and hill share (not in KG).
rows = []
for w, t in tabs.items():
    for (aq, cn), g in t.group_by(["ctx_aquifer", "ctx_canal"]):
        r, n = partial_spearman(g, "f_forest", "dg_share", ["ci_mean", "f_hill"])
        rows.append({"period": w, "aquifer": aq, "canal": cn, "n": n, "partial_r": r})
est = pl.DataFrame(rows).sort("aquifer", "canal", "period")
print(est)

# [S7] Has it changed? Compare the two periods stratum by stratum, and relate the change in
#      forest share to the change in storage within each micro-watershed.
both = tabs["2013-17"].join(tabs["2018-22"], on="mws_id", suffix="_late")
both = both.with_columns((pl.col("f_forest_late") - pl.col("f_forest")).alias("d_forest"),
                         (pl.col("dg_share_late") - pl.col("dg_share")).alias("d_dg_share"),
                         (pl.col("ci_mean_late") - pl.col("ci_mean")).alias("d_ci"))
for (aq,), g in both.group_by(["ctx_aquifer"]):
    r, n = partial_spearman(g, "d_forest", "d_dg_share", ["d_ci"])
    print(f"Within-place change, aquifer={aq}: partial r={r if r is None else round(r, 3)} (n={n})")

# [S8] Read as evidence about e027, by context. The KG sign is unclear, so this is not a check
#      against the KG: a consistent sign within a context is what would let the edge be split.
for row in est.iter_rows(named=True):
    kg.check_sign(row["partial_r"], e027, label=f"e027 in {row['aquifer']}, {row['canal']}, {row['period']}")
print("\nKG elements this answer relied on:")
print(kg.report())
