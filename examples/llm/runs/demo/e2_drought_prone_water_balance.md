# e2_drought_prone_water_balance: Analyse the water balance situation in the drought-prone regions of India.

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

Question: Analyse the water balance situation in the drought-prone regions of India.

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
"""
Water balance in drought-prone micro-watersheds (MWS) of India, from CoRE Stack data via CoRE Lens.

Approach
1. Load annual hydrology (precipitation, et, runoff, delta_g, welldepth) and drought (moderate, severe)
   for MWS in a set of states that contain most of India's drought-prone area (configurable).
2. Mark a year as a "drought year" for an MWS when it had >= --drought-weeks weeks of moderate + severe
   drought. An MWS is "drought-prone" when its drought-year frequency >= --prone-freq.
3. Compare the long-term water balance (P = ET + Q + dG) of drought-prone vs other MWS, by state,
   and within drought-prone MWS compare drought years with normal years.
4. Check whether groundwater storage (welldepth) is trending down in drought-prone MWS.

Assumptions (check them against the CoRE Stack documentation)
- precipitation, et, runoff, delta_g are annual depths in mm; delta_g ~ P - ET - Q (net groundwater change).
- welldepth is the cumulative sum of delta_g (mm), so a negative OLS slope means falling groundwater storage.
- moderate / severe are counts of weeks in moderate / severe drought during the (kharif) season.
- The year column is an agricultural-year label that can be cast to an integer start year.
"""
import argparse
import sys

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod

DEFAULT_STATES = [
    "Rajasthan", "Gujarat", "Maharashtra", "Karnataka", "Andhra Pradesh",
    "Telangana", "Madhya Pradesh", "Tamil Nadu", "Jharkhand", "Odisha",
]
HYDRO = ["precipitation", "et", "runoff", "delta_g", "welldepth"]
DROUGHT = ["moderate", "severe"]


def require(result, cols, label):
    missing = [c for c in cols if c not in result.columns]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(result.columns)}")


