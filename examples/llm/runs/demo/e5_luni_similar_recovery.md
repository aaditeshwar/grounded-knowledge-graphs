# e5_luni_similar_recovery: We are planning a watershed restoration project in the Luni basin. Find microwatersheds in other basins that have similar terrain and hydrological characteristics but have shown recovery in groundwater levels, so we can learn from their interventions.

Model: files:claude-opus-5.5 · plan mode: full · status: done

## Stage: code_baseline

### System prompt

```text
You are an expert Python data analyst who writes code with the CoRE Lens library and Polars to answer questions about Indian micro-watersheds from CoRE Stack data. Write one complete, runnable Python script. Use the CoRE Lens API as documented; do not invent other libraries or data. Explain the reasoning briefly in comments, state the assumptions you make, and print the answer in a form a domain expert can check.
```

### Prompt

````text
# CoRE Lens: short API reference

CoRE Lens reads CoRE Stack data (Parquet files) for an area of interest (AoI) and returns Polars data with a `stats` namespace.

```python
import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity              # micro-watersheds (also: waterbody, tehsil, farms)
from core_lens.base.view import Season                # Season.KHARIF, RABI, ZAID (summer), CURRENT
from core_lens.base.namespaces.stats import (ChangeMethod, CorrelateMethod, SimilarityMethod,
                                             TestMethod, AnomalyTsMethod, AnomalyCrossMethod)

AoI.register(MWSEntity)                                   # once, before creating an AoI
aoi = AoI(data_root, basin_name="Krishna")                # or district="Nashik", state=["Maharashtra"], tehsil=...,
                                                          # or bbox=(minx, miny, maxx, maxy)
view = aoi.mws                                            # a lazy View of the AoI's micro-watersheds
view = view.where(aquifer_class="Hard Rock")              # filter on static attribute columns (AND-ed)
view = view.between("2015-01-01", "2021-12-31")           # time filter by date range
view = view.between(season=Season.KHARIF, year=(2018, 2023))   # or by season (year= only works with season=)

static = view.static        # Result: one row per micro-watershed (key column mws_id; also state, district, basin_name, tehsil)
annual = view.annual        # Result: one row per micro-watershed and year (column year; agricultural-year label)
sub    = view.sub_annual    # Result: one row per micro-watershed and date (column sub_annual_date)
```

## Result

| Method | Returns |
|---|---|
| `r.df()` | `pl.DataFrame` |
| `r.lazy()` | `pl.LazyFrame` |
| `r.columns` | column names |
| `r.derive(name, expr)` | new Result with column `name` = Polars expression, computed row by row |
| `r.aggregate(*exprs, by=None)` | `by=None`: one row per micro-watershed over all its rows (e.g. mean over years). `by="year"` (annual or sub-annual); `by="month" / "year_month" / "season" / "season_year"` (sub-annual only), each per micro-watershed |
| `r.gdf()`, `r.with_geometry()` | geometries |

## r.stats

| Method | Returns |
|---|---|
| `describe(columns=None)` | summary statistics |
| `change(column, from_period: int, to_period: int, method=ChangeMethod.ABSOLUTE \| PERCENTAGE \| TREND)` | one row per micro-watershed; TREND gives an OLS `slope` per year between the two years |
| `correlate(columns: list[str], method=CorrelateMethod.PEARSON \| SPEARMAN \| KENDALL, across="entity", group_by=None, min_obs=3)` | pooled: `column_a, column_b, correlation, p_value`. With `group_by=<column>`: one correlation per value of that column (`<group_by>, correlation, p_value, n_obs`). Use `group_by` to correlate within classes of a categorical column |
| `similarity(target: str, columns: dict[str, None], method=SimilarityMethod.EUCLIDEAN \| COSINE \| MAHALANOBIS \| MANHATTAN, top_n=10)` | the `top_n` micro-watersheds most similar to `target` (an `mws_id`) on the given columns: `mws_id, similarity_score, rank` |
| `test(column, groups=None, periods=None, against=None, method=None, significance_level=0.05)` | compare two groups (a boolean or two-valued column), two periods (`[(2014, 2018), (2019, 2023)]`) or a constant. The result's `.metadata` has `method`, `p_value` and `significant` |
| `anomaly(column, mode="timeseries" \| "cross_sectional", method=AnomalyTsMethod.MAD \| STL \| CUSUM or AnomalyCrossMethod.ZSCORE \| IQR \| PERCENTILE \| THRESHOLD, baseline=(y0, y1), target_years=(y0, y1), threshold=2.0)` | anomaly scores (`anomaly_score`); timeseries mode scores each micro-watershed against its own baseline years |

The stats methods take column names, not expressions: add derived quantities first with `derive` or in Polars. To run stats on a table you built yourself, keep it as a Result (use `derive` and `aggregate`), or compute the statistic in Polars or scipy.

## Columns

The names below are the probable CoRE Lens column names (the CoRE Stack field without its dataset prefix). **They are not confirmed**: check `result.columns` and fail with a clear message if a column is missing.


- annual / ci: cropping_intensity, doubly_cropped_area, single_cropped_area, single_kharif_cropped_area, single_non_kharif_cropped_area, triply_cropped_area
- annual / drought: dry_spell, kharif_cropped, kharif_cropped_area, moderate, monsoon_onset, severe
- annual / fire: fire_count_per_year
- annual / hseas: precipitation_kharif
- annual / hydro: delta_g, et, precipitation, runoff, welldepth
- annual / lulc: barrenlands_area, built_up_area, k_water_area, kr_water_area, krz_water_area, shrub_scrub_area, tree_forest_area
- annual / nrega: community_assets, irrigation_on_farms, land_restoration, nrega_n (name uncertain), off_farm_livelihood_assets, other_farm_works, plantations, soil_and_water_conservation
- annual / swb: kharif_area, rabi_area, total_area, zaid_area
- static / anty: anty_area_covered (name uncertain), fpo_available, fpo_known, total_hhd, total_hhd_having_piped_water_connection, total_hhd_mobilized_into_shg, total_hhd_source_of_minor_forest_production, total_hhd_with_kuccha_wall_kuccha_roof
- static / aquifer: aquifer_class, pa_alluvium, pa_basalt
- static / canal: canal_n (name uncertain)
- static / conn: n_upstream
- static / degr: farm_to_barren_area, farm_to_scrub_land_area, total_degradation_area
- static / fac: fac_area_covered (name uncertain), bank_branch_distance_in_km, cooperative_cat_distance_in_km, financial_inclusion_cat_distance_in_km
- static / fringe: forest_fringe_area_in_ha, tree_deforestation_fringe_area_in_ha, tree_degradation_fringe_area_in_ha
- static / gc: gc_n (name uncertain)
- static / mine: mine_n (name uncertain)
- static / ndvi: shrub_slope, shrub_trend
- static / other: area_ha, rain_factor
- static / rest: mosaic_restoration_area, protection_area, wide_scale_restoration_area
- static / river: river_n (name uncertain)
- static / soge: class_name, soge_dev
- static / soil: nutrient percentiles {k,n,p}_p{05,10,20,...,95}_in_kg_per_ha and oc_p{05,...,95}_in_percent
- static / tcd: forest_to_farm_area, total_tree_cover_decrease_area
- static / tci: total_tree_cover_increase_area
- static / terrain: hill_slope_area, plain_area, ridge_area, slopy_area, terrain_description
- static / tig: shrubs_trees_area_in_ha, tree_loss_in_tree_in_shrub_area_in_ha
- static / urb: total_urbanization_area, tree_farm_to_built_up_area
- static / vill: area_livestock, area_social, buffalo, cattle, goat, literacy, pig, pop, sc, sheep, st
- sub_annual / hydro: precipitation, et, soil_moisture (column sub_annual_date)

Data root: read it from the command line (argparse --data, default 'DATA_ROOT').

Question: We are planning a watershed restoration project in the Luni basin. Find microwatersheds in other basins that have similar terrain and hydrological characteristics but have shown recovery in groundwater levels, so we can learn from their interventions.

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
"""
Luni basin restoration planning: find micro-watersheds (MWS) in OTHER basins that look like Luni MWS
(terrain + hydro-climate) and whose groundwater has recovered, then show what interventions they had.

Approach
1. Build one feature profile per MWS:
   terrain shares (plain, slopy, hill_slope, ridge as % of area), mean precipitation, ET/P, runoff/P,
   aquifer class (used as an exact-match filter, not a distance term).
2. Target profile = the median Luni MWS (or one MWS given with --target-mws).
3. Recovery in candidate MWS = rising groundwater storage in the recent period:
   OLS slope of welldepth over the recent years > 0 AND mean delta_g in the recent period
   higher than in the earlier period.
4. Similarity = Euclidean distance on z-scored features (z-scores computed over all MWS loaded).
   CoRE Lens' stats.similarity works within one Result, and the candidates come from several AoIs,
   so the distance is computed in Polars with the same logic.
5. For the closest recovered MWS, print NREGA works (counts per category) next to the Luni median.

Assumptions
- welldepth is cumulative delta_g (mm); a positive slope = groundwater storage rising (recovery).
- Candidate basins are a list of semi-arid/arid basins (editable with --basins).
- Year column is an agricultural-year label castable to its start year.
- NREGA columns are counts of works; they show what was done, not that it caused the recovery.
"""
import argparse
import sys

import numpy as np
import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity

