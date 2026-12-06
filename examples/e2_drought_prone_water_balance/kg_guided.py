"""E2 (KG-guided). Water balance in drought-prone regions, from core-seft .data() rows."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from coredata import mws_table, pearson
from kglens import KG

kg = KG()
QUERY = "What is the water balance situation in drought-prone regions?"
print("Data: scored MWS in Godda and Pune example tehsils via core-seft Session.data(); no annual panel.")

kg.suggest("drought-prone regions", k=3)
DROUGHT = "drought.kharif_drought"
kg.rule(DROUGHT, why="'drought-prone' is this condition")
print(f"     grounding {kg.rules[DROUGHT]['grounding']}; gaps:")
for g in kg.rules[DROUGHT]["gaps"]:
    print("      -", g)

kg.suggest("water balance", k=3)
kg.concept("groundwater_storage", why="the stock whose balance is asked about")
balance = kg.upstream("groundwater_storage", hops=2, edge_kinds=("mechanism", "accumulation"))
balance.show()
balance.cite("terms of the balance")
kg.edge("e045", why="ET exceeding rainfall defines the water-balance-deficit condition")

TERMS = {"rainfall": "precip_mean", "evapotranspiration": "et_p_ratio", "groundwater_storage": "dg_share",
         "groundwater_extraction": "irr_share"}
have = set(TERMS.values()) & set(balance.indicator_ids())
print("term indicators in subgraph:", have)
for concept in TERMS:
    kg.observed_by(concept)
print("[not in KG] runoff: no annual hydro.runoff in .data(); residual not computed")

kg.inputs_for(DROUGHT, "groundwater.water_balance_deficit")
table = mws_table()
kg.caveats("o031")
table = kg.evaluate_rule(table, DROUGHT)
table = kg.evaluate_rule(table, "groundwater.water_balance_deficit")
prone = pl.col(f"{DROUGHT}__holds").fill_null(False)
table = table.with_columns(prone.alias("drought_prone"))

kg.edge("e089", why="hard rock amplifies the response of water levels to storage loss")
for (aq,), g in table.group_by(["ctx_aquifer"]):
    n_p = g.filter(pl.col("drought_prone")).height
    if n_p >= 3 and g.height - n_p >= 3:
        r = pearson(g.with_columns(pl.col("drought_prone").cast(pl.Float64)), "drought_prone", "dg_share")
        print(f"aquifer={aq}: n={g.height} drought-prone={n_p} corr(prone, dg_share)={r}")
summary = (table.group_by(["ctx_aquifer", "drought_prone"])
           .agg(pl.len().alias("n"),
                pl.col("precip_mean").median() if "precip_mean" in table.columns else pl.len(),
                pl.col("et_p_ratio").median() if "et_p_ratio" in table.columns else pl.len(),
                pl.col("dg_share").median(),
                pl.col("groundwater.water_balance_deficit__holds").mean().alias("share_deficit"))
           .sort("ctx_aquifer", "drought_prone"))
print(summary)

both = table.filter(prone & pl.col("groundwater.water_balance_deficit__holds").fill_null(False))
print(f"\n{both.height} drought-prone micro-watersheds also use more water than falls as rain.")
cols = [c for c in ("mws_id", "ctx_aquifer", "ctx_rainfall", "precip_mean", "et_p_ratio", "dg_share") if c in both.columns]
print(both.select(cols).sort("et_p_ratio" if "et_p_ratio" in cols else "dg_share", descending=True).head(20))
print("\nKG elements this answer relied on:")
print(kg.report())