def year_as_int(df):
    """Agricultural-year labels may be ints or strings like '2017_2018'; keep the start year as int."""
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--states", nargs="+", default=DEFAULT_STATES)
    ap.add_argument("--drought-weeks", type=int, default=4, help="moderate+severe weeks that make a drought year")
    ap.add_argument("--prone-freq", type=float, default=0.3, help="share of drought years that makes an MWS drought-prone")
    args = ap.parse_args()

    AoI.register(MWSEntity)
    aoi = AoI(args.data, state=args.states)
    view = aoi.mws

    static_r = view.static
    annual_r = view.annual
    require(static_r, ["mws_id", "state", "district", "area_ha"], "static")
    require(annual_r, ["mws_id", "year"] + HYDRO + DROUGHT, "annual")

    static = static_r.df().select("mws_id", "state", "district", "area_ha",
                                  *[c for c in ["aquifer_class"] if c in static_r.columns])
    annual = year_as_int(annual_r.df()).drop_nulls(subset=["precipitation", "et", "runoff", "delta_g"])
    years = sorted(annual["year"].unique().to_list())
    print(f"MWS: {static.height:,}  |  years: {years[0]}-{years[-1]} ({len(years)})  |  states: {', '.join(args.states)}")

    # --- 1. Drought years and drought-prone MWS -------------------------------------------------
    annual = annual.with_columns(
        ((pl.col("moderate").fill_null(0) + pl.col("severe").fill_null(0)) >= args.drought_weeks).alias("drought_year")
    )
    per_mws = (
        annual.group_by("mws_id")
        .agg(
            pl.col("drought_year").mean().alias("drought_freq"),
            pl.col("precipitation").mean().alias("P_mm"),
            pl.col("et").mean().alias("ET_mm"),
            pl.col("runoff").mean().alias("Q_mm"),
            pl.col("delta_g").mean().alias("dG_mm"),
            (pl.col("delta_g") < 0).mean().alias("share_deficit_years"),
            pl.len().alias("n_years"),
        )
        .with_columns(
            (pl.col("drought_freq") >= args.prone_freq).alias("drought_prone"),
            (pl.col("ET_mm") / pl.col("P_mm")).alias("ET_over_P"),
            (pl.col("Q_mm") / pl.col("P_mm")).alias("Q_over_P"),
            (pl.col("dG_mm") / pl.col("P_mm")).alias("dG_over_P"),
            # closure residual: what P does not account for after ET, Q and dG (soil moisture, errors)
            (pl.col("P_mm") - pl.col("ET_mm") - pl.col("Q_mm") - pl.col("dG_mm")).alias("residual_mm"),
        )
        .join(static, on="mws_id", how="left")
    )

    # --- 2. Groundwater storage trend (welldepth slope, mm/yr) ----------------------------------
    trend = annual_r.stats.change("welldepth", years[0], years[-1], method=ChangeMethod.TREND).df()
    per_mws = per_mws.join(trend.select("mws_id", pl.col("slope").alias("welldepth_slope_mm_yr")), on="mws_id", how="left")

    metrics = ["P_mm", "ET_mm", "Q_mm", "dG_mm", "ET_over_P", "Q_over_P", "dG_over_P",
               "residual_mm", "share_deficit_years", "welldepth_slope_mm_yr"]

    pl.Config.set_tbl_cols(20)
    pl.Config.set_tbl_rows(40)
    pl.Config.set_float_precision(2)

    print("\n=== 1. Drought-prone vs other MWS: mean annual water balance (MWS medians) ===")
    print(per_mws.group_by("drought_prone").agg(pl.len().alias("n_mws"),
                                                 *[pl.col(m).median() for m in metrics]).sort("drought_prone"))

    # Statistical test: is net groundwater change lower in drought-prone MWS?
    try:
        from scipy.stats import mannwhitneyu
        a = per_mws.filter(pl.col("drought_prone"))["dG_mm"].drop_nulls().to_numpy()
        b = per_mws.filter(~pl.col("drought_prone"))["dG_mm"].drop_nulls().to_numpy()
        if len(a) > 2 and len(b) > 2:
            u, p = mannwhitneyu(a, b, alternative="two-sided")
            print(f"Mann-Whitney on mean dG (prone vs other): U={u:.0f}, p={p:.3g}")
    except ImportError:
        print("scipy not installed: skipping test")

    print("\n=== 2. Drought-prone MWS by state (medians) ===")
    prone = per_mws.filter(pl.col("drought_prone"))
    print(
        per_mws.group_by("state").agg(
            pl.len().alias("n_mws"),
            pl.col("drought_prone").mean().alias("share_prone"),
        ).join(
            prone.group_by("state").agg(*[pl.col(m).median() for m in
                                          ["P_mm", "ET_over_P", "Q_over_P", "dG_mm", "share_deficit_years",
                                           "welldepth_slope_mm_yr"]],
                                        (pl.col("welldepth_slope_mm_yr") < 0).mean().alias("share_declining")),
            on="state", how="left",
        ).sort("share_prone", descending=True)
    )

    # --- 3. Drought years vs normal years inside drought-prone MWS ------------------------------
    print("\n=== 3. Inside drought-prone MWS: drought years vs normal years (MWS-year medians) ===")
    ay = annual.join(prone.select("mws_id"), on="mws_id", how="semi")
    print(ay.group_by("drought_year").agg(
        pl.len().alias("n_mws_years"),
        pl.col("precipitation").median().alias("P_mm"),
        pl.col("et").median().alias("ET_mm"),
        pl.col("runoff").median().alias("Q_mm"),
        pl.col("delta_g").median().alias("dG_mm"),
        (pl.col("et") / pl.col("precipitation")).median().alias("ET_over_P"),
        (pl.col("delta_g") < 0).mean().alias("share_dG_negative"),
    ).sort("drought_year"))

    print("\n=== 4. Year-by-year water balance across drought-prone MWS (area-weighted means, mm) ===")
    w = ay.join(static.select("mws_id", "area_ha"), on="mws_id", how="left")
    wm = lambda c: ((pl.col(c) * pl.col("area_ha")).sum() / pl.col("area_ha").filter(pl.col(c).is_not_null()).sum()).alias(c)
    print(w.group_by("year").agg(wm("precipitation"), wm("et"), wm("runoff"), wm("delta_g"),
                                 pl.col("drought_year").mean().alias("share_mws_in_drought")).sort("year"))

    print("\n=== 5. Most stressed drought-prone MWS (lowest groundwater trend) ===")
    print(prone.sort("welldepth_slope_mm_yr").select(
        "mws_id", "state", "district", "drought_freq", "P_mm", "ET_over_P", "dG_mm",
        "share_deficit_years", "welldepth_slope_mm_yr").head(20))

    if "aquifer_class" in per_mws.columns:
        print("\n=== 6. Drought-prone MWS by aquifer class ===")
        print(prone.group_by("aquifer_class").agg(pl.len().alias("n_mws"),
                                                  pl.col("dG_mm").median(),
                                                  pl.col("welldepth_slope_mm_yr").median(),
                                                  (pl.col("welldepth_slope_mm_yr") < 0).mean().alias("share_declining"))
              .sort("n_mws", descending=True))


if __name__ == "__main__":
    main()
