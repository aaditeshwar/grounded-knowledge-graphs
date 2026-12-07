"""O5 (KG-guided). Wells dried early despite normal rainfall: the target year against each micro-watershed's other years."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import polars as pl
import coredata as cd
from kglens import KG

kg = KG()
QUERY = ("Several farmers in the Krishna basin have reported that their wells dried up unusually early "
         "in 2022 despite normal rainfall. Can the CoreStack data help explain what happened?")
YEAR = 2021   # agricultural year 2021-22: its rabi and zaid seasons are the dry months of early 2022
print(f"[data] 'early in 2022' is read as the dry season of agricultural year {YEAR} ({YEAR}-{YEAR - 1999}).")
years = cd.table("Krishna", grain="year")
cd.need(years, "hydro.precipitation", "hydro.et", "hydro.delta_g", "hseas.delta_g_rabi", "hseas.delta_g_zaid",
        "irr_ts", "drought.dry_spell")
snap = cd.table("Krishna")
cd.need(snap, "dg_neg_frac", "ctx_aquifer", "ctx_canal")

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

# Each hypothesis is an anomaly of the target year against the same micro-watershed's other years.
VARS = {"hydro.precipitation": "rain", "hydro.et": "et", "irr_ts": "irrigated", "hseas.delta_g_rabi": "dg_rabi",
        "hseas.delta_g_zaid": "dg_zaid", "drought.dry_spell": "dry_spell", "hydro.delta_g": "dg"}
base = (years.filter(pl.col("year") != YEAR).group_by("mws_id")
        .agg(*[pl.col(v).mean().alias(f"{k}_base") for v, k in VARS.items()],
             *[pl.col(v).std().alias(f"{k}_sd") for v, k in VARS.items()]))
t = (years.filter(pl.col("year") == YEAR).select("mws_id", *VARS).rename(VARS)
     .join(base, on="mws_id").join(snap.select("mws_id", "ctx_aquifer", "ctx_canal", "dg_neg_frac"), on="mws_id"))
z = {k: (pl.col(k) - pl.col(f"{k}_base")) / pl.col(f"{k}_sd") for k in VARS.values()}
t = t.with_columns(
    ((pl.col("rain") / pl.col("rain_base") - 1).abs() < 0.15).alias("rain_normal"),
    (z["dg_zaid"] < -1).alias("early_drying"),
    ((pl.col("dry_spell") > pl.col("dry_spell_base")) & (pl.col("ctx_aquifer") == "hard_rock")).alias("H1_rain_distribution"),
    ((z["irrigated"] > 0.5) & (pl.col("ctx_canal") == "no_canal")).alias("H2_more_extraction"),
    (pl.col("dg_neg_frac") >= 0.6).alias("H3_antecedent_depletion"),
    (z["et"] > 0.5).alias("H4_higher_et"),
)
kg.edge("o034", why="H3 uses the share of years with falling storage")
sub = t.filter(pl.col("rain_normal"))
for col, path in (("irrigated", ["e006", "e007"]), ("et", ["e009"])):
    r = cd.corr(sub.with_columns(z[col].alias("anom")), "anom", "dg_zaid")
    kg.check_sign(r, [kg.edges[e] for e in path], label=f"{col} anomaly vs zaid storage change, {YEAR}")

hit = sub.filter(pl.col("early_drying"))
H = ["H1_rain_distribution", "H2_more_extraction", "H3_antecedent_depletion", "H4_higher_et"]
print(f"\n{sub.height} of {t.height} micro-watersheds had rainfall within 15% of their own mean in {YEAR}; "
      f"{hit.height} of them lost unusually much storage in zaid (more than 1 sd below their other years).")
print(hit.select([pl.col(h).sum() for h in H]))
print(hit.select("mws_id", "ctx_aquifer", "ctx_canal", "rain", "rain_base", "dg_zaid", "dg_zaid_base", *H)
      .sort("dg_zaid").head(25))
print("\nUnexplained (no hypothesis holds):")
print(hit.filter(~pl.any_horizontal(H)).select("mws_id", "ctx_aquifer", "ctx_canal", "dg_zaid").head(20))
print("\nKG elements this answer relied on:")
print(kg.report())
