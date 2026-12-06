"""O5 (KG-guided). Wells dried early despite normal rainfall — snapshot via .data()."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
from coredata import for_place, mws_table, pearson
from kglens import KG

kg = KG()
QUERY = ("Several farmers in the Krishna basin have reported that their wells dried up unusually early "
         "in 2022 despite normal rainfall. Can the CoreStack data help explain what happened?")
table, note = for_place("Krishna", mws_table())
print("Data:", note)
print("[data] .data() is a scored snapshot, not year 2022 vs a baseline; hypotheses use long-run indicators.")

kg.suggest(QUERY, k=5)
SEED = "well_failure"
kg.concept(SEED, why="'wells dried up early' is a well-failure event")
kg.observed_by(SEED)

causes = kg.upstream(SEED, hops=3)
causes.show()
causes.cite("candidate cause of well failure")
print("[KG gap] concepts on the causal chain with no indicator:", causes.gaps())

H_EDGES = {"H1": "e003", "H2": "e006", "H4": "e009"}
assert set(H_EDGES.values()) <= set(causes.edges)
dims = causes.context_dims()
kg.caveats("o031", "o018")
for oid in ("o001", "o004", "o020", "o040", "o031"):
    kg.edge(oid, why="indicator used for this cause")

# Snapshot stand-ins for year-specific anomalies.
t = table.with_columns(
    ((pl.col("dry_spell_mean") > pl.col("dry_spell_mean").median()) & (pl.col("ctx_aquifer") == "hard_rock")).alias("H1_rain_distribution")
    if "dry_spell_mean" in table.columns else pl.lit(False).alias("H1_rain_distribution"),
    ((pl.col("ci_mean") > pl.col("ci_mean").median()) & (pl.col("ctx_canal") == "no_canal")).alias("H2_more_extraction"),
    (pl.col("dg_neg_frac") >= 0.6).alias("H3_antecedent_depletion") if "dg_neg_frac" in table.columns else pl.lit(False).alias("H3_antecedent_depletion"),
    ((pl.col("et_p_ratio") > pl.col("et_p_ratio").median()) & (pl.col("ctx_canal") == "no_canal")).alias("H4_higher_et")
    if "et_p_ratio" in table.columns else pl.lit(False).alias("H4_higher_et"),
)
kg.edge("o034", why="H3 uses the share of years with falling storage")
rain_ok = (pl.col("precip_mean") / pl.col("rain_norm") - 1).abs() < 0.15 if "precip_mean" in t.columns else pl.lit(True)
t = t.with_columns(rain_ok.alias("rain_normal"))

sub = t.filter(pl.col("rain_normal"))
for col, path in (("ci_mean", ["e006", "e007"]), ("et_p_ratio", ["e009"])):
    r = pearson(sub, col, "dg_share") if col in sub.columns else None
    kg.check_sign(r, [kg.edges[e] for e in path], label=f"{col} vs dg_share")

hit = sub.filter(pl.col("dg_share") < 0) if "dg_share" in sub.columns else sub
H = ["H1_rain_distribution", "H2_more_extraction", "H3_antecedent_depletion", "H4_higher_et"]
print(f"\n{hit.height} of {sub.height} micro-watersheds with near-normal rainfall totals have negative dg_share.")
print(hit.select([pl.col(h).sum() for h in H]))
keep = [c for c in ("mws_id", "ctx_aquifer", "ctx_canal", "ci_mean", "dg_share", *H) if c in hit.columns]
print(hit.select(keep).sort("dg_share").head(25))
print("\nUnexplained (no hypothesis holds):")
print(hit.filter(~pl.any_horizontal(H)).select("mws_id", "ctx_aquifer", "ctx_canal", "dg_share").head(20))
print("\nKG elements this answer relied on:")
print(kg.report())