```

Section 1 compares the long-term water balance (P = ET + Q + dG, mm/yr) of drought-prone MWS with the others; ET/P near 1 and negative dG mean little water is left for recharge.
Section 2 shows where drought-prone MWS are concentrated and the share of them whose groundwater storage (welldepth slope) is falling.
Section 3 shows how much recharge (dG) drops in drought years, and section 4 shows the basin-wide year-by-year balance.
Section 5 lists the MWS with the steepest groundwater decline, as candidates for field checks.
The thresholds (--drought-weeks, --prone-freq) are assumptions: rerun with other values to check that the conclusions hold.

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

Question: Analyse the water balance situation in the drought-prone regions of India.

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
    "condition": "groundwater.water_balance_deficit"
   },
   "why": "Gives the diagnostic rule, indicators and thresholds for water use exceeding rainfall, the core of a water balance analysis."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "drought.kharif_drought"
   },
   "why": "Defines how drought-prone micro-watersheds are identified so the analysis can select the drought-prone regions."
  },
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "groundwater_storage",
    "hops": 2
   },
   "why": "Lists the inflows (rainfall, recharge, canal seepage) and outflows (extraction, evapotranspiration) that make up the water balance, with signs, contexts and indicators."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "evapotranspiration"
   },
   "why": "Specifies the CoRE Stack fields and units for water use, needed to compute the balance against rainfall."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["rainfall", "aquifer", "canal"]
   },
   "why": "Defines rainfall regimes, aquifer types and canal presence so results can be stratified and drought-prone areas delineated."
  }
 ],
 "notes": "The KG has no explicit 'drought-prone region' concept; it is approximated by the recurrent kharif drought condition and semi-arid rainfall context. National-scale aggregation and time-series trend choices are left to the analysis code."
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
Question: Analyse the water balance situation in the drought-prone regions of India.
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. describe_condition({"condition": "groundwater.water_balance_deficit"})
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

### 2. describe_condition({"condition": "drought.kharif_drought"})
Condition drought.kharif_drought: Recurrent kharif drought (stress, grounding partly grounded).
Kharif crops repeatedly face moisture stress. Expect yield loss, re-sowing and reliance on crop insurance and relief.
Holds when: `(s_drought_weeks or s_drought_years or s_drought_worst or (s_dry_spells and ctx_semi_arid)) and ntrue(ctx_low_kharif_rain, ctx_runoff_loss, ctx_dry_year) >= 1`
Intensity (0-100, severe at 70): `100 * max(s_drought_weeks, s_drought_years, s_drought_worst, min(s_dry_spells, ctx_semi_arid)) * (0.8 + 0.2 * max(s_dry_spells, ctx_headwater))`
Signals:
- sys_cropland [system]: Farming systems hold ≥ 10% — true when `share_rainfed_dryland + share_rainfed_rice_subhumid + share_groundwater_irrigated + share_canal_irrigated + share_tank_irrigated >= 0.10`
- s_drought_weeks [stress]: Moderate+severe kharif drought weeks — indicator dr_modsev_mean (direction high); where rainfall = semi_arid: fires at 3.5, severe at 6; always: fires at 3, severe at 5; uses absolute thresholds.
- s_drought_years [stress]: Seasons with ≥ 4 drought weeks — indicator dr_years_modsev4 (direction high); always: fires at 5, severe at 7; uses absolute thresholds.
- s_drought_worst [stress]: A severe drought season — indicator dr_modsev_max (direction high); always: fires at 9, severe at 13; uses absolute thresholds.
- s_dry_spells [stress]: Seasons with ≥ 3 dry-spell weeks — indicator dry_spell_years3 (direction high); always: fires at 4, severe at 6; uses absolute thresholds.
- ctx_semi_arid [context]: Semi-arid rainfall regime — true when `rainfall = semi_arid`
- ctx_low_kharif_rain [context]: Rainfall-limited: low rain or little of it in kharif — true when `rain_norm < 600 or kharif_rain_share < 0.66`
- ctx_runoff_loss [context]: Much of the rain runs off — true when `runoff_ratio > 0.2`
- ctx_dry_year [context]: At least one very dry year (< 400 mm) — true when `precip_min < 400`
- ctx_headwater [context]: Headwater MWS (no upstream inflow) — true when `n_upstream == 0`
KG edges this condition rests on:
- e046: Kharif soil moisture --(-)--> Recurrent kharif drought [definitional]
- e094: Agricultural drought --(+)--> Recurrent kharif drought [definitional]
Gaps (parts of the rule the KG does not account for): ctx_dry_year: context precip_min not in KG; ctx_headwater: context n_upstream not in KG; ctx_low_kharif_rain: context concept rainfall has no path to drought.kharif_drought; ctx_runoff_loss: context runoff_ratio not in KG; ctx_semi_arid: context ctx.rainfall == 'semi_arid' not in KG; s_drought_worst: evidence signal not linked to drought.kharif_drought (indicator unobserved); s_drought_years: evidence signal not linked to drought.kharif_drought (indicator unobserved); s_dry_spells: evidence signal not linked to drought.kharif_drought (indicator unobserved)
System gate ['sys_cropland']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### 3. enumerate_causes({"concept": "groundwater_storage", "hops": 2})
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

### 4. how_to_measure({"concept": "evapotranspiration"})
How Evapotranspiration (evapotranspiration) is observed in CoRE Stack data.
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`; observation edge o040, sign + (an increase in the concept shows as an increase), scale native.
- et_slope: ET trend (mm/yr per yr) = `slope(hydro.et)`; observation edge o041, sign + (an increase in the concept shows as an increase), scale native.

### 5. describe_contexts({"dimensions": ["rainfall", "aquifer", "canal"]})
Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

### Indicator definitions (computed per micro-watershed over its years)
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- dr_modsev_mean: Moderate+severe drought weeks (mean) (weeks/yr) = `mean(drought.moderate + drought.severe)`
- dr_years_modsev4: Years with >=4 moderate+severe weeks (years) = `count(drought.moderate + drought.severe >= 4)`
- dr_modsev_max: Worst year moderate+severe weeks (weeks) = `max(drought.moderate + drought.severe)`
- dry_spell_years3: Years with >=3 dry-spell weeks (years) = `count(drought.dry_spell >= 3)`
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- irr_share: Non-kharif cropped share of cropland (share) = `mean(div(irr_ts, crop_ts))`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- double_slope_pp: Trend in double-cropped area (pp of MWS per yr) = `slope(div(dbl_ts, area)) * 100`
- ci_slope: Cropping intensity trend (per yr) = `slope(ci.cropping_intensity)`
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
- n_canals: Canals intersecting MWS (count) = `canal.n`

### Context class definitions
- rainfall: semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300` (first match wins)
- aquifer: saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'` (first match wins)
- canal: canal_present if `n_canals >= 1`; no_canal if `n_canals == 0` (first match wins)

