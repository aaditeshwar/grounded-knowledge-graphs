"""P5 (KG-guided). Which microwatersheds in the Godavari basin are most water-stressed, and how does
this vary by season?

"Water-stressed" is not a column. The KG has several water-stress conditions, each a derived rule,
and each concerns a season through the concept it rests on: kharif soil moisture, rabi irrigation
water, summer water for people and livestock, and the annual groundwater balance. The code
evaluates those rules and reports stress by season, with the condition behind each score.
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
ap.add_argument("--basin", default="Godavari")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()

# [S1] Water stress, by season, as KG conditions. The season comes from the concept each
#      condition is defined on (its definitional or mechanism edge into the condition).
SEASONS = {
    "kharif": {"drought.kharif_drought": "e046", "drought.unstable_sowing": "e047"},     # soil moisture
    "rabi": {"irrigation.rabi_water_shortfall": "e061", "groundwater.over_extraction": "e055"},  # surface water; pumping vs rabi area
    "summer": {"livestock_water_scarcity": "e068", "drinking_water.scarcity": "e083"},  # surface water left for people and animals
    "annual": {"groundwater.water_balance_deficit": "e045"},                             # evapotranspiration vs rainfall
}
for season, rules in SEASONS.items():
    for rid, eid in rules.items():
        kg.rule(rid, why=f"{season} water stress")
        kg.edge(eid, why=f"ties {rid} to the {season} season")

# [S2] Inputs the rules' signals need, from the derived signals.
all_rules = [r for rules in SEASONS.values() for r in rules]
inds, dims = kg.inputs_for(*all_rules)
aoi = AoI(args.data, **kg.scope_kwargs(basin=args.basin))
static = aoi.mws.static.df()
annual = aoi.mws.annual.df()
table = kg.indicator_table(annual, static, inds + kg.context_inputs(("aquifer", "canal", "rainfall", "terrain", "cropping")))
table = kg.add_contexts(table, dims=("aquifer", "canal", "rainfall", "terrain", "cropping"))
kg.caveats("o031", "o018")

# [S3] Evaluate every rule (SEFT's triggers and intensities, unchanged).
for rid in all_rules:
    table = kg.evaluate_rule(table, rid)

# [S4] Season stress = the strongest condition that holds in that season; keep which one it was.
for season, rules in SEASONS.items():
    vals = [pl.when(pl.col(f"{r}__holds")).then(pl.col(f"{r}__intensity")).otherwise(0).fill_null(0) for r in rules]
    names = list(rules)
    table = table.with_columns(pl.max_horizontal(vals).alias(f"stress_{season}"),
                               pl.concat_list([pl.when(pl.col(f"{r}__holds")).then(pl.lit(r)) for r in names]).list.drop_nulls().alias(f"why_{season}"))

# [S5] Most stressed overall: the number of seasons under stress, then the summed intensity.
S = [f"stress_{s}" for s in SEASONS]
table = table.with_columns(pl.sum_horizontal([(pl.col(c) > 0).cast(pl.Int8) for c in S]).alias("seasons_stressed"),
                           pl.sum_horizontal(S).alias("stress_total"))
print(table.sort(["seasons_stressed", "stress_total"], descending=True)
      .select("mws_id", "seasons_stressed", *S, *[f"why_{s}" for s in SEASONS]).head(20))

# [S6] How it varies by season: the share of micro-watersheds stressed in each, and the grounding
#      of the conditions behind it (a season whose rules are weakly grounded is weakly known).
for season, rules in SEASONS.items():
    share = table.select((pl.col(f"stress_{season}") > 0).mean()).item()
    grounding = {r: kg.rules[r]["grounding"] for r in rules}
    print(f"{season:7s} stressed in {share:.0%} of micro-watersheds; conditions: {grounding}")
print("\nKG elements this answer relied on:")
print(kg.report())