DEFAULT_BASINS = ["Mahi", "Sabarmati", "Banas", "Chambal", "Narmada", "Tapi", "Godavari",
                  "Krishna", "Pennar", "Cauvery", "Kutch and Saurashtra"]
TERRAIN = ["plain_area", "slopy_area", "hill_slope_area", "ridge_area"]
HYDRO = ["precipitation", "et", "runoff", "delta_g", "welldepth"]
NREGA = ["soil_and_water_conservation", "irrigation_on_farms", "land_restoration", "plantations",
         "community_assets", "other_farm_works", "off_farm_livelihood_assets"]


def require(cols_avail, cols, label):
    missing = [c for c in cols if c not in cols_avail]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(cols_avail)}")


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def load_basin(data_root, basin, recent_from):
    """One row per MWS with features, recovery indicators and NREGA totals."""
    view = AoI(data_root, basin_name=basin).mws
    s_r, a_r = view.static, view.annual
    require(s_r.columns, ["mws_id", "area_ha"] + TERRAIN, f"{basin} static")
    require(a_r.columns, ["mws_id", "year"] + HYDRO, f"{basin} annual")
    s_cols = ["mws_id", "area_ha", "district"] + TERRAIN + [c for c in ["aquifer_class", "terrain_description"]
                                                             if c in s_r.columns]
    s = s_r.df().select([c for c in s_cols if c in s_r.columns]).with_columns(pl.lit(basin).alias("basin"))
    s = s.with_columns([(100 * pl.col(c) / pl.col("area_ha")).alias(c.replace("_area", "_pct")) for c in TERRAIN])

    nrega = [c for c in NREGA if c in a_r.columns]
    a = year_as_int(a_r.df())
    recent = pl.col("year") >= recent_from

    def slope(col):
        # OLS slope of col on year within the recent period, per MWS
        x, y = pl.col("year").filter(recent).cast(pl.Float64), pl.col(col).filter(recent)
        return ((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum()

    agg = a.group_by("mws_id").agg(
        pl.col("precipitation").mean().alias("P_mm"),
        (pl.col("et").mean() / pl.col("precipitation").mean()).alias("ET_over_P"),
        (pl.col("runoff").mean() / pl.col("precipitation").mean()).alias("Q_over_P"),
        pl.col("delta_g").filter(~recent).mean().alias("dG_early_mm"),
        pl.col("delta_g").filter(recent).mean().alias("dG_recent_mm"),
        slope("welldepth").alias("welldepth_slope_recent"),
        *[pl.col(c).sum().alias(c) for c in nrega],
    )
    return s.join(agg, on="mws_id", how="inner")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--target-basin", default="Luni")
    ap.add_argument("--target-mws", default=None, help="match one Luni MWS instead of the Luni median")
    ap.add_argument("--basins", nargs="+", default=DEFAULT_BASINS)
    ap.add_argument("--recent-from", type=int, default=2018, help="first year of the 'recent' period")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    luni = load_basin(args.data, args.target_basin, args.recent_from)
    others = []
    for b in args.basins:
        if b == args.target_basin:
            continue
        try:
            others.append(load_basin(args.data, b, args.recent_from))
            print(f"loaded {b}: {others[-1].height:,} MWS")
        except SystemExit as e:
            print(f"skip {b}: {e}")
        except Exception as e:  # basin not in the data root, etc.
            print(f"skip {b}: {type(e).__name__}: {e}")
    if not others:
        sys.exit("No candidate basins could be loaded.")
    cand = pl.concat(others, how="diagonal_relaxed")
    allm = pl.concat([luni, cand], how="diagonal_relaxed")

    feats = [c.replace("_area", "_pct") for c in TERRAIN] + ["P_mm", "ET_over_P", "Q_over_P"]
    mu = {f: allm[f].mean() for f in feats}
    sd = {f: allm[f].std() or 1.0 for f in feats}

    # --- Target profile -------------------------------------------------------------------------
    if args.target_mws:
        tgt = luni.filter(pl.col("mws_id") == args.target_mws)
        if tgt.height == 0:
            sys.exit(f"{args.target_mws} not found in {args.target_basin}")
        target = {f: tgt[f][0] for f in feats}
        tgt_aq = tgt["aquifer_class"][0] if "aquifer_class" in tgt.columns else None
    else:
        target = {f: luni[f].median() for f in feats}
        tgt_aq = (luni["aquifer_class"].mode()[0] if "aquifer_class" in luni.columns else None)
    print(f"\nTarget ({args.target_mws or args.target_basin + ' median'}), aquifer class = {tgt_aq}")
    print(pl.DataFrame({"feature": feats, "target": [target[f] for f in feats],
                        "luni_p25": [luni[f].quantile(0.25) for f in feats],
                        "luni_p75": [luni[f].quantile(0.75) for f in feats]}))
    print(f"Luni: {luni.height:,} MWS; share with rising groundwater (recent slope>0): "
          f"{(luni['welldepth_slope_recent'] > 0).mean():.2f}")

    # --- Recovered candidates ---------------------------------------------------------------
    rec = cand.filter((pl.col("welldepth_slope_recent") > 0) & (pl.col("dG_recent_mm") > pl.col("dG_early_mm")))
    if tgt_aq is not None and "aquifer_class" in rec.columns:
        rec = rec.filter(pl.col("aquifer_class") == tgt_aq)
    print(f"\nCandidates with groundwater recovery (and same aquifer class): {rec.height:,} of {cand.height:,}")

    dist = sum(((pl.col(f) - mu[f]) / sd[f] - (target[f] - mu[f]) / sd[f]) ** 2 for f in feats).sqrt()
    ranked = rec.drop_nulls(subset=feats).with_columns(dist.alias("distance")).sort("distance").head(args.top)
    ranked = ranked.with_columns(pl.int_range(1, pl.len() + 1).alias("rank"))

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_float_precision(2)
    print(f"\n=== Top {args.top} similar MWS with groundwater recovery (smaller distance = more similar) ===")
    print(ranked.select("rank", "mws_id", "basin", "district", "distance", *feats,
                        "dG_early_mm", "dG_recent_mm", "welldepth_slope_recent"))

    nrega = [c for c in NREGA if c in ranked.columns]
    if nrega:
        print("\n=== NREGA works in these MWS (total over all years) vs Luni median MWS ===")
        print(ranked.select("rank", "mws_id", "basin", *nrega))
        comp = pl.DataFrame({
            "work": nrega,
            "matched_recovered_median": [ranked[c].median() for c in nrega],
            "luni_median": [luni[c].median() for c in nrega],
            "all_recovered_median": [rec[c].median() for c in nrega],
            "non_recovered_median": [cand.join(rec.select("mws_id"), on="mws_id", how="anti")[c].median() for c in nrega],
        })
        print(comp)
    print("\nBasin mix of the top matches:")
    print(ranked.group_by("basin").agg(pl.len().alias("n")).sort("n", descending=True))


if __name__ == "__main__":
    main()
```

The first table is the Luni target profile (terrain shares, rainfall, ET/P, runoff/P) with the Luni interquartile range, so you can see how typical the target is.
The ranked table lists MWS in other basins with the same aquifer class and rising groundwater since --recent-from; distance is in standard-deviation units (below about 1 is a close match).
dG_early vs dG_recent and welldepth_slope_recent show how strong each recovery is; check these against rainfall, since a wetter recent period alone can explain it.
The NREGA table shows which kinds of works (soil and water conservation, land restoration, etc.) are over-represented in recovered matches compared with Luni and with non-recovered MWS; these are leads for field visits, not proof of cause.
Change --target-mws to match a specific Luni project site instead of the basin median.

````

## Stage: plan

### System prompt

```text
You plan queries to a knowledge-graph service called KGLens. The knowledge graph (KG) is a curated causal graph of micro-watershed hydrology, land use and livelihoods in India: concepts (stocks, flows, conditions), causal edges with signs and the contexts they hold in, indicators that measure concepts from CoRE Stack data, and diagnostic conditions. Another model will later write data-analysis code for the user's question, and will be given the KGLens answers as grounded clarification. Choose the queries whose answers that model needs to answer the question comprehensively and correctly: which concepts the question is about, their causes or effects, the contexts that switch relationships on or off, confounders, how things are measured, and any diagnostic conditions. Reply with JSON only.
```

### Prompt

````text
KGLens queries (answer with JSON; parameters may be KG ids or plain phrases):
- find_concepts(text: phrase from the question, entity_type: mws | waterbody (optional), k: int, default 8)
  Find the KG concepts (variables, stocks, flows, conditions) a phrase refers to, with ids, labels and aliases. Use first when unsure of ids.
- enumerate_causes(concept: id or phrase, context: optional, e.g. 'hard rock, no canal' or {"aquifer": "hard_rock"}, hops: 1-4, default 2, entity_type: optional)
  What drives a concept: upstream causes with signs, mechanisms, the contexts each edge holds in, and how each cause is measured. Use for 'why did X happen', 'what explains X', 'what affects X'.
- enumerate_outcomes(concept: id or phrase, context: optional, hops: 1-4, default 2, entity_type: optional)
  What a concept leads to: downstream effects with signs, mechanisms and contexts. Use for 'what happens if X changes', 'impact of X', 'what does X affect'.
- explain_link(source: id or phrase, target: id or phrase, context: optional, max_hops: 1-5, default 4)
  All causal paths between two concepts, the expected sign of each path, the contexts each edge needs, and which ends can be measured. Use for 'is there a relationship between X and Y', 'does X affect Y'.
- find_confounders(source: id or phrase, target: id or phrase, hops: 1-3, default 2)
  Other causes of the target that do not pass through the source, with their indicators, so code can control or stratify for them. Use with explain_link when testing a relationship.
- how_to_measure(concept: id or phrase)
  Indicators that observe a concept: expression over CoRE Stack fields, unit, sign, scale and known biases; or the nearest measurable proxies if it has none.
- list_conditions(about: id or phrase (optional), text: optional phrase, entity_type: optional)
  Derived stress or opportunity conditions (diagnostic rules) about a concept or matching a phrase, with label and grounding. Use for 'which areas are stressed', 'prioritise', 'where is X a problem'.
- describe_condition(condition: rule id or phrase)
  How a condition is diagnosed: trigger and intensity, each signal's indicator and thresholds (with context-dependent values), context gates, grounding in the KG and known gaps.
- describe_contexts(dimensions: optional list, e.g. ['aquifer','canal'], concept: optional id or phrase: contexts that switch edges around it)
  Context classes (aquifer, canal, rainfall regime, terrain, groundwater category, cropping) with their definitions as expressions over indicators. Use when results must be stratified or an edge holds only in some places.

KG concepts (id | label | some aliases):
rainfall | Rainfall | rain, precipitation, monsoon rainfall
rainfall_variability | Monsoon variability | rainfall variability, erratic monsoon, uneven rainfall
dry_spell | Dry spell | dry spells, break in monsoon, monsoon break
drought | Agricultural drought | drought, agricultural drought, meteorological drought
aquifer_type | Aquifer type and quality | aquifer, geology, hard rock
terrain | Slope and terrain | slope, topography, hilly
canal_inflow | Canal water import | canal water, canal supply, imported water
river_flood | River flood | flood, flooding, inundation
population | Population | people, population density, households
livestock_population | Livestock numbers | livestock, cattle, animals
mining_extent | Mining | mining, quarrying, mines
groundwater_extraction | Groundwater extraction | groundwater use, pumping, over-pumping
stage_of_extraction | Stage of groundwater extraction | stage of groundwater extraction, SoGE, groundwater category
cropping_intensity | Cropping intensity | cropping intensity, double cropping, area cropped more than once
canal_irrigation | Canal irrigation applied | canal irrigation, surface irrigation, command area irrigation
canal_seepage | Canal and field seepage | canal seepage, conveyance losses, return flow
deforestation | Clearing of tree cover | deforestation, tree felling, forest clearing
grazing_offtake | Grazing on commons | grazing, overgrazing, grazing pressure
urban_conversion | Conversion to built-up | urbanisation, urbanization, built-up expansion
tank_siltation | Tank siltation | siltation, sedimentation, silt in tanks
waterbody_encroachment | Encroachment of waterbodies | encroachment, tank encroachment, pond encroachment
forest_fire | Forest fire | forest fire, wildfire, fire
groundwater_storage | Groundwater storage | groundwater, groundwater level, water table
groundwater_depth | Depth to groundwater | depth to water, water level depth, water table depth
groundwater_recharge | Groundwater recharge | recharge, groundwater recharge, infiltration to aquifer
surface_water_storage | Surface water storage | surface water, tanks and ponds, water bodies
soil_moisture | Kharif soil moisture | soil moisture, kharif soil moisture, residual moisture
evapotranspiration | Evapotranspiration | evapotranspiration, ET, crop water use
tree_cover | Tree and forest cover | tree cover, forest cover, forest
commons_area | Area of commons | commons, common lands, village commons
commons_vegetation | Vegetation on commons | vegetation on commons, pasture quality, common land greenness
soil_health | Soil and land condition | soil health, land degradation, soil condition
soil_nutrients | Soil nutrient status | soil nutrients, soil fertility, NPK
crop_yield | Crop output | yield, crop yield, farm output
crop_failure | Crop failure | crop failure, crop loss, failed crop
rabi_cropped_area | Rabi and summer cropped area | rabi area, rabi crop, winter crop
well_failure | Well failure | wells dried, wells drying up, dry wells
borewell_deepening | Deeper drilling | deeper borewells, deepening wells, drilling deeper
distress_migration | Distress migration | migration, distress migration, seasonal migration
fish_production | Fishery output | fishery, fish production, fish catch
waterbody_water_storage | Water held in the waterbody | tank water, pond water, waterbody fill
waterbody_siltation | Siltation of the waterbody | waterbody siltation, tank silt, pond siltation
zoi_cropping_intensity | Cropping intensity in the zone of influence | zone of influence cropping, cropping around the tank, command of the tank

KG conditions (diagnostic rules; id | label):
groundwater.over_extraction | Groundwater over-extraction
groundwater.irrigation_expansion | Irrigation expanding on a depleting aquifer
groundwater.water_balance_deficit | Water use exceeds rainfall
groundwater.recharge_opportunity | Groundwater recharge opportunity
drought.kharif_drought | Recurrent kharif drought
drought.unstable_sowing | Unstable kharif sowing
irrigation.rabi_water_shortfall | Rabi irrigation water falling short
irrigation.waterlogging | Waterlogging and salinity risk in canal commands
waterbody_shrinkage | Tanks and ponds shrinking or drying early
soil.nutrient_deficiency | Low soil nutrients
soil.erosion | Erosion risk on sloping farmland
productivity.farmland_abandonment | Farmland going out of use
productivity.declining_intensity | Cropping intensity declining
productivity.rice_fallow_opportunity | Unused rabi on residual moisture (rice fallows)
urban_encroachment | Farmland lost to built-up
livestock_water_scarcity | Water scarcity for livestock
fodder.grazing_pressure | Grazing pressure on commons
fodder.commons_degradation | Commons degrading
fishery_potential | Water bodies suited to fish culture
agroforestry_opportunity | Tree-based restoration opportunity
forest.tree_cover_loss | Net loss of tree cover
forest.fringe_degradation | Forest edges degrading
forest.fire | Frequent forest fires
multidimensional_vulnerability | Multi-sector vulnerability
drinking_water.scarcity | Drinking water scarcity
drinking_water.salinity | Saline groundwater
drinking_water.mining | Mining near water sources
flood_exposure | Flood exposure

Context classes: rainfall: semi_arid, dry_subhumid, humid; aquifer: saline, alluvium, hard_rock; terrain: hilly, undulating, plain; gw_category: over_exploited, critical, semi_critical, safe, saline_gw; canal: canal_present, no_canal; cropping: intensive, under_sown, single_season, moderate

Question: We are planning a watershed restoration project in the Luni basin. Find microwatersheds in other basins that have similar terrain and hydrological characteristics but have shown recovery in groundwater levels, so we can learn from their interventions.

Return JSON with 2 to 5 queries. Use KG ids from the lists where you can; a plain phrase is also accepted and will be matched. Give a context only if the question names one.

JSON format:
{
 "queries": [
  {
   "type": "one of the query types",
   "params": {
    "...": "..."
   },
   "why": "one line: what this query contributes to answering the question"
  }
 ],
 "notes": "optional: anything in the question the KG queries will not cover"
}
````

### Response

````text
{
 "queries": [
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "groundwater_storage",
    "hops": 2
   },
   "why": "Lists what drives groundwater levels (recharge, extraction, rainfall, land cover, waterbodies) with indicators, so recovery can be attributed to intervention-related drivers rather than rainfall alone."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "groundwater_storage"
   },
   "why": "Specifies the CoRE Stack indicator, unit and biases for groundwater level so 'recovery' can be computed as a trend over time."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["terrain", "aquifer", "rainfall", "canal", "gw_category"]
   },
   "why": "Defines terrain, aquifer, rainfall regime, canal and groundwater category classes as indicator expressions, giving the features to match Luni micro-watersheds with similar ones elsewhere."
  },
  {
   "type": "find_confounders",
   "params": {
    "source": "groundwater_recharge",
    "target": "groundwater_storage",
    "hops": 2
   },
   "why": "Identifies non-intervention causes of groundwater change (rainfall variability, canal inflow, reduced extraction) to control for when selecting genuine recovery cases."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.recharge_opportunity"
   },
   "why": "Shows how recharge potential is diagnosed, which helps characterise the Luni target and which intervention types fit similar settings."
  }
 ],
 "notes": "The KG does not record specific watershed interventions or basin boundaries; identifying what interventions occurred in recovering micro-watersheds (e.g. new waterbodies, tree cover gain) must be inferred from data changes or external records."
}

````

## Stage: code_kg

### System prompt

```text
You are an expert Python data analyst who writes code with the CoRE Lens library and Polars to answer questions about Indian micro-watersheds from CoRE Stack data. Write one complete, runnable Python script. Use the CoRE Lens API as documented; do not invent other libraries or data. Explain the reasoning briefly in comments, state the assumptions you make, and print the answer in a form a domain expert can check.
```

### Prompt

````text
# CoRE Lens: short API reference

CoRE Lens reads CoRE Stack data (Parquet files) for an area of interest (AoI) and returns Polars data with a `stats` namespace.

```python
import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity              # micro-watersheds (also: waterbody, tehsil, farms)
from core_lens.base.view import Season                # Season.KHARIF, RABI, ZAID (summer), CURRENT
from core_lens.base.namespaces.stats import (ChangeMethod, CorrelateMethod, SimilarityMethod,
                                             TestMethod, AnomalyTsMethod, AnomalyCrossMethod)

AoI.register(MWSEntity)                                   # once, before creating an AoI
aoi = AoI(data_root, basin_name="Krishna")                # or district="Nashik", state=["Maharashtra"], tehsil=...,
                                                          # or bbox=(minx, miny, maxx, maxy)
view = aoi.mws                                            # a lazy View of the AoI's micro-watersheds
view = view.where(aquifer_class="Hard Rock")              # filter on static attribute columns (AND-ed)
view = view.between("2015-01-01", "2021-12-31")           # time filter by date range
view = view.between(season=Season.KHARIF, year=(2018, 2023))   # or by season (year= only works with season=)

static = view.static        # Result: one row per micro-watershed (key column mws_id; also state, district, basin_name, tehsil)
annual = view.annual        # Result: one row per micro-watershed and year (column year; agricultural-year label)
sub    = view.sub_annual    # Result: one row per micro-watershed and date (column sub_annual_date)
```

## Result

| Method | Returns |
|---|---|
| `r.df()` | `pl.DataFrame` |
| `r.lazy()` | `pl.LazyFrame` |
| `r.columns` | column names |
| `r.derive(name, expr)` | new Result with column `name` = Polars expression, computed row by row |
| `r.aggregate(*exprs, by=None)` | `by=None`: one row per micro-watershed over all its rows (e.g. mean over years). `by="year"` (annual or sub-annual); `by="month" / "year_month" / "season" / "season_year"` (sub-annual only), each per micro-watershed |
| `r.gdf()`, `r.with_geometry()` | geometries |

## r.stats

| Method | Returns |
|---|---|
| `describe(columns=None)` | summary statistics |
| `change(column, from_period: int, to_period: int, method=ChangeMethod.ABSOLUTE \| PERCENTAGE \| TREND)` | one row per micro-watershed; TREND gives an OLS `slope` per year between the two years |
| `correlate(columns: list[str], method=CorrelateMethod.PEARSON \| SPEARMAN \| KENDALL, across="entity", group_by=None, min_obs=3)` | pooled: `column_a, column_b, correlation, p_value`. With `group_by=<column>`: one correlation per value of that column (`<group_by>, correlation, p_value, n_obs`). Use `group_by` to correlate within classes of a categorical column |
| `similarity(target: str, columns: dict[str, None], method=SimilarityMethod.EUCLIDEAN \| COSINE \| MAHALANOBIS \| MANHATTAN, top_n=10)` | the `top_n` micro-watersheds most similar to `target` (an `mws_id`) on the given columns: `mws_id, similarity_score, rank` |
| `test(column, groups=None, periods=None, against=None, method=None, significance_level=0.05)` | compare two groups (a boolean or two-valued column), two periods (`[(2014, 2018), (2019, 2023)]`) or a constant. The result's `.metadata` has `method`, `p_value` and `significant` |
| `anomaly(column, mode="timeseries" \| "cross_sectional", method=AnomalyTsMethod.MAD \| STL \| CUSUM or AnomalyCrossMethod.ZSCORE \| IQR \| PERCENTILE \| THRESHOLD, baseline=(y0, y1), target_years=(y0, y1), threshold=2.0)` | anomaly scores (`anomaly_score`); timeseries mode scores each micro-watershed against its own baseline years |

The stats methods take column names, not expressions: add derived quantities first with `derive` or in Polars. To run stats on a table you built yourself, keep it as a Result (use `derive` and `aggregate`), or compute the statistic in Polars or scipy.

## Columns

The names below are the probable CoRE Lens column names (the CoRE Stack field without its dataset prefix). **They are not confirmed**: check `result.columns` and fail with a clear message if a column is missing.


- annual / ci: cropping_intensity, doubly_cropped_area, single_cropped_area, single_kharif_cropped_area, single_non_kharif_cropped_area, triply_cropped_area
- annual / drought: dry_spell, kharif_cropped, kharif_cropped_area, moderate, monsoon_onset, severe
- annual / fire: fire_count_per_year
- annual / hseas: precipitation_kharif
- annual / hydro: delta_g, et, precipitation, runoff, welldepth
- annual / lulc: barrenlands_area, built_up_area, k_water_area, kr_water_area, krz_water_area, shrub_scrub_area, tree_forest_area
- annual / nrega: community_assets, irrigation_on_farms, land_restoration, nrega_n (name uncertain), off_farm_livelihood_assets, other_farm_works, plantations, soil_and_water_conservation
- annual / swb: kharif_area, rabi_area, total_area, zaid_area
- static / anty: anty_area_covered (name uncertain), fpo_available, fpo_known, total_hhd, total_hhd_having_piped_water_connection, total_hhd_mobilized_into_shg, total_hhd_source_of_minor_forest_production, total_hhd_with_kuccha_wall_kuccha_roof
- static / aquifer: aquifer_class, pa_alluvium, pa_basalt
- static / canal: canal_n (name uncertain)
- static / conn: n_upstream
- static / degr: farm_to_barren_area, farm_to_scrub_land_area, total_degradation_area
- static / fac: fac_area_covered (name uncertain), bank_branch_distance_in_km, cooperative_cat_distance_in_km, financial_inclusion_cat_distance_in_km
- static / fringe: forest_fringe_area_in_ha, tree_deforestation_fringe_area_in_ha, tree_degradation_fringe_area_in_ha
- static / gc: gc_n (name uncertain)
- static / mine: mine_n (name uncertain)
- static / ndvi: shrub_slope, shrub_trend
- static / other: area_ha, rain_factor
- static / rest: mosaic_restoration_area, protection_area, wide_scale_restoration_area
- static / river: river_n (name uncertain)
- static / soge: class_name, soge_dev
- static / soil: nutrient percentiles {k,n,p}_p{05,10,20,...,95}_in_kg_per_ha and oc_p{05,...,95}_in_percent
- static / tcd: forest_to_farm_area, total_tree_cover_decrease_area
- static / tci: total_tree_cover_increase_area
- static / terrain: hill_slope_area, plain_area, ridge_area, slopy_area, terrain_description
- static / tig: shrubs_trees_area_in_ha, tree_loss_in_tree_in_shrub_area_in_ha
- static / urb: total_urbanization_area, tree_farm_to_built_up_area
- static / vill: area_livestock, area_social, buffalo, cattle, goat, literacy, pig, pop, sc, sheep, st
- sub_annual / hydro: precipitation, et, soil_moisture (column sub_annual_date)

Data root: read it from the command line (argparse --data, default 'DATA_ROOT').

## Grounded clarification from the knowledge graph
Question: We are planning a watershed restoration project in the Luni basin. Find microwatersheds in other basins that have similar terrain and hydrological characteristics but have shown recovery in groundwater levels, so we can learn from their interventions.
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. enumerate_causes({"concept": "groundwater_storage", "hops": 2})
Causes of Groundwater storage (groundwater_storage) in the KG, up to 2 causal edges away.
Groundwater storage itself is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.

Hop 1 (direct causes):
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation] — Draft in excess of recharge lowers storage. Groundwater extraction is measured by irr_share (o017, sign +).
- e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal] — Sustained ET above rainfall without canal import must come from stored water. Evapotranspiration is measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] — Recharge fills groundwater storage. Groundwater recharge is measured by no indicator in the KG.

Hop 2 (further causes):
- e002: Rainfall --(+)--> Groundwater recharge [mechanism] — Monsoon rainfall is the main source of recharge. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] — Below-normal years give little recharge; in hard rock, storage cannot carry over between years. Monsoon variability is measured by precip_cv (o003, sign +).
- e005: Market and policy pull toward water-intensive and cash crops --(+)--> Groundwater extraction [mechanism] — Remunerative water-intensive crops and flat-rate power encourage pumping. Market and policy pull toward water-intensive and cash crops is measured by no indicator in the KG.
- e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal] — Where no canal exists, a second crop is irrigated from wells and borewells. Cropping intensity is measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).
- e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism] — Irrigation raises evapotranspiration above what rainfall alone supports. Groundwater extraction is measured by irr_share (o017, sign +).
- e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present] — Seepage from canals and fields recharges groundwater. Canal and field seepage is measured by no indicator in the KG.
- e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present] — Imported water lets ET exceed local rainfall. Canal irrigation applied is measured by et_p_ratio (o023, sign +).
- e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] — Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested. Tree and forest cover is measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).

Net sign of each cause on Groundwater storage (product of edge signs along the path; unclear if any edge is):
- Groundwater extraction: - via e007
- Evapotranspiration: - via e009
- Groundwater recharge: + via e088
- Market and policy pull toward water-intensive and cash crops: - via e005 > e007
- Cropping intensity: - via e006 > e007
- Canal irrigation applied: - via e017 > e009
- Rainfall: + via e002 > e088
- Monsoon variability: - via e003 > e088
- Canal and field seepage: + via e015 > e088
- Tree and forest cover: unclear via e027 > e088

Not measurable with CoRE Stack data (no indicator): groundwater_recharge, market_policy_pull, canal_seepage.

5 edges hold only in some contexts (aquifer, canal); test them only in micro-watersheds of that class.

### 2. how_to_measure({"concept": "groundwater_storage"})
How Groundwater storage (groundwater_storage) is observed in CoRE Stack data.
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`; observation edge o031, sign + (an increase in the concept shows as an increase), scale native. Caveat: Modelled storage change is biased negative (CS-67); pooled percentiles only.
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`; observation edge o032, sign + (an increase in the concept shows as an increase), scale native. Caveat: Modelled storage change is biased negative (CS-67); pooled percentiles only.
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`; observation edge o033, sign + (an increase in the concept shows as an increase), scale native. Caveat: Mean yearly change in storage (delta G) divided by mean yearly rainfall, so a deficit counts for more where rain is scarce. Replaces the water-level trend from SEFT commit bd487f5. Modelled storage change is biased negative (CS-67); pooled percentiles only.
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`; observation edge o034, sign - (an increase in the concept shows as a decrease), scale native. Caveat: Modelled storage change is biased negative (CS-67); pooled percentiles only.

### 3. describe_contexts({"dimensions": ["terrain", "aquifer", "rainfall", "canal", "gw_category"]})
Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- terrain (Terrain): hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25`
  edges that hold only in some terrain classes: e016
- gw_category (Groundwater assessment category (block, CGWB)): over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')`
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

### 4. find_confounders({"source": "groundwater_recharge", "target": "groundwater_storage", "hops": 2})
Other causes of Groundwater storage (groundwater_storage) within 2 edges that do not pass through Groundwater recharge (groundwater_recharge).
Control for the measurable ones, or stratify by the contexts they need:
- Groundwater extraction (groundwater_extraction), hop 1: e007: Groundwater extraction --(-)--> Groundwater storage [accumulation]; e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism]. Measured by irr_share (o017, sign +).
- Evapotranspiration (evapotranspiration), hop 1: e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal]. Measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- Market and policy pull toward water-intensive and cash crops (market_policy_pull), hop 2: e005: Market and policy pull toward water-intensive and cash crops --(+)--> Groundwater extraction [mechanism]. Measured by no indicator in the KG.
- Cropping intensity (cropping_intensity), hop 2: e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal]. Measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).
- Canal irrigation applied (canal_irrigation), hop 2: e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present]. Measured by et_p_ratio (o023, sign +).
- Rainfall (rainfall), hop 2: e002: Rainfall --(+)--> Groundwater recharge [mechanism]. Measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- Monsoon variability (rainfall_variability), hop 2: e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock]. Measured by precip_cv (o003, sign +).
- Canal and field seepage (canal_seepage), hop 2: e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present]. Measured by no indicator in the KG.
- Tree and forest cover (tree_cover), hop 2: e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism]. Measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).
- Water held in the waterbody (waterbody_water_storage), hop 2: w003: Water held in the waterbody --(+)--> Groundwater recharge [mechanism]. Measured by waterbody:k_mean (o064, sign +), waterbody:kr_mean (o065, sign +), waterbody:krz_mean (o066, sign +) and 2 more.
Contexts to stratify by: aquifer, canal.

