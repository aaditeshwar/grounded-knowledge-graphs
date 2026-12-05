# p5_godavari_water_stress: Which microwatersheds in the Godavari basin are most water-stressed, and how does this vary by season?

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

Question: Which microwatersheds in the Godavari basin are most water-stressed, and how does this vary by season?

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
"""
Godavari basin: which micro-watersheds (MWS) are most water-stressed, and how does stress vary by season?

Stress definition (per MWS)
 Annual / structural stress:
   - groundwater storage trend: OLS slope of welldepth (mm/yr), negative = depletion
   - mean net groundwater change delta_g (mm/yr) and share of deficit years
   - stage of groundwater extraction (soge_dev, %) if available
 Seasonal stress (kharif = Jun-Oct, rabi = Nov-Feb, zaid = Mar-May):
   - climatic water deficit = ET - precipitation in the season (mm), from sub-annual hydrology
   - soil moisture in the season (lower = drier)
   - surface water left in the season: swb rabi_area / kharif_area and zaid_area / kharif_area

Each indicator becomes a percentile rank within the basin (1 = most stressed); a season's stress index is
the mean of its seasonal indicators plus the annual groundwater indicators (so the index is comparable
across seasons). The script lists the most stressed MWS overall and per season, and how stress shifts across seasons.

Assumptions
- precipitation, et in mm; soil_moisture in the CoRE Stack unit (relative comparisons only); areas in ha.
- welldepth = cumulative delta_g (mm). Year = agricultural-year label castable to its start year.
- Season months are assigned here from sub_annual_date, so the result does not depend on how
  CoRE Lens labels seasons.
"""
import argparse
import sys

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod

SEASON_OF_MONTH = {6: "kharif", 7: "kharif", 8: "kharif", 9: "kharif", 10: "kharif",
                   11: "rabi", 12: "rabi", 1: "rabi", 2: "rabi",
                   3: "zaid", 4: "zaid", 5: "zaid"}
SEASONS = ["kharif", "rabi", "zaid"]


