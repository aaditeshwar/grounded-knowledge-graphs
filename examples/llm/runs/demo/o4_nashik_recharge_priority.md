# o4_nashik_recharge_priority: The district government of Nashik has funding for groundwater recharge interventions in 50 microwatersheds. Which 50 would you recommend and why? (E4: identify the top 10 microwatersheds in Nashik that are most urgently in need of water conservation intervention, and justify the selection criteria.)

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

Question: The district government of Nashik has funding for groundwater recharge interventions in 50 microwatersheds. Which 50 would you recommend and why? (E4: identify the top 10 microwatersheds in Nashik that are most urgently in need of water conservation intervention, and justify the selection criteria.)

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
"""
Nashik district: which 50 micro-watersheds (MWS) should get groundwater recharge funding, and which 10 are
most urgent? Transparent, multi-criteria ranking from CoRE Stack data via CoRE Lens.

Logic: a recharge intervention is most useful where (a) groundwater is under stress (NEED) and
(b) recharge structures can work and matter (SUITABILITY / IMPACT).

NEED (weights sum to 0.70)
  gw_trend      0.25  OLS slope of welldepth over all years (mm/yr); more negative = worse
  dG_mean       0.15  mean annual delta_g (mm/yr); more negative = worse
  deficit_share 0.10  share of years with delta_g < 0
  soge_dev      0.10  stage of groundwater extraction (%); higher = worse
  drought_weeks 0.10  mean weeks of moderate+severe drought per year
SUITABILITY / IMPACT (0.30)
  runoff_ratio  0.10  runoff / precipitation: water available to harvest
  plain_slopy   0.05  share of plain + gentle-slope land, where check dams / percolation tanks are feasible
  rabi_dep      0.10  rabi-season cropping dependence (cropping intensity): more people depend on dry-season water
  low_swc       0.05  fewer existing NREGA soil & water conservation works = more unmet scope

Each criterion is converted to a 0-1 percentile within Nashik (1 = highest priority), then weighted.
Missing columns are dropped and the remaining weights re-normalised.

Assumptions
- welldepth = cumulative delta_g (mm): negative slope = falling storage. delta_g, precipitation, runoff in mm/yr.
- moderate/severe = drought weeks; soge_dev = stage of extraction in %; areas in ha.
- Year column is an agricultural-year label castable to its start year.
- The ranking is a screening tool: field verification and local priorities must follow.
"""
import argparse
import sys

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod

WEIGHTS = {
    "gw_trend_mm_yr": (0.25, False),   # (weight, higher_is_more_priority)
    "dG_mean_mm": (0.15, False),
    "deficit_share": (0.10, True),
    "soge_dev": (0.10, True),
    "drought_weeks": (0.10, True),
    "runoff_ratio": (0.10, True),
    "plain_slopy_pct": (0.05, True),
    "cropping_intensity": (0.10, True),
    "swc_works": (0.05, False),
}