### 5. describe_condition({"condition": "groundwater.recharge_opportunity"})
Condition groundwater.recharge_opportunity: Groundwater recharge opportunity (opportunity, grounding ungrounded).
Runoff leaves the watershed while aquifers are stressed: check dams, percolation tanks and recharge shafts can help, together with demand management.
Holds when: `ctx_hard_rock and s_runoff_available and s_soge_stage`
Intensity (0-100, severe at 70): `100 * min(s_runoff_available, s_soge_stage) * (0.8 + 0.2 * ctx_headwater)`
Signals:
- sys_gw_users [system]: Groundwater-using systems hold ≥ 10% — true when `share_groundwater_irrigated + share_tree_crops + 0.5 * share_canal_irrigated >= 0.10`
- s_runoff_available [stress]: Runoff available for recharge — indicator runoff_ratio (direction high); always: fires at 0.2, severe at 0.3; uses absolute thresholds.
- s_soge_stage [stress]: Block stage of groundwater extraction — indicator soge_stage (direction high); always: fires at 70, severe at 100; uses absolute thresholds.
- ctx_hard_rock [context]: Hard-rock aquifer — true when `aquifer = hard_rock`
- ctx_headwater [context]: Headwater MWS (no upstream inflow) — true when `n_upstream == 0`
KG edges this condition rests on:
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock]
- e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock]
- e035: Surface water storage --(+)--> Rabi and summer cropped area [mechanism; holds only where aquifer = hard_rock]
- e089: Groundwater storage --(-)--> Depth to groundwater [definitional; amplifies where aquifer = hard_rock]
Gaps (parts of the rule the KG does not account for): ctx_headwater: context n_upstream not in KG; s_runoff_available: evidence signal not linked to groundwater.recharge_opportunity (indicator unobserved); s_soge_stage: evidence signal not linked to groundwater.recharge_opportunity (observes stage_of_extraction)
System gate ['sys_gw_users']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### Indicator definitions (computed per micro-watershed over its years)
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- irr_share: Non-kharif cropped share of cropland (share) = `mean(div(irr_ts, crop_ts))`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- double_slope_pp: Trend in double-cropped area (pp of MWS per yr) = `slope(div(dbl_ts, area)) * 100`
- ci_slope: Cropping intensity trend (per yr) = `slope(ci.cropping_intensity)`
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- et_slope: ET trend (mm/yr per yr) = `slope(hydro.et)`
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`
- aquifer_class: Aquifer class (class) = `aquifer.aquifer_class`
- soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
- f_hill: Hill-slope + ridge share (share) = `div(terrain.hill_slope_area + terrain.ridge_area, 100)`
- f_plain: Plain share (share) = `div(terrain.plain_area, 100)`
- n_canals: Canals intersecting MWS (count) = `canal.n`
- waterbody:k_mean: Kharif fill (mean) (%) = `None`
- waterbody:kr_mean: Rabi water (mean) (%) = `None`
- waterbody:krz_mean: Summer water (mean) (%) = `None`
- waterbody:retention_kr: Water kept into rabi (ratio) = `None`
- waterbody:retention_krz: Water kept into summer (ratio) = `None`
- runoff_ratio: Runoff coefficient (ratio) = `div(sum(hydro.runoff), sum(hydro.precipitation))`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`

