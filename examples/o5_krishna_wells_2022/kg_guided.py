"""O5 (KG-guided). Several farmers in the Krishna basin have reported that their wells dried up
unusually early in 2022 despite normal rainfall. Can the CoreStack data help explain what happened?

The KG turns "wells dried up" into a concept with known causes, says which of them a normal
rainfall total does and does not rule out, and says in which aquifers and canal settings each
cause operates. Each cause becomes one test against the micro-watershed's own baseline.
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
ap.add_argument("--basin", default="Krishna")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()

# [S1] "Wells dried up" is a well-failure event. The KG has no indicator for it, so the
#      explanation has to go through its causes.
kg.concept("well_failure", why="'wells dried up early' is a well-failure event")
kg.observed_by("well_failure")
kg.into("well_failure")            # e010 storage (-, in hard rock), e054 over-extraction (+)

# [S2] Groundwater storage is a stock: what fills it and what drains it are the candidate causes.
kg.into("groundwater_storage")     # e088 recharge (+), e007 extraction (-), e009 ET (-, where no canal)

# [S3] One level further back.
kg.into("groundwater_recharge")    # e002 rainfall (+), e003 rainfall variability (-, hard rock), e015 canal seepage, e027 tree cover (?)
kg.into("groundwater_extraction")  # e006 cropping intensity (+, where no canal), e005 market pull (no indicator)

# [S4] Timing. Wells that fail "early in 2022" fail before the 2022 monsoon, at the end of
#      agricultural year 2021-22: storage then reflects the 2021 monsoon's recharge and rabi and
#      summer pumping. CoRE's agricultural year runs July to June; YEAR below is the year label
#      your build uses for 2021-22 (check it). A normal rainfall total rules out e002 but not
#      e003 (how the rain fell) or the extraction and storage paths.
YEAR, BASE = 2021, (2015, 2020)

aoi = AoI(args.data, **kg.scope_kwargs(basin=args.basin))
static = aoi.mws.static.df()
annual = aoi.mws.between(f"{BASE[0]}-01-01", f"{YEAR}-12-31").annual.df()

# [S5] Indicators named by the KG, each computed from its registry expression, once for the
#      baseline years and once for the year in question.
IND = ["precip_mean", "dry_spell_mean", "ci_mean", "irr_share", "et_mean", "dg_mean",
       "aquifer_class", "soge_class", "n_canals", "rain_norm", "f_hill", "f_plain"]
for oid in ("o001", "o004", "o020", "o017", "o031"):
    kg.edge(oid, why="indicator used for this cause")
base = kg.indicator_table(annual.filter(pl.col("year").is_between(*BASE)), static, IND + ["dg_neg_frac"])
now = kg.indicator_table(annual.filter(pl.col("year") == YEAR), static, ["precip_mean", "dry_spell_mean", "ci_mean", "irr_share", "et_mean", "dg_mean"])
base = kg.add_contexts(base, dims=("aquifer", "canal", "rainfall", "terrain"))

# [S6] Known biases decide how storage is compared: modelled delta G leans negative and the
#      stage of extraction is a block figure, so storage is compared within each micro-watershed
#      against its own baseline, and the block figure is not used to rank micro-watersheds.
kg.caveats("o031", "o018")

t = now.join(base, on="mws_id", suffix="_base")
rel = lambda c: (pl.col(c) - pl.col(f"{c}_base")) / pl.col(f"{c}_base").abs()
t = t.with_columns(
    rel("precip_mean").alias("rain_dev"), rel("dry_spell_mean").alias("dry_spell_dev"),
    rel("ci_mean").alias("ci_dev"), rel("irr_share").alias("irr_dev"), rel("et_mean").alias("et_dev"),
    (pl.col("dg_mean") - pl.col("dg_mean_base")).alias("dg_anom"))

# [S7] Did the rain total look normal? Keep the micro-watersheds where it did, which is the case
#      the farmers describe.
t = t.with_columns((pl.col("rain_dev").abs() <= 0.15).alias("rain_normal"))

# [S8] One test per cause, each applied only in the context where the KG says it operates.
e003, e006, e009 = kg.edge("e003"), kg.edge("e006"), kg.edge("e009")
t = t.with_columns(
    # H1 rain fell badly although the total was normal. The KG's variability indicator (precip_cv)
    #    is inter-annual, so dry spells stand in for it; dry_spell -> recharge is not a KG edge.
    ((pl.col("dry_spell_dev") > 0.25) & (pl.col("ctx_aquifer") == "hard_rock")).alias("H1_rain_distribution"),
    # H2 more pumping: cropping intensity or irrigated share up, where no canal supplies water (e006).
    (((pl.col("ci_dev") > 0.10) | (pl.col("irr_dev") > 0.10)) & (pl.col("ctx_canal") == "no_canal")).alias("H2_more_extraction"),
    # H3 storage already run down before 2021: deficits in most baseline years (o034).
    (pl.col("dg_neg_frac") >= 0.6).alias("H3_antecedent_depletion"),
    # H4 higher evapotranspiration drawing on groundwater, where no canal (e009).
    ((pl.col("et_dev") > 0.10) & (pl.col("ctx_canal") == "no_canal")).alias("H4_higher_et"),
)
kg.edge("o034", why="H3 uses the share of years with falling storage")

# [S9] Check the KG's expected signs on the data: across micro-watersheds with normal rain,
#      the 2021 storage anomaly should fall as extraction rises (e006 then e007: + then -).
sub = t.filter(pl.col("rain_normal"))
for col, path in (("ci_dev", [e006, kg.edges["e007"]]), ("et_dev", [e009])):
    r = sub.select(pl.corr(col, "dg_anom", method="spearman")).item() if sub.height > 5 else None
    kg.check_sign(r, path, label=f"{col} vs 2021 storage anomaly")

# [S10] Answer: which causes hold where, among micro-watersheds whose storage fell in 2021-22
#       while their rain total was normal.
hit = sub.filter(pl.col("dg_anom") < 0)
H = ["H1_rain_distribution", "H2_more_extraction", "H3_antecedent_depletion", "H4_higher_et"]
print(f"\n{hit.height} of {sub.height} micro-watersheds with normal rainfall lost storage in {YEAR}.")
print(hit.select([pl.col(h).sum() for h in H]))
print(hit.select("mws_id", "ctx_aquifer", "ctx_canal", "rain_dev", "dry_spell_dev", "ci_dev", "dg_anom", *H)
      .sort("dg_anom").head(25))
print("\nUnexplained (no hypothesis holds): candidates for field checks and for new KG edges.")
print(hit.filter(~pl.any_horizontal(H)).select("mws_id", "ctx_aquifer", "ctx_canal", "dg_anom").head(20))
print("\nKG elements this answer relied on:")
print(kg.report())