def require(cols_avail, cols, label):
    missing = [c for c in cols if c not in cols_avail]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(cols_avail)}")


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--district", default="Nashik")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--urgent", type=int, default=10)
    args = ap.parse_args()

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(70)
    pl.Config.set_float_precision(2)

    AoI.register(MWSEntity)
    view = AoI(args.data, district=args.district).mws
    s_r, a_r = view.static, view.annual
    require(s_r.columns, ["mws_id", "area_ha", "tehsil"], "static")
    require(a_r.columns, ["mws_id", "year", "delta_g", "welldepth", "precipitation", "runoff"], "annual")

    s_opt = [c for c in ["soge_dev", "class_name", "aquifer_class", "plain_area", "slopy_area",
                         "terrain_description"] if c in s_r.columns]
    a_opt = [c for c in ["moderate", "severe", "cropping_intensity", "soil_and_water_conservation"]
             if c in a_r.columns]
    static = s_r.df().select("mws_id", "tehsil", "area_ha", *s_opt)
    annual = year_as_int(a_r.df())
    y0, y1 = int(annual["year"].min()), int(annual["year"].max())
    print(f"{args.district}: {static.height:,} MWS, years {y0}-{y1}")

    trend = a_r.stats.change("welldepth", y0, y1, method=ChangeMethod.TREND).df() \
        .select("mws_id", pl.col("slope").alias("gw_trend_mm_yr"))

    agg = [
        pl.col("delta_g").mean().alias("dG_mean_mm"),
        (pl.col("delta_g") < 0).mean().alias("deficit_share"),
        pl.col("precipitation").mean().alias("P_mm"),
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
    ]
    if {"moderate", "severe"} <= set(a_opt):
        agg.append((pl.col("moderate").fill_null(0) + pl.col("severe").fill_null(0)).mean().alias("drought_weeks"))
    if "cropping_intensity" in a_opt:
        agg.append(pl.col("cropping_intensity").mean())
    if "soil_and_water_conservation" in a_opt:
        agg.append(pl.col("soil_and_water_conservation").sum().alias("swc_works"))

    m = annual.group_by("mws_id").agg(agg).join(trend, on="mws_id", how="left").join(static, on="mws_id", how="left")
    if {"plain_area", "slopy_area"} <= set(m.columns):
        m = m.with_columns((100 * (pl.col("plain_area") + pl.col("slopy_area")) / pl.col("area_ha")).alias("plain_slopy_pct"))
    if "swc_works" in m.columns:  # normalise by area (works per 1000 ha) so large MWS are not penalised
        m = m.with_columns((1000 * pl.col("swc_works") / pl.col("area_ha")).alias("swc_works"))

    used = {k: v for k, v in WEIGHTS.items() if k in m.columns}
    dropped = sorted(set(WEIGHTS) - set(used))
    if dropped:
        print(f"note: criteria not available and dropped: {dropped}")
    total_w = sum(w for w, _ in used.values())
    print("\nCriteria and weights used (re-normalised):")
    for k, (w, hi) in used.items():
        print(f"  {k:20s} weight={w / total_w:.3f}  priority when {'high' if hi else 'low'}")

    def score(col, hi):
        r = pl.col(col).rank("average") / pl.col(col).count()
        return (r if hi else 1 - r + 1 / pl.col(col).count()).fill_null(0.5).alias(f"s_{col}")

    m = m.with_columns([score(c, hi) for c, (_, hi) in used.items()])
    m = m.with_columns(
        pl.sum_horizontal([pl.col(f"s_{c}") * (w / total_w) for c, (w, _) in used.items()]).alias("priority_score")
    ).sort("priority_score", descending=True).with_columns(pl.int_range(1, pl.len() + 1).alias("rank"))

    # Short, human-readable reason: the three criteria that contribute most to each MWS score
    contrib_cols = [f"s_{c}" for c in used]
    def reasons(row):
        parts = sorted(((row[f"s_{c}"] * used[c][0], c) for c in used), reverse=True)[:3]
        return "; ".join(f"{c}={row[c]:.2f}" if isinstance(row[c], float) else f"{c}={row[c]}" for _, c in parts)

    top = m.head(args.n)
    top = top.with_columns(pl.Series("main_reasons", [reasons(r) for r in top.iter_rows(named=True)]))

    show = ["rank", "mws_id", "tehsil", "priority_score", "area_ha", "gw_trend_mm_yr", "dG_mean_mm",
            "deficit_share"] + [c for c in ["soge_dev", "class_name", "drought_weeks", "runoff_ratio",
                                            "plain_slopy_pct", "cropping_intensity", "swc_works"] if c in top.columns]

    print(f"\n=== Top {args.urgent}: most urgent MWS ===")
    print(top.head(args.urgent).select(show + ["main_reasons"]))
    print(f"\n=== Recommended {args.n} MWS for recharge funding ===")
    print(top.select(show))

    print("\n=== How the selected MWS differ from the rest of the district (medians) ===")
    cmp_cols = [c for c in ["gw_trend_mm_yr", "dG_mean_mm", "deficit_share", "soge_dev", "drought_weeks",
                            "runoff_ratio", "plain_slopy_pct", "cropping_intensity", "P_mm"] if c in m.columns]
    print(m.with_columns((pl.col("rank") <= args.n).alias("selected")).group_by("selected")
          .agg(pl.len().alias("n_mws"), *[pl.col(c).median() for c in cmp_cols]).sort("selected"))

    print("\n=== Selected MWS by tehsil ===")
    print(top.group_by("tehsil").agg(pl.len().alias("n_selected"), pl.col("area_ha").sum())
          .sort("n_selected", descending=True))

    # Robustness: how stable is the top-n if weights change? (need-only vs equal weights)
    def rank_with(wmap):
        tw = sum(wmap.values())
        s = m.with_columns(pl.sum_horizontal([pl.col(f"s_{c}") * (w / tw) for c, w in wmap.items()]).alias("alt"))
        return set(s.sort("alt", descending=True).head(args.n)["mws_id"].to_list())
    base = set(top["mws_id"].to_list())
    need_only = {c: used[c][0] for c in ["gw_trend_mm_yr", "dG_mean_mm", "deficit_share", "soge_dev", "drought_weeks"] if c in used}
    equal = {c: 1.0 for c in used}
    print(f"\nRobustness: overlap of top {args.n} with need-only weights: {len(base & rank_with(need_only))}/{args.n}; "
          f"with equal weights: {len(base & rank_with(equal))}/{args.n}")


if __name__ == "__main__":
    main()