### Context class definitions
- rainfall: semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300` (first match wins)
- aquifer: saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'` (first match wins)
- terrain: hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25` (first match wins)
- gw_category: over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')` (first match wins)
- canal: canal_present if `n_canals >= 1`; no_canal if `n_canals == 0` (first match wins)

### Expression language used for indicators and context classes (SEFT's):
- `hydro.delta_g`, `lulc.tree_forest_area` ...: a CoRE Stack field (dataset.field); in CoRE Lens the column is usually the field name without the dataset prefix (check the column list).
- `mean, sum, min, max, std, cv, count`: over a micro-watershed's years; `frac(cond)`: share of years where cond holds; `slope(x)`: OLS trend per year; `late(x, k)` / `early(x, k)`: mean of the last / first k years; `first`, `last`.
- `div(a, b, d)`: a / b, or d when b is 0; `nz(x)`: null as 0; `a if c else b`; comparisons and `and / or / not` as in Python.
- `ctx.aquifer == 'hard_rock'`: the micro-watershed's class in a context dimension (see context class definitions).
- Signals are graded 0 below the threshold, 0.5 at it, rising to 1 at the severe threshold; a direction 'low' signal fires when the value is at or below the threshold.

Use the grounded clarification above to decide what to compute, where (which contexts) and what result to expect. Cite the KG ids (edges like e006, indicators like dg_share) in comments where the code relies on them. Where the clarification says something cannot be measured, say so in the output instead of substituting silently.

