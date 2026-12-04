"""O4 and E4 (KG-guided). The district government of Nashik has funding for groundwater recharge
interventions in 50 microwatersheds: which 50, and why? (E4 asks the same for the 10 most urgent
water-conservation cases, with the selection criteria justified.)

The KG supplies the criteria: three derived rules define the conditions that make recharge work
worth funding, each signal in them is traced to a KG concept, and the rules' grounding says how
far each criterion can be trusted. The justification for every pick is generated from those
derivations, not written after the fact.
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
ap.add_argument("--district", default="Nashik")
ap.add_argument("--n", type=int, default=50)
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()

# [S1] Recharge work adds to groundwater storage through recharge (e088). It is worth funding
#      where storage is being run down (need) and where recharge structures can work (opportunity).
kg.edge("e088", why="recharge interventions act on this flow")
NEED = ["groundwater.over_extraction", "groundwater.water_balance_deficit"]
OPP = "groundwater.recharge_opportunity"

# [S2] The criteria are the derived rules; their grounding says how much weight each can bear.
for rid in NEED + [OPP]:
    kg.rule(rid, why="criterion")
    print(f"     grounding: {kg.rules[rid]['grounding']}; gaps: {len(kg.rules[rid]['gaps'])}")

# [S3] Indicators and contexts the rules' signals need, read from the derived signals.
inds, dims = kg.inputs_for(*NEED, OPP)
print("indicators:", inds, "contexts:", dims)

aoi = AoI(args.data, **kg.scope_kwargs(district=args.district))
static = aoi.mws.static.df()
annual = aoi.mws.annual.df()
table = kg.indicator_table(annual, static, inds + kg.context_inputs())
table = kg.add_contexts(table, dims=("aquifer", "canal", "rainfall", "terrain"))

# [S4] Caveats on the inputs: the block stage of extraction is shared by every micro-watershed
#      in a block, and modelled storage change leans negative (SEFT therefore pools percentiles).
kg.caveats("o018", "o031")

# [S5] Evaluate the rules: SEFT's triggers and intensities, unchanged.
for rid in NEED + [OPP]:
    table = kg.evaluate_rule(table, rid)

# [S6] Combine. Need is the larger of the two need intensities. Opportunity rests on an
#      UNGROUNDED rule (its runoff signal has no KG concept; the stage-of-extraction signal reaches
#      it only through a shared cause), so it is a tie-breaker, not a filter.
table = table.with_columns(
    pl.max_horizontal([pl.when(pl.col(f"{r}__holds")).then(pl.col(f"{r}__intensity")).otherwise(0) for r in NEED]).alias("need"),
    pl.col(f"{OPP}__holds").fill_null(False).alias("opportunity"))
ranked = table.filter(pl.col("need") > 0).sort(["need", "opportunity"], descending=True)
pick = ranked.head(args.n)
print(f"\n{ranked.height} micro-watersheds meet a need criterion; the top {pick.height} are recommended.")
print(pick.select("mws_id", "need", "opportunity", "ctx_aquifer", "ctx_canal", *[f"{r}__holds" for r in NEED]))

# [S7] Justify the top 10 (E4) from the derivations of the signals that fired in each.
sig_cols = [s for r in NEED + [OPP] for v in kg.rules[r]["signals"].values() for s in v if s in table.columns]
for row in pick.head(10).iter_rows(named=True):
    print(f"\n{row['mws_id']}  need {row['need']:.0f}  aquifer {row['ctx_aquifer']}  canal {row['ctx_canal']}")
    for rid in NEED + [OPP]:
        if row.get(f"{rid}__holds"):
            on = [s for s in dict.fromkeys(sig_cols) if (row.get(s) or 0) >= 0.5 and any(s in v for v in kg.rules[rid]["signals"].values())]
            print(f"  {kg.rules[rid]['label']} ({kg.rules[rid]['grounding']}):")
            for line in kg.explain(rid, on):
                print("   -", line)

# [S8] Where the criteria are weak: list what the KG cannot yet account for.
for rid in NEED + [OPP]:
    for g in kg.rules[rid]["gaps"]:
        print(f"[KG gap] {rid}: {g}")
print("\nKG elements this answer relied on:")
print(kg.report())