```

The first tables give the 10 most urgent MWS and the full 50, each with its score (0-1, higher = higher priority) and the raw values behind it (gw_trend in mm/yr, dG in mm/yr, extraction stage, drought weeks, runoff ratio); main_reasons names the criteria that drive the score.
The "selected vs rest" table is the justification in one view: the selected MWS should show clearly more negative groundwater trends and higher extraction or drought exposure.
The tehsil table shows whether funding clusters geographically, which can help logistics or may point to an equity concern.
The robustness line shows how many of the 50 stay selected under other weightings; MWS selected under all weightings are the safest picks.
Weights are a stated judgement: change WEIGHTS at the top of the script to match district priorities.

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

Question: The district government of Nashik has funding for groundwater recharge interventions in 50 microwatersheds. Which 50 would you recommend and why? (E4: identify the top 10 microwatersheds in Nashik that are most urgently in need of water conservation intervention, and justify the selection criteria.)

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
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.recharge_opportunity"
   },
   "why": "Gives the indicators, thresholds and context gates for where recharge interventions are suitable, the main selection criterion."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.over_extraction"
   },
   "why": "Defines groundwater over-extraction, used to rank micro-watersheds by urgency of need."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.water_balance_deficit"
   },
   "why": "Defines water use exceeding rainfall, a further urgency signal for ranking."
  },
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "groundwater_recharge",
    "hops": 2
   },
   "why": "Lists what drives recharge (terrain, aquifer, rainfall, land cover, waterbodies) with indicators, to justify where interventions will be effective."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["aquifer", "terrain", "gw_category"]
   },
   "why": "Defines aquifer, terrain and groundwater category classes so selection can respect where recharge works (e.g. hard rock, slope)."
  }
 ],
 "notes": "The KG does not give Nashik district boundaries, intervention costs or a ranking method; combining need and suitability into a top-50 (and top-10) list is left to the analysis code."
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
Question: The district government of Nashik has funding for groundwater recharge interventions in 50 microwatersheds. Which 50 would you recommend and why? (E4: identify the top 10 microwatersheds in Nashik that are most urgently in need of water conservation intervention, and justify the selection criteria.)
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. describe_condition({"condition": "groundwater.recharge_opportunity"})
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

### 2. describe_condition({"condition": "groundwater.over_extraction"})
Condition groundwater.over_extraction: Groundwater over-extraction (stress, grounding partly grounded).
Extraction exceeds or approaches recharge. Expect well failure, deeper borewells and reduced rabi area; in hard rock the fall is fast.
Holds when: `(s_soge_stage and (ctx_hard_rock or ctx_high_ci or ctx_headwater or (ctx_no_canal and ctx_no_river) or s_gw_deficit or s_dg_neg_years)) or (s_gw_deficit and s_dg_neg_years)`
Intensity (0-100, severe at 70): `100 * max(s_soge_stage, min(s_gw_deficit, s_dg_neg_years)) * (0.75 + 0.25 * max(ctx_hard_rock, ctx_high_ci, ctx_headwater))`
Signals:
- sys_gw_users [system]: Groundwater-using systems hold ≥ 10% — true when `share_groundwater_irrigated + share_tree_crops + 0.5 * share_canal_irrigated >= 0.10`
- s_soge_stage [stress]: Block stage of groundwater extraction — indicator soge_stage (direction high); always: fires at 70, severe at 100; uses absolute thresholds.
- s_gw_deficit [stress]: Groundwater balance in deficit (modelled) — indicator dg_share (direction low); always: fires at -0.1, severe at -0.2; uses pooled percentiles (25th, severe 10th) of the area, limited by {'value': -0.1, 'severe': -0.2}.
- s_dg_neg_years [stress]: Most years with groundwater storage loss — indicator dg_neg_frac (direction high); always: fires at 0.625, severe at 0.875; uses pooled percentiles (75th, severe 90th) of the area, limited by None.
- ctx_hard_rock [context]: Hard-rock aquifer — true when `aquifer = hard_rock`
- ctx_no_canal [context]: No canal crosses the MWS — true when `n_canals == 0`
- ctx_no_river [context]: No river flows through the MWS — true when `river_present == 0`
- ctx_high_ci [context]: High cropping intensity — indicator ci_mean (direction high); always: fires at 1.5, severe at 1.8; uses absolute thresholds.
- ctx_headwater [context]: Headwater MWS (no upstream inflow) — true when `n_upstream == 0`
KG edges this condition rests on:
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation]
- e042: Groundwater storage --(-)--> Groundwater over-extraction [definitional]
- e089: Groundwater storage --(-)--> Depth to groundwater [definitional; amplifies where aquifer = hard_rock]
- e090: Groundwater extraction --(+)--> Stage of groundwater extraction [definitional]
- e092: Depth to groundwater --(-)--> Groundwater surplus (shallow or rising water table) [definitional]
Gaps (parts of the rule the KG does not account for): ctx_headwater: context n_upstream not in KG; ctx_no_river: context river_present not in KG
System gate ['sys_gw_users']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### 3. describe_condition({"condition": "groundwater.water_balance_deficit"})
Condition groundwater.water_balance_deficit: Water use exceeds rainfall (stress, grounding grounded).
The landscape evaporates more water than it receives as rain. Without canal water this means mining storage.
Holds when: `s_et_excess`
Intensity (0-100, severe at 70): `100 * s_et_excess * (0.8 + 0.2 * ctx_no_canal)`
Signals:
- sys_irrigated [system]: Irrigated farming or orchards hold ≥ 10% — true when `share_groundwater_irrigated + share_canal_irrigated + share_tree_crops >= 0.10`
- s_et_excess [stress]: Evapotranspiration exceeds rainfall — indicator et_p_ratio (direction high); where canal = canal_present: fires at 1.15, severe at 1.3; always: fires at 1.0, severe at 1.15; uses absolute thresholds.
- ctx_no_canal [context]: No canal crosses the MWS — true when `n_canals == 0`
KG edges this condition rests on:
- e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present]
- e045: Evapotranspiration --(+)--> Water use exceeds rainfall [definitional]
System gate ['sys_irrigated']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### 4. enumerate_causes({"concept": "groundwater_recharge", "hops": 2})
Causes of Groundwater recharge (groundwater_recharge) in the KG, up to 2 causal edges away.
Groundwater recharge itself is measured by no indicator in the KG.

Hop 1 (direct causes):
- e002: Rainfall --(+)--> Groundwater recharge [mechanism] — Monsoon rainfall is the main source of recharge. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] — Below-normal years give little recharge; in hard rock, storage cannot carry over between years. Monsoon variability is measured by precip_cv (o003, sign +).
- e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present] — Seepage from canals and fields recharges groundwater. Canal and field seepage is measured by no indicator in the KG.
- e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] — Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested. Tree and forest cover is measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).

Hop 2 (further causes):
- e025: Clearing of tree cover --(-)--> Tree and forest cover [accumulation] — Direct loss of tree cover. Clearing of tree cover is measured by forest_to_farm_frac (o024, sign +), tcd_frac (o025, sign +).
- e093: Rainfall --(unclear)--> Monsoon variability [structural] — variability(rainfall) is derived from rainfall. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).

Net sign of each cause on Groundwater recharge (product of edge signs along the path; unclear if any edge is):
- Rainfall: + via e002
- Monsoon variability: - via e003
- Canal and field seepage: + via e015
- Tree and forest cover: unclear via e027
- Clearing of tree cover: unclear via e025 > e027

Not measurable with CoRE Stack data (no indicator): groundwater_recharge, canal_seepage.

2 edges hold only in some contexts (aquifer, canal); test them only in micro-watersheds of that class.

### 5. describe_contexts({"dimensions": ["aquifer", "terrain", "gw_category"]})
Context classes (each micro-watershed falls in the first class whose condition holds):
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- terrain (Terrain): hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25`
  edges that hold only in some terrain classes: e016