### Expression language used for indicators and context classes (SEFT's):
- `hydro.delta_g`, `lulc.tree_forest_area` ...: a CoRE Stack field (dataset.field); in CoRE Lens the column is usually the field name without the dataset prefix (check the column list).
- `mean, sum, min, max, std, cv, count`: over a micro-watershed's years; `frac(cond)`: share of years where cond holds; `slope(x)`: OLS trend per year; `late(x, k)` / `early(x, k)`: mean of the last / first k years; `first`, `last`.
- `div(a, b, d)`: a / b, or d when b is 0; `nz(x)`: null as 0; `a if c else b`; comparisons and `and / or / not` as in Python.
- `ctx.aquifer == 'hard_rock'`: the micro-watershed's class in a context dimension (see context class definitions).
- Signals are graded 0 below the threshold, 0.5 at it, rising to 1 at the severe threshold; a direction 'low' signal fires when the value is at or below the threshold.

Use the grounded clarification above to decide what to compute, where (which contexts) and what result to expect. Cite the KG ids (edges like e006, indicators like dg_share) in comments where the code relies on them. Where the clarification says something cannot be measured, say so in the output instead of substituting silently.

Question: Analyse the water balance situation in the drought-prone regions of India.

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
#!/usr/bin/env python3
"""
Water balance of drought-prone micro-watersheds (MWS) in India, CoRE Stack via CoRE Lens.

Plan (from the KG clarification):
  1. Identify "drought-prone" MWS with the SEFT rule drought.kharif_drought
     (signals dr_modsev_mean, dr_years_modsev4, dr_modsev_max, dry_spell_years3,
     plus at least one rainfall-limitation context).
  2. Describe their annual water balance: P, ET, runoff, delta_g and the closure residual.
  3. Diagnose groundwater.water_balance_deficit (et_p_ratio, canal-dependent thresholds, e045, e017).
  4. Read groundwater storage through dg_mean / dg_share / dg_neg_frac (o031, o033, o034).
  5. Test the context-bound edge e009 (ET -> -groundwater storage, only where canal = no_canal):
     expect a NEGATIVE association between et_p_ratio and dg_share in no_canal MWS, and a weaker or
     absent one where a canal exists (e017: canal water lets ET exceed rain without mining storage).

Assumptions (stated, check them):
  - "Drought-prone regions of India" = MWS in the dryland states below (override with --states);
    within them the KG drought rule, not the state, decides which MWS are drought-prone.
  - Column names are the probable CoRE Lens names; the script stops with a clear message if one is missing.
  - Canal count column is 'canal_n' (name uncertain). If absent, canal context is unknown and the
    "always" thresholds are used; this is printed.
  - System gates (sys_cropland, sys_irrigated) need irrigation-source shares not in CoRE Stack: skipped.
"""
import argparse
import sys

import polars as pl
from scipy import stats as sps

from core_lens import AoI
from core_lens.entities import MWSEntity

DRYLAND_STATES = ["Rajasthan", "Gujarat", "Maharashtra", "Karnataka", "Andhra Pradesh",
                  "Telangana", "Madhya Pradesh", "Tamil Nadu"]


def require(df: pl.DataFrame, cols, label):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        sys.exit(f"ERROR [{label}]: missing column(s) {missing}.\nAvailable: {sorted(df.columns)}")


def first_present(df: pl.DataFrame, candidates):
    for c in candidates:
        if c in df.columns:
            return c
    return None


def grade(x: pl.Expr, fire, severe, direction="high") -> pl.Expr:
    """SEFT signal grading: 0 below threshold, 0.5 at it, rising linearly to 1 at severe."""
    fire = fire if isinstance(fire, pl.Expr) else pl.lit(fire)
    severe = severe if isinstance(severe, pl.Expr) else pl.lit(severe)
    if direction == "high":
        hit, frac = x >= fire, (x - fire) / (severe - fire)
    else:
        hit, frac = x <= fire, (fire - x) / (fire - severe)
    return (pl.when(x.is_null()).then(None)
            .when(~hit).then(0.0)
            .otherwise(pl.min_horizontal(pl.lit(1.0), 0.5 + 0.5 * frac)))


