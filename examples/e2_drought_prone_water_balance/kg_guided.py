"""E2 (KG-guided). Analyse the water balance situation in the drought-prone regions of India.

Two phrases need the KG. "Drought-prone" is a condition with a derived rule (recurrent kharif
drought), so the regions are the micro-watersheds where that rule holds, not a list of state
names. "Water balance" is the accumulation structure around groundwater storage: what fills it
(recharge from rainfall), what drains it (extraction, evapotranspiration), and its observed change.
Run:  python kg_guided.py --data /path/to/core-lens/data
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity

from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
ap.add_argument("--bbox", default="68,6,98,37", help="India by default")
ap.add_argument("--states", default=None, help="comma-separated states instead of the bounding box")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()

# [S1] "Drought-prone" is the condition 'recurrent kharif drought', defined by a derived rule.
DROUGHT = "drought.kharif_drought"
kg.rule(DROUGHT, why="'drought-prone' is this condition")
print(f"     grounding {kg.rules[DROUGHT]['grounding']}; gaps:")
for g in kg.rules[DROUGHT]["gaps"]:
    print("      -", g)

# [S2] "Water balance" is the stock-and-flow structure around groundwater storage.
kg.concept("groundwater_storage", why="the stock whose balance is asked about")
inflow_outflow = kg.into("groundwater_storage", why="terms of the balance")   # e088 recharge, e007 extraction, e009 ET
kg.into("groundwater_recharge", why="what sets the inflow")                    # e002 rainfall, e003 variability (hard rock), ...
kg.edge("e045", why="ET exceeding rainfall defines the water-balance-deficit condition")

# [S3] How each term is observed, from the KG's observation edges.
TERMS = {"rainfall": "precip_mean", "evapotranspiration": "et_mean", "groundwater_storage": "dg_mean",
         "groundwater_extraction": "irr_share"}
for concept, ind in TERMS.items():
    kg.observed_by(concept)
print("[not in KG] runoff: SEFT's runoff_ratio indicator has no concept; it is reported as the residual's partner")

inds, dims = kg.inputs_for(DROUGHT, "groundwater.water_balance_deficit")
aoi = (AoI(args.data, **kg.scope_kwargs(state=args.states.split(","))) if args.states
       else AoI(args.data, bbox=tuple(float(v) for v in args.bbox.split(","))))
static = aoi.mws.static.df()
annual = aoi.mws.annual.df()
table = kg.indicator_table(annual, static, inds + list(TERMS.values()) + ["runoff_ratio", "et_p_ratio", "dg_share", "dg_neg_frac"] + kg.context_inputs())
table = kg.add_contexts(table)
kg.caveats("o031")

# [S4] Which micro-watersheds are drought-prone (SEFT's rule, unchanged).
table = kg.evaluate_rule(table, DROUGHT)
table = kg.evaluate_rule(table, "groundwater.water_balance_deficit")
prone = pl.col(f"{DROUGHT}__holds").fill_null(False)

# [S5] The balance per micro-watershed: P, ET, runoff and storage change, and what is left over
#      (lateral flow and error; delta G is a vertical balance with no lateral term).
table = table.with_columns((pl.col("precip_mean") * (1 - pl.col("runoff_ratio"))).alias("p_after_runoff"))
table = table.with_columns((pl.col("p_after_runoff") - pl.col("et_mean") - pl.col("dg_mean")).alias("residual"))

# [S6] Compare drought-prone with other micro-watersheds, within each aquifer class: the KG says
#      storage responds to the same deficit far more steeply in hard rock (e089 context effect).
kg.edge("e089", why="hard rock amplifies the response of water levels to storage loss")
summary = (table.with_columns(prone.alias("drought_prone"))
           .group_by(["ctx_aquifer", "drought_prone"])
           .agg(pl.len().alias("n"), pl.col("precip_mean").median(), pl.col("et_p_ratio").median(),
                pl.col("dg_share").median(), pl.col("dg_neg_frac").median(),
                pl.col("groundwater.water_balance_deficit__holds").mean().alias("share_deficit"))
           .sort("ctx_aquifer", "drought_prone"))
print(summary)

# [S7] Where drought-prone areas are also in deficit: the places the question is really about.
both = table.filter(prone & pl.col("groundwater.water_balance_deficit__holds").fill_null(False))
print(f"\n{both.height} drought-prone micro-watersheds also use more water than falls as rain.")
print(both.select("mws_id", "ctx_aquifer", "ctx_rainfall", "precip_mean", "et_p_ratio", "dg_share", "residual")
      .sort("et_p_ratio", descending=True).head(20))
print("\nKG elements this answer relied on:")
print(kg.report())