- gw_category (Groundwater assessment category (block, CGWB)): over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')`

### Indicator definitions (computed per micro-watershed over its years)
- runoff_ratio: Runoff coefficient (ratio) = `div(sum(hydro.runoff), sum(hydro.precipitation))`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- forest_to_farm_frac: Forest converted to farm (share) = `div(tcd.forest_to_farm_area, area)`
- tcd_frac: Tree cover lost (share) = `div(tcd.total_tree_cover_decrease_area, area)`
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`
- aquifer_class: Aquifer class (class) = `aquifer.aquifer_class`
- soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
- f_hill: Hill-slope + ridge share (share) = `div(terrain.hill_slope_area + terrain.ridge_area, 100)`
- f_plain: Plain share (share) = `div(terrain.plain_area, 100)`
- n_canals: Canals intersecting MWS (count) = `canal.n`

### Context class definitions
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

Question: The district government of Nashik has funding for groundwater recharge interventions in 50 microwatersheds. Which 50 would you recommend and why? (E4: identify the top 10 microwatersheds in Nashik that are most urgently in need of water conservation intervention, and justify the selection criteria.)

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
#!/usr/bin/env python3
"""
Nashik district: which 50 micro-watersheds (MWS) should get groundwater-recharge funding, and which 10 most
urgently need water-conservation intervention? CoRE Stack via CoRE Lens.

KG-grounded selection logic
  A. Recharge OPPORTUNITY (groundwater.recharge_opportunity, ungrounded rule; edges e003, e010, e035, e089):
       holds when hard-rock aquifer AND runoff available (runoff_ratio >= 0.2, severe 0.3) AND block stage of
       extraction high (soge_stage >= 70, severe 100). Intensity = 100*min(s_runoff, s_soge)*(0.8+0.2*headwater).
       Rationale: in hard rock storage cannot carry over between years (e003), and falling storage dries wells
       (e010), so capturing runoff locally pays off most there.
  B. NEED (stress):
       groundwater.over_extraction (partly grounded; e007, e042, e089, e090, e092): soge_stage, dg_share LOW
         (pooled 25th/10th pct, limited -0.1/-0.2), dg_neg_frac HIGH (pooled 75th/90th pct), with contexts.
       groundwater.water_balance_deficit (grounded; e045, e017): et_p_ratio >= 1.0 (1.15 with canal).
  Funding 50 for RECHARGE: rank first by opportunity (A), then by need (B); recharge structures only make
       sense where there is runoff to capture, so need alone does not qualify an MWS.
  Top 10 URGENT for water conservation: rank by need (B), the most stressed regardless of runoff.
  Tie-breaks at MWS level because soge_stage is a BLOCK value: dg_share (more negative first), runoff_ratio.
  Not measurable: groundwater recharge itself and canal seepage (no indicator). System gate sys_gw_users needs
  irrigation-source shares that CoRE Stack lacks: skipped.

Assumptions: canal/river columns 'canal_n'/'river_n' (uncertain); terrain areas in % of MWS.
"""
import argparse
import sys

import polars as pl

from core_lens import AoI
from core_lens.entities import MWSEntity


def require(df, cols, label):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        sys.exit(f"ERROR [{label}]: missing column(s) {miss}. Available: {sorted(df.columns)}")


def grade(x, fire, severe, direction="high"):
    if direction == "high":
        hit, frac = x >= fire, (x - fire) / (severe - fire)
    else:
        hit, frac = x <= fire, (fire - x) / (fire - severe)
    return pl.when(x.is_null()).then(0.0).when(~hit).then(0.0).otherwise(pl.min_horizontal(pl.lit(1.0), 0.5 + 0.5 * frac))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--district", default="Nashik")
    ap.add_argument("--n-fund", type=int, default=50)
    ap.add_argument("--n-urgent", type=int, default=10)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, district=args.district).mws
    st, an = view.static.df(), view.annual.df()
    require(an, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g"], "annual")
    require(st, ["mws_id", "area_ha", "aquifer_class", "soge_dev"], "static")
    notes = ["sys_gw_users gate skipped (irrigation-source shares not in CoRE Stack).",
             "Groundwater recharge and canal seepage have no indicator: recharge potential is inferred from runoff, "
             "not measured.", "soge_stage is assessed per block: MWS in one block share it."]

    xc = pl.col("year") - pl.col("year").mean()
    aggs = [
        pl.col("year").min().alias("y0"), pl.col("year").max().alias("y1"),
        pl.col("precipitation").mean().alias("precip_mean"),
        (pl.col("precipitation").std() / pl.col("precipitation").mean()).alias("precip_cv"),
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
        pl.col("runoff").mean().alias("runoff_mm"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),
        pl.col("delta_g").mean().alias("dg_mean"),
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),
        ((xc * (pl.col("delta_g") - pl.col("delta_g").mean())).sum() / (xc * xc).sum()).alias("dg_slope"),
    ]
    if "cropping_intensity" in an.columns:
        aggs.append(pl.col("cropping_intensity").mean().alias("ci_mean"))
    else:
        notes.append("cropping_intensity missing: ctx_high_ci not used.")
    per = an.group_by("mws_id").agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    river_col = next((c for c in ["river_n", "river_present"] if c in st.columns), None)
    keep = [c for c in ["mws_id", "tehsil", "area_ha", "aquifer_class", "class_name", "soge_dev", "n_upstream",
                        "hill_slope_area", "ridge_area", "plain_area", "rain_factor", canal_col, river_col]
            if c and c in st.columns]
    df = per.join(st.select(keep), on="mws_id", how="left")
    soge_cls = pl.col("class_name") if "class_name" in df.columns else pl.lit(None, dtype=pl.Utf8)
    df = df.with_columns(
        aquifer=pl.when(soge_cls.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
        .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
        .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other")),
        headwater=(pl.col("n_upstream") == 0).fill_null(False) if "n_upstream" in df.columns else pl.lit(False),
        no_canal=(pl.col(canal_col) == 0) if canal_col else pl.lit(True),
        no_river=(pl.col(river_col) == 0) if river_col else pl.lit(False),
    )
    if "n_upstream" not in df.columns: notes.append("n_upstream missing: headwater bonus not applied.")
    if canal_col is None: notes.append("canal column missing: treated as no canal ('always' ET thresholds).")
    if river_col is None: notes.append("river column missing: ctx_no_river treated as false.")
    if {"hill_slope_area", "ridge_area", "plain_area"} <= set(df.columns):
        fh, fp = (pl.col("hill_slope_area") + pl.col("ridge_area")) / 100, pl.col("plain_area") / 100
        df = df.with_columns(terrain=pl.when(fh >= 0.25).then(pl.lit("hilly")).when(fp < 0.6).then(pl.lit("undulating"))
                             .otherwise(pl.lit("plain")))

    gw_fire, gw_sev = min(df["dg_share"].quantile(0.25), -0.1), min(df["dg_share"].quantile(0.10), -0.2)
    n_fire = df["dg_neg_frac"].quantile(0.75)
    n_sev = max(df["dg_neg_frac"].quantile(0.90), n_fire + 1e-6)
    canal_present = ~pl.col("no_canal")
    df = df.with_columns(
        s_runoff=grade(pl.col("runoff_ratio"), 0.2, 0.3),
        s_soge=grade(pl.col("soge_dev"), 70, 100),
        s_gw_deficit=grade(pl.col("dg_share"), gw_fire, gw_sev, "low"),
        s_dg_neg=grade(pl.col("dg_neg_frac"), n_fire, n_sev),
        s_et_excess=grade(pl.col("et_p_ratio"), pl.when(canal_present).then(1.15).otherwise(1.0),
                          pl.when(canal_present).then(1.3).otherwise(1.15)),
        ctx_high_ci=grade(pl.col("ci_mean"), 1.5, 1.8) if "ci_mean" in df.columns else pl.lit(0.0),
        hard=(pl.col("aquifer") == "hard_rock"),
    )
    hw = pl.col("headwater").cast(pl.Float64)
    pos = lambda c: pl.col(c) > 0
    opp = pl.col("hard") & pos("s_runoff") & pos("s_soge")
    over = ((pos("s_soge") & (pl.col("hard") | pos("ctx_high_ci") | pl.col("headwater")
                               | (pl.col("no_canal") & pl.col("no_river")) | pos("s_gw_deficit") | pos("s_dg_neg")))
            | (pos("s_gw_deficit") & pos("s_dg_neg")))
    df = df.with_columns(
        recharge_opp=opp,
        opp_int=pl.when(opp).then(100 * pl.min_horizontal("s_runoff", "s_soge") * (0.8 + 0.2 * hw)).otherwise(0.0),
        over_extraction=over,
        over_int=pl.when(over).then(100 * pl.max_horizontal(pl.col("s_soge"), pl.min_horizontal("s_gw_deficit", "s_dg_neg"))
                                    * (0.75 + 0.25 * pl.max_horizontal(pl.col("hard").cast(pl.Float64), pl.col("ctx_high_ci"), hw))
                                    ).otherwise(0.0),
        wb_int=100 * pl.col("s_et_excess") * (0.8 + 0.2 * pl.col("no_canal").cast(pl.Float64)),
    ).with_columns(need=pl.max_horizontal("over_int", "wb_int"))

    def reason(row):
        r = []
        if row["recharge_opp"]: r.append(f"recharge opportunity {row['opp_int']:.0f} (runoff {row['runoff_ratio']:.2f}, hard rock, soge {row['soge_dev']:.0f}%)")
        if row["over_extraction"]: r.append(f"over-extraction {row['over_int']:.0f}")
        if row["wb_int"] > 0: r.append(f"ET/P {row['et_p_ratio']:.2f}")
        if row["dg_share"] is not None and row["dg_share"] <= gw_fire: r.append(f"dg_share {row['dg_share']:.2f}")
        if row["headwater"]: r.append("headwater")
        return "; ".join(r) or "below thresholds (filled by rank)"

    pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(14); pl.Config.set_fmt_str_lengths(110)
    print("=" * 100)
    print(f"District {args.district}: {df.height} MWS, years {df['y0'].min()}-{df['y1'].max()}")
    for n in notes: print("NOTE:", n)
    print(f"Thresholds: runoff_ratio 0.2/0.3; soge_stage 70/100; dg_share <= {gw_fire:.3f} (severe {gw_sev:.3f}); "
          f"dg_neg_frac >= {n_fire:.2f} (severe {n_sev:.2f}); ET/P 1.0/1.15 (1.15/1.3 with canal)")
    print("Counts:", {"hard_rock": df.filter("hard").height, "recharge_opportunity": df.filter("recharge_opp").height,
                      "over_extraction": df.filter("over_extraction").height,
                      "ET>P": df.filter(pl.col("wb_int") > 0).height})
    if "tehsil" in df.columns:
        print(df.group_by("tehsil").agg(n=pl.len(), soge=pl.col("soge_dev").first(), opp=pl.col("recharge_opp").sum(),
                                        over=pl.col("over_extraction").sum(), med_dg_share=pl.col("dg_share").median())
              .sort("opp", descending=True))

    cols = [c for c in ["rank", "mws_id", "tehsil", "terrain", "opp_int", "need", "runoff_ratio", "soge_dev", "dg_share",
                        "dg_neg_frac", "et_p_ratio", "headwater", "why"] if c in df.columns or c in ("rank", "why")]

    # ---- 50 for recharge funding: opportunity first, then need, then MWS-level tie-breaks ----
    fund = df.sort(["recharge_opp", "opp_int", "need", "dg_share", "runoff_ratio"],
                   descending=[True, True, True, False, True], nulls_last=True).head(args.n_fund)
    fund = fund.with_columns(rank=pl.int_range(1, pl.len() + 1),
                             why=pl.struct(pl.all()).map_elements(reason, return_dtype=pl.Utf8))
    n_opp = fund.filter("recharge_opp").height
    print(f"\n[A] {args.n_fund} MWS recommended for recharge interventions ({n_opp} meet the KG recharge-opportunity rule"
          + (f"; the other {args.n_fund - n_opp} are filled by need and runoff and should be checked on the ground)" if n_opp < args.n_fund else ")"))
    print(fund.select(cols))

    # ---- top 10 urgent for water conservation: need first ----
    urg = df.sort(["need", "dg_share", "dg_neg_frac"], descending=[True, False, True], nulls_last=True).head(args.n_urgent)
    urg = urg.with_columns(rank=pl.int_range(1, pl.len() + 1),
                           why=pl.struct(pl.all()).map_elements(reason, return_dtype=pl.Utf8))
    print(f"\n[B] Top {args.n_urgent} most urgent for water-conservation intervention (by stress intensity)")
    print(urg.select(cols))
    both = set(fund["mws_id"]) & set(urg["mws_id"])
    print(f"\n{len(both)} of the top {args.n_urgent} urgent MWS are also in the recharge list; the rest need demand "
          f"management (crop-water budgeting, e007/e009) more than recharge structures, e.g. little runoff to capture.")


if __name__ == "__main__":
    main()
```
[A] is the funding list. MWS that meet the KG recharge-opportunity rule (hard rock, runoff_ratio of at least 0.2, block extraction stage of at least 70%) come first and are ordered by intensity (0–100). Rows marked "filled by rank" do not meet the rule.
[B] ranks MWS by stress (the stronger of over-extraction and ET>P). These are the most urgent cases even where there is little runoff to harvest.
The `why` column gives each MWS's justification in numbers. Check that runoff_ratio, soge_dev and dg_share support it.
soge_stage is a block value, so ties within a block are broken by the MWS-level dg_share and runoff_ratio.
Recharge itself is not measured; the potential is inferred from runoff, and ground truthing is still needed.