def slope(col: str, x: str = "year") -> pl.Expr:
    """OLS slope per year inside a group_by."""
    xc = pl.col(x) - pl.col(x).mean()
    yc = pl.col(col) - pl.col(col).mean()
    return (xc * yc).sum() / (xc * xc).sum()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="DATA_ROOT", help="CoRE Stack data root")
    ap.add_argument("--states", nargs="+", default=DRYLAND_STATES, help="states treated as drought-prone region")
    args = ap.parse_args()

    AoI.register(MWSEntity)
    aoi = AoI(args.data, state=args.states)
    view = aoi.mws
    static = view.static.df()
    annual = view.annual.df()

    require(annual, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g",
                     "moderate", "severe", "dry_spell"], "annual")
    require(static, ["mws_id", "rain_factor"], "static")

    canal_col = first_present(static, ["canal_n", "n_canals"])
    kharif_col = "precipitation_kharif" if "precipitation_kharif" in annual.columns else None
    aq_col = first_present(static, ["aquifer_class"])
    soge_col = first_present(static, ["class_name"])
    up_col = first_present(static, ["n_upstream"])
    notes = []
    if canal_col is None:
        notes.append("Canal count column not found: canal context unknown, 'always' et_p_ratio thresholds used, e009 test skipped.")
    if kharif_col is None:
        notes.append("precipitation_kharif missing: kharif_rain_share part of ctx_low_kharif_rain not evaluated.")

    # ---- per-MWS indicators over the years (indicator definitions in the KG notes) ----
    ann = annual.with_columns(dr_ms=pl.col("moderate") + pl.col("severe"))
    aggs = [
        pl.len().alias("n_years"),
        pl.col("year").min().alias("y0"), pl.col("year").max().alias("y1"),
        pl.col("precipitation").mean().alias("precip_mean"),            # o001
        pl.col("precipitation").min().alias("precip_min"),
        (pl.col("precipitation").std() / pl.col("precipitation").mean()).alias("precip_cv"),  # o003
        pl.col("et").mean().alias("et_mean"),
        pl.col("runoff").mean().alias("runoff_mean"),
        pl.col("delta_g").mean().alias("dg_mean"),                       # o031
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),             # o034 (sign -)
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),       # o040
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
        slope("et").alias("et_slope"),                                   # o041
        pl.col("dr_ms").mean().alias("dr_modsev_mean"),
        (pl.col("dr_ms") >= 4).sum().alias("dr_years_modsev4"),
        pl.col("dr_ms").max().alias("dr_modsev_max"),
        (pl.col("dry_spell") >= 3).sum().alias("dry_spell_years3"),
    ]
    if kharif_col:
        aggs.append((pl.col(kharif_col).sum() / pl.col("precipitation").sum()).alias("kharif_rain_share"))
    per = ann.group_by("mws_id").agg(aggs)

    keep = ["mws_id", "rain_factor"] + [c for c in ["state", "district", canal_col, aq_col, soge_col, up_col] if c]
    df = per.join(static.select(list(dict.fromkeys(keep))), on="mws_id", how="left")

    df = df.with_columns(
        rain_norm=pl.col("precip_mean") * pl.col("rain_factor"),        # o002
        dg_share=pl.col("dg_mean") / pl.col("precip_mean"),             # o033
        wb_residual=pl.col("precip_mean") - pl.col("et_mean") - pl.col("runoff_mean") - pl.col("dg_mean"),
    )
    # ---- contexts ----
    df = df.with_columns(
        rainfall=pl.when(pl.col("rain_norm") < 900).then(pl.lit("semi_arid"))
        .when(pl.col("rain_norm") < 1300).then(pl.lit("dry_subhumid"))
        .when(pl.col("rain_norm").is_not_null()).then(pl.lit("humid")),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present"))
               .when(pl.col(canal_col) == 0).then(pl.lit("no_canal")) if canal_col else pl.lit("unknown")),
        headwater=(pl.col(up_col) == 0) if up_col else pl.lit(False),
    )

    # ---- drought.kharif_drought (partly grounded: e046, e094) ----
    semi = pl.col("rainfall") == "semi_arid"
    low_kharif = (pl.col("rain_norm") < 600)
    if kharif_col:
        low_kharif = low_kharif | (pl.col("kharif_rain_share") < 0.66)
    df = df.with_columns(
        s_drought_weeks=grade(pl.col("dr_modsev_mean"),
                              pl.when(semi).then(3.5).otherwise(3.0), pl.when(semi).then(6.0).otherwise(5.0)),
        s_drought_years=grade(pl.col("dr_years_modsev4").cast(pl.Float64), 5, 7),
        s_drought_worst=grade(pl.col("dr_modsev_max").cast(pl.Float64), 9, 13),
        s_dry_spells=grade(pl.col("dry_spell_years3").cast(pl.Float64), 4, 6),
        ctx_low_kharif_rain=low_kharif.fill_null(False),
        ctx_runoff_loss=(pl.col("runoff_ratio") > 0.2).fill_null(False),
        ctx_dry_year=(pl.col("precip_min") < 400).fill_null(False),
        ctx_semi_arid=semi.fill_null(False),
    )
    stress_any = ((pl.col("s_drought_weeks") > 0) | (pl.col("s_drought_years") > 0) | (pl.col("s_drought_worst") > 0)
                  | ((pl.col("s_dry_spells") > 0) & pl.col("ctx_semi_arid")))
    ctx_n = (pl.col("ctx_low_kharif_rain").cast(pl.Int8) + pl.col("ctx_runoff_loss").cast(pl.Int8)
             + pl.col("ctx_dry_year").cast(pl.Int8))
    df = df.with_columns(drought_prone=(stress_any & (ctx_n >= 1)).fill_null(False))
    df = df.with_columns(
        drought_intensity=pl.when(pl.col("drought_prone")).then(
            100 * pl.max_horizontal("s_drought_weeks", "s_drought_years", "s_drought_worst",
                                    pl.min_horizontal("s_dry_spells", pl.col("ctx_semi_arid").cast(pl.Float64)))
            * (0.8 + 0.2 * pl.max_horizontal("s_dry_spells", pl.col("headwater").cast(pl.Float64)))).otherwise(0.0)
    )

    # ---- groundwater.water_balance_deficit (grounded: e045, e017) ----
    canal_present = pl.col("canal") == "canal_present"
    df = df.with_columns(
        s_et_excess=grade(pl.col("et_p_ratio"),
                          pl.when(canal_present).then(1.15).otherwise(1.0),
                          pl.when(canal_present).then(1.30).otherwise(1.15)),
    ).with_columns(
        wb_deficit=(pl.col("s_et_excess") > 0).fill_null(False),
        wb_deficit_intensity=100 * pl.col("s_et_excess").fill_null(0)
        * (0.8 + 0.2 * (pl.col("canal") == "no_canal").cast(pl.Float64)),
    )

    pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20); pl.Config.set_fmt_str_lengths(40)
    print("=" * 90)
    print(f"AoI: states {args.states}; MWS with data: {df.height}; years {df['y0'].min()}-{df['y1'].max()}")
    for n in notes:
        print("NOTE:", n)
    print("NOTE: system gates sys_cropland / sys_irrigated need irrigation-source shares not in CoRE Stack: skipped.")
    print("NOT MEASURABLE (no KG indicator): groundwater recharge, canal/field seepage, market/policy pull to "
          "water-intensive crops. Recharge is only inferred from rainfall (e002) and delta_g (e088).")

    dp = df.filter(pl.col("drought_prone"))
    print(f"\n[1] Drought-prone MWS (drought.kharif_drought holds): {dp.height} of {df.height} "
          f"({100 * dp.height / max(df.height, 1):.1f}%)")
    if "state" in df.columns:
        print(df.group_by("state").agg(n=pl.len(), drought_prone_pct=100 * pl.col("drought_prone").mean())
              .sort("drought_prone_pct", descending=True))

    print("\n[2] Mean annual water balance (mm/yr) by drought status and canal context")
    wb = (df.group_by(["drought_prone", "canal"]).agg(
        n=pl.len(), P=pl.col("precip_mean").mean(), ET=pl.col("et_mean").mean(),
        runoff=pl.col("runoff_mean").mean(), dG=pl.col("dg_mean").mean(),
        residual=pl.col("wb_residual").mean(), et_p=pl.col("et_p_ratio").median(),
        runoff_ratio=pl.col("runoff_ratio").median(), dg_share=pl.col("dg_share").median(),
        dg_neg_frac=pl.col("dg_neg_frac").median(), wb_deficit_pct=100 * pl.col("wb_deficit").mean(),
    ).sort(["drought_prone", "canal"], descending=[True, False]))
    print(wb)
    print("  residual = P - ET - runoff - dG; large |residual| means the modelled components do not close.")

    print("\n[3] Water balance deficit (ET > P) inside drought-prone MWS by rainfall regime")
    print(dp.group_by("rainfall").agg(
        n=pl.len(), wb_deficit_pct=100 * pl.col("wb_deficit").mean(),
        et_p_median=pl.col("et_p_ratio").median(), dg_mean_median=pl.col("dg_mean").median(),
        dg_neg_frac_median=pl.col("dg_neg_frac").median(), et_slope_median=pl.col("et_slope").median(),
    ).sort("rainfall"))

    # ---- e009 test: within canal classes, separately; expected negative only for no_canal ----
    print("\n[4] e009 check: Spearman(et_p_ratio, dg_share) within drought-prone MWS, by canal class")
    print("    expected: negative where canal = no_canal (ET beyond rain is drawn from storage); "
          "weaker where canal_present (e017 imported water)")
    if canal_col is None:
        print("    skipped: no canal column")
    else:
        for cls in ["no_canal", "canal_present"]:
            sub = dp.filter((pl.col("canal") == cls)).drop_nulls(["et_p_ratio", "dg_share"])
            if sub.height < 10:
                print(f"    {cls:14s}: n={sub.height} too few"); continue
            rho, p = sps.spearmanr(sub["et_p_ratio"].to_numpy(), sub["dg_share"].to_numpy())
            verdict = "consistent with e009" if (cls == "no_canal" and rho < 0 and p < 0.05) else ""
            print(f"    {cls:14s}: n={sub.height:6d} rho={rho:+.3f} p={p:.2g} {verdict}")

    print("\n[5] Rainfall drivers of storage in drought-prone MWS (e002 +, e003 - only in hard rock)")
    for label, sub in [("all", dp)] + ([("hard_rock", dp.filter(pl.col(aq_col) == "Hard Rock")),
                                        ("alluvium", dp.filter(pl.col(aq_col) == "Alluvium"))] if aq_col else []):
        for x, exp in [("precip_mean", "+"), ("precip_cv", "-")]:
            s = sub.drop_nulls([x, "dg_share"])
            if s.height >= 10:
                rho, p = sps.spearmanr(s[x].to_numpy(), s["dg_share"].to_numpy())
                print(f"    {label:10s} {x:12s} vs dg_share: rho={rho:+.3f} p={p:.2g} (KG expects {exp})")

    print("\n[6] 20 drought-prone MWS with the most intense water balance deficit")
    cols = [c for c in ["mws_id", "state", "district", "rainfall", "canal", "precip_mean", "et_mean", "et_p_ratio",
                        "dg_mean", "dg_share", "dg_neg_frac", "drought_intensity", "wb_deficit_intensity"] if c in dp.columns]
    print(dp.sort(["wb_deficit_intensity", "dg_share"], descending=[True, False]).select(cols).head(20))


