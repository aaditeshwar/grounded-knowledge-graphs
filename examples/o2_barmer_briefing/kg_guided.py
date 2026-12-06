"""O2 (KG-guided). District briefing from .data() rows."""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from coredata import for_place, mws_table
from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="briefing_barmer.md")
args = ap.parse_args()
kg = KG()
table, note = for_place("Barmer", mws_table())
print("Data:", note)

for phrase in ("groundwater situation", "seasonal water stress drinking water livestock", "recharge opportunity"):
    kg.suggest(phrase, k=4, kinds=("rule",))
SECTIONS = {
    "Groundwater situation": ["groundwater.over_extraction", "groundwater.water_balance_deficit", "groundwater.irrigation_expansion"],
    "Seasonal water stress": ["drought.kharif_drought", "irrigation.rabi_water_shortfall", "livestock_water_scarcity", "drinking_water.scarcity"],
    "Where intervention can work": ["groundwater.recharge_opportunity"],
}
rules = [r for rs in SECTIONS.values() for r in rs]
for r in rules:
    kg.rule(r, why="briefing topic")
kg.inputs_for(*rules)
caveats = kg.caveats("o018", "o031")
for r in rules:
    table = kg.evaluate_rule(table, r)

falling = table.select((pl.col("dg_share") < 0).mean()).item() or 0
G = {"grounded": 2, "partly grounded": 1}
stress_rules = SECTIONS["Groundwater situation"] + SECTIONS["Seasonal water stress"]
table = table.with_columns(pl.max_horizontal(
    [pl.when(pl.col(f"{r}__holds")).then(pl.col(f"{r}__intensity")).otherwise(0).fill_null(0) for r in stress_rules]).alias("priority"))
top = table.filter(pl.col("priority") > 0).sort("priority", descending=True).head(15)
n = table.height
L = [f"# Water briefing: Barmer district (stand-in data)", "",
     f"Based on {n} micro-watersheds. {note}",
     f"Share with negative dg_share: {falling:.0%}. Caveats: {caveats}", ""]
for sec, rs in SECTIONS.items():
    L += [f"## {sec}", ""]
    for r in rs:
        rr = kg.rules[r]
        share = table[f"{r}__holds"].fill_null(False).mean() or 0
        L.append(f"- **{rr['label']}** ({rr['grounding']}): holds in {share:.0%} of MWS.")
        L += [f"  - {line}" for line in kg.explain(r, [s for v in rr["signals"].values() for s in v][:3])]
    L.append("")
L += ["## Priority micro-watersheds", ""]
for row in top.iter_rows(named=True):
    L.append(f"- `{row['mws_id']}` intensity {row['priority']:.0f} aquifer {row['ctx_aquifer']} canal {row['ctx_canal']}")
path = pathlib.Path(args.out)
path.write_text("\n".join(L), encoding="utf-8")
print(path.read_text(encoding="utf-8"))
print("\nKG elements this answer relied on:")
print(kg.report())