def require(cols_avail, cols, label):
    missing = [c for c in cols if c not in cols_avail]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(cols_avail)}")


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def prank(col, higher_is_worse):
    r = pl.col(col).rank("average") / pl.col(col).count()
    return (r if higher_is_worse else 1 - r + 1 / pl.col(col).count()).alias(f"r_{col}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Godavari")
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args()

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_float_precision(2)

    AoI.register(MWSEntity)
    view = AoI(args.data, basin_name=args.basin).mws
    s_r, a_r, sub_r = view.static, view.annual, view.sub_annual
    require(s_r.columns, ["mws_id", "area_ha"], "static")
    require(a_r.columns, ["mws_id", "year", "delta_g", "welldepth"], "annual")
    require(sub_r.columns, ["mws_id", "sub_annual_date", "precipitation", "et"], "sub_annual")
    has_sm = "soil_moisture" in sub_r.columns
    has_swb = all(c in a_r.columns for c in ["kharif_area", "rabi_area", "zaid_area"])
    if not has_sm:
        print("note: soil_moisture not found; seasonal index uses water deficit only")
    if not has_swb:
        print("note: swb seasonal areas not found; surface-water retention skipped")

    s_opt = [c for c in ["state", "district", "tehsil", "aquifer_class", "soge_dev", "class_name"] if c in s_r.columns]
    static = s_r.df().select("mws_id", "area_ha", *s_opt)
    annual = year_as_int(a_r.df())
    y0, y1 = int(annual["year"].min()), int(annual["year"].max())
    print(f"{args.basin}: {static.height:,} MWS, annual years {y0}-{y1}")

    # --- Annual groundwater indicators ---------------------------------------------------------
    trend = a_r.stats.change("welldepth", y0, y1, method=ChangeMethod.TREND).df() \
        .select("mws_id", pl.col("slope").alias("gw_trend_mm_yr"))
    ann = annual.group_by("mws_id").agg(
        pl.col("delta_g").mean().alias("dG_mean_mm"),
        (pl.col("delta_g") < 0).mean().alias("deficit_share"),
        *([(pl.col("rabi_area").sum() / pl.col("kharif_area").sum()).alias("rabi_sw_retention"),
           (pl.col("zaid_area").sum() / pl.col("kharif_area").sum()).alias("zaid_sw_retention")] if has_swb else []),
    ).join(trend, on="mws_id", how="left").join(static, on="mws_id", how="left")

    # --- Seasonal indicators from sub-annual data -----------------------------------------------
    sub_cols = ["precipitation", "et"] + (["soil_moisture"] if has_sm else [])
    sub = sub_r.df().select("mws_id", "sub_annual_date", *sub_cols)
    if sub.schema["sub_annual_date"] in (pl.Utf8, pl.String):
        sub = sub.with_columns(pl.col("sub_annual_date").str.to_date(strict=False))
    sub = sub.with_columns(
        pl.col("sub_annual_date").dt.month().replace_strict(SEASON_OF_MONTH, return_dtype=pl.Utf8).alias("season"),
        # season-year: Jan-May belong to the agricultural year that started the previous June
        pl.when(pl.col("sub_annual_date").dt.month() >= 6).then(pl.col("sub_annual_date").dt.year())
        .otherwise(pl.col("sub_annual_date").dt.year() - 1).alias("ag_year"),
    )
    # sum P and ET within each season and year, then average over years
    sy = sub.group_by("mws_id", "ag_year", "season").agg(
        pl.col("precipitation").sum().alias("P_mm"), pl.col("et").sum().alias("ET_mm"),
        *([pl.col("soil_moisture").mean().alias("SM")] if has_sm else []))
    seas = sy.group_by("mws_id", "season").agg(
        pl.col("P_mm").mean(), pl.col("ET_mm").mean(),
        (pl.col("ET_mm") - pl.col("P_mm")).mean().alias("deficit_mm"),
        *([pl.col("SM").mean()] if has_sm else []),
        pl.len().alias("n_years"))
    print("\nBasin-wide seasonal water balance (median across MWS, mm per season):")
    print(seas.group_by("season").agg(pl.col("P_mm").median(), pl.col("ET_mm").median(),
                                      pl.col("deficit_mm").median(),
                                      *([pl.col("SM").median()] if has_sm else []),
                                      (pl.col("deficit_mm") > 0).mean().alias("share_mws_in_deficit"))
          .sort(pl.col("season").replace_strict({s: i for i, s in enumerate(SEASONS)})))

    # --- Stress index per season -----------------------------------------------------------------
    annual_crit = [("gw_trend_mm_yr", False), ("dG_mean_mm", False), ("deficit_share", True)]
    if "soge_dev" in ann.columns:
        annual_crit.append(("soge_dev", True))
    ann = ann.with_columns([prank(c, hi) for c, hi in annual_crit])
    ann = ann.with_columns(pl.mean_horizontal([f"r_{c}" for c, _ in annual_crit]).alias("gw_stress"))

    per_season = []
    for s in SEASONS:
        d = seas.filter(pl.col("season") == s).join(ann, on="mws_id", how="inner")
        crit = [("deficit_mm", True)] + ([("SM", False)] if has_sm else [])
        if has_swb and s in ("rabi", "zaid"):
            crit.append((f"{s}_sw_retention", False))
        d = d.with_columns([prank(c, hi) for c, hi in crit])
        d = d.with_columns(pl.mean_horizontal([f"r_{c}" for c, _ in crit]).alias("seasonal_stress"))
        d = d.with_columns((0.5 * pl.col("seasonal_stress") + 0.5 * pl.col("gw_stress")).alias("stress_index"))
        per_season.append(d.select("mws_id", "season", "deficit_mm", *(["SM"] if has_sm else []),
                                   *([f"{s}_sw_retention"] if has_swb and s != "kharif" else []),
                                   "seasonal_stress", "gw_stress", "stress_index"))
        print(f"\n=== Most stressed MWS in {s.upper()} (index 0-1, 1 = most stressed; criteria: "
              f"{[c for c, _ in crit]} + groundwater) ===")
        print(d.sort("stress_index", descending=True).head(args.top).select(
            "mws_id", *[c for c in ("district", "tehsil") if c in d.columns], "stress_index", "seasonal_stress",
            "gw_stress", "P_mm", "ET_mm", "deficit_mm", *(["SM"] if has_sm else []),
            *([f"{s}_sw_retention"] if has_swb and s != "kharif" else []), "gw_trend_mm_yr", "dG_mean_mm"))

    long = pl.concat(per_season, how="diagonal_relaxed")
    wide = long.pivot(on="season", index="mws_id", values="stress_index").join(
        ann.select("mws_id", *[c for c in ("district", "tehsil", "aquifer_class") if c in ann.columns],
                   "gw_trend_mm_yr", "dG_mean_mm", "gw_stress"), on="mws_id", how="left")
    present = [s for s in SEASONS if s in wide.columns]
    wide = wide.with_columns(
        pl.mean_horizontal(present).alias("mean_stress"),
        pl.max_horizontal(present).alias("max_stress"),
        pl.concat_list(present).list.arg_max().replace_strict({i: s for i, s in enumerate(present)},
                                                              return_dtype=pl.Utf8).alias("worst_season"),
    ).sort("mean_stress", descending=True)

    print(f"\n=== Most water-stressed MWS overall (mean of seasonal indices) — top {args.top} ===")
    print(wide.head(args.top))

    print("\n=== How stress varies by season ===")
    print("Worst season for each MWS (count of MWS):")
    print(wide.group_by("worst_season").len().sort("len", descending=True))
    top_sets = {s: set(long.filter(pl.col("season") == s).sort("stress_index", descending=True)
                       .head(max(args.top, int(0.1 * wide.height)))["mws_id"].to_list()) for s in present}
    print("Overlap of the top-10% stressed MWS between seasons:")
    for i, a in enumerate(present):
        for b in present[i + 1:]:
            print(f"  {a} & {b}: {len(top_sets[a] & top_sets[b])} of {len(top_sets[a])}")
    if "district" in wide.columns:
        print("\nBy district (median stress index per season; share of district MWS in basin top decile overall):")
        cut = wide["mean_stress"].quantile(0.9)
        print(wide.group_by("district").agg(pl.len().alias("n_mws"), *[pl.col(s).median() for s in present],
                                            (pl.col("mean_stress") >= cut).mean().alias("share_top_decile"))
              .sort("share_top_decile", descending=True).head(25))


if __name__ == "__main__":
    main()
