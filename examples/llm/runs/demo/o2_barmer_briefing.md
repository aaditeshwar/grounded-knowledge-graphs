# o2_barmer_briefing: Prepare a briefing for the district water officer of Barmer on the groundwater situation, seasonal water stress patterns, and priority areas for intervention.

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

Question: Prepare a briefing for the district water officer of Barmer on the groundwater situation, seasonal water stress patterns, and priority areas for intervention.

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
"""
Briefing for the District Water Officer, Barmer (Rajasthan): groundwater situation, seasonal water stress,
and priority micro-watersheds (MWS) for intervention. Data: CoRE Stack via CoRE Lens.

Sections
 1. Groundwater situation: district-wide annual water balance (P, ET, runoff, delta_g), trend in groundwater
    storage (welldepth slope) per MWS, share of deficit years, stage of groundwater development (soge).
 2. Seasonal water stress: monthly rainfall, ET and soil moisture; surface water bodies that still hold water in
    rabi and zaid as a share of their kharif extent; drought weeks per year.
 3. Priority areas: a transparent composite score per MWS (percentile ranks, equal weights by default),
    with the top MWS and a tehsil summary.

Assumptions
- precipitation, et, runoff, delta_g in mm; welldepth is cumulative delta_g (mm), so a negative slope means
  groundwater storage is falling.
- swb kharif_area / rabi_area / zaid_area are the areas (ha) of surface water seen in each season.
- moderate / severe are numbers of weeks in moderate / severe drought in the year.
- soge class_name is the CGWB stage-of-extraction category (Safe / Semi-critical / Critical / Over-exploited).
- Year column is an agricultural-year label castable to its start year.
"""
import argparse
import sys

import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod, AnomalyTsMethod


def require(result, cols, label):
    missing = [c for c in cols if c not in result.columns]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(result.columns)}")