if __name__ == "__main__":
    main()
```
Section [1] counts drought-prone MWS by the KG drought rule and [2] compares the water-balance terms (mm/yr) of drought-prone and other MWS, split by canal access. A positive residual means the modelled components do not account for all the rain.
In [3], wb_deficit_pct is the share of MWS where ET exceeds rainfall (et_p_ratio above 1.0, or above 1.15 where there is a canal), and a negative dg_mean or dg_share means storage is falling.
In [4], a significantly negative rho in no_canal MWS supports e009 (ET beyond rainfall is drawn from groundwater storage). A weaker rho where a canal exists is what e017 predicts.
Section [6] lists the MWS to check first. Groundwater recharge itself is not measured; it is only inferred from rainfall and delta_g.

````

## KGLens call 1: describe_condition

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

## KGLens call 2: describe_condition

Parameters (LLM): `{"condition": "drought.kharif_drought"}`

Condition drought.kharif_drought: Recurrent kharif drought (stress, grounding partly grounded).
Kharif crops repeatedly face moisture stress. Expect yield loss, re-sowing and reliance on crop insurance and relief.
Holds when: `(s_drought_weeks or s_drought_years or s_drought_worst or (s_dry_spells and ctx_semi_arid)) and ntrue(ctx_low_kharif_rain, ctx_runoff_loss, ctx_dry_year) >= 1`
Intensity (0-100, severe at 70): `100 * max(s_drought_weeks, s_drought_years, s_drought_worst, min(s_dry_spells, ctx_semi_arid)) * (0.8 + 0.2 * max(s_dry_spells, ctx_headwater))`
Signals:
- sys_cropland [system]: Farming systems hold ≥ 10% — true when `share_rainfed_dryland + share_rainfed_rice_subhumid + share_groundwater_irrigated + share_canal_irrigated + share_tank_irrigated >= 0.10`
- s_drought_weeks [stress]: Moderate+severe kharif drought weeks — indicator dr_modsev_mean (direction high); where rainfall = semi_arid: fires at 3.5, severe at 6; always: fires at 3, severe at 5; uses absolute thresholds.
- s_drought_years [stress]: Seasons with ≥ 4 drought weeks — indicator dr_years_modsev4 (direction high); always: fires at 5, severe at 7; uses absolute thresholds.
- s_drought_worst [stress]: A severe drought season — indicator dr_modsev_max (direction high); always: fires at 9, severe at 13; uses absolute thresholds.
- s_dry_spells [stress]: Seasons with ≥ 3 dry-spell weeks — indicator dry_spell_years3 (direction high); always: fires at 4, severe at 6; uses absolute thresholds.
- ctx_semi_arid [context]: Semi-arid rainfall regime — true when `rainfall = semi_arid`
- ctx_low_kharif_rain [context]: Rainfall-limited: low rain or little of it in kharif — true when `rain_norm < 600 or kharif_rain_share < 0.66`
- ctx_runoff_loss [context]: Much of the rain runs off — true when `runoff_ratio > 0.2`
- ctx_dry_year [context]: At least one very dry year (< 400 mm) — true when `precip_min < 400`
- ctx_headwater [context]: Headwater MWS (no upstream inflow) — true when `n_upstream == 0`
KG edges this condition rests on:
- e046: Kharif soil moisture --(-)--> Recurrent kharif drought [definitional]
- e094: Agricultural drought --(+)--> Recurrent kharif drought [definitional]
Gaps (parts of the rule the KG does not account for): ctx_dry_year: context precip_min not in KG; ctx_headwater: context n_upstream not in KG; ctx_low_kharif_rain: context concept rainfall has no path to drought.kharif_drought; ctx_runoff_loss: context runoff_ratio not in KG; ctx_semi_arid: context ctx.rainfall == 'semi_arid' not in KG; s_drought_worst: evidence signal not linked to drought.kharif_drought (indicator unobserved); s_drought_years: evidence signal not linked to drought.kharif_drought (indicator unobserved); s_dry_spells: evidence signal not linked to drought.kharif_drought (indicator unobserved)
System gate ['sys_cropland']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

## KGLens call 3: enumerate_causes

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

## KGLens call 4: how_to_measure

Parameters (LLM): `{"concept": "evapotranspiration"}`

How Evapotranspiration (evapotranspiration) is observed in CoRE Stack data.
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`; observation edge o040, sign + (an increase in the concept shows as an increase), scale native.
- et_slope: ET trend (mm/yr per yr) = `slope(hydro.et)`; observation edge o041, sign + (an increase in the concept shows as an increase), scale native.

