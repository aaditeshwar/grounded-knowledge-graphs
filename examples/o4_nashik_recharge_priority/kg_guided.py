"""O4/E4 (KG-guided). Recharge priority, scored rows via .data()."""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from coredata import for_place, mws_table, pearson
from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=50)
args = ap.parse_args()
kg = KG()
QUERY = ("The district government of Nashik has funding for groundwater recharge work in 50 micro-watersheds. "
         "Which ones should it prioritise?")
table, note = for_place("Nashik", mws_table())
print("Data:", note)

kg.suggest(QUERY, k=4)
effect = kg.downstream("groundwater_recharge", hops=1)
effect.show()
assert "e088" in effect.edges
kg.edge("e088", why="recharge interventions act on this flow")
print("rules about what recharge reaches:", effect.rules())
NEED = ["groundwater.over_extraction", "groundwater.water_balance_deficit"]
OPP = "groundwater.recharge_opportunity"
assert {NEED[0], OPP} <= set(effect.rules())
kg.edge("e045", why="ET exceeding rainfall defines the water-balance deficit")
for rid in NEED + [OPP]:
    kg.rule(rid, why="criterion")
    print(f"     grounding: {kg.rules[rid]['grounding']}; gaps: {len(kg.rules[rid]['gaps'])}")

kg.inputs_for(*NEED, OPP)
kg.caveats("o018", "o031")
for rid in NEED + [OPP]:
    table = kg.evaluate_rule(table, rid)

table = table.with_columns(
    pl.max_horizontal([pl.when(pl.col(f"{r}__holds")).then(pl.col(f"{r}__intensity")).otherwise(0) for r in NEED]).alias("need"),
    pl.col(f"{OPP}__holds").fill_null(False).alias("opportunity"),
    pl.col("dg_share").alias("dg_trend"),
)
ranked = table.filter(pl.col("need") > 0).sort(["need", "opportunity", "dg_trend"], descending=[True, True, False])
pick = ranked.head(args.n)
print(f"\n{ranked.height} micro-watersheds meet a need criterion; the top {pick.height} are recommended.")
print(pick.select("mws_id", "need", "opportunity", "dg_trend", "ctx_aquifer", "ctx_canal", *[f"{r}__holds" for r in NEED]))

if pick.height >= 3 and table.height - pick.height >= 3:
    kg.edge("o033", why="check that the picks have lower storage balance than the rest")
    tagged = table.with_columns(pl.col("mws_id").is_in(pick["mws_id"].implode()).cast(pl.Float64).alias("picked"))
    print("corr(picked, dg_share)", pearson(tagged, "picked", "dg_share"))

sig_cols = [s for r in NEED + [OPP] for v in kg.rules[r]["signals"].values() for s in v if s in table.columns]
for row in pick.head(10).iter_rows(named=True):
    print(f"\n{row['mws_id']}  need {row['need']:.0f}  aquifer {row['ctx_aquifer']}  canal {row['ctx_canal']}")
    for rid in NEED + [OPP]:
        if row.get(f"{rid}__holds"):
            on = [s for s in dict.fromkeys(sig_cols) if (row.get(s) or 0) >= 0.5 and any(s in v for v in kg.rules[rid]["signals"].values())]
            print(f"  {kg.rules[rid]['label']} ({kg.rules[rid]['grounding']}):")
            for line in kg.explain(rid, on):
                print("   -", line)
for rid in NEED + [OPP]:
    for g in kg.rules[rid]["gaps"]:
        print(f"[KG gap] {rid}: {g}")
print("\nKG elements this answer relied on:")
print(kg.report())
