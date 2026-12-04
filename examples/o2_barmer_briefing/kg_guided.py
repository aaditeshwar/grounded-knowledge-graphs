"""O2 (KG-guided). Prepare a briefing for the district water officer of Barmer on the groundwater
situation, seasonal water stress patterns, and priority areas for intervention.

Each section of the briefing is a set of derived rules; each claim in it carries the rule's
grounding and an explanation generated from the rule's derivation, so the officer can see which
statements rest on a KG mechanism and which rest only on SEFT's rule. Writes briefing_barmer.md.
Run:  python kg_guided.py --data /path/to/core-lens/data
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from core_lens import AoI
from core_lens.base.namespaces.stats import ChangeMethod
from core_lens.entities import MWSEntity

from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
ap.add_argument("--district", default="Barmer")
ap.add_argument("--out", default="briefing_barmer.md")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()

# [S1] The briefing's three sections, each a set of KG conditions (derived rules). kg.suggest() is
#      run on each section's phrase to propose conditions; the chosen rule ids are still written out
#      explicitly below, so that the trace can be checked.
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

# [S2] Inputs from the derived signals, computed from the KG registry.
inds, dims = kg.inputs_for(*rules)
aoi = AoI(args.data, **kg.scope_kwargs(district=args.district))
static = aoi.mws.static.df()
annual = aoi.mws.annual.df()
table = kg.add_contexts(kg.indicator_table(annual, static, inds + kg.context_inputs(("aquifer", "canal", "rainfall", "terrain", "cropping"))),
                        dims=("aquifer", "canal", "rainfall", "terrain", "cropping"))
caveats = kg.caveats("o018", "o031")

# [S3] Evaluate the rules.
for r in rules:
    table = kg.evaluate_rule(table, r)

# [S4] Trend of storage from CoRE Lens: each micro-watershed's slope of yearly storage change
#      (change, TREND). The KG's caveat on o031 (modelled delta G leans negative) means the
#      direction of the trend is more reliable than its level.
years = annual["year"]
trend = (aoi.mws.annual.stats.change(kg.column("dg_mean", annual.columns), int(years.min()), int(years.max()),
                                     method=ChangeMethod.TREND).df())
table = table.join(trend.select("mws_id", pl.col("slope").alias("dg_trend")), on="mws_id", how="left")
falling = table.select((pl.col("dg_trend") < 0).mean()).item() or 0

# [S5] Priority: micro-watersheds where a groundwater or seasonal stress holds, ranked by the
#      strongest such intensity; grounded rules first when intensities tie.
G = {"grounded": 2, "partly grounded": 1}
stress_rules = SECTIONS["Groundwater situation"] + SECTIONS["Seasonal water stress"]
table = table.with_columns(pl.max_horizontal([pl.when(pl.col(f"{r}__holds")).then(pl.col(f"{r}__intensity")).otherwise(0).fill_null(0) for r in stress_rules]).alias("priority"))
top = table.filter(pl.col("priority") > 0).sort("priority", descending=True).head(15)

# [S6] Write the briefing: every claim with its grounding and its KG explanation.
n = table.height
L = [f"# Water briefing: {args.district} district", "",
     f"Based on {n} micro-watersheds in CoRE Stack. Statements marked *grounded* rest on mechanisms in the knowledge graph; "
     "*partly grounded* or *ungrounded* statements rest partly or only on SEFT's diagnostic rules and should be checked in the field.", ""]
for sec, rs in SECTIONS.items():
    L += [f"## {sec}", ""]
    if sec == "Groundwater situation":
        L.append(f"- Storage change is trending down in {falling:.0%} of micro-watersheds (CoRE Lens trend of delta G; level biased negative, direction reliable).")
    for r in rs:
        rr = kg.rules[r]
        share = table.select(pl.col(f"{r}__holds").fill_null(False).mean()).item()
        L.append(f"- **{rr['label']}** in {share:.0%} of micro-watersheds (*{rr['grounding']}*).")
        fired = [s for v in rr["signals"].values() for s in v if s in table.columns and (table.select((pl.col(s) >= 0.5).mean()).item() or 0) > 0.25]
        L += [f"  - {line}" for line in kg.explain(r, fired)[:4]]
    L.append("")
L += ["## Priority micro-watersheds", "", "| MWS | Priority | Aquifer | Canal | Conditions that hold |", "|---|---|---|---|---|"]
for row in top.iter_rows(named=True):
    holds = [kg.rules[r]["label"] for r in stress_rules if row.get(f"{r}__holds")]
    L.append(f"| {row['mws_id']} | {row['priority']:.0f} | {row.get('ctx_aquifer')} | {row.get('ctx_canal')} | {'; '.join(holds)} |")
L += ["", "## Data caveats", ""] + [f"- {c}" for c in caveats]
L += ["", "## What this briefing cannot say", ""] + [f"- {r}: {g}" for r in rules for g in kg.rules[r]["gaps"][:3]]
pathlib.Path(args.out).write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L[:40]))
print(f"\n... written to {args.out}")
print("\nKG elements this answer relied on:")
print(kg.report())