## KGLens call 5: describe_contexts

Parameters (LLM): `{"dimensions": ["rainfall", "aquifer", "canal"]}`

Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

## Clarification sent with the KG-guided prompt

## Grounded clarification from the knowledge graph
Question: Analyse the water balance situation in the drought-prone regions of India.
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. describe_condition({"condition": "groundwater.water_balance_deficit"})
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

### 2. describe_condition({"condition": "drought.kharif_drought"})
Condition drought.kharif_drought: Recurrent kharif drought (stress, grounding partly grounded).
Kharif crops repeatedly face moisture stress. Expect yield loss, re-sowing and reliance on crop insurance and relief.
Holds when: `(s_drought_weeks or s_drought_years or s_drought_worst or (s_dry_spells and ctx_semi_arid)) and ntrue(ctx_low_kharif_rain, ctx_runoff_loss, ctx_dry_year) >= 1`
Intensity (0-100, severe at 70): `100 * max(s_drought_weeks, s_drought_years, s_drought_worst, min(s_dry_spells, ctx_semi_arid)) * (0.8 + 0.2 * max(s_dry_spells, ctx_headwater))`
Signals:
- sys_cropland [system]: Farming systems hold ≥ 10% — true when `share_rainfed_dryland + share_rainfed_rice_subhumid + share_groundwater_irrigated + share_canal_irrigated + share_tank_irrigated >= 0.10`
- s_drought_weeks [stress]: Moderate+severe kharif drought weeks — indicator dr_modsev_mean (direction high); where rainfall = semi_arid: fires at 3.5, severe at 6; always: fires at 3, severe at 5; uses absolute thresholds.
- s_drought_years [stress]: Seasons with ≥ 4 drought weeks — indicator dr_years_modsev4 (direction high); always: fires at 5, severe at 7; uses absolute thresholds.
- s_drought_worst [stress]: A severe drought season — indicator dr_modsev_max (direction high); always: fires at 9, severe at 13; uses absolute thresholds.
- s_dry_spells [stress]: Seasons with ≥ 3 dry-spell weeks — indicator dry_spell_years3 (direction high); always: fires at 4, severe at 6; uses absolute thresholds.
- ctx_semi_arid [context]: Semi-arid rainfall regime — true when `rainfall = semi_arid`
- ctx_low_kharif_rain [context]: Rainfall-limited: low rain or little of it in kharif — true when `rain_norm < 600 or kharif_rain_share < 0.66`
- ctx_runoff_loss [context]: Much of the rain runs off — true when `runoff_ratio > 0.2`
- ctx_dry_year [context]: At least one very dry year (< 400 mm) — true when `precip_min < 400`
- ctx_headwater [context]: Headwater MWS (no upstream inflow) — true when `n_upstream == 0`
KG edges this condition rests on:
- e046: Kharif soil moisture --(-)--> Recurrent kharif drought [definitional]
- e094: Agricultural drought --(+)--> Recurrent kharif drought [definitional]
Gaps (parts of the rule the KG does not account for): ctx_dry_year: context precip_min not in KG; ctx_headwater: context n_upstream not in KG; ctx_low_kharif_rain: context concept rainfall has no path to drought.kharif_drought; ctx_runoff_loss: context runoff_ratio not in KG; ctx_semi_arid: context ctx.rainfall == 'semi_arid' not in KG; s_drought_worst: evidence signal not linked to drought.kharif_drought (indicator unobserved); s_drought_years: evidence signal not linked to drought.kharif_drought (indicator unobserved); s_dry_spells: evidence signal not linked to drought.kharif_drought (indicator unobserved)
System gate ['sys_cropland']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### 3. enumerate_causes({"concept": "groundwater_storage", "hops": 2})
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

