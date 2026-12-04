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
from core_lens.base.namespaces.stats import AnomalyTsMethod, ChangeMethod, CorrelateMethod, SimilarityMethod, TestMethod
from core_lens.entities import MWSEntity

from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
ap.add_argument("--basin", default="Godavari")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()
QUERY = "How does water stress vary by season across micro-watersheds in the Godavari basin, and which are most stressed?"

# [S1] Water stress, by season, as KG conditions. kg.suggest() proposes conditions from the query
#      (water-balance deficit, rabi water shortfall, livestock stress); the seasonal set is still
#      written out explicitly below, so that the trace can be checked. The season comes from the
#      concept each condition is defined on (the definitional or mechanism edge that touches the condition).
kg.suggest(QUERY, k=6, kinds=("concept", "rule"))
SEASONS = {
    "kharif": {"drought.kharif_drought": "e046", "drought.unstable_sowing": "e047"},     # soil moisture
    "rabi": {"irrigation.rabi_water_shortfall": "e061", "groundwater.over_extraction": "e055"},  # surface water; pumping vs rabi area
    "summer": {"livestock_water_scarcity": "e068", "drinking_water.scarcity": "e083"},  # surface water left for people and animals
    "annual": {"groundwater.water_balance_deficit": "e045"},                             # evapotranspiration vs rainfall
}
for season, rules in SEASONS.items():
    for rid, eid in rules.items():
        kg.rule(rid, why=f"{season} water stress")
        assert eid in kg.neighbourhood(rid, "both", hops=1).edges, f"{eid} does not touch {rid}"
        kg.edge(eid, why=f"ties {rid} to the {season} season")

# [S2] Inputs the rules' signals need, from the derived signals.
all_rules = [r for rules in SEASONS.values() for r in rules]
inds, dims = kg.inputs_for(*all_rules)
aoi = AoI(args.data, **kg.scope_kwargs(basin=args.basin))
static = aoi.mws.static.df()
annual = aoi.mws.annual
table = kg.indicator_table(annual.df(), static, inds + kg.context_inputs(("aquifer", "canal", "rainfall", "terrain", "cropping")))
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

# [S5] A measured cross-check by season. The KG defines the deficit condition as evapotranspiration
#      exceeding rainfall (e045); CoRE Lens's sub-annual data, aggregated by season, gives each
#      micro-watershed's rainfall minus ET in each season.
sub = aoi.mws.sub_annual
P, ET = kg.field_column("hydro.precipitation", sub.columns), kg.field_column("hydro.et", sub.columns)
seasonal = (sub.aggregate(pl.col(P).sum().alias("p"), pl.col(ET).sum().alias("et"), by="season_year")
            .df().with_columns(pl.col("season_year").cast(pl.Utf8).str.extract(r"([a-z]+)").alias("season"))
            .group_by("mws_id", "season").agg(((pl.col("p") - pl.col("et")).mean()).alias("p_minus_et"))
            .pivot(on="season", index="mws_id", values="p_minus_et"))
CL_SEASON = {"kharif": "kharif", "rabi": "rabi", "zaid": "summer"}   # CoRE Lens calls the summer season zaid
seasonal = seasonal.rename({c: f"p_minus_et_{CL_SEASON.get(c, c)}" for c in seasonal.columns if c != "mws_id"})
table = table.join(seasonal, on="mws_id", how="left")

# [S6] Most stressed overall: the number of seasons under stress, then the summed intensity.
S = [f"stress_{s}" for s in SEASONS]
table = table.with_columns(pl.sum_horizontal([(pl.col(c) > 0).cast(pl.Int8) for c in S]).alias("seasons_stressed"),
                           pl.sum_horizontal(S).alias("stress_total"))
print(table.sort(["seasons_stressed", "stress_total"], descending=True)
      .select("mws_id", "seasons_stressed", *S, *[f"why_{s}" for s in SEASONS]).head(20))

# [S7] How it varies by season: the share of micro-watersheds stressed in each, the grounding of
#      the conditions behind it (a season whose rules are weakly grounded is weakly known), and
#      the measured seasonal balance where the season is and is not stressed.
for season, rules in SEASONS.items():
    share = table.select((pl.col(f"stress_{season}") > 0).mean()).item()
    grounding = {r: kg.rules[r]["grounding"] for r in rules}
    print(f"{season:7s} stressed in {share:.0%} of micro-watersheds; conditions: {grounding}")
    col = f"p_minus_et_{season}"
    if col in table.columns:
        print(table.group_by((pl.col(f"stress_{season}") > 0).alias("stressed")).agg(pl.col(col).median().alias("median P-ET")).sort("stressed"))
print("\nKG elements this answer relied on:")
print(kg.report())