Question: We are planning a watershed restoration project in the Luni basin. Find microwatersheds in other basins that have similar terrain and hydrological characteristics but have shown recovery in groundwater levels, so we can learn from their interventions.

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
#!/usr/bin/env python3
"""
Luni basin restoration: find micro-watersheds (MWS) in OTHER basins that look like Luni MWS in terrain and
hydrology but whose groundwater storage has recovered, and show what interventions they had.

KG-grounded design:
  - Groundwater storage (outcome) is observed through dg_mean (o031), dg_late_mean (o032), dg_share (o033),
    dg_neg_frac (o034, sign -). Caveat from the KG: modelled delta_g is biased negative (CS-67), so use
    POOLED PERCENTILES, not absolute zero, to call "recovery".
  - Its causes (enumerate_causes): extraction (e007 -, via irr_share / ci_mean, e006 only where no_canal),
    ET (e009 -, only where no_canal; et_p_ratio), recharge (e088 +; NOT measurable), rainfall (e002 +),
    monsoon variability (e003 -, only hard rock), canal seepage (e015, NOT measurable), tree cover (e027, unclear).
  - So "similar" = same contexts (terrain, aquifer, rainfall regime, canal) + close on hydrological drivers
    (rain_norm, precip_cv, runoff_ratio, et_p_ratio, f_hill, f_plain).
  - "Recovered" = late-window storage change better than early window, in the top pooled percentiles, and
    NOT explained by a wetter late window alone (rainfall is a confounder via e002).
  - Interventions: NREGA soil & water conservation / irrigation / land restoration / plantation works and
    restoration areas are reported as descriptive leads, not proven causes.

Assumptions: candidate pool = the states given by --states (default: dry and semi-arid states around Luni);
terrain area columns are percentages of the MWS (f_hill = (hill_slope_area+ridge_area)/100 as in the KG);
canal column 'canal_n' (uncertain). System gate sys_gw_users needs irrigation-source shares: skipped.
"""
import argparse
import sys

import polars as pl

from core_lens import AoI
from core_lens.entities import MWSEntity

