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
from core_lens.base.namespaces.stats import AnomalyTsMethod, ChangeMethod, CorrelateMethod, SimilarityMethod, TestMethod
from core_lens.entities import MWSEntity

from kglens import KG

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True)
ap.add_argument("--basin", default="Krishna")
args = ap.parse_args()
AoI.register(MWSEntity)
kg = KG()
QUERY = ("Several farmers in the Krishna basin have reported that their wells dried up unusually early "
         "in 2022 despite normal rainfall. Can the CoreStack data help explain what happened?")

# [S1] Map the phrase to a concept. kg.suggest() proposes entry points from the query (here
#      well_failure, through its id, label and aliases such as "wells dried"). The chosen id is
#      still written out explicitly below, so that the trace can be checked against the query.
kg.suggest(QUERY, k=5)
SEED = "well_failure"
kg.concept(SEED, why="'wells dried up early' is a well-failure event")
kg.observed_by(SEED)                     # none: well failure has no indicator, so go through its causes

# [S2] Walk upstream three hops from well failure: what drains or fails to fill groundwater
#      storage. kg.upstream() returns the subgraph; it is cited so the run records every edge.
causes = kg.upstream(SEED, hops=3)
causes.show()
causes.cite("candidate cause of well failure")
print("[KG gap] concepts on the causal chain with no indicator:", causes.gaps())

# [S3] The four testable causes, written out explicitly (each must be in the traversed subgraph):
#      H1 how the rain fell (e003, hard rock), H2 more pumping as cropping intensifies (e006, no
#      canal), H3 storage already run down before the year (o034), H4 higher evapotranspiration
#      drawing on groundwater (e009, no canal). Market pull (e005) has no indicator.
H_EDGES = {"H1": "e003", "H2": "e006", "H4": "e009"}
assert set(H_EDGES.values()) <= set(causes.edges), "a hypothesis edge is not upstream of well failure"
dims = causes.context_dims()             # aquifer and canal: the contexts these edges depend on

# [S4] Timing. Wells that fail "early in 2022" fail before the 2022 monsoon, at the end of
#      agricultural year 2021-22: storage then reflects the 2021 monsoon's recharge and rabi and
#      summer pumping. CoRE's agricultural year runs July to June; YEAR below is the year label
#      your build uses for 2021-22 (check it). A normal rainfall total rules out e002 but not
#      e003 (how the rain fell) or the extraction and storage paths.
YEAR, BASE = 2021, (2015, 2020)
aoi = AoI(args.data, **kg.scope_kwargs(basin=args.basin))
annual = aoi.mws.between(f"{BASE[0]}-01-01", f"{YEAR}-12-31").annual
static = aoi.mws.static.df()

# [S5] Indicators named by the KG for each cause (they must be among the subgraph's indicators),
#      and the context classes the hypothesis edges depend on. The KG observes evapotranspiration
#      only as ET/P (o040, et_p_ratio); with rainfall normal, the anomaly of ET itself is used.
CAUSE_IND = {"rain": "precip_mean", "dry_spell": "dry_spell_mean", "ci": "ci_mean", "et": "hydro.et", "dg": "dg_mean"}
in_sg = set(causes.indicator_ids()) | {"dry_spell_mean"}   # dry spells stand in for e003's variability (see S8)
assert {v for v in CAUSE_IND.values() if v in kg.indicators} <= in_sg
for oid in ("o001", "o004", "o020", "o040", "o031"):
    kg.edge(oid, why="indicator used for this cause")
base = kg.indicator_table(annual.df().filter(pl.col("year").is_between(*BASE)), static,
                          ["dg_neg_frac"] + kg.context_inputs(dims))
base = kg.add_contexts(base, dims=dims)

# [S6] Known biases decide how storage is compared: modelled delta G leans negative and the
#      stage of extraction is a block figure, so storage is compared within each micro-watershed
#      against its own baseline, and the block figure is not used to rank micro-watersheds.
kg.caveats("o031", "o018")

# [S7] CoRE Lens scores each cause's field for 2021-22 against the micro-watershed's own
#      2015-20 baseline (timeseries anomaly, MAD score). kg.column() finds the CoRE Lens column
#      of the field each KG indicator aggregates. CoRE Lens's MAD needs 8 baseline years per
#      micro-watershed and silently drops the rest; the annual series is shorter, so when every
#      micro-watershed is dropped the same score is computed here (CORE_LENS_ISSUES.md, I4).