```

The first table shows the basin's seasonal water balance: zaid (Mar-May) and rabi normally show ET greater than rainfall, i.e. crops and vegetation draw on stored soil water, groundwater or surface water.
Each per-season table ranks MWS by a 0-1 stress index (1 = most stressed): half seasonal stress (deficit, soil moisture, surface water left) and half groundwater stress (welldepth trend, delta_g, extraction stage), with the raw mm values so you can check them.
The overall table lists MWS that are stressed in every season (high mean_stress) and names each MWS's worst season.
The overlap and district tables show whether the same places are stressed all year or whether stress moves between seasons.
Indices are relative within the Godavari basin, not absolute thresholds: rank 1 means worst in this basin.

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

Question: Which microwatersheds in the Godavari basin are most water-stressed, and how does this vary by season?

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
   "type": "list_conditions",
   "params": {
    "text": "water stress",
    "entity_type": "mws"
   },
   "why": "Lists the diagnostic conditions that define water stress, so the code can score and rank micro-watersheds."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.water_balance_deficit"
   },
   "why": "Gives indicators and thresholds for water use exceeding rainfall, a core water-stress measure."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "irrigation.rabi_water_shortfall"
   },
   "why": "Defines rabi-season water shortfall, needed for the seasonal dimension of stress."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "drought.kharif_drought"
   },
   "why": "Defines kharif drought diagnosis, covering monsoon-season stress for the seasonal comparison."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["rainfall", "aquifer", "canal"]
   },
   "why": "Defines contexts whose thresholds differ, so stress is assessed and stratified correctly across the basin."
  }
 ],
 "notes": "Godavari basin boundaries and the exact season definitions (kharif, rabi, zaid) must be handled by the analysis code."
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
Question: Which microwatersheds in the Godavari basin are most water-stressed, and how does this vary by season?
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. list_conditions({"text": "water stress", "entity_type": "mws"})
Derived diagnostic conditions (SEFT rules linked to the KG):
- livestock_water_scarcity (stress): Water scarcity for livestock. Many animals and little surface water in summer: herders travel far or migrate for water. Grounding: partly grounded.
- groundwater.water_balance_deficit (stress): Water use exceeds rainfall. The landscape evaporates more water than it receives as rain. Without canal water this means mining storage. Grounding: grounded.
- drinking_water.scarcity (stress): Drinking water scarcity. Groundwater, the main drinking source, is under pressure and there is no reliable summer alternative. Grounding: partly grounded.
- fishery_potential (opportunity): Water bodies suited to fish culture. Water bodies hold water long enough for a fish crop; a livelihood option beyond farming. Grounding: partly grounded.
- irrigation.rabi_water_shortfall (stress): Rabi irrigation water falling short. Irrigated second-season cropping is exposed: surface water shrinks by rabi and there is no reliable fallback. Grounding: partly grounded.
- drinking_water.mining (stress): Mining near water sources. Mining in the micro-watershed may contaminate wells, streams and ponds with sediment, metals or acid drainage. Grounding: partly grounded.
Use describe_condition for how any of these is computed.

### 2. describe_condition({"condition": "groundwater.water_balance_deficit"})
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

### 3. describe_condition({"condition": "irrigation.rabi_water_shortfall"})
Condition irrigation.rabi_water_shortfall: Rabi irrigation water falling short (stress, grounding partly grounded).
Irrigated second-season cropping is exposed: surface water shrinks by rabi and there is no reliable fallback.
Holds when: `(s_rabi_water_drop and ntrue(s_swb_shrinking or s_swb_rabi_trend, s_soge_stage or s_gw_deficit, ctx_no_canal and ctx_no_river, ctx_low_nrega_water) >= 1) and ctx_flat`
Intensity (0-100, severe at 70): `100 * s_rabi_water_drop * (0.6 + 0.4 * max(s_swb_shrinking, s_swb_rabi_trend, s_soge_stage, s_gw_deficit, min(ctx_no_canal, ctx_no_river), ctx_low_nrega_water))`
Signals:
- sys_irrigated_cropland [system]: Double or triple cropping on 40% or more of cropland — true when `double_share >= 0.4`
- s_rabi_water_drop [stress]: Surface water shrinks from kharif to rabi — indicator rabi_kharif_water (direction low); always: fires at 0.995, severe at 0.5; uses absolute thresholds.
- s_swb_shrinking [stress]: Water-body area shrinking — indicator swb_slope_pct (direction low); always: fires at -3, severe at -8; uses absolute thresholds.
- s_swb_rabi_trend [stress]: Rabi water-body area shrinking — indicator swb_rabi_slope_pct (direction low); always: fires at -5, severe at -10; uses absolute thresholds.
- s_soge_stage [context]: Block stage of groundwater extraction — indicator soge_stage (direction high); always: fires at 70, severe at 100; uses absolute thresholds.
- s_gw_deficit [context]: Groundwater balance in deficit (modelled) — indicator dg_share (direction low); always: fires at -0.1, severe at -0.2; uses pooled percentiles (25th, severe 10th) of the area, limited by {'value': -0.1, 'severe': -0.2}.
- ctx_no_canal [context]: No canal crosses the MWS — true when `n_canals == 0`
- ctx_no_river [context]: No river flows through the MWS — true when `river_present == 0`
- ctx_low_nrega_water [context]: Few NREGA water works — indicator nrega_water_per_1000ha (direction low); ; uses absolute thresholds.
- ctx_flat [context]: Mostly flat land — true when `terrain = plain`
KG edges this condition rests on:
- e016: Canal and field seepage --(+)--> Groundwater surplus (shallow or rising water table) [mechanism; holds only where terrain = plain]
- e061: Surface water storage --(-)--> Rabi irrigation water falling short [mechanism]
Gaps (parts of the rule the KG does not account for): ctx_low_nrega_water: context nrega_water_per_1000ha not in KG; ctx_no_river: context river_present not in KG; s_rabi_water_drop: evidence signal not linked to irrigation.rabi_water_shortfall (indicator unobserved); s_soge_stage: context concept stage_of_extraction has no path to irrigation.rabi_water_shortfall; s_swb_shrinking: evidence signal not linked to irrigation.rabi_water_shortfall (indicator unobserved)
System gate ['sys_irrigated_cropland']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### 4. describe_condition({"condition": "drought.kharif_drought"})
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
- rabi_kharif_water: Rabi water-body area over kharif water-body area (mean of years) (ratio) = `mean(div(swb.rabi_area, swb.kharif_area))`
- swb_slope_pct: Trend in water-body area (relative) (% per yr) = `div(slope(swb.total_area), mean(swb.total_area)) * 100`
- swb_rabi_slope_pct: Trend in rabi water-body area (relative) (% per yr) = `div(slope(swb.rabi_area), mean(swb.rabi_area)) * 100`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- nrega_water_per_1000ha: NREGA irrigation and soil-water conservation works per 1000 ha, 2017–24 (per 1000 ha) = `div(sum(nz(nrega.irrigation_on_farms)) + sum(nz(nrega.soil_and_water_conservation)), area / 1000)`
- dr_modsev_mean: Moderate+severe drought weeks (mean) (weeks/yr) = `mean(drought.moderate + drought.severe)`
- dr_years_modsev4: Years with >=4 moderate+severe weeks (years) = `count(drought.moderate + drought.severe >= 4)`
- dr_modsev_max: Worst year moderate+severe weeks (weeks) = `max(drought.moderate + drought.severe)`
- dry_spell_years3: Years with >=3 dry-spell weeks (years) = `count(drought.dry_spell >= 3)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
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

