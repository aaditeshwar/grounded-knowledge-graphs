"""E3 (KG-guided). Forest cover and groundwater recharge in the Godavari basin, and whether the relationship changed
over the decade: within terrain classes (the KG's confounder) and in two halves of the period."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd
from kglens import KG
from kgquery import ask

kg = KG(verbose=False)
QUERY = ("In the Godavari basin, do microwatersheds with more forest cover show better groundwater recharge? "
         "Has this relationship changed over the past decade?")

# [S1] the KG: is there a path, and what drives both
link = ask(kg, {"type": "explain_link", "params": {"source": "tree_cover", "target": "groundwater_storage"}})
conf = ask(kg, {"type": "find_confounders", "params": {"source": "tree_cover", "target": "groundwater_storage"}})
print("KG edges from tree cover to storage:", [e["id"] for e in link.edges] or "none")
print("KG common causes:", [c["id"] for c in conf.concepts][:8])
print("Recharge has no indicator (KG gap); storage change dg (o031) stands in for it.")

# [S2] forest share per micro-watershed and storage change per year
y = cd.table("Godavari", grain="year")
cd.need(y, "year", "hydro.delta_g", "hydro.precipitation", "f_forest", "ctx_terrain")
yrs = sorted(y["year"].unique().to_list())
half = yrs[len(yrs) // 2]
per = (y.with_columns(pl.when(pl.col("year") < half).then(pl.lit(f"{yrs[0]}-{half - 1}")).otherwise(pl.lit(f"{half}-{yrs[-1]}")).alias("period"))
       .group_by("mws_id", "period", "ctx_terrain", "f_forest")
       .agg((pl.col("hydro.delta_g").sum() / pl.col("hydro.precipitation").sum()).alias("dg_share_period")))

# [S3] forest share in quartiles: storage balance by quartile, within terrain classes, in each half
per = per.drop_nulls(["f_forest", "ctx_terrain"])
q = (pl.col("f_forest").rank("ordinal").over("period") - 1) * 4 // pl.len().over("period")
per = per.with_columns(q.replace_strict({0: "q1 least forest", 1: "q2", 2: "q3", 3: "q4 most forest"}, return_dtype=pl.String).alias("forest_q"))
print("\nGroundwater balance (share of rainfall) by forest quartile and period:")
print(per.group_by("forest_q", "period").agg(pl.col("dg_share_period").median().round(3).alias("median"), pl.len().alias("n"))
      .pivot(on="period", index="forest_q", values="median").sort("forest_q"))
rows = []
for (terr, period), g in per.group_by("ctx_terrain", "period"):
    rows.append({"terrain": terr, "period": period, "n": g.height,
                 "corr_forest_balance": round(cd.corr(g, "f_forest", "dg_share_period") or float("nan"), 3)})
print("\nCorrelation of forest share and balance, within terrain classes (terrain held fixed: it shapes both forest share and runoff; the KG's common causes are listed above):")
print(pl.DataFrame(rows).sort("terrain", "period"))
print("Note: forest share is fixed (one value per micro-watershed); a change between periods is in the balance, not in forest.")