def anomaly_score(col: str) -> pl.DataFrame:
    res = annual.stats.anomaly(col, mode="timeseries", method=AnomalyTsMethod.MAD,
                               baseline=BASE, target_years=(YEAR, YEAR), threshold=2.0)
    d = res.df()
    if d.height:
        return d.select("mws_id", "anomaly_score")
    print(f"[CoRE Lens] anomaly({col!r}) dropped {res.metadata.get('n_entities_dropped')} micro-watersheds "
          f"(too few baseline years); computing the MAD score directly")
    a = annual.df()
    ref = (a.filter(pl.col("year").is_between(*BASE)).group_by("mws_id")
           .agg(pl.col(col).median().alias("med"), pl.col(col).alias("v"))
           .with_columns((pl.col("v").list.eval((pl.element() - pl.element().median()).abs()).list.median() * 1.4826)
                         .clip(lower_bound=1e-12).alias("scale")))
    return (a.filter(pl.col("year") == YEAR).join(ref, on="mws_id")
            .select("mws_id", ((pl.col(col) - pl.col("med")) / pl.col("scale")).alias("anomaly_score")))


t = base
for name, ind in CAUSE_IND.items():
    a = anomaly_score(kg.column(ind, annual))
    t = t.join(a.select("mws_id", pl.col("anomaly_score").alias(f"{name}_score")), on="mws_id", how="left")

# [S8] Did the rain total look normal? Keep the micro-watersheds where it did, which is the case
#      the farmers describe. Then one test per cause, each applied only in the context where the
#      KG says it operates. The KG's variability indicator (precip_cv) is inter-annual, so dry
#      spells stand in for e003; dry_spell -> recharge is not a KG edge.
t = t.with_columns((pl.col("rain_score").abs() < 1.0).alias("rain_normal"))
t = t.with_columns(
    ((pl.col("dry_spell_score") > 1.0) & (pl.col("ctx_aquifer") == "hard_rock")).alias("H1_rain_distribution"),
    ((pl.col("ci_score") > 1.0) & (pl.col("ctx_canal") == "no_canal")).alias("H2_more_extraction"),
    (pl.col("dg_neg_frac") >= 0.6).alias("H3_antecedent_depletion"),
    ((pl.col("et_score") > 1.0) & (pl.col("ctx_canal") == "no_canal")).alias("H4_higher_et"),
)
kg.edge("o034", why="H3 uses the share of years with falling storage")

# [S9] Check the KG's expected signs on the data with CoRE Lens: across micro-watersheds with
#      normal rain, the storage anomaly should fall as cropping (e006 then e007: + then -) and
#      ET (e009: -) rise.
sub = t.filter(pl.col("rain_normal"))
for col, path in (("ci_score", ["e006", "e007"]), ("et_score", ["e009"])):
    r = None
    if sub.height > 5:
        c = kg.as_result(sub, annual).stats.correlate([col, "dg_score"], method=CorrelateMethod.SPEARMAN).df()
        r = c["correlation"][0] if c.height else None
    kg.check_sign(r, [kg.edges[e] for e in path], label=f"{col} vs {YEAR} storage anomaly")

# [S10] Answer: which causes hold where, among micro-watersheds whose storage fell in 2021-22
#       while their rain total was normal.
hit = sub.filter(pl.col("dg_score") < 0)
H = ["H1_rain_distribution", "H2_more_extraction", "H3_antecedent_depletion", "H4_higher_et"]
print(f"\n{hit.height} of {sub.height} micro-watersheds with normal rainfall lost storage in {YEAR}.")
print(hit.select([pl.col(h).sum() for h in H]))
print(hit.select("mws_id", "ctx_aquifer", "ctx_canal", "rain_score", "dry_spell_score", "ci_score", "dg_score", *H)
      .sort("dg_score").head(25))
print("\nUnexplained (no hypothesis holds): candidates for field checks and for new KG edges.")
print(hit.filter(~pl.any_horizontal(H)).select("mws_id", "ctx_aquifer", "ctx_canal", "dg_score").head(20))
print("\nKG elements this answer relied on:")
print(kg.report())