def optional(result, cols, label):
    miss = [c for c in cols if c not in result.columns]
    if miss:
        print(f"  note [{label}]: not found, skipped: {miss}")
    return [c for c in cols if c in result.columns]


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def pct_rank(col, higher_is_worse=True):
    r = pl.col(col).rank("average") / pl.col(col).count()
    return (r if higher_is_worse else 1 - r).alias(f"r_{col}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--district", default="Barmer")
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args()

    pl.Config.set_tbl_cols(25)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_float_precision(2)

    AoI.register(MWSEntity)
    view = AoI(args.data, district=args.district).mws
    s_r, a_r, sub_r = view.static, view.annual, view.sub_annual
    require(s_r, ["mws_id", "area_ha", "tehsil"], "static")
    require(a_r, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g", "welldepth"], "annual")
    s_opt = optional(s_r, ["class_name", "soge_dev", "aquifer_class", "terrain_description"], "static")
    a_opt = optional(a_r, ["moderate", "severe", "dry_spell", "kharif_area", "rabi_area", "zaid_area",
                           "cropping_intensity", "soil_and_water_conservation", "irrigation_on_farms"], "annual")

    static = s_r.df().select("mws_id", "tehsil", "area_ha", *s_opt)
    annual = year_as_int(a_r.df())
    years = sorted(annual["year"].unique().to_list())
    y0, y1 = years[0], years[-1]
    print(f"BRIEFING: {args.district} district | {static.height:,} micro-watersheds | "
          f"{static['area_ha'].sum():,.0f} ha | data years {y0}-{y1}")

    # ---------------- 1. GROUNDWATER SITUATION ----------------
    print("\n" + "=" * 80 + "\n1. GROUNDWATER SITUATION\n" + "=" * 80)
    aw = annual.join(static.select("mws_id", "area_ha"), on="mws_id")
    wmean = lambda c: ((pl.col(c) * pl.col("area_ha")).sum() / pl.col("area_ha").filter(pl.col(c).is_not_null()).sum()).alias(c)
    yearly = aw.group_by("year").agg(wmean("precipitation"), wmean("et"), wmean("runoff"), wmean("delta_g"),
                                     (pl.col("delta_g") < 0).mean().alias("share_mws_deficit")).sort("year")
    print("District water balance per year (area-weighted mm):")
    print(yearly)
    print(f"Mean annual: P={yearly['precipitation'].mean():.0f} mm, ET={yearly['et'].mean():.0f} mm, "
          f"runoff={yearly['runoff'].mean():.0f} mm, net groundwater change={yearly['delta_g'].mean():+.0f} mm")

    trend = a_r.stats.change("welldepth", y0, y1, method=ChangeMethod.TREND).df().select(
        "mws_id", pl.col("slope").alias("gw_trend_mm_yr"))
    per_mws = annual.group_by("mws_id").agg(
        pl.col("delta_g").mean().alias("dG_mean_mm"),
        (pl.col("delta_g") < 0).mean().alias("share_deficit_years"),
        pl.col("precipitation").mean().alias("P_mm"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("ET_over_P"),
        *([(pl.col("moderate").fill_null(0) + pl.col("severe").fill_null(0)).mean().alias("drought_weeks")]
          if {"moderate", "severe"} <= set(a_opt) else []),
        *([pl.col("cropping_intensity").mean()] if "cropping_intensity" in a_opt else []),
        *([pl.col(c).sum() for c in ("soil_and_water_conservation", "irrigation_on_farms") if c in a_opt]),
    ).join(trend, on="mws_id", how="left").join(static, on="mws_id", how="left")

    print(f"\nMWS with falling groundwater storage (welldepth slope < 0): "
          f"{(per_mws['gw_trend_mm_yr'] < 0).sum()} of {per_mws.height} "
          f"({(per_mws['gw_trend_mm_yr'] < 0).mean():.0%})")
    if "class_name" in per_mws.columns:
        print("\nStage of groundwater extraction (CGWB category), MWS count and area:")
        print(per_mws.group_by("class_name").agg(pl.len().alias("n_mws"), pl.col("area_ha").sum(),
                                                 pl.col("gw_trend_mm_yr").median()).sort("n_mws", descending=True))
    if "aquifer_class" in per_mws.columns:
        print("\nBy aquifer class:")
        print(per_mws.group_by("aquifer_class").agg(pl.len().alias("n_mws"), pl.col("dG_mean_mm").median(),
                                                    pl.col("gw_trend_mm_yr").median()))

    # Unusual recent years per MWS vs own baseline
    if len(years) >= 6:
        base = (y0, years[-4])
        tgt = (years[-3], y1)
        an = a_r.stats.anomaly("delta_g", mode="timeseries", method=AnomalyTsMethod.MAD,
                               baseline=base, target_years=tgt, threshold=2.0).df()
        if "anomaly_score" in an.columns:
            print(f"\nRecent groundwater anomalies {tgt[0]}-{tgt[1]} vs baseline {base[0]}-{base[1]} (MAD score):")
            print(f"  MWS-years with score <= -2 (unusually large deficit): {(an['anomaly_score'] <= -2).sum()}")

    # ---------------- 2. SEASONAL WATER STRESS ----------------
    print("\n" + "=" * 80 + "\n2. SEASONAL WATER STRESS\n" + "=" * 80)
    sub_cols = optional(sub_r, ["precipitation", "et", "soil_moisture"], "sub_annual")
    if sub_cols and "sub_annual_date" in sub_r.columns:
        monthly = sub_r.aggregate(*[pl.col(c).sum() if c != "soil_moisture" else pl.col(c).mean() for c in sub_cols],
                                  by="month").df()
        # aggregate is per MWS and month: average across MWS -> district climatology
        print("District monthly climatology (mean across MWS; P and ET summed within each month, then averaged over years):")
        n_years = max(1, len(years))
        clim = monthly.group_by("month").agg(
            *[(pl.col(c).mean() / (n_years if c != "soil_moisture" else 1)).alias(c) for c in sub_cols]).sort("month")
        if {"precipitation", "et"} <= set(sub_cols):
            clim = clim.with_columns((pl.col("precipitation") - pl.col("et")).alias("P_minus_ET"))
        print(clim)
        print("(Assumption: aggregate(by='month') pools all years; we divide sums by the number of years. "
              "Months with P_minus_ET < 0 are water-deficit months.)")

    if {"kharif_area", "rabi_area", "zaid_area"} <= set(a_opt):
        swb = annual.group_by("year").agg(pl.col("kharif_area").sum(), pl.col("rabi_area").sum(),
                                          pl.col("zaid_area").sum()).sort("year").with_columns(
            (pl.col("rabi_area") / pl.col("kharif_area")).alias("rabi_retention"),
            (pl.col("zaid_area") / pl.col("kharif_area")).alias("zaid_retention"))
        print("\nSurface water bodies, district total area (ha) by season; retention = share of kharif extent left:")
        print(swb)
        ret = annual.group_by("mws_id").agg(
            (pl.col("zaid_area").sum() / pl.col("kharif_area").sum()).alias("zaid_retention"))
        per_mws = per_mws.join(ret, on="mws_id", how="left")

    if "drought_weeks" in per_mws.columns:
        dy = annual.group_by("year").agg(
            (pl.col("moderate").fill_null(0) + pl.col("severe").fill_null(0)).mean().alias("mean_drought_weeks"),
            (pl.col("severe").fill_null(0) > 0).mean().alias("share_mws_severe")).sort("year")
        print("\nDrought weeks per year (mean across MWS) and share of MWS with any severe-drought week:")
        print(dy)

    # ---------------- 3. PRIORITY AREAS ----------------
    print("\n" + "=" * 80 + "\n3. PRIORITY MICRO-WATERSHEDS FOR INTERVENTION\n" + "=" * 80)
    crit = [("gw_trend_mm_yr", False), ("dG_mean_mm", False), ("share_deficit_years", True)]
    if "drought_weeks" in per_mws.columns:
        crit.append(("drought_weeks", True))
    if "zaid_retention" in per_mws.columns:
        crit.append(("zaid_retention", False))
    if "soge_dev" in per_mws.columns:
        crit.append(("soge_dev", True))  # higher stage of extraction = worse
    print("Criteria (equal weight; percentile rank where 1 = worst in district):")
    for c, worse_high in crit:
        print(f"  - {c}: {'higher' if worse_high else 'lower'} is worse")
    scored = per_mws.with_columns([pct_rank(c, w) for c, w in crit])
    scored = scored.with_columns(pl.mean_horizontal([f"r_{c}" for c, _ in crit]).alias("priority_score")) \
        .sort("priority_score", descending=True).with_columns(pl.int_range(1, pl.len() + 1).alias("rank"))

    show = ["rank", "mws_id", "tehsil", "priority_score", "area_ha"] + [c for c, _ in crit] + \
        [c for c in ("class_name", "aquifer_class", "soil_and_water_conservation") if c in scored.columns]
    print(f"\nTop {args.top} priority MWS:")
    print(scored.select(show).head(args.top))

    print("\nTehsil summary (priority = share of the district's top-quartile MWS in the tehsil):")
    cut = scored["priority_score"].quantile(0.75)
    print(scored.group_by("tehsil").agg(
        pl.len().alias("n_mws"),
        (pl.col("priority_score") >= cut).sum().alias("n_top_quartile"),
        pl.col("gw_trend_mm_yr").median(), pl.col("dG_mean_mm").median(),
        *([pl.col("zaid_retention").median()] if "zaid_retention" in scored.columns else []),
    ).sort("n_top_quartile", descending=True))

    print("\nSuggested reading: MWS with falling storage AND low dry-season surface water are candidates for "
          "recharge structures and demand management; where soge is Over-exploited, demand-side measures "
          "(crop choice, micro-irrigation) matter more than new structures.")


if __name__ == "__main__":
    main()
```

Section 1 gives the district water balance per year and how many MWS have falling groundwater storage (welldepth slope < 0, mm/yr), broken down by CGWB extraction category.
Section 2 shows when stress happens: deficit months (P_minus_ET < 0), how much surface water is left in rabi and zaid compared with kharif, and drought weeks per year.
Section 3 ranks MWS with a transparent equal-weight score (each criterion is a 0-1 percentile, 1 = worst) and summarises by tehsil; check the top MWS against field knowledge before acting.
Barmer is arid with very low rainfall, so small absolute delta_g values can still be large relative to recharge; read dG together with P_mm.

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

Question: Prepare a briefing for the district water officer of Barmer on the groundwater situation, seasonal water stress patterns, and priority areas for intervention.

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
    "text": "groundwater and water stress",
    "entity_type": "mws"
   },
   "why": "Lists the diagnostic stress conditions relevant to groundwater and water scarcity, to structure the briefing and flag priority areas."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.over_extraction"
   },
   "why": "Gives the indicators and thresholds for diagnosing groundwater over-extraction, the core of the groundwater situation section."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "drinking_water.salinity"
   },
   "why": "Defines saline groundwater diagnosis, a key groundwater-quality issue for an arid district."
  },
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "groundwater_storage",
    "hops": 2
   },
   "why": "Explains drivers of groundwater decline with their indicators so the briefing can say why stress occurs and what interventions address it."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.water_balance_deficit"
   },
   "why": "Defines water use exceeding rainfall, useful for seasonal water-stress patterns and ranking priority micro-watersheds."
  }
 ],
 "notes": "Seasonal patterns (kharif/rabi/zaid) and Barmer district boundaries must be handled by the analysis code; drinking-water and livestock water scarcity conditions may also be relevant for a desert district."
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
Question: Prepare a briefing for the district water officer of Barmer on the groundwater situation, seasonal water stress patterns, and priority areas for intervention.
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. list_conditions({"text": "groundwater and water stress", "entity_type": "mws"})
Derived diagnostic conditions (SEFT rules linked to the KG):
- drinking_water.salinity (stress): Saline groundwater. Groundwater unsuitable for drinking or irrigation in parts of the aquifer; rainwater harvesting and piped supply matter more. Grounding: ungrounded.
- groundwater.over_extraction (stress): Groundwater over-extraction. Extraction exceeds or approaches recharge. Expect well failure, deeper borewells and reduced rabi area; in hard rock the fall is fast. Grounding: partly grounded.
- groundwater.recharge_opportunity (opportunity): Groundwater recharge opportunity. Runoff leaves the watershed while aquifers are stressed: check dams, percolation tanks and recharge shafts can help, together with demand management. Grounding: ungrounded.
- drinking_water.scarcity (stress): Drinking water scarcity. Groundwater, the main drinking source, is under pressure and there is no reliable summer alternative. Grounding: partly grounded.
- livestock_water_scarcity (stress): Water scarcity for livestock. Many animals and little surface water in summer: herders travel far or migrate for water. Grounding: partly grounded.
- groundwater.water_balance_deficit (stress): Water use exceeds rainfall. The landscape evaporates more water than it receives as rain. Without canal water this means mining storage. Grounding: grounded.
Use describe_condition for how any of these is computed.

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

### 3. describe_condition({"condition": "drinking_water.salinity"})
Condition drinking_water.salinity: Saline groundwater (stress, grounding ungrounded).
Groundwater unsuitable for drinking or irrigation in parts of the aquifer; rainwater harvesting and piped supply matter more.
Holds when: `s_saline`
Intensity (0-100, severe at 70): `60 * s_saline + 40 * s_saline * s_low_piped_water`
Signals:
- sys_socio [system]: Socio-economic system (every MWS) — true when `True`
- s_saline [stress]: Block assessed as saline — true when `ctx.aquifer == 'saline'`
- s_low_piped_water [context]: Few households with piped water — indicator piped_water_coverage (direction low); always: fires at 0.5, severe at 0.2; uses absolute thresholds.
Gaps (parts of the rule the KG does not account for): s_low_piped_water: context piped_water_coverage not in KG; s_saline: evidence signal not linked to drinking_water.salinity (indicator unobserved)
System gate ['sys_socio']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### 4. enumerate_causes({"concept": "groundwater_storage", "hops": 2})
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

### 5. describe_condition({"condition": "groundwater.water_balance_deficit"})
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

### Indicator definitions (computed per micro-watershed over its years)
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- piped_water_coverage: Households with a piped water connection (share) = `div(anty.total_hhd_having_piped_water_connection, anty.total_hhd)`
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- irr_share: Non-kharif cropped share of cropland (share) = `mean(div(irr_ts, crop_ts))`
- double_slope_pp: Trend in double-cropped area (pp of MWS per yr) = `slope(div(dbl_ts, area)) * 100`
- ci_slope: Cropping intensity trend (per yr) = `slope(ci.cropping_intensity)`
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- et_slope: ET trend (mm/yr per yr) = `slope(hydro.et)`
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`
- soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
- aquifer_class: Aquifer class (class) = `aquifer.aquifer_class`
- n_canals: Canals intersecting MWS (count) = `canal.n`

### Context class definitions
- aquifer: saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'` (first match wins)
- canal: canal_present if `n_canals >= 1`; no_canal if `n_canals == 0` (first match wins)

### Expression language used for indicators and context classes (SEFT's):
- `hydro.delta_g`, `lulc.tree_forest_area` ...: a CoRE Stack field (dataset.field); in CoRE Lens the column is usually the field name without the dataset prefix (check the column list).
- `mean, sum, min, max, std, cv, count`: over a micro-watershed's years; `frac(cond)`: share of years where cond holds; `slope(x)`: OLS trend per year; `late(x, k)` / `early(x, k)`: mean of the last / first k years; `first`, `last`.
- `div(a, b, d)`: a / b, or d when b is 0; `nz(x)`: null as 0; `a if c else b`; comparisons and `and / or / not` as in Python.
- `ctx.aquifer == 'hard_rock'`: the micro-watershed's class in a context dimension (see context class definitions).
- Signals are graded 0 below the threshold, 0.5 at it, rising to 1 at the severe threshold; a direction 'low' signal fires when the value is at or below the threshold.

Use the grounded clarification above to decide what to compute, where (which contexts) and what result to expect. Cite the KG ids (edges like e006, indicators like dg_share) in comments where the code relies on them. Where the clarification says something cannot be measured, say so in the output instead of substituting silently.

Question: Prepare a briefing for the district water officer of Barmer on the groundwater situation, seasonal water stress patterns, and priority areas for intervention.

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
#!/usr/bin/env python3
"""
Briefing for the District Water Officer, Barmer (Rajasthan): groundwater situation, seasonal water stress,
and priority micro-watersheds (MWS) for intervention. CoRE Stack data via CoRE Lens.

KG-grounded design
  Groundwater situation
    - groundwater.over_extraction (partly grounded; e007, e042, e089, e090, e092):
        s_soge_stage (soge_stage, fires 70 / severe 100), s_gw_deficit (dg_share LOW, pooled 25th/10th pct,
        limited by -0.1/-0.2), s_dg_neg_years (dg_neg_frac HIGH, pooled 75th/90th pct);
        contexts hard rock, high CI (ci_mean 1.5/1.8), headwater, no canal & no river.
    - groundwater.water_balance_deficit (grounded; e045, e017): et_p_ratio > 1.0 (no canal) / 1.15 (canal).
    - drinking_water.salinity (ungrounded): block assessed saline; piped_water_coverage LOW (0.5 / 0.2).
    - Storage causes (enumerate_causes): extraction e007 (-), ET e009 (- where no canal), rainfall e002 (+),
      monsoon variability e003 (- hard rock only). Recharge, canal seepage, market pull: NOT measurable.
  Seasonal stress: monthly rainfall / ET / soil moisture (sub-annual hydro) and kharif -> rabi -> zaid survival of
    surface water bodies (swb) - descriptive; the KG notes given here define no seasonal threshold, so none is invented.
  Priority = max of condition intensities (0-100, severe at 70), reported per MWS and summarised per tehsil.

Assumptions: s_gw_deficit thresholds = min(pooled pct, limit) (never looser than the KG limit);
canal / river counts in 'canal_n' / 'river_n' (names uncertain); system gates need irrigation-source shares
that CoRE Stack lacks: skipped. Modelled delta_g may be biased; it is used as given.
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
    ap.add_argument("--district", default="Barmer")
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, district=args.district).mws
    st, an = view.static.df(), view.annual.df()
    require(an, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g"], "annual")
    require(st, ["mws_id", "area_ha"], "static")
    gaps = ["System gates (sys_gw_users, sys_irrigated, sys_socio) skipped: irrigation-source shares not in CoRE Stack."]

    xc = pl.col("year") - pl.col("year").mean()
    aggs = [
        pl.col("year").min().alias("y0"), pl.col("year").max().alias("y1"),
        pl.col("precipitation").mean().alias("precip_mean"),
        (pl.col("precipitation").std() / pl.col("precipitation").mean()).alias("precip_cv"),
        pl.col("delta_g").mean().alias("dg_mean"),
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),
        pl.col("delta_g").sort_by("year").tail(3).mean().alias("dg_late_mean"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),
        ((xc * (pl.col("et") - pl.col("et").mean())).sum() / (xc * xc).sum()).alias("et_slope"),
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("runoff_ratio"),
    ]
    if "cropping_intensity" in an.columns:
        aggs.append(pl.col("cropping_intensity").mean().alias("ci_mean"))
    else:
        gaps.append("cropping_intensity missing: ctx_high_ci not evaluated.")
    if "welldepth" in an.columns:
        aggs.append(pl.col("welldepth").sort_by("year").last().alias("welldepth_last"))
    swb_ok = all(c in an.columns for c in ["kharif_area", "rabi_area", "zaid_area"])
    if swb_ok:
        aggs += [pl.col("kharif_area").mean().alias("swb_kharif_ha"), pl.col("rabi_area").mean().alias("swb_rabi_ha"),
                 pl.col("zaid_area").mean().alias("swb_zaid_ha")]
    per = an.group_by("mws_id").agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    river_col = next((c for c in ["river_n", "river_present"] if c in st.columns), None)
    keep = [c for c in ["mws_id", "tehsil", "area_ha", "aquifer_class", "class_name", "soge_dev", "n_upstream",
                        canal_col, river_col, "total_hhd", "total_hhd_having_piped_water_connection"] if c and c in st.columns]
    df = per.join(st.select(keep), on="mws_id", how="left")

    soge_cls = pl.col("class_name") if "class_name" in df.columns else pl.lit(None, dtype=pl.Utf8)
    df = df.with_columns(
        aquifer=pl.when(soge_cls.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
        .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
        .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other"))
        if "aquifer_class" in df.columns else pl.lit("unknown"),
        no_canal=(pl.col(canal_col) == 0) if canal_col else pl.lit(None, dtype=pl.Boolean),
        no_river=(pl.col(river_col) == 0) if river_col else pl.lit(None, dtype=pl.Boolean),
        headwater=(pl.col("n_upstream") == 0) if "n_upstream" in df.columns else pl.lit(False),
    )
    if canal_col is None:
        gaps.append("canal column missing: canal context unknown; 'always' ET thresholds used.")
    if river_col is None:
        gaps.append("river column missing: ctx_no_river not evaluated.")
    if "soge_dev" not in df.columns:
        gaps.append("soge_dev missing: s_soge_stage cannot fire.")
        df = df.with_columns(soge_dev=pl.lit(None, dtype=pl.Float64))

    # pooled-percentile thresholds over the district (as the KG rule specifies)
    p25, p10 = df["dg_share"].quantile(0.25), df["dg_share"].quantile(0.10)
    gw_fire, gw_sev = min(p25, -0.1), min(p10, -0.2)
    n75, n90 = df["dg_neg_frac"].quantile(0.75), df["dg_neg_frac"].quantile(0.90)
    n90 = n90 if n90 > n75 else n75 + 1e-6

    canal_present = (~pl.col("no_canal")).fill_null(False)
    df = df.with_columns(
        s_soge_stage=grade(pl.col("soge_dev"), 70, 100),
        s_gw_deficit=grade(pl.col("dg_share"), gw_fire, gw_sev, "low"),
        s_dg_neg_years=grade(pl.col("dg_neg_frac"), n75, n90),
        ctx_hard_rock=(pl.col("aquifer") == "hard_rock").cast(pl.Float64),
        ctx_high_ci=grade(pl.col("ci_mean"), 1.5, 1.8) if "ci_mean" in df.columns else pl.lit(0.0),
        ctx_dry_channel=(pl.col("no_canal") & pl.col("no_river")).fill_null(False),
        s_et_excess=grade(pl.col("et_p_ratio"), pl.when(canal_present).then(1.15).otherwise(1.0),
                          pl.when(canal_present).then(1.30).otherwise(1.15)),
    )
    s, ctx = pl.col, lambda c: pl.col(c) > 0
    over = ((ctx("s_soge_stage") & (ctx("ctx_hard_rock") | ctx("ctx_high_ci") | pl.col("headwater")
                                     | pl.col("ctx_dry_channel") | ctx("s_gw_deficit") | ctx("s_dg_neg_years")))
            | (ctx("s_gw_deficit") & ctx("s_dg_neg_years")))
    df = df.with_columns(
        over_extraction=over,
        over_extraction_int=pl.when(over).then(
            100 * pl.max_horizontal(s("s_soge_stage"), pl.min_horizontal(s("s_gw_deficit"), s("s_dg_neg_years")))
            * (0.75 + 0.25 * pl.max_horizontal(s("ctx_hard_rock"), s("ctx_high_ci"), s("headwater").cast(pl.Float64)))
        ).otherwise(0.0),
        wb_deficit=ctx("s_et_excess"),
        wb_deficit_int=100 * s("s_et_excess") * (0.8 + 0.2 * s("no_canal").fill_null(False).cast(pl.Float64)),
    )
    # drinking_water.salinity (ungrounded rule)
    if {"total_hhd", "total_hhd_having_piped_water_connection"} <= set(df.columns):
        df = df.with_columns(piped_water_coverage=s("total_hhd_having_piped_water_connection") / s("total_hhd"))
        df = df.with_columns(s_low_piped=grade(s("piped_water_coverage"), 0.5, 0.2, "low"))
    else:
        gaps.append("piped-water columns missing: salinity intensity uses s_saline only.")
        df = df.with_columns(s_low_piped=pl.lit(0.0))
    saline = (s("aquifer") == "saline").cast(pl.Float64)
    df = df.with_columns(salinity=saline > 0, salinity_int=60 * saline + 40 * saline * s("s_low_piped"))
    df = df.with_columns(priority=pl.max_horizontal("over_extraction_int", "wb_deficit_int", "salinity_int"))

    pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(16); pl.Config.set_fmt_str_lengths(30)
    print("=" * 95)
    print(f"BRIEFING - District {args.district}: {df.height} micro-watersheds, data years {df['y0'].min()}-{df['y1'].max()}")
    for g in gaps:
        print("NOTE:", g)
    print("NOTE: groundwater recharge, canal seepage and market/policy pull have no indicator (not measurable).")

    print("\n1. GROUNDWATER SITUATION")
    if "class_name" in df.columns:
        print("  Block groundwater category (CGWB, share of MWS):",
              dict(df.group_by("class_name").len().sort("len", descending=True).iter_rows()))
    print(f"  Aquifer contexts: {dict(df.group_by('aquifer').len().iter_rows())}")
    print(df.select(
        pl.col("precip_mean").median().alias("rain_mm_median"), pl.col("precip_cv").median().alias("rain_cv"),
        pl.col("dg_mean").median().alias("dg_mm_yr_median"), pl.col("dg_share").median().alias("dg_share_median"),
        pl.col("dg_neg_frac").median().alias("yrs_loss_share"), pl.col("et_p_ratio").median().alias("et_p_median"),
        pl.col("soge_dev").median().alias("soge_stage_median"),
    ))
    print(f"  Thresholds used: s_gw_deficit fires at dg_share <= {gw_fire:.3f} (severe {gw_sev:.3f}); "
          f"s_dg_neg_years fires at dg_neg_frac >= {n75:.2f} (severe {n90:.2f})")
    for c, lab in [("over_extraction", "Groundwater over-extraction"), ("wb_deficit", "Water use exceeds rainfall (ET>P)"),
                   ("salinity", "Saline groundwater")]:
        n = df.filter(pl.col(c)).height
        n_sev = df.filter(pl.col(f"{c}_int") >= 70).height
        print(f"  {lab:38s}: {n:5d} MWS ({100 * n / df.height:.0f}%), severe (intensity >= 70): {n_sev}")

    print("\n  Year-by-year district picture (median over MWS):")
    print(an.group_by("year").agg(rain_mm=pl.col("precipitation").median(), et_mm=pl.col("et").median(),
                                  dg_mm=pl.col("delta_g").median(), share_mws_losing=(pl.col("delta_g") < 0).mean())
          .sort("year"))

    print("\n2. SEASONAL WATER STRESS")
    try:
        sub = view.sub_annual.df()
        need = [c for c in ["precipitation", "et", "soil_moisture"] if c in sub.columns]
        if "sub_annual_date" in sub.columns and need:
            m = sub.with_columns(month=pl.col("sub_annual_date").cast(pl.Date).dt.month())
            mon = m.group_by(["mws_id", "month"]).agg([pl.col(c).mean() for c in need]) \
                   .group_by("month").agg([pl.col(c).median() for c in need]).sort("month")
            if {"precipitation", "et"} <= set(need):
                mon = mon.with_columns(p_minus_et=pl.col("precipitation") - pl.col("et"))
            print("  Monthly climatology (district median of MWS means; units as in CoRE Stack):")
            print(mon)
            print("  Months with P - ET < 0 are deficit months: soil and groundwater must supply ET.")
        else:
            print("  sub-annual hydro columns missing; monthly pattern skipped.")
    except Exception as exc:  # sub-annual data may not be present for every AoI
        print(f"  sub-annual data unavailable ({exc}); monthly pattern skipped.")
    if swb_ok:
        t = df.select(pl.col("swb_kharif_ha").sum(), pl.col("swb_rabi_ha").sum(), pl.col("swb_zaid_ha").sum()).row(0)
        print(f"  Surface water bodies (mean ha, district total): kharif {t[0]:.0f}, rabi {t[1]:.0f}, zaid/summer {t[2]:.0f}"
              f" -> {100 * t[1] / max(t[0], 1e-9):.0f}% survives to rabi, {100 * t[2] / max(t[0], 1e-9):.0f}% to summer")
        df = df.with_columns(summer_water_frac=pl.col("swb_zaid_ha") / pl.col("swb_kharif_ha"))
    else:
        print("  swb seasonal areas missing; surface-water seasonality skipped.")

    print("\n3. PRIORITY AREAS FOR INTERVENTION")
    if "tehsil" in df.columns:
        print("  By tehsil:")
        print(df.group_by("tehsil").agg(
            n_mws=pl.len(), over_extraction_pct=100 * pl.col("over_extraction").mean(),
            et_gt_p_pct=100 * pl.col("wb_deficit").mean(), saline_pct=100 * pl.col("salinity").mean(),
            median_priority=pl.col("priority").median(), severe_mws=(pl.col("priority") >= 70).sum(),
        ).sort("median_priority", descending=True))
    cols = [c for c in ["mws_id", "tehsil", "aquifer", "priority", "over_extraction_int", "wb_deficit_int", "salinity_int",
                        "soge_dev", "dg_share", "dg_neg_frac", "et_p_ratio", "ci_mean", "runoff_ratio",
                        "summer_water_frac", "piped_water_coverage"] if c in df.columns]
    print(f"  Top {args.top} MWS by priority (max condition intensity):")
    print(df.sort("priority", descending=True).select(cols).head(args.top))
    print("  Suggested response by driver: over-extraction -> demand management + recharge where runoff_ratio is "
          "material; ET>P without canal -> crop-water budgeting (e009); saline -> rainwater harvesting / piped supply.")


if __name__ == "__main__":
    main()
```
Section 1 is the groundwater picture: CGWB block categories, median storage indicators, and how many MWS meet the over-extraction, ET>P and salinity rules. Intensity is on a 0–100 scale and counts as severe at 70 or above.
The year-by-year table shows whether storage losses (negative dg, and the share of MWS losing storage) follow the dry years.
Section 2 is the seasonal pattern. Months with negative P−ET are deficit months, and the kharif→rabi→summer surface-water survival percentages show when water bodies run dry.
Section 3 ranks tehsils and then MWS by the strongest condition. The driver columns (soge_dev, dg_share, et_p_ratio, salinity) indicate which kind of intervention fits each MWS.
The NOTE lines list missing columns and unmeasurable concepts (such as recharge) that limit the conclusions.

````

## KGLens call 1: list_conditions

Parameters (LLM): `{"text": "groundwater and water stress", "entity_type": "mws"}`

Derived diagnostic conditions (SEFT rules linked to the KG):
- drinking_water.salinity (stress): Saline groundwater. Groundwater unsuitable for drinking or irrigation in parts of the aquifer; rainwater harvesting and piped supply matter more. Grounding: ungrounded.
- groundwater.over_extraction (stress): Groundwater over-extraction. Extraction exceeds or approaches recharge. Expect well failure, deeper borewells and reduced rabi area; in hard rock the fall is fast. Grounding: partly grounded.
- groundwater.recharge_opportunity (opportunity): Groundwater recharge opportunity. Runoff leaves the watershed while aquifers are stressed: check dams, percolation tanks and recharge shafts can help, together with demand management. Grounding: ungrounded.
- drinking_water.scarcity (stress): Drinking water scarcity. Groundwater, the main drinking source, is under pressure and there is no reliable summer alternative. Grounding: partly grounded.
- livestock_water_scarcity (stress): Water scarcity for livestock. Many animals and little surface water in summer: herders travel far or migrate for water. Grounding: partly grounded.
- groundwater.water_balance_deficit (stress): Water use exceeds rainfall. The landscape evaporates more water than it receives as rain. Without canal water this means mining storage. Grounding: grounded.
Use describe_condition for how any of these is computed.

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

Parameters (LLM): `{"condition": "drinking_water.salinity"}`

Condition drinking_water.salinity: Saline groundwater (stress, grounding ungrounded).
Groundwater unsuitable for drinking or irrigation in parts of the aquifer; rainwater harvesting and piped supply matter more.
Holds when: `s_saline`
Intensity (0-100, severe at 70): `60 * s_saline + 40 * s_saline * s_low_piped_water`
Signals:
- sys_socio [system]: Socio-economic system (every MWS) — true when `True`
- s_saline [stress]: Block assessed as saline — true when `ctx.aquifer == 'saline'`
- s_low_piped_water [context]: Few households with piped water — indicator piped_water_coverage (direction low); always: fires at 0.5, severe at 0.2; uses absolute thresholds.
Gaps (parts of the rule the KG does not account for): s_low_piped_water: context piped_water_coverage not in KG; s_saline: evidence signal not linked to drinking_water.salinity (indicator unobserved)
System gate ['sys_socio']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

## KGLens call 4: enumerate_causes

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

## KGLens call 5: describe_condition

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

## Clarification sent with the KG-guided prompt

## Grounded clarification from the knowledge graph
Question: Prepare a briefing for the district water officer of Barmer on the groundwater situation, seasonal water stress patterns, and priority areas for intervention.
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. list_conditions({"text": "groundwater and water stress", "entity_type": "mws"})
Derived diagnostic conditions (SEFT rules linked to the KG):
- drinking_water.salinity (stress): Saline groundwater. Groundwater unsuitable for drinking or irrigation in parts of the aquifer; rainwater harvesting and piped supply matter more. Grounding: ungrounded.
- groundwater.over_extraction (stress): Groundwater over-extraction. Extraction exceeds or approaches recharge. Expect well failure, deeper borewells and reduced rabi area; in hard rock the fall is fast. Grounding: partly grounded.
- groundwater.recharge_opportunity (opportunity): Groundwater recharge opportunity. Runoff leaves the watershed while aquifers are stressed: check dams, percolation tanks and recharge shafts can help, together with demand management. Grounding: ungrounded.
- drinking_water.scarcity (stress): Drinking water scarcity. Groundwater, the main drinking source, is under pressure and there is no reliable summer alternative. Grounding: partly grounded.
- livestock_water_scarcity (stress): Water scarcity for livestock. Many animals and little surface water in summer: herders travel far or migrate for water. Grounding: partly grounded.
- groundwater.water_balance_deficit (stress): Water use exceeds rainfall. The landscape evaporates more water than it receives as rain. Without canal water this means mining storage. Grounding: grounded.
Use describe_condition for how any of these is computed.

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

### 3. describe_condition({"condition": "drinking_water.salinity"})
Condition drinking_water.salinity: Saline groundwater (stress, grounding ungrounded).
Groundwater unsuitable for drinking or irrigation in parts of the aquifer; rainwater harvesting and piped supply matter more.
Holds when: `s_saline`
Intensity (0-100, severe at 70): `60 * s_saline + 40 * s_saline * s_low_piped_water`
Signals:
- sys_socio [system]: Socio-economic system (every MWS) — true when `True`
- s_saline [stress]: Block assessed as saline — true when `ctx.aquifer == 'saline'`
- s_low_piped_water [context]: Few households with piped water — indicator piped_water_coverage (direction low); always: fires at 0.5, severe at 0.2; uses absolute thresholds.
Gaps (parts of the rule the KG does not account for): s_low_piped_water: context piped_water_coverage not in KG; s_saline: evidence signal not linked to drinking_water.salinity (indicator unobserved)
System gate ['sys_socio']: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.

### 4. enumerate_causes({"concept": "groundwater_storage", "hops": 2})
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

### 5. describe_condition({"condition": "groundwater.water_balance_deficit"})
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

### Indicator definitions (computed per micro-watershed over its years)
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- piped_water_coverage: Households with a piped water connection (share) = `div(anty.total_hhd_having_piped_water_connection, anty.total_hhd)`
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- irr_share: Non-kharif cropped share of cropland (share) = `mean(div(irr_ts, crop_ts))`
- double_slope_pp: Trend in double-cropped area (pp of MWS per yr) = `slope(div(dbl_ts, area)) * 100`
- ci_slope: Cropping intensity trend (per yr) = `slope(ci.cropping_intensity)`
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- et_slope: ET trend (mm/yr per yr) = `slope(hydro.et)`
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`
- soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
- aquifer_class: Aquifer class (class) = `aquifer.aquifer_class`
- n_canals: Canals intersecting MWS (count) = `canal.n`

### Context class definitions
- aquifer: saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'` (first match wins)
- canal: canal_present if `n_canals >= 1`; no_canal if `n_canals == 0` (first match wins)

### Expression language used for indicators and context classes (SEFT's):
- `hydro.delta_g`, `lulc.tree_forest_area` ...: a CoRE Stack field (dataset.field); in CoRE Lens the column is usually the field name without the dataset prefix (check the column list).
- `mean, sum, min, max, std, cv, count`: over a micro-watershed's years; `frac(cond)`: share of years where cond holds; `slope(x)`: OLS trend per year; `late(x, k)` / `early(x, k)`: mean of the last / first k years; `first`, `last`.
- `div(a, b, d)`: a / b, or d when b is 0; `nz(x)`: null as 0; `a if c else b`; comparisons and `and / or / not` as in Python.
- `ctx.aquifer == 'hard_rock'`: the micro-watershed's class in a context dimension (see context class definitions).
- Signals are graded 0 below the threshold, 0.5 at it, rising to 1 at the severe threshold; a direction 'low' signal fires when the value is at or below the threshold.
