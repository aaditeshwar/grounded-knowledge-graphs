"""E3 (KG-guided). Forest cover vs recharge on a .data() snapshot."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from coredata import for_place, mws_table, pearson
from kglens import KG

kg = KG()
QUERY = "In the Godavari basin, do microwatersheds with more forest cover show better groundwater recharge?"
table, note = for_place("Godavari", mws_table())
print("Data:", note)
print("[data] one scored window, not 2013–17 vs 2018–22.")

kg.suggest(QUERY, k=4)
X, Y = "tree_cover", "groundwater_recharge"
assert [p[0]["id"] for p in kg.paths(X, Y, max_hops=1)] == ["e027"]
kg.edge("e027", why="'does more forest mean better recharge' is this edge")
kg.observed_by(X)
kg.observed_by(Y)
kg.edge("e088", why="recharge is seen through the storage it fills")
kg.edge("o033", why="storage change divided by rainfall")
conf = kg.upstream("groundwater_storage", hops=2, edge_kinds=("mechanism", "accumulation"))
conf.show()
conf.cite("other inflows and outflows of storage: control or stratify")
print("[not in KG] terrain -> recharge: hill share flagged if present")
dims = conf.context_dims()
kg.caveats("o033")
table = table.with_columns(pl.concat_str([pl.col(f"ctx_{d}").fill_null("?") for d in dims], separator="/").alias("stratum"))

print("e027 sign is unclear in the KG; correlations below are evidence by aquifer/canal stratum.")
for g in table.drop_nulls(["f_forest", "dg_share"]).partition_by("stratum"):
    r = pearson(g, "f_forest", "dg_share")
    extra = pearson(g, "ci_mean", "dg_share") if "ci_mean" in g.columns else None
    print(f"stratum={g['stratum'][0]} n={g.height} corr(f_forest, dg_share)={r} corr(ci_mean, dg_share)={extra}")
kg.check_sign(pearson(table, "f_forest", "dg_share"), kg.edges["e027"], label="pooled f_forest vs dg_share")
print("\nKG elements this answer relied on:")
print(kg.report())