````

## KGLens call 1: describe_condition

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

## KGLens call 2: describe_condition

Parameters (LLM): `{"condition": "groundwater.over_extraction"}`

Condition groundwater.over_extraction: Groundwater over-extraction (stress, grounding partly grounded).
Extraction exceeds or approaches recharge. Expect well failure, deeper borewells and reduced rabi area; in hard rock the fall is fast.
Holds when: `(s_soge_stage and (ctx_hard_rock or ctx_high_ci or ctx_headwater or (ctx_no_canal and ctx_no_river) or s_gw_deficit or s_dg_neg_years)) or (s_gw_deficit and s_dg_neg_years)`
Intensity (0-100, severe at 70): `100 * max(s_soge_stage, min(s_gw_deficit, s_dg_neg_years)) * (0.75 + 0.25 * max(ctx_hard_rock, ctx_high_ci, ctx_headwater))`
Signals:
- sys_gw_users [system]: Groundwater-using systems hold ≥ 10% — true when `share_groundwater_irrigated + share_tree_crops + 0.5 * share_canal_irrigated >= 0.10`
- s_soge_stage [stress]: Block stage of groundwater extraction — indicator soge_stage (direction high); always: fires at 70, severe at 100; uses absolute thresholds.
- s_gw_deficit [stress]: Groundwater balance in deficit (modelled) — indicator dg_share (direction low); always: fires at -0.1, severe at -0.2; uses pooled percentiles (25th, severe 10th) of the area, limited by {'value': -0.1, 'severe': -0.2}.
- s_dg_neg_years [stress]: Most years with groundwater storage loss — indicator dg_neg_frac (direction high); always: fires at 0.625, severe at 0.875; uses pooled percentiles (75th, severe 90th) of the area, limited by None.
- ctx_hard_rock [context]: Hard-rock aquifer — true when `aquifer = hard_rock`
- ctx_no_canal [context]: No canal crosses the MWS — true when `n_canals == 0`
- ctx_no_river [context]: No river flows through the MWS — true when `river_present == 0`
- ctx_high_ci [context]: High cropping intensity — indicator ci_mean (direction high); always: fires at 1.5, severe at 1.8; uses absolute thresholds.
- ctx_headwater [context]: Headwater MWS (no upstream inflow) — true when `n_upstream == 0`
KG edges this condition rests on:
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation]
- e042: Groundwater storage --(-)--> Groundwater over-extraction [definitional]
- e089: Groundwater storage --(-)--> Depth to groundwater [definitional; amplifies where aquifer = hard_rock]
- e090: Groundwater extraction --(+)--> Stage of groundwater extraction [definitional]
- e092: Depth to groundwater --(-)--> Groundwater surplus (shallow or rising water table) [definitional]
Gaps (parts of the rule the KG does not account for): ctx_headwater: context n_upstream not in KG; ctx_no_river: context river_present not in KG
System gate ['sys_gw_users']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