FEATURES = ["rain_norm", "precip_cv", "runoff_ratio", "et_p_ratio", "f_hill", "f_plain"]
NREGA = ["soil_and_water_conservation", "irrigation_on_farms", "land_restoration", "plantations"]
DEFAULT_STATES = ["Rajasthan", "Gujarat", "Madhya Pradesh", "Maharashtra", "Karnataka",
                  "Telangana", "Andhra Pradesh", "Tamil Nadu", "Haryana"]


def require(df, cols, label):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        sys.exit(f"ERROR [{label}]: missing column(s) {miss}. Available: {sorted(df.columns)}")


def build(view, label, k_window=3):
    static, annual = view.static.df(), view.annual.df()
    require(annual, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g"], f"{label} annual")
    require(static, ["mws_id", "basin_name", "area_ha", "rain_factor", "hill_slope_area", "ridge_area", "plain_area",
                     "aquifer_class"],
            f"{label} static")
    years = sorted(annual["year"].unique().drop_nulls().to_list())
    early, late = years[:k_window], years[-k_window:]
    xc = pl.col("year") - pl.col("year").mean()
    aggs = [
        pl.col("precipitation").mean().alias("precip_mean"),                                # o001
        (pl.col("precipitation").std() / pl.col("precipitation").mean()).alias("precip_cv"),  # o003
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),            # o040
        pl.col("delta_g").mean().alias("dg_mean"),                                           # o031
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),       # o033
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),                                 # o034
        pl.col("delta_g").filter(pl.col("year").is_in(early)).mean().alias("dg_early"),
        pl.col("delta_g").filter(pl.col("year").is_in(late)).mean().alias("dg_late_mean"),   # o032
        pl.col("precipitation").filter(pl.col("year").is_in(early)).mean().alias("p_early"),
        pl.col("precipitation").filter(pl.col("year").is_in(late)).mean().alias("p_late"),
        ((xc * (pl.col("delta_g") - pl.col("delta_g").mean())).sum() / (xc * xc).sum()).alias("dg_slope"),
    ]
    if "cropping_intensity" in annual.columns:
        aggs.append(pl.col("cropping_intensity").mean().alias("ci_mean"))                    # o020
    for c in NREGA:
        if c in annual.columns:
            aggs.append(pl.col(c).fill_null(0).sum().alias(f"nrega_{c}"))
    per = annual.group_by("mws_id").agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in static.columns), None)
    keep = ["mws_id", "basin_name", "state", "district", "area_ha", "rain_factor", "hill_slope_area", "ridge_area",
            "plain_area", "aquifer_class", "class_name", "soge_dev", "n_upstream", canal_col,
            "mosaic_restoration_area", "protection_area", "wide_scale_restoration_area"]
    keep = [c for c in dict.fromkeys(keep) if c and c in static.columns]
    df = per.join(static.select(keep), on="mws_id", how="left").with_columns(
        rain_norm=pl.col("precip_mean") * pl.col("rain_factor"),                             # o002
        f_hill=(pl.col("hill_slope_area") + pl.col("ridge_area")) / 100,
        f_plain=pl.col("plain_area") / 100,
        dg_change=pl.col("dg_late_mean") - pl.col("dg_early"),
        p_change_pct=100 * (pl.col("p_late") - pl.col("p_early")) / pl.col("p_early"),
    )
    soge = pl.col("class_name") if "class_name" in df.columns else pl.lit(None, dtype=pl.Utf8)
    df = df.with_columns(
        rainfall=pl.when(pl.col("rain_norm") < 900).then(pl.lit("semi_arid"))
        .when(pl.col("rain_norm") < 1300).then(pl.lit("dry_subhumid")).otherwise(pl.lit("humid")),
        aquifer=pl.when(soge.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
        .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
        .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other")),
        terrain=pl.when(pl.col("f_hill") >= 0.25).then(pl.lit("hilly"))
        .when(pl.col("f_plain") < 0.6).then(pl.lit("undulating")).otherwise(pl.lit("plain")),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
    )
    nrega_cols = [f"nrega_{c}" for c in NREGA if f"nrega_{c}" in df.columns]
    if nrega_cols:
        df = df.with_columns(nrega_water_works_per_1000ha=pl.sum_horizontal(
            [pl.col(c) for c in nrega_cols if c.endswith(("conservation", "farms"))]) / (pl.col("area_ha") / 1000))
    return df, years, early, late, canal_col


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--target-basin", default="Luni")
    ap.add_argument("--states", nargs="+", default=DEFAULT_STATES, help="where to search for analogues")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    luni, yrs_l, *_ = build(AoI(args.data, basin_name=args.target_basin).mws, "target")
    pool, yrs, early, late, canal_col = build(AoI(args.data, state=args.states).mws, "pool")
    pool = pool.filter(pl.col("basin_name") != args.target_basin)
    if luni.height == 0:
        sys.exit(f"No MWS found for basin {args.target_basin}")

    # ---- Luni profile: dominant context classes + median drivers ----
    dom = {c: luni[c].drop_nulls().mode().to_list()[0] for c in ["terrain", "aquifer", "rainfall", "canal"]}
    prof = {f: luni[f].median() for f in FEATURES}
    print("=" * 95)
    print(f"Target {args.target_basin}: {luni.height} MWS, years {yrs_l[0]}-{yrs_l[-1]}")
    print("Context mix in Luni:")
    for c in ["terrain", "aquifer", "rainfall", "canal"]:
        print("  ", c, dict(luni.group_by(c).len().sort("len", descending=True).iter_rows()))
    print("Luni median drivers:", {k: round(v, 3) if v is not None else None for k, v in prof.items()})
    print(f"Luni storage: median dg_share={luni['dg_share'].median():.3f}, dg_neg_frac={luni['dg_neg_frac'].median():.2f}, "
          f"median dg_change={luni['dg_change'].median():.1f} mm/yr")

    # ---- 1) same contexts (edges e003/e006/e009/e015 are context-bound, so analogues must share them) ----
    cand = pool.filter((pl.col("aquifer") == dom["aquifer"]) & (pl.col("rainfall") == dom["rainfall"])
                       & (pl.col("terrain") == dom["terrain"]))
    if canal_col and dom["canal"] != "unknown":
        cand = cand.filter(pl.col("canal") == dom["canal"])
    print(f"\nCandidates in other basins sharing Luni's dominant contexts {dom}: {cand.height} of {pool.height}")
    if cand.height < 20:
        print("  few exact-context matches; relaxing terrain (keeping aquifer and rainfall, which gate e003/e002)")
        cand = pool.filter((pl.col("aquifer") == dom["aquifer"]) & (pl.col("rainfall") == dom["rainfall"]))

    # ---- 2) similarity on hydrological drivers: z-scores from the pool, Euclidean distance to Luni profile ----
    cand = cand.drop_nulls(FEATURES)
    z = [((pl.col(f) - prof[f]) / pool[f].std()) ** 2 for f in FEATURES]
    cand = cand.with_columns(distance=pl.sum_horizontal(z).sqrt()).with_columns(
        similarity_pct=100 * (1 - pl.col("distance").rank() / pl.len()))
    similar = cand.filter(pl.col("distance") <= cand["distance"].quantile(0.25))   # closest quarter

    # ---- 3) recovery, judged with POOLED percentiles because delta_g is biased negative (CS-67) ----
    pool_q = pool["dg_change"].quantile(0.75)
    similar = similar.with_columns(
        dg_change_pctile=pl.col("dg_change").rank() / pl.len(),
        rain_explained=(pl.col("p_change_pct") > 10),   # late window >10% wetter: recovery may be rain (e002)
    )
    recovered = similar.filter((pl.col("dg_change") >= pool_q) & (pl.col("dg_slope") > 0))
    print(f"\nSimilar MWS (closest 25% on {FEATURES}): {similar.height}")
    print(f"Recovered = dg_change (mean delta_g {late} minus {early}) >= pool 75th pct ({pool_q:.1f} mm/yr) "
          f"and positive delta_g trend: {recovered.height}")
    print(f"  of which late window was >10% wetter (recovery may be rainfall, e002): "
          f"{recovered.filter(pl.col('rain_explained')).height}")

    show = [c for c in ["mws_id", "basin_name", "state", "district", "distance", "dg_early", "dg_late_mean",
                        "dg_change", "p_change_pct", "dg_neg_frac", "et_p_ratio", "runoff_ratio", "ci_mean",
                        "soge_dev", "nrega_water_works_per_1000ha", "nrega_land_restoration", "nrega_plantations",
                        "wide_scale_restoration_area", "mosaic_restoration_area", "protection_area"]
            if c in recovered.columns]
    pl.Config.set_tbl_rows(args.top + 5); pl.Config.set_tbl_cols(len(show))
    print(f"\nTop {args.top} analogues (not rain-explained first, then most similar):")
    print(recovered.sort(["rain_explained", "distance"]).select(show).head(args.top))

    # ---- 4) what distinguishes recovered analogues from non-recovered similar ones (leads, not proof) ----
    print("\nRecovered vs non-recovered similar MWS (medians) - candidate levers:")
    comp = [c for c in ["et_p_ratio", "ci_mean", "runoff_ratio", "p_change_pct", "soge_dev",
                        "nrega_water_works_per_1000ha", "nrega_land_restoration", "nrega_plantations"]
            if c in similar.columns]
    print(similar.with_columns(recovered=pl.col("mws_id").is_in(recovered["mws_id"].implode()))
          .group_by("recovered").agg([pl.len().alias("n")] + [pl.col(c).median() for c in comp]))
    print("KG expectation: lower et_p_ratio / ci_mean (less extraction, e006/e007/e009) should go with recovery.")
    print("\nNOT MEASURABLE: groundwater recharge, canal seepage, market/policy pull (no KG indicator). "
          "Waterbody storage and actual intervention siting are not observed; NREGA counts are leads only. "
          "System gate sys_gw_users skipped (no irrigation-source shares).")


if __name__ == "__main__":
    main()
```
The first block profiles Luni: its dominant terrain, aquifer, rainfall and canal classes and its median hydrological drivers. Analogues must share those contexts.
distance is a z-scored Euclidean distance to the Luni profile (lower is more similar). dg_change is late-window minus early-window mean delta_g in mm/yr.
Recovery is judged against the pool's 75th percentile, not against zero, because modelled delta_g is biased negative (CS-67).
Rows with rain_explained = true had a late window more than 10% wetter, so their recovery may just be rainfall (e002). Learn from the rows marked false.
The last table compares recovered with non-recovered analogues. Differences in NREGA works, ET/P or cropping intensity are leads to investigate, not proven intervention effects.

````

## KGLens call 1: enumerate_causes

Parameters (LLM): `{"concept": "groundwater_storage", "hops": 2}`

Causes of Groundwater storage (groundwater_storage) in the KG, up to 2 causal edges away.
Groundwater storage itself is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.

Hop 1 (direct causes):
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation] — Draft in excess of recharge lowers storage. Groundwater extraction is measured by irr_share (o017, sign +).
- e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal] — Sustained ET above rainfall without canal import must come from stored water. Evapotranspiration is measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] — Recharge fills groundwater storage. Groundwater recharge is measured by no indicator in the KG.

Hop 2 (further causes):
- e002: Rainfall --(+)--> Groundwater recharge [mechanism] — Monsoon rainfall is the main source of recharge. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] — Below-normal years give little recharge; in hard rock, storage cannot carry over between years. Monsoon variability is measured by precip_cv (o003, sign +).
- e005: Market and policy pull toward water-intensive and cash crops --(+)--> Groundwater extraction [mechanism] — Remunerative water-intensive crops and flat-rate power encourage pumping. Market and policy pull toward water-intensive and cash crops is measured by no indicator in the KG.
- e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal] — Where no canal exists, a second crop is irrigated from wells and borewells. Cropping intensity is measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).
- e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism] — Irrigation raises evapotranspiration above what rainfall alone supports. Groundwater extraction is measured by irr_share (o017, sign +).
- e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present] — Seepage from canals and fields recharges groundwater. Canal and field seepage is measured by no indicator in the KG.
- e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present] — Imported water lets ET exceed local rainfall. Canal irrigation applied is measured by et_p_ratio (o023, sign +).
- e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] — Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested. Tree and forest cover is measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).

Net sign of each cause on Groundwater storage (product of edge signs along the path; unclear if any edge is):
- Groundwater extraction: - via e007
- Evapotranspiration: - via e009
- Groundwater recharge: + via e088
- Market and policy pull toward water-intensive and cash crops: - via e005 > e007
- Cropping intensity: - via e006 > e007
- Canal irrigation applied: - via e017 > e009
- Rainfall: + via e002 > e088
- Monsoon variability: - via e003 > e088
- Canal and field seepage: + via e015 > e088
- Tree and forest cover: unclear via e027 > e088

Not measurable with CoRE Stack data (no indicator): groundwater_recharge, market_policy_pull, canal_seepage.

5 edges hold only in some contexts (aquifer, canal); test them only in micro-watersheds of that class.

## KGLens call 2: how_to_measure

Parameters (LLM): `{"concept": "groundwater_storage"}`

How Groundwater storage (groundwater_storage) is observed in CoRE Stack data.
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`; observation edge o031, sign + (an increase in the concept shows as an increase), scale native. Caveat: Modelled storage change is biased negative (CS-67); pooled percentiles only.
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`; observation edge o032, sign + (an increase in the concept shows as an increase), scale native. Caveat: Modelled storage change is biased negative (CS-67); pooled percentiles only.
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`; observation edge o033, sign + (an increase in the concept shows as an increase), scale native. Caveat: Mean yearly change in storage (delta G) divided by mean yearly rainfall, so a deficit counts for more where rain is scarce. Replaces the water-level trend from SEFT commit bd487f5. Modelled storage change is biased negative (CS-67); pooled percentiles only.
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`; observation edge o034, sign - (an increase in the concept shows as a decrease), scale native. Caveat: Modelled storage change is biased negative (CS-67); pooled percentiles only.

## KGLens call 3: describe_contexts

Parameters (LLM): `{"dimensions": ["terrain", "aquifer", "rainfall", "canal", "gw_category"]}`

Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- terrain (Terrain): hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25`
  edges that hold only in some terrain classes: e016
- gw_category (Groundwater assessment category (block, CGWB)): over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')`
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

## KGLens call 4: find_confounders

Parameters (LLM): `{"source": "groundwater_recharge", "target": "groundwater_storage", "hops": 2}`

Other causes of Groundwater storage (groundwater_storage) within 2 edges that do not pass through Groundwater recharge (groundwater_recharge).
Control for the measurable ones, or stratify by the contexts they need:
- Groundwater extraction (groundwater_extraction), hop 1: e007: Groundwater extraction --(-)--> Groundwater storage [accumulation]; e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism]. Measured by irr_share (o017, sign +).
- Evapotranspiration (evapotranspiration), hop 1: e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal]. Measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- Market and policy pull toward water-intensive and cash crops (market_policy_pull), hop 2: e005: Market and policy pull toward water-intensive and cash crops --(+)--> Groundwater extraction [mechanism]. Measured by no indicator in the KG.
- Cropping intensity (cropping_intensity), hop 2: e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal]. Measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).
- Canal irrigation applied (canal_irrigation), hop 2: e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present]. Measured by et_p_ratio (o023, sign +).
- Rainfall (rainfall), hop 2: e002: Rainfall --(+)--> Groundwater recharge [mechanism]. Measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- Monsoon variability (rainfall_variability), hop 2: e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock]. Measured by precip_cv (o003, sign +).
- Canal and field seepage (canal_seepage), hop 2: e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present]. Measured by no indicator in the KG.
- Tree and forest cover (tree_cover), hop 2: e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism]. Measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).
- Water held in the waterbody (waterbody_water_storage), hop 2: w003: Water held in the waterbody --(+)--> Groundwater recharge [mechanism]. Measured by waterbody:k_mean (o064, sign +), waterbody:kr_mean (o065, sign +), waterbody:krz_mean (o066, sign +) and 2 more.
Contexts to stratify by: aquifer, canal.

