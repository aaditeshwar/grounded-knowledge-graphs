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
from core_lens.base.namespaces.stats import AnomalyTsMethod, ChangeMethod, CorrelateMethod, SimilarityMethod, TestMethod
from core_lens.entities import MWSEntity

from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
ap.add_argument("--bbox", default="68,6,98,37", help="India by default")
ap.add_argument("--states", default=None, help="comma-separated states instead of the bounding box")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()
QUERY = "What is the water balance situation in drought-prone regions?"

# [S1] "Drought-prone" is the condition 'recurrent kharif drought', defined by a derived rule.
#      kg.suggest() proposes drought and drought.kharif_drought from the phrase; the chosen id is
#      still written out explicitly below, so that the trace can be checked.
kg.suggest("drought-prone regions", k=3)
DROUGHT = "drought.kharif_drought"
kg.rule(DROUGHT, why="'drought-prone' is this condition")
print(f"     grounding {kg.rules[DROUGHT]['grounding']}; gaps:")
for g in kg.rules[DROUGHT]["gaps"]:
    print("      -", g)

# [S2] "Water balance" is the stock-and-flow structure around groundwater storage: its inflows
#      and outflows (one hop up) and what sets them (two hops up), from one traversal.
kg.suggest("water balance", k=3)
kg.concept("groundwater_storage", why="the stock whose balance is asked about")
balance = kg.upstream("groundwater_storage", hops=2, edge_kinds=("mechanism", "accumulation"))
balance.show()
balance.cite("terms of the balance")                 # e088 recharge, e007 extraction, e009 ET; e002, e003, ...
kg.edge("e045", why="ET exceeding rainfall defines the water-balance-deficit condition")

# [S3] How each term is observed, from the KG's observation edges in the traversed subgraph.
TERMS = {"rainfall": "precip_mean", "evapotranspiration": "et_p_ratio", "groundwater_storage": "dg_share",
         "groundwater_extraction": "irr_share"}
assert set(TERMS.values()) <= set(balance.indicator_ids())
for concept in TERMS:
    kg.observed_by(concept)
print("[not in KG] runoff: SEFT's runoff_ratio indicator has no concept; it is reported as the residual's partner")

inds, dims = kg.inputs_for(DROUGHT, "groundwater.water_balance_deficit")
aoi = (AoI(args.data, **kg.scope_kwargs(state=args.states.split(","))) if args.states
       else AoI(args.data, bbox=tuple(float(v) for v in args.bbox.split(","))))
static = aoi.mws.static.df()
annual = aoi.mws.annual
table = kg.indicator_table(annual.df(), static, inds + list(TERMS.values()) + ["dg_neg_frac"] + kg.context_inputs())
table = kg.add_contexts(table)
kg.caveats("o031")

# [S4] Which micro-watersheds are drought-prone (SEFT's rule, unchanged).
table = kg.evaluate_rule(table, DROUGHT)
table = kg.evaluate_rule(table, "groundwater.water_balance_deficit")
prone = pl.col(f"{DROUGHT}__holds").fill_null(False)

# [S5] The balance per micro-watershed from CoRE Lens: mean yearly rainfall, ET, runoff and storage
#      change (aggregate per micro-watershed over years), and what is left over (lateral flow and
#      error; delta G is a vertical balance with no lateral term).
cols = {k: kg.field_column(f, annual.columns) for k, f in
        {"P": "hydro.precipitation", "ET": "hydro.et", "RO": "hydro.runoff", "dG": "hydro.delta_g"}.items()}
bal = annual.aggregate(*[pl.col(c).mean().alias(k) for k, c in cols.items()]).df()
table = table.join(bal, on="mws_id", how="left").with_columns(
    (pl.col("P") - pl.col("RO") - pl.col("ET") - pl.col("dG")).alias("residual"))

# [S6] Compare drought-prone with other micro-watersheds, within each aquifer class: the KG says
#      storage responds to the same deficit far more steeply in hard rock (e089 context effect).
#      CoRE Lens tests storage balance per unit rainfall (o033) between the two groups in each class.
kg.edge("e089", why="hard rock amplifies the response of water levels to storage loss")
table = table.with_columns(prone.alias("drought_prone"))
for (aq,), g in table.group_by(["ctx_aquifer"]):
    n_p = g.filter(pl.col("drought_prone")).height
    if n_p >= 3 and g.height - n_p >= 3:
        tst = kg.as_result(g, annual).stats.test("dg_share", groups="drought_prone")
        print(f"aquifer={aq}:", {k: tst.metadata[k] for k in ("method", "p_value", "significant")})
        print(tst.df())
summary = (table.group_by(["ctx_aquifer", "drought_prone"])
           .agg(pl.len().alias("n"), pl.col("P").median(), pl.col("et_p_ratio").median(), pl.col("dg_share").median(),
                pl.col("dg_neg_frac").median(), pl.col("groundwater.water_balance_deficit__holds").mean().alias("share_deficit"))
           .sort("ctx_aquifer", "drought_prone"))
print(summary)

# [S7] Where drought-prone areas are also in deficit: the places the question is really about.
both = table.filter(prone & pl.col("groundwater.water_balance_deficit__holds").fill_null(False))
print(f"\n{both.height} drought-prone micro-watersheds also use more water than falls as rain.")
print(both.select("mws_id", "ctx_aquifer", "ctx_rainfall", "P", "ET", "et_p_ratio", "dg_share", "residual")
      .sort("et_p_ratio", descending=True).head(20))
print("\nKG elements this answer relied on:")
print(kg.report())
