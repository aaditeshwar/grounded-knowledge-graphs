"""P5 (KG-guided). Seasonal water stress as derived rules on .data() rows."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from coredata import for_place, mws_table
from kglens import KG

kg = KG()
QUERY = "How does water stress vary by season across micro-watersheds in the Godavari basin, and which are most stressed?"
table, note = for_place("Godavari", mws_table())
print("Data:", note)
print("[data] no sub-annual P−ET series; seasons come from which condition holds.")

kg.suggest(QUERY, k=6, kinds=("concept", "rule"))
SEASONS = {
    "kharif": {"drought.kharif_drought": "e046", "drought.unstable_sowing": "e047"},
    "rabi": {"irrigation.rabi_water_shortfall": "e061", "groundwater.over_extraction": "e055"},
    "summer": {"livestock_water_scarcity": "e068", "drinking_water.scarcity": "e083"},
    "annual": {"groundwater.water_balance_deficit": "e045"},
}
for season, rules in SEASONS.items():
    for rid, eid in rules.items():
        kg.rule(rid, why=f"{season} water stress")
        assert eid in kg.neighbourhood(rid, "both", hops=1).edges, f"{eid} does not touch {rid}"
        kg.edge(eid, why=f"ties {rid} to the {season} season")
all_rules = [r for rules in SEASONS.values() for r in rules]
kg.inputs_for(*all_rules)
kg.caveats("o031", "o018")
for rid in all_rules:
    table = kg.evaluate_rule(table, rid)
for season, rules in SEASONS.items():
    vals = [pl.when(pl.col(f"{r}__holds")).then(pl.col(f"{r}__intensity")).otherwise(0).fill_null(0) for r in rules]
    table = table.with_columns(pl.max_horizontal(vals).alias(f"stress_{season}"))
print(table.select("mws_id", *[f"stress_{s}" for s in SEASONS]).describe())
print("share holding by season:")
for season, rules in SEASONS.items():
    for r in rules:
        print(f"  {season} {r}: {table[f'{r}__holds'].fill_null(False).mean():.0%}")
top = table.with_columns(pl.max_horizontal([f"stress_{s}" for s in SEASONS]).alias("worst")).sort("worst", descending=True)
print(top.select("mws_id", "ctx_aquifer", "worst", *[f"stress_{s}" for s in SEASONS]).head(15))
print("\nKG elements this answer relied on:")
print(kg.report())