### 4. how_to_measure({"concept": "evapotranspiration"})
How Evapotranspiration (evapotranspiration) is observed in CoRE Stack data.
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`; observation edge o040, sign + (an increase in the concept shows as an increase), scale native.
- et_slope: ET trend (mm/yr per yr) = `slope(hydro.et)`; observation edge o041, sign + (an increase in the concept shows as an increase), scale native.

### 5. describe_contexts({"dimensions": ["rainfall", "aquifer", "canal"]})
Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

### Indicator definitions (computed per micro-watershed over its years)
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- dr_modsev_mean: Moderate+severe drought weeks (mean) (weeks/yr) = `mean(drought.moderate + drought.severe)`
- dr_years_modsev4: Years with >=4 moderate+severe weeks (years) = `count(drought.moderate + drought.severe >= 4)`
- dr_modsev_max: Worst year moderate+severe weeks (weeks) = `max(drought.moderate + drought.severe)`
- dry_spell_years3: Years with >=3 dry-spell weeks (years) = `count(drought.dry_spell >= 3)`
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- irr_share: Non-kharif cropped share of cropland (share) = `mean(div(irr_ts, crop_ts))`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- double_slope_pp: Trend in double-cropped area (pp of MWS per yr) = `slope(div(dbl_ts, area)) * 100`
- ci_slope: Cropping intensity trend (per yr) = `slope(ci.cropping_intensity)`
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
- n_canals: Canals intersecting MWS (count) = `canal.n`

### Context class definitions
- rainfall: semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300` (first match wins)
- aquifer: saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'` (first match wins)
- canal: canal_present if `n_canals >= 1`; no_canal if `n_canals == 0` (first match wins)

### Expression language used for indicators and context classes (SEFT's):
- `hydro.delta_g`, `lulc.tree_forest_area` ...: a CoRE Stack field (dataset.field); in CoRE Lens the column is usually the field name without the dataset prefix (check the column list).
- `mean, sum, min, max, std, cv, count`: over a micro-watershed's years; `frac(cond)`: share of years where cond holds; `slope(x)`: OLS trend per year; `late(x, k)` / `early(x, k)`: mean of the last / first k years; `first`, `last`.
- `div(a, b, d)`: a / b, or d when b is 0; `nz(x)`: null as 0; `a if c else b`; comparisons and `and / or / not` as in Python.
- `ctx.aquifer == 'hard_rock'`: the micro-watershed's class in a context dimension (see context class definitions).
- Signals are graded 0 below the threshold, 0.5 at it, rising to 1 at the severe threshold; a direction 'low' signal fires when the value is at or below the threshold.