## KGLens call 5: describe_condition

Parameters (LLM): `{"condition": "groundwater.recharge_opportunity"}`

Condition groundwater.recharge_opportunity: Groundwater recharge opportunity (opportunity, grounding ungrounded).
Runoff leaves the watershed while aquifers are stressed: check dams, percolation tanks and recharge shafts can help, together with demand management.
Holds when: `ctx_hard_rock and s_runoff_available and s_soge_stage`
Intensity (0-100, severe at 70): `100 * min(s_runoff_available, s_soge_stage) * (0.8 + 0.2 * ctx_headwater)`
Signals:
- sys_gw_users [system]: Groundwater-using systems hold ≥ 10% — true when `share_groundwater_irrigated + share_tree_crops + 0.5 * share_canal_irrigated >= 0.10`
- s_runoff_available [stress]: Runoff available for recharge — indicator runoff_ratio (direction high); always: fires at 0.2, severe at 0.3; uses absolute thresholds.
- s_soge_stage [stress]: Block stage of groundwater extraction — indicator soge_stage (direction high); always: fires at 70, severe at 100; uses absolute thresholds.
- ctx_hard_rock [context]: Hard-rock aquifer — true when `aquifer = hard_rock`
- ctx_headwater [context]: Headwater MWS (no upstream inflow) — true when `n_upstream == 0`
KG edges this condition rests on:
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock]
- e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock]
- e035: Surface water storage --(+)--> Rabi and summer cropped area [mechanism; holds only where aquifer = hard_rock]
- e089: Groundwater storage --(-)--> Depth to groundwater [definitional; amplifies where aquifer = hard_rock]
Gaps (parts of the rule the KG does not account for): ctx_headwater: context n_upstream not in KG; s_runoff_available: evidence signal not linked to groundwater.recharge_opportunity (indicator unobserved); s_soge_stage: evidence signal not linked to groundwater.recharge_opportunity (observes stage_of_extraction)
System gate ['sys_gw_users']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

## Clarification sent with the KG-guided prompt

## Grounded clarification from the knowledge graph
Question: We are planning a watershed restoration project in the Luni basin. Find microwatersheds in other basins that have similar terrain and hydrological characteristics but have shown recovery in groundwater levels, so we can learn from their interventions.
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. enumerate_causes({"concept": "groundwater_storage", "hops": 2})
Causes of Groundwater storage (groundwater_storage) in the KG, up to 2 causal edges away.
Groundwater storage itself is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.

Hop 1 (direct causes):
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation] — Draft in excess of recharge lowers storage. Groundwater extraction is measured by irr_share (o017, sign +).
- e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal] — Sustained ET above rainfall without canal import must come from stored water. Evapotranspiration is measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] — Recharge fills groundwater storage. Groundwater recharge is measured by no indicator in the KG.