## KGLens call 3: describe_condition

Parameters (LLM): `{"condition": "groundwater.water_balance_deficit"}`

Condition groundwater.water_balance_deficit: Water use exceeds rainfall (stress, grounding grounded).
The landscape evaporates more water than it receives as rain. Without canal water this means mining storage.
Holds when: `s_et_excess`
Intensity (0-100, severe at 70): `100 * s_et_excess * (0.8 + 0.2 * ctx_no_canal)`
Signals:
- sys_irrigated [system]: Irrigated farming or orchards hold ≥ 10% — true when `share_groundwater_irrigated + share_canal_irrigated + share_tree_crops >= 0.10`
- s_et_excess [stress]: Evapotranspiration exceeds rainfall — indicator et_p_ratio (direction high); where canal = canal_present: fires at 1.15, severe at 1.3; always: fires at 1.0, severe at 1.15; uses absolute thresholds.
- ctx_no_canal [context]: No canal crosses the MWS — true when `n_canals == 0`
KG edges this condition rests on:
- e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present]
- e045: Evapotranspiration --(+)--> Water use exceeds rainfall [definitional]
System gate ['sys_irrigated']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

## KGLens call 4: enumerate_causes

Parameters (LLM): `{"concept": "groundwater_recharge", "hops": 2}`