Question: Which microwatersheds in the Godavari basin are most water-stressed, and how does this vary by season?

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
#!/usr/bin/env python3
"""
Godavari basin: which micro-watersheds (MWS) are most water-stressed, and how does stress vary by season?

KG-grounded design: one SEFT condition per season, plus the annual water balance.
  - Annual: groundwater.water_balance_deficit (grounded; e045, e017): et_p_ratio HIGH, fires 1.0 / severe 1.15,
    or 1.15 / 1.3 where canal_present; intensity * (0.8 + 0.2 * no_canal).
  - Kharif (monsoon): drought.kharif_drought (partly grounded; e046, e094): dr_modsev_mean (3/5; 3.5/6 if
    semi-arid), dr_years_modsev4 (5/7), dr_modsev_max (9/13), dry_spell_years3 (4/6, with semi-arid), and >=1 of
    low kharif rain, runoff loss (runoff_ratio > 0.2), very dry year (< 400 mm).
  - Rabi (post-monsoon): irrigation.rabi_water_shortfall (partly grounded; e061, e016): rabi_kharif_water LOW
    (0.995 / 0.5) AND >=1 of [swb shrinking (swb_slope_pct -3/-8) or rabi swb shrinking (-5/-10)],
    [soge_stage 70/100 or dg_share LOW (pooled 25th/10th, limited -0.1/-0.2)], [no canal and no river],
    [few NREGA water works] - AND flat terrain (ctx_flat).
  - Summer (zaid): no KG condition was given for summer; it is DESCRIBED (not scored) with the share of kharif
    water-body area still holding water in zaid and the seasonal P - ET from the sub-annual series.
  Overall stress = max of the scored intensities (0-100, severe at 70).

Assumptions / gaps: ctx_low_nrega_water has no threshold in the KG notes, so it is NOT used (reported);
canal/river columns 'canal_n'/'river_n' (uncertain); terrain areas in % of MWS; system gates (sys_irrigated,
sys_cropland, sys_irrigated_cropland) need irrigation-source shares not in CoRE Stack: skipped.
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
    fire = fire if isinstance(fire, pl.Expr) else pl.lit(fire)
    severe = severe if isinstance(severe, pl.Expr) else pl.lit(severe)
    if direction == "high":
        hit, frac = x >= fire, (x - fire) / (severe - fire)
    else:
        hit, frac = x <= fire, (fire - x) / (fire - severe)
    return pl.when(x.is_null()).then(0.0).when(~hit).then(0.0).otherwise(pl.min_horizontal(pl.lit(1.0), 0.5 + 0.5 * frac))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Godavari")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, basin_name=args.basin).mws
    st, an = view.static.df(), view.annual.df()
    require(an, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g", "moderate", "severe", "dry_spell"], "annual")
    require(st, ["mws_id", "area_ha", "rain_factor"], "static")
    gaps = ["ctx_low_nrega_water: no threshold in the KG notes, not used.",
            "System gates skipped (irrigation-source shares not in CoRE Stack).",
            "Summer (zaid) stress: no KG condition supplied; described only."]

    xc = pl.col("year") - pl.col("year").mean()
    slope = lambda e: (xc * (e - e.mean())).sum() / (xc * xc).sum()
    an = an.with_columns(dr_ms=pl.col("moderate") + pl.col("severe"))
    aggs = [
        pl.col("precipitation").mean().alias("precip_mean"), pl.col("precipitation").min().alias("precip_min"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),
        pl.col("dr_ms").mean().alias("dr_modsev_mean"), (pl.col("dr_ms") >= 4).sum().alias("dr_years_modsev4"),
        pl.col("dr_ms").max().alias("dr_modsev_max"), (pl.col("dry_spell") >= 3).sum().alias("dry_spell_years3"),
    ]
    if "precipitation_kharif" in an.columns:
        aggs.append((pl.col("precipitation_kharif").sum() / pl.col("precipitation").sum()).alias("kharif_rain_share"))
    else:
        gaps.append("precipitation_kharif missing: kharif_rain_share part of ctx_low_kharif_rain not evaluated.")
    swb_ok = {"kharif_area", "rabi_area", "zaid_area", "total_area"} <= set(an.columns)
    if swb_ok:
        k = pl.col("kharif_area")
        aggs += [
            pl.when(k > 0).then(pl.col("rabi_area") / k).mean().alias("rabi_kharif_water"),
            pl.when(k > 0).then(pl.col("zaid_area") / k).mean().alias("zaid_kharif_water"),
            (100 * slope(pl.col("total_area")) / pl.col("total_area").mean()).alias("swb_slope_pct"),
            (100 * slope(pl.col("rabi_area")) / pl.col("rabi_area").mean()).alias("swb_rabi_slope_pct"),
            pl.col("kharif_area").mean().alias("swb_kharif_ha"),
        ]
    else:
        gaps.append("swb seasonal columns missing: rabi shortfall cannot be evaluated.")
    per = an.group_by("mws_id").agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    river_col = next((c for c in ["river_n", "river_present"] if c in st.columns), None)
    keep = [c for c in ["mws_id", "district", "tehsil", "area_ha", "rain_factor", "aquifer_class", "class_name", "soge_dev",
                        "n_upstream", "plain_area", "hill_slope_area", "ridge_area", canal_col, river_col]
            if c and c in st.columns]
    df = per.join(st.select(keep), on="mws_id", how="left").with_columns(
        rain_norm=pl.col("precip_mean") * pl.col("rain_factor"))
    df = df.with_columns(
        rainfall=pl.when(pl.col("rain_norm") < 900).then(pl.lit("semi_arid"))
        .when(pl.col("rain_norm") < 1300).then(pl.lit("dry_subhumid")).otherwise(pl.lit("humid")),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
        no_river=(pl.col(river_col) == 0) if river_col else pl.lit(None, dtype=pl.Boolean),
        headwater=(pl.col("n_upstream") == 0).fill_null(False) if "n_upstream" in df.columns else pl.lit(False),
    )
    if {"plain_area", "hill_slope_area", "ridge_area"} <= set(df.columns):
        df = df.with_columns(ctx_flat=((pl.col("plain_area") / 100 >= 0.6)
                                       & ((pl.col("hill_slope_area") + pl.col("ridge_area")) / 100 < 0.25)).fill_null(False))
    else:
        gaps.append("terrain columns missing: ctx_flat unknown, rabi shortfall evaluated without the flat-land gate.")
        df = df.with_columns(ctx_flat=pl.lit(True))
    if canal_col is None: gaps.append("canal column missing: 'always' ET thresholds used.")
    if river_col is None: gaps.append("river column missing: [no canal and no river] term not evaluated.")
    if "soge_dev" not in df.columns:
        df = df.with_columns(soge_dev=pl.lit(None, dtype=pl.Float64)); gaps.append("soge_dev missing.")

    # ---- annual: water balance deficit ----
    cp = pl.col("canal") == "canal_present"
    df = df.with_columns(s_et_excess=grade(pl.col("et_p_ratio"), pl.when(cp).then(1.15).otherwise(1.0),
                                           pl.when(cp).then(1.3).otherwise(1.15)))
    df = df.with_columns(annual_wb_int=100 * pl.col("s_et_excess") * (0.8 + 0.2 * (pl.col("canal") == "no_canal").cast(pl.Float64)))

    # ---- kharif: drought ----
    semi = pl.col("rainfall") == "semi_arid"
    low_k = pl.col("rain_norm") < 600
    if "kharif_rain_share" in df.columns:
        low_k = low_k | (pl.col("kharif_rain_share") < 0.66)
    df = df.with_columns(
        s_dw=grade(pl.col("dr_modsev_mean"), pl.when(semi).then(3.5).otherwise(3.0), pl.when(semi).then(6.0).otherwise(5.0)),
        s_dy=grade(pl.col("dr_years_modsev4").cast(pl.Float64), 5, 7),
        s_dmax=grade(pl.col("dr_modsev_max").cast(pl.Float64), 9, 13),
        s_ds=grade(pl.col("dry_spell_years3").cast(pl.Float64), 4, 6),
        semi=semi.cast(pl.Float64),
        n_ctx=low_k.fill_null(False).cast(pl.Int8) + (pl.col("runoff_ratio") > 0.2).fill_null(False).cast(pl.Int8)
        + (pl.col("precip_min") < 400).fill_null(False).cast(pl.Int8),
    )
    kharif = (((pl.col("s_dw") > 0) | (pl.col("s_dy") > 0) | (pl.col("s_dmax") > 0) | ((pl.col("s_ds") > 0) & (pl.col("semi") > 0)))
              & (pl.col("n_ctx") >= 1))
    df = df.with_columns(kharif_int=pl.when(kharif).then(
        100 * pl.max_horizontal("s_dw", "s_dy", "s_dmax", pl.min_horizontal("s_ds", "semi"))
        * (0.8 + 0.2 * pl.max_horizontal(pl.col("s_ds"), pl.col("headwater").cast(pl.Float64)))).otherwise(0.0))

    # ---- rabi: water shortfall ----
    if swb_ok:
        gw_fire, gw_sev = min(df["dg_share"].quantile(0.25), -0.1), min(df["dg_share"].quantile(0.10), -0.2)
        df = df.with_columns(
            s_drop=grade(pl.col("rabi_kharif_water"), 0.995, 0.5, "low"),
            s_shrink=grade(pl.col("swb_slope_pct"), -3, -8, "low"),
            s_rabi_tr=grade(pl.col("swb_rabi_slope_pct"), -5, -10, "low"),
            s_soge=grade(pl.col("soge_dev"), 70, 100),
            s_gwd=grade(pl.col("dg_share"), gw_fire, gw_sev, "low"),
            dry_channel=((pl.col("canal") == "no_canal") & pl.col("no_river")).fill_null(False).cast(pl.Float64),
        )
        terms = ((pl.max_horizontal("s_shrink", "s_rabi_tr") > 0).cast(pl.Int8)
                 + (pl.max_horizontal("s_soge", "s_gwd") > 0).cast(pl.Int8) + (pl.col("dry_channel") > 0).cast(pl.Int8))
        rabi = (pl.col("s_drop") > 0) & (terms >= 1) & pl.col("ctx_flat")
        df = df.with_columns(rabi_int=pl.when(rabi).then(100 * pl.col("s_drop") * (0.6 + 0.4 * pl.max_horizontal(
            "s_shrink", "s_rabi_tr", "s_soge", "s_gwd", "dry_channel"))).otherwise(0.0))
    else:
        df = df.with_columns(rabi_int=pl.lit(None, dtype=pl.Float64))

    df = df.with_columns(overall=pl.max_horizontal("annual_wb_int", "kharif_int", pl.col("rabi_int").fill_null(0)))
    df = df.with_columns(dominant=pl.when(pl.col("overall") == 0).then(pl.lit("none"))
                         .when(pl.col("overall") == pl.col("kharif_int")).then(pl.lit("kharif drought"))
                         .when(pl.col("overall") == pl.col("rabi_int")).then(pl.lit("rabi water shortfall"))
                         .otherwise(pl.lit("annual ET>P")))

    pl.Config.set_tbl_rows(50); pl.Config.set_tbl_cols(18)
    print("=" * 100)
    print(f"Basin {args.basin}: {df.height} MWS, years {an['year'].min()}-{an['year'].max()}")
    for g in gaps: print("NOTE:", g)

    print("\n[1] How many MWS are stressed in each season (intensity > 0; severe >= 70)")
    rows = []
    for lab, c in [("annual: water use exceeds rainfall", "annual_wb_int"), ("kharif: recurrent drought", "kharif_int"),
                   ("rabi: rabi irrigation water shortfall", "rabi_int"), ("any (max)", "overall")]:
        s = df[c].drop_nulls()
        rows.append({"season/condition": lab, "n_stressed": int((s > 0).sum()), "pct": 100 * float((s > 0).mean()) if len(s) else None,
                     "n_severe": int((s >= 70).sum()), "median_if_stressed": s.filter(s > 0).median()})
    print(pl.DataFrame(rows))
    if swb_ok:
        print(f"  summer (described): median share of kharif water-body area still wet in zaid = "
              f"{df['zaid_kharif_water'].median():.2f}; MWS with < 10% left: {(df['zaid_kharif_water'] < 0.1).sum()}")

    print("\n[2] Seasonal profile by rainfall regime and canal access (medians)")
    print(df.group_by(["rainfall", "canal"]).agg(
        pl.len().alias("n"), pl.col("kharif_int").median(), pl.col("rabi_int").median(), pl.col("annual_wb_int").median(),
        *([pl.col("rabi_kharif_water").median(), pl.col("zaid_kharif_water").median()] if swb_ok else []),
        pl.col("et_p_ratio").median(),
    ).sort(["rainfall", "canal"]))

    print("\n[3] Seasonal water balance P - ET by season from the sub-annual series (basin median of MWS)")
    try:
        sub = view.sub_annual
        if {"precipitation", "et"} <= set(sub.columns):
            seas = sub.aggregate(pl.col("precipitation").sum(), pl.col("et").sum(),
                                 *( [pl.col("soil_moisture").mean()] if "soil_moisture" in sub.columns else []), by="season_year").df()
            scol = "season" if "season" in seas.columns else next(c for c in seas.columns if "season" in c)
            print(seas.with_columns(p_minus_et=pl.col("precipitation") - pl.col("et"))
                  .group_by(["mws_id", scol]).agg(pl.col("precipitation", "et", "p_minus_et").mean())
                  .group_by(scol).agg(pl.col("precipitation", "et", "p_minus_et").median(),
                                      deficit_share=(pl.col("p_minus_et") < 0).mean()))
            print("  Negative P-ET seasons draw on soil water, surface storage or groundwater.")
    except Exception as exc:
        print(f"  sub-annual seasonal aggregation unavailable ({exc})")

    print(f"\n[4] Top {args.top} most water-stressed MWS (overall = max seasonal/annual intensity)")
    cols = [c for c in ["mws_id", "district", "tehsil", "rainfall", "canal", "overall", "dominant", "kharif_int", "rabi_int",
                        "annual_wb_int", "et_p_ratio", "dr_modsev_mean", "rabi_kharif_water", "zaid_kharif_water",
                        "soge_dev", "dg_share"] if c in df.columns]
    print(df.sort(["overall", "et_p_ratio"], descending=True, nulls_last=True).select(cols).head(args.top))

    print("\n[5] MWS stressed in more than one season (compound stress)")
    multi = df.with_columns(n_seasons=(pl.col("kharif_int") > 0).cast(pl.Int8) + (pl.col("rabi_int").fill_null(0) > 0).cast(pl.Int8)
                            + (pl.col("annual_wb_int") > 0).cast(pl.Int8))
    print(multi.group_by("n_seasons").len().sort("n_seasons"))
    if "district" in df.columns:
        print(multi.group_by("district").agg(n=pl.len(), compound=(pl.col("n_seasons") >= 2).sum(),
                                             mean_overall=pl.col("overall").mean()).sort("mean_overall", descending=True).head(15))


if __name__ == "__main__":
    main()
```
[1] counts the MWS stressed under each season's KG condition (intensity 0–100, severe at 70 or above). Kharif is scored with recurrent drought, rabi with rabi water shortfall and the year with ET exceeding rainfall. Summer is only described, by how much water-body area survives into zaid.
[2] shows how the seasonal pattern changes with rainfall regime and canal access. Canal MWS can show high ET/P without groundwater mining (e017).
[3] shows which seasons run a P−ET deficit across the basin.
[4] is the ranked answer, and `dominant` names the season that drives each MWS's stress. [5] flags MWS stressed in two or more seasons, which are the highest priority.
The NOTE lines list conditions that could not be fully evaluated, such as the NREGA term with no threshold or missing columns.

````

## KGLens call 1: list_conditions

Parameters (LLM): `{"text": "water stress", "entity_type": "mws"}`

Derived diagnostic conditions (SEFT rules linked to the KG):
- livestock_water_scarcity (stress): Water scarcity for livestock. Many animals and little surface water in summer: herders travel far or migrate for water. Grounding: partly grounded.
- groundwater.water_balance_deficit (stress): Water use exceeds rainfall. The landscape evaporates more water than it receives as rain. Without canal water this means mining storage. Grounding: grounded.
- drinking_water.scarcity (stress): Drinking water scarcity. Groundwater, the main drinking source, is under pressure and there is no reliable summer alternative. Grounding: partly grounded.
- fishery_potential (opportunity): Water bodies suited to fish culture. Water bodies hold water long enough for a fish crop; a livelihood option beyond farming. Grounding: partly grounded.
- irrigation.rabi_water_shortfall (stress): Rabi irrigation water falling short. Irrigated second-season cropping is exposed: surface water shrinks by rabi and there is no reliable fallback. Grounding: partly grounded.
- drinking_water.mining (stress): Mining near water sources. Mining in the micro-watershed may contaminate wells, streams and ponds with sediment, metals or acid drainage. Grounding: partly grounded.
Use describe_condition for how any of these is computed.

## KGLens call 2: describe_condition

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

## KGLens call 3: describe_condition

Parameters (LLM): `{"condition": "irrigation.rabi_water_shortfall"}`

Condition irrigation.rabi_water_shortfall: Rabi irrigation water falling short (stress, grounding partly grounded).
Irrigated second-season cropping is exposed: surface water shrinks by rabi and there is no reliable fallback.
Holds when: `(s_rabi_water_drop and ntrue(s_swb_shrinking or s_swb_rabi_trend, s_soge_stage or s_gw_deficit, ctx_no_canal and ctx_no_river, ctx_low_nrega_water) >= 1) and ctx_flat`
Intensity (0-100, severe at 70): `100 * s_rabi_water_drop * (0.6 + 0.4 * max(s_swb_shrinking, s_swb_rabi_trend, s_soge_stage, s_gw_deficit, min(ctx_no_canal, ctx_no_river), ctx_low_nrega_water))`
Signals:
- sys_irrigated_cropland [system]: Double or triple cropping on 40% or more of cropland — true when `double_share >= 0.4`
- s_rabi_water_drop [stress]: Surface water shrinks from kharif to rabi — indicator rabi_kharif_water (direction low); always: fires at 0.995, severe at 0.5; uses absolute thresholds.
- s_swb_shrinking [stress]: Water-body area shrinking — indicator swb_slope_pct (direction low); always: fires at -3, severe at -8; uses absolute thresholds.
- s_swb_rabi_trend [stress]: Rabi water-body area shrinking — indicator swb_rabi_slope_pct (direction low); always: fires at -5, severe at -10; uses absolute thresholds.
- s_soge_stage [context]: Block stage of groundwater extraction — indicator soge_stage (direction high); always: fires at 70, severe at 100; uses absolute thresholds.
- s_gw_deficit [context]: Groundwater balance in deficit (modelled) — indicator dg_share (direction low); always: fires at -0.1, severe at -0.2; uses pooled percentiles (25th, severe 10th) of the area, limited by {'value': -0.1, 'severe': -0.2}.
- ctx_no_canal [context]: No canal crosses the MWS — true when `n_canals == 0`
- ctx_no_river [context]: No river flows through the MWS — true when `river_present == 0`
- ctx_low_nrega_water [context]: Few NREGA water works — indicator nrega_water_per_1000ha (direction low); ; uses absolute thresholds.
- ctx_flat [context]: Mostly flat land — true when `terrain = plain`
KG edges this condition rests on:
- e016: Canal and field seepage --(+)--> Groundwater surplus (shallow or rising water table) [mechanism; holds only where terrain = plain]
- e061: Surface water storage --(-)--> Rabi irrigation water falling short [mechanism]
Gaps (parts of the rule the KG does not account for): ctx_low_nrega_water: context nrega_water_per_1000ha not in KG; ctx_no_river: context river_present not in KG; s_rabi_water_drop: evidence signal not linked to irrigation.rabi_water_shortfall (indicator unobserved); s_soge_stage: context concept stage_of_extraction has no path to irrigation.rabi_water_shortfall; s_swb_shrinking: evidence signal not linked to irrigation.rabi_water_shortfall (indicator unobserved)
System gate ['sys_irrigated_cropland']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

## KGLens call 4: describe_condition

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
Question: Which microwatersheds in the Godavari basin are most water-stressed, and how does this vary by season?
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. list_conditions({"text": "water stress", "entity_type": "mws"})
Derived diagnostic conditions (SEFT rules linked to the KG):
- livestock_water_scarcity (stress): Water scarcity for livestock. Many animals and little surface water in summer: herders travel far or migrate for water. Grounding: partly grounded.
- groundwater.water_balance_deficit (stress): Water use exceeds rainfall. The landscape evaporates more water than it receives as rain. Without canal water this means mining storage. Grounding: grounded.
- drinking_water.scarcity (stress): Drinking water scarcity. Groundwater, the main drinking source, is under pressure and there is no reliable summer alternative. Grounding: partly grounded.
- fishery_potential (opportunity): Water bodies suited to fish culture. Water bodies hold water long enough for a fish crop; a livelihood option beyond farming. Grounding: partly grounded.
- irrigation.rabi_water_shortfall (stress): Rabi irrigation water falling short. Irrigated second-season cropping is exposed: surface water shrinks by rabi and there is no reliable fallback. Grounding: partly grounded.
- drinking_water.mining (stress): Mining near water sources. Mining in the micro-watershed may contaminate wells, streams and ponds with sediment, metals or acid drainage. Grounding: partly grounded.
Use describe_condition for how any of these is computed.

### 2. describe_condition({"condition": "groundwater.water_balance_deficit"})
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

### 3. describe_condition({"condition": "irrigation.rabi_water_shortfall"})
Condition irrigation.rabi_water_shortfall: Rabi irrigation water falling short (stress, grounding partly grounded).
Irrigated second-season cropping is exposed: surface water shrinks by rabi and there is no reliable fallback.
Holds when: `(s_rabi_water_drop and ntrue(s_swb_shrinking or s_swb_rabi_trend, s_soge_stage or s_gw_deficit, ctx_no_canal and ctx_no_river, ctx_low_nrega_water) >= 1) and ctx_flat`
Intensity (0-100, severe at 70): `100 * s_rabi_water_drop * (0.6 + 0.4 * max(s_swb_shrinking, s_swb_rabi_trend, s_soge_stage, s_gw_deficit, min(ctx_no_canal, ctx_no_river), ctx_low_nrega_water))`
Signals:
- sys_irrigated_cropland [system]: Double or triple cropping on 40% or more of cropland — true when `double_share >= 0.4`
- s_rabi_water_drop [stress]: Surface water shrinks from kharif to rabi — indicator rabi_kharif_water (direction low); always: fires at 0.995, severe at 0.5; uses absolute thresholds.
- s_swb_shrinking [stress]: Water-body area shrinking — indicator swb_slope_pct (direction low); always: fires at -3, severe at -8; uses absolute thresholds.
- s_swb_rabi_trend [stress]: Rabi water-body area shrinking — indicator swb_rabi_slope_pct (direction low); always: fires at -5, severe at -10; uses absolute thresholds.
- s_soge_stage [context]: Block stage of groundwater extraction — indicator soge_stage (direction high); always: fires at 70, severe at 100; uses absolute thresholds.
- s_gw_deficit [context]: Groundwater balance in deficit (modelled) — indicator dg_share (direction low); always: fires at -0.1, severe at -0.2; uses pooled percentiles (25th, severe 10th) of the area, limited by {'value': -0.1, 'severe': -0.2}.
- ctx_no_canal [context]: No canal crosses the MWS — true when `n_canals == 0`
- ctx_no_river [context]: No river flows through the MWS — true when `river_present == 0`
- ctx_low_nrega_water [context]: Few NREGA water works — indicator nrega_water_per_1000ha (direction low); ; uses absolute thresholds.
- ctx_flat [context]: Mostly flat land — true when `terrain = plain`
KG edges this condition rests on:
- e016: Canal and field seepage --(+)--> Groundwater surplus (shallow or rising water table) [mechanism; holds only where terrain = plain]
- e061: Surface water storage --(-)--> Rabi irrigation water falling short [mechanism]
Gaps (parts of the rule the KG does not account for): ctx_low_nrega_water: context nrega_water_per_1000ha not in KG; ctx_no_river: context river_present not in KG; s_rabi_water_drop: evidence signal not linked to irrigation.rabi_water_shortfall (indicator unobserved); s_soge_stage: context concept stage_of_extraction has no path to irrigation.rabi_water_shortfall; s_swb_shrinking: evidence signal not linked to irrigation.rabi_water_shortfall (indicator unobserved)
System gate ['sys_irrigated_cropland']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### 4. describe_condition({"condition": "drought.kharif_drought"})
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
- rabi_kharif_water: Rabi water-body area over kharif water-body area (mean of years) (ratio) = `mean(div(swb.rabi_area, swb.kharif_area))`
- swb_slope_pct: Trend in water-body area (relative) (% per yr) = `div(slope(swb.total_area), mean(swb.total_area)) * 100`
- swb_rabi_slope_pct: Trend in rabi water-body area (relative) (% per yr) = `div(slope(swb.rabi_area), mean(swb.rabi_area)) * 100`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- nrega_water_per_1000ha: NREGA irrigation and soil-water conservation works per 1000 ha, 2017–24 (per 1000 ha) = `div(sum(nz(nrega.irrigation_on_farms)) + sum(nz(nrega.soil_and_water_conservation)), area / 1000)`
- dr_modsev_mean: Moderate+severe drought weeks (mean) (weeks/yr) = `mean(drought.moderate + drought.severe)`
- dr_years_modsev4: Years with >=4 moderate+severe weeks (years) = `count(drought.moderate + drought.severe >= 4)`
- dr_modsev_max: Worst year moderate+severe weeks (weeks) = `max(drought.moderate + drought.severe)`
- dry_spell_years3: Years with >=3 dry-spell weeks (years) = `count(drought.dry_spell >= 3)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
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