Hop 2 (further causes):
- e002: Rainfall --(+)--> Groundwater recharge [mechanism] — Monsoon rainfall is the main source of recharge. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] — Below-normal years give little recharge; in hard rock, storage cannot carry over between years. Monsoon variability is measured by precip_cv (o003, sign +).
- e005: Market and policy pull toward water-intensive and cash crops --(+)--> Groundwater extraction [mechanism] — Remunerative water-intensive crops and flat-rate power encourage pumping. Market and policy pull toward water-intensive and cash crops is measured by no indicator in the KG.
- e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal] — Where no canal exists, a second crop is irrigated from wells and borewells. Cropping intensity is measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).
- e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism] — Irrigation raises evapotranspiration above what rainfall alone supports. Groundwater extraction is measured by irr_share (o017, sign +).
- e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present] — Seepage from canals and fields recharges groundwater. Canal and field seepage is measured by no indicator in the KG.
- e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present] — Imported water lets ET exceed local rainfall. Canal irrigation applied is measured by et_p_ratio (o023, sign +).
- e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] — Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested. Tree and forest cover is measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).

Net sign of each cause on Groundwater storage (product of edge signs along the path; unclear if any edge is):
- Groundwater extraction: - via e007
- Evapotranspiration: - via e009
- Groundwater recharge: + via e088
- Market and policy pull toward water-intensive and cash crops: - via e005 > e007
- Cropping intensity: - via e006 > e007
- Canal irrigation applied: - via e017 > e009
- Rainfall: + via e002 > e088
- Monsoon variability: - via e003 > e088
- Canal and field seepage: + via e015 > e088
- Tree and forest cover: unclear via e027 > e088

Not measurable with CoRE Stack data (no indicator): groundwater_recharge, market_policy_pull, canal_seepage.

5 edges hold only in some contexts (aquifer, canal); test them only in micro-watersheds of that class.

### 2. how_to_measure({"concept": "groundwater_storage"})
How Groundwater storage (groundwater_storage) is observed in CoRE Stack data.
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`; observation edge o031, sign + (an increase in the concept shows as an increase), scale native. Caveat: Modelled storage change is biased negative (CS-67); pooled percentiles only.
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`; observation edge o032, sign + (an increase in the concept shows as an increase), scale native. Caveat: Modelled storage change is biased negative (CS-67); pooled percentiles only.
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`; observation edge o033, sign + (an increase in the concept shows as an increase), scale native. Caveat: Mean yearly change in storage (delta G) divided by mean yearly rainfall, so a deficit counts for more where rain is scarce. Replaces the water-level trend from SEFT commit bd487f5. Modelled storage change is biased negative (CS-67); pooled percentiles only.
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`; observation edge o034, sign - (an increase in the concept shows as a decrease), scale native. Caveat: Modelled storage change is biased negative (CS-67); pooled percentiles only.

### 3. describe_contexts({"dimensions": ["terrain", "aquifer", "rainfall", "canal", "gw_category"]})
Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- terrain (Terrain): hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25`
  edges that hold only in some terrain classes: e016
- gw_category (Groundwater assessment category (block, CGWB)): over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')`
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

### 4. find_confounders({"source": "groundwater_recharge", "target": "groundwater_storage", "hops": 2})
Other causes of Groundwater storage (groundwater_storage) within 2 edges that do not pass through Groundwater recharge (groundwater_recharge).
Control for the measurable ones, or stratify by the contexts they need:
- Groundwater extraction (groundwater_extraction), hop 1: e007: Groundwater extraction --(-)--> Groundwater storage [accumulation]; e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism]. Measured by irr_share (o017, sign +).
- Evapotranspiration (evapotranspiration), hop 1: e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal]. Measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- Market and policy pull toward water-intensive and cash crops (market_policy_pull), hop 2: e005: Market and policy pull toward water-intensive and cash crops --(+)--> Groundwater extraction [mechanism]. Measured by no indicator in the KG.
- Cropping intensity (cropping_intensity), hop 2: e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal]. Measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).
- Canal irrigation applied (canal_irrigation), hop 2: e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present]. Measured by et_p_ratio (o023, sign +).
- Rainfall (rainfall), hop 2: e002: Rainfall --(+)--> Groundwater recharge [mechanism]. Measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- Monsoon variability (rainfall_variability), hop 2: e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock]. Measured by precip_cv (o003, sign +).
- Canal and field seepage (canal_seepage), hop 2: e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present]. Measured by no indicator in the KG.
- Tree and forest cover (tree_cover), hop 2: e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism]. Measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).
- Water held in the waterbody (waterbody_water_storage), hop 2: w003: Water held in the waterbody --(+)--> Groundwater recharge [mechanism]. Measured by waterbody:k_mean (o064, sign +), waterbody:kr_mean (o065, sign +), waterbody:krz_mean (o066, sign +) and 2 more.
Contexts to stratify by: aquifer, canal.

### 5. describe_condition({"condition": "groundwater.recharge_opportunity"})
Condition groundwater.recharge_opportunity: Groundwater recharge opportunity (opportunity, grounding ungrounded).
Runoff leaves the watershed while aquifers are stressed: check dams, percolation tanks and recharge shafts can help, together with demand management.
Holds when: `ctx_hard_rock and s_runoff_available and s_soge_stage`
Intensity (0-100, severe at 70): `100 * min(s_runoff_available, s_soge_stage) * (0.8 + 0.2 * ctx_headwater)`
Signals:
- sys_gw_users [system]: Groundwater-using systems hold ≥ 10% — true when `share_groundwater_irrigated + share_tree_crops + 0.5 * share_canal_irrigated >= 0.10`
- s_runoff_available [stress]: Runoff available for recharge — indicator runoff_ratio (direction high); always: fires at 0.2, severe at 0.3; uses absolute thresholds.
- s_soge_stage [stress]: Block stage of groundwater extraction — indicator soge_stage (direction high); always: fires at 70, severe at 100; uses absolute thresholds.
- ctx_hard_rock [context]: Hard-rock aquifer — true when `aquifer = hard_rock`
- ctx_headwater [context]: Headwater MWS (no upstream inflow) — true when `n_upstream == 0`
KG edges this condition rests on:
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock]
- e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock]
- e035: Surface water storage --(+)--> Rabi and summer cropped area [mechanism; holds only where aquifer = hard_rock]
- e089: Groundwater storage --(-)--> Depth to groundwater [definitional; amplifies where aquifer = hard_rock]
Gaps (parts of the rule the KG does not account for): ctx_headwater: context n_upstream not in KG; s_runoff_available: evidence signal not linked to groundwater.recharge_opportunity (indicator unobserved); s_soge_stage: evidence signal not linked to groundwater.recharge_opportunity (observes stage_of_extraction)
System gate ['sys_gw_users']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### Indicator definitions (computed per micro-watershed over its years)
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- irr_share: Non-kharif cropped share of cropland (share) = `mean(div(irr_ts, crop_ts))`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- double_slope_pp: Trend in double-cropped area (pp of MWS per yr) = `slope(div(dbl_ts, area)) * 100`
- ci_slope: Cropping intensity trend (per yr) = `slope(ci.cropping_intensity)`
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- et_slope: ET trend (mm/yr per yr) = `slope(hydro.et)`
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`
- aquifer_class: Aquifer class (class) = `aquifer.aquifer_class`
- soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
- f_hill: Hill-slope + ridge share (share) = `div(terrain.hill_slope_area + terrain.ridge_area, 100)`
- f_plain: Plain share (share) = `div(terrain.plain_area, 100)`
- n_canals: Canals intersecting MWS (count) = `canal.n`
- waterbody:k_mean: Kharif fill (mean) (%) = `None`
- waterbody:kr_mean: Rabi water (mean) (%) = `None`
- waterbody:krz_mean: Summer water (mean) (%) = `None`
- waterbody:retention_kr: Water kept into rabi (ratio) = `None`
- waterbody:retention_krz: Water kept into summer (ratio) = `None`
- runoff_ratio: Runoff coefficient (ratio) = `div(sum(hydro.runoff), sum(hydro.precipitation))`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`

### Context class definitions
- rainfall: semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300` (first match wins)
- aquifer: saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'` (first match wins)
- terrain: hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25` (first match wins)
- gw_category: over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')` (first match wins)
- canal: canal_present if `n_canals >= 1`; no_canal if `n_canals == 0` (first match wins)

### Expression language used for indicators and context classes (SEFT's):
- `hydro.delta_g`, `lulc.tree_forest_area` ...: a CoRE Stack field (dataset.field); in CoRE Lens the column is usually the field name without the dataset prefix (check the column list).
- `mean, sum, min, max, std, cv, count`: over a micro-watershed's years; `frac(cond)`: share of years where cond holds; `slope(x)`: OLS trend per year; `late(x, k)` / `early(x, k)`: mean of the last / first k years; `first`, `last`.
- `div(a, b, d)`: a / b, or d when b is 0; `nz(x)`: null as 0; `a if c else b`; comparisons and `and / or / not` as in Python.
- `ctx.aquifer == 'hard_rock'`: the micro-watershed's class in a context dimension (see context class definitions).
- Signals are graded 0 below the threshold, 0.5 at it, rising to 1 at the severe threshold; a direction 'low' signal fires when the value is at or below the threshold.