Causes of Groundwater recharge (groundwater_recharge) in the KG, up to 2 causal edges away.
Groundwater recharge itself is measured by no indicator in the KG.

Hop 1 (direct causes):
- e002: Rainfall --(+)--> Groundwater recharge [mechanism] — Monsoon rainfall is the main source of recharge. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] — Below-normal years give little recharge; in hard rock, storage cannot carry over between years. Monsoon variability is measured by precip_cv (o003, sign +).
- e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present] — Seepage from canals and fields recharges groundwater. Canal and field seepage is measured by no indicator in the KG.
- e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] — Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested. Tree and forest cover is measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).

Hop 2 (further causes):
- e025: Clearing of tree cover --(-)--> Tree and forest cover [accumulation] — Direct loss of tree cover. Clearing of tree cover is measured by forest_to_farm_frac (o024, sign +), tcd_frac (o025, sign +).
- e093: Rainfall --(unclear)--> Monsoon variability [structural] — variability(rainfall) is derived from rainfall. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).

Net sign of each cause on Groundwater recharge (product of edge signs along the path; unclear if any edge is):
- Rainfall: + via e002
- Monsoon variability: - via e003
- Canal and field seepage: + via e015
- Tree and forest cover: unclear via e027
- Clearing of tree cover: unclear via e025 > e027

Not measurable with CoRE Stack data (no indicator): groundwater_recharge, canal_seepage.

2 edges hold only in some contexts (aquifer, canal); test them only in micro-watersheds of that class.

## KGLens call 5: describe_contexts

Parameters (LLM): `{"dimensions": ["aquifer", "terrain", "gw_category"]}`

Context classes (each micro-watershed falls in the first class whose condition holds):
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- terrain (Terrain): hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25`
  edges that hold only in some terrain classes: e016
- gw_category (Groundwater assessment category (block, CGWB)): over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')`

## Clarification sent with the KG-guided prompt

## Grounded clarification from the knowledge graph
Question: The district government of Nashik has funding for groundwater recharge interventions in 50 microwatersheds. Which 50 would you recommend and why? (E4: identify the top 10 microwatersheds in Nashik that are most urgently in need of water conservation intervention, and justify the selection criteria.)
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. describe_condition({"condition": "groundwater.recharge_opportunity"})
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

