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
from core_lens.base.namespaces.stats import AnomalyTsMethod, ChangeMethod, CorrelateMethod, SimilarityMethod, TestMethod
from core_lens.entities import MWSEntity

from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
ap.add_argument("--basin", default="Godavari")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()
QUERY = "In the Godavari basin, do microwatersheds with more forest cover show better groundwater recharge?"

# [S1] The question is an edge already in the KG. kg.suggest() proposes tree_cover and
#      groundwater_recharge from the query; the chosen ids are still written out explicitly
#      below, so that the trace can be checked. The one-hop path between them is edge e027,
#      whose sign is unclear (plantations transpire, natural forest helps infiltration).
kg.suggest(QUERY, k=4)
X, Y = "tree_cover", "groundwater_recharge"
assert [p[0]["id"] for p in kg.paths(X, Y, max_hops=1)] == ["e027"]
e027 = kg.edge("e027", why="'does more forest mean better recharge' is this edge")

# [S2] How each end is observed. Recharge has no indicator of its own; it reaches the data
#      through the storage it fills (e088), observed as storage change per unit rainfall (o033).
kg.observed_by(X)                        # o042 f_forest, o043 net_tree_frac, o044 tree_slope_pp
kg.observed_by(Y)                        # none: a gap
kg.edge("e088", why="recharge is seen through the storage it fills")
kg.edge("o033", why="storage change divided by rainfall removes rainfall's direct effect (e002)")

# [S3] Everything else that changes storage is a confounder. Walk two hops upstream of storage
#      (mechanism and accumulation edges) and keep what has an indicator: cropping intensity
#      drives extraction where there is no canal (e006), observed by ci_mean (o020).
conf = kg.upstream("groundwater_storage", hops=2, edge_kinds=("mechanism", "accumulation"))
conf.show()
conf.cite("other inflows and outflows of storage: control or stratify")
assert "e006" in conf.edges and "ci_mean" in conf.indicator_ids()
CONTROLS = ["ci_mean", "f_hill"]
print("[not in KG] terrain -> recharge: forests sit on hills, so hill share is added as a control and flagged")

# [S4] Contexts named on those edges become strata: aquifer (e003, e010) and canal (e006, e009, e015).
dims = conf.context_dims()
aoi = AoI(args.data, **kg.scope_kwargs(basin=args.basin))
static = aoi.mws.static.df()
WINDOWS = {"2013-17": (2013, 2017), "2018-22": (2018, 2022)}
IND = ["f_forest", "dg_share", "ci_mean", "f_hill"] + kg.context_inputs(dims)

# [S5] The same KG indicators for each period, from CoRE Lens's annual data for that period.
tabs, results = {}, {}
for w, (a, b) in WINDOWS.items():
    results[w] = aoi.mws.between(f"{a}-01-01", f"{b}-12-31").annual
    t = kg.indicator_table(results[w].df(), static, IND, why=f"period {w}")
    tabs[w] = kg.add_contexts(t, dims=dims).with_columns(pl.concat_str(
        [pl.col(f"ctx_{d}").fill_null("?") for d in dims], separator="/").alias("stratum"))
kg.caveats("o033")


def residual_ranks(df: pl.DataFrame, cols: list[str], controls: list[str], by: str) -> pl.DataFrame:
    """Within each stratum, ranks of cols with a linear effect of the controls' ranks removed
    (CoRE Lens's correlate has no controls: CORE_LENS_ISSUES.md, I6)."""
    out = []
    for g in df.drop_nulls([*cols, *controls]).partition_by(by):
        if g.height < 8:
            continue
        Z = np.column_stack([np.ones(g.height)] + [g[c].rank().to_numpy().astype(float) for c in controls])
        res = {f"{c}_res": (v := g[c].rank().to_numpy().astype(float)) - Z @ np.linalg.lstsq(Z, v, rcond=None)[0] for c in cols}
        out.append(g.with_columns([pl.Series(k, v) for k, v in res.items()]))
    return pl.concat(out) if out else df.head(0).with_columns([pl.lit(None, pl.Float64).alias(f"{c}_res") for c in cols])


# [S6] Estimate e027 in each stratum with CoRE Lens: correlation of forest share with
#      rainfall-normalised storage change, after removing cropping intensity (e006) and hill
#      share (not in KG); one correlation per stratum (group_by).
rows = []
for w, t in tabs.items():
    r = residual_ranks(t, ["f_forest", "dg_share"], CONTROLS, "stratum")
    if r.height:
        c = kg.as_result(r, results[w]).stats.correlate(["f_forest_res", "dg_share_res"], method=CorrelateMethod.PEARSON,
                                                         group_by="stratum", min_obs=8).df()
        rows += [{"period": w, **x} for x in c.iter_rows(named=True)]
est = pl.DataFrame(rows) if rows else pl.DataFrame({"period": [], "stratum": [], "correlation": [], "p_value": [], "n_obs": []})
print(est.sort("stratum", "period"))

# [S7] Has it changed? CoRE Lens's trend (change, TREND) gives each micro-watershed's slope of
#      tree area and of storage change over the decade; correlate the two slopes in each aquifer
#      class. The KG says hard rock and alluvium recharge differently (e003, e010).
decade = aoi.mws.between("2013-01-01", "2022-12-31").annual
tree_col = kg.field_column("lulc.tree_forest_area", decade.columns)
dg_col = kg.column("dg_mean", decade)
slopes = (decade.stats.change(tree_col, 2013, 2022, method=ChangeMethod.TREND).df().select("mws_id", pl.col("slope").alias("tree_slope"))
          .join(decade.stats.change(dg_col, 2013, 2022, method=ChangeMethod.TREND).df().select("mws_id", pl.col("slope").alias("dg_slope")), on="mws_id")
          .join(tabs["2018-22"].select("mws_id", "ctx_aquifer"), on="mws_id"))
print(kg.as_result(slopes, decade).stats.correlate(["tree_slope", "dg_slope"], method=CorrelateMethod.SPEARMAN,
                                                   group_by="ctx_aquifer", min_obs=8).df())

# [S8] Read as evidence about e027, by context. The KG sign is unclear, so this is not a check
#      against the KG: a consistent sign within a context is what would let the edge be split.
for row in est.iter_rows(named=True):
    kg.check_sign(row["correlation"], e027, label=f"e027 in {row['stratum']}, {row['period']}")
print("\nKG elements this answer relied on:")
print(kg.report())