### 2. describe_condition({"condition": "groundwater.over_extraction"})
Condition groundwater.over_extraction: Groundwater over-extraction (stress, grounding partly grounded).
Extraction exceeds or approaches recharge. Expect well failure, deeper borewells and reduced rabi area; in hard rock the fall is fast.
Holds when: `(s_soge_stage and (ctx_hard_rock or ctx_high_ci or ctx_headwater or (ctx_no_canal and ctx_no_river) or s_gw_deficit or s_dg_neg_years)) or (s_gw_deficit and s_dg_neg_years)`
Intensity (0-100, severe at 70): `100 * max(s_soge_stage, min(s_gw_deficit, s_dg_neg_years)) * (0.75 + 0.25 * max(ctx_hard_rock, ctx_high_ci, ctx_headwater))`
Signals:
- sys_gw_users [system]: Groundwater-using systems hold ≥ 10% — true when `share_groundwater_irrigated + share_tree_crops + 0.5 * share_canal_irrigated >= 0.10`
- s_soge_stage [stress]: Block stage of groundwater extraction — indicator soge_stage (direction high); always: fires at 70, severe at 100; uses absolute thresholds.
- s_gw_deficit [stress]: Groundwater balance in deficit (modelled) — indicator dg_share (direction low); always: fires at -0.1, severe at -0.2; uses pooled percentiles (25th, severe 10th) of the area, limited by {'value': -0.1, 'severe': -0.2}.
- s_dg_neg_years [stress]: Most years with groundwater storage loss — indicator dg_neg_frac (direction high); always: fires at 0.625, severe at 0.875; uses pooled percentiles (75th, severe 90th) of the area, limited by None.
- ctx_hard_rock [context]: Hard-rock aquifer — true when `aquifer = hard_rock`
- ctx_no_canal [context]: No canal crosses the MWS — true when `n_canals == 0`
- ctx_no_river [context]: No river flows through the MWS — true when `river_present == 0`
- ctx_high_ci [context]: High cropping intensity — indicator ci_mean (direction high); always: fires at 1.5, severe at 1.8; uses absolute thresholds.
- ctx_headwater [context]: Headwater MWS (no upstream inflow) — true when `n_upstream == 0`
KG edges this condition rests on:
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation]
- e042: Groundwater storage --(-)--> Groundwater over-extraction [definitional]
- e089: Groundwater storage --(-)--> Depth to groundwater [definitional; amplifies where aquifer = hard_rock]
- e090: Groundwater extraction --(+)--> Stage of groundwater extraction [definitional]
- e092: Depth to groundwater --(-)--> Groundwater surplus (shallow or rising water table) [definitional]
Gaps (parts of the rule the KG does not account for): ctx_headwater: context n_upstream not in KG; ctx_no_river: context river_present not in KG
System gate ['sys_gw_users']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### 3. describe_condition({"condition": "groundwater.water_balance_deficit"})
Condition groundwater.water_balance_deficit: Water use exceeds rainfall (stress, grounding grounded).
The landscape evaporates more water than it receives as rain. Without canal water this means mining storage.
Holds when: `s_et_excess`
Intensity (0-100, severe at 70): `100 * s_et_excess * (0.8 + 0.2 * ctx_no_canal)`
Signals:
- sys_irrigated [system]: Irrigated farming or orchards hold ≥ 10% — true when `share_groundwater_irrigated + share_canal_irrigated + share_tree_crops >= 0.10`
- s_et_excess [stress]: Evapotranspiration exceeds rainfall — indicator et_p_ratio (direction high); where canal = canal_present: fires at 1.15, severe at 1.3; always: fires at 1.0, severe at 1.15; uses absolute thresholds.
- ctx_no_canal [context]: No canal crosses the MWS — true when `n_canals == 0`
KG edges this condition rests on:
- e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present]
- e045: Evapotranspiration --(+)--> Water use exceeds rainfall [definitional]
System gate ['sys_irrigated']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### 4. enumerate_causes({"concept": "groundwater_recharge", "hops": 2})
Causes of Groundwater recharge (groundwater_recharge) in the KG, up to 2 causal edges away.
Groundwater recharge itself is measured by no indicator in the KG.

Hop 1 (direct causes):
- e002: Rainfall --(+)--> Groundwater recharge [mechanism] — Monsoon rainfall is the main source of recharge. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] — Below-normal years give little recharge; in hard rock, storage cannot carry over between years. Monsoon variability is measured by precip_cv (o003, sign +).
- e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present] — Seepage from canals and fields recharges groundwater. Canal and field seepage is measured by no indicator in the KG.
- e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] — Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested. Tree and forest cover is measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).

Hop 2 (further causes):
- e025: Clearing of tree cover --(-)--> Tree and forest cover [accumulation] — Direct loss of tree cover. Clearing of tree cover is measured by forest_to_farm_frac (o024, sign +), tcd_frac (o025, sign +).
- e093: Rainfall --(unclear)--> Monsoon variability [structural] — variability(rainfall) is derived from rainfall. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).

Net sign of each cause on Groundwater recharge (product of edge signs along the path; unclear if any edge is):
- Rainfall: + via e002
- Monsoon variability: - via e003
- Canal and field seepage: + via e015
- Tree and forest cover: unclear via e027
- Clearing of tree cover: unclear via e025 > e027

Not measurable with CoRE Stack data (no indicator): groundwater_recharge, canal_seepage.

2 edges hold only in some contexts (aquifer, canal); test them only in micro-watersheds of that class.

### 5. describe_contexts({"dimensions": ["aquifer", "terrain", "gw_category"]})
Context classes (each micro-watershed falls in the first class whose condition holds):
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- terrain (Terrain): hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25`
  edges that hold only in some terrain classes: e016
- gw_category (Groundwater assessment category (block, CGWB)): over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')`

### Indicator definitions (computed per micro-watershed over its years)
- runoff_ratio: Runoff coefficient (ratio) = `div(sum(hydro.runoff), sum(hydro.precipitation))`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- forest_to_farm_frac: Forest converted to farm (share) = `div(tcd.forest_to_farm_area, area)`
- tcd_frac: Tree cover lost (share) = `div(tcd.total_tree_cover_decrease_area, area)`
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`
- aquifer_class: Aquifer class (class) = `aquifer.aquifer_class`
- soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
- f_hill: Hill-slope + ridge share (share) = `div(terrain.hill_slope_area + terrain.ridge_area, 100)`
- f_plain: Plain share (share) = `div(terrain.plain_area, 100)`
- n_canals: Canals intersecting MWS (count) = `canal.n`

### Context class definitions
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
