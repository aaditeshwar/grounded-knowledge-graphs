# o5_krishna_wells_2022: Several farmers in the Krishna basin have reported that their wells dried up unusually early in 2022 despite normal rainfall. Can the CoreStack data help explain what happened?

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

Question: Several farmers in the Krishna basin have reported that their wells dried up unusually early in 2022 despite normal rainfall. Can the CoreStack data help explain what happened?

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
"""
Krishna basin: farmers report wells drying up unusually early in 2022 despite normal rainfall.
Can CoRE Stack data explain it?

Hypotheses that the data can test (each compares 2022 with each MWS's own baseline years)
 H1 Rainfall total was normal but its TIMING/INTENSITY was not (late onset, long dry spells, rain packed into
    a few months) -> more runoff, less recharge.
 H2 Recharge (delta_g) was low even though rainfall was normal: runoff ratio up, or ET up.
 H3 Demand was higher: more rabi/zaid cropping (cropping intensity, double/triple cropped area) -> more pumping
    in the dry season, so wells drop earlier.
 H4 Carry-over: the preceding year(s) left groundwater storage low (welldepth already falling).
 H5 Surface water dried earlier (less rabi/zaid surface-water area), increasing reliance on wells.

Year labels: CoRE Stack years are agricultural years. Wells that dry "early in 2022" (Mar-Jun 2022) belong to
the agricultural year that started in mid-2021, while the 2022 monsoon belongs to the year starting mid-2022.
The script therefore analyses BOTH labels (--year and --year minus 1) and the monthly series around them.

Assumptions
- precipitation, et, runoff, delta_g in mm; welldepth = cumulative delta_g (mm).
- moderate/severe = drought weeks; dry_spell = number/length of dry spells; monsoon_onset = onset date or day.
- The year column is an agricultural-year label castable to its start year.
- "Normal rainfall" = annual precipitation within +-15% of the MWS's own baseline mean.
"""
import argparse
import sys

import numpy as np
import polars as pl
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import AnomalyTsMethod


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def check(cols_avail, required, optional, label):
    miss = [c for c in required if c not in cols_avail]
    if miss:
        sys.exit(f"[{label}] missing required columns {miss}. Available: {sorted(cols_avail)}")
    absent = [c for c in optional if c not in cols_avail]
    if absent:
        print(f"  note [{label}]: optional columns not found: {absent}")
    return [c for c in optional if c in cols_avail]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Krishna")
    ap.add_argument("--year", type=int, default=2022)
    ap.add_argument("--baseline", type=int, nargs=2, default=None, help="baseline years, default: 5 years before")
    args = ap.parse_args()

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_float_precision(2)

    AoI.register(MWSEntity)
    view = AoI(args.data, basin_name=args.basin).mws
    s_r, a_r, sub_r = view.static, view.annual, view.sub_annual
    check(s_r.columns, ["mws_id", "area_ha"], [], "static")
    core = ["mws_id", "year", "precipitation", "et", "runoff", "delta_g", "welldepth"]
    opt = check(a_r.columns, core, ["precipitation_kharif", "monsoon_onset", "dry_spell", "moderate", "severe",
                                    "cropping_intensity", "doubly_cropped_area", "triply_cropped_area",
                                    "single_non_kharif_cropped_area", "kharif_area", "rabi_area", "zaid_area"], "annual")
    s_opt = [c for c in ["district", "aquifer_class", "class_name"] if c in s_r.columns]

    static = s_r.df().select("mws_id", "area_ha", *s_opt)
    a = year_as_int(a_r.df())
    years = sorted(a["year"].unique().to_list())
    targets = [y for y in (args.year - 1, args.year) if y in years]
    if not targets:
        sys.exit(f"Neither {args.year - 1} nor {args.year} in data years {years}")
    b0, b1 = args.baseline or (min(targets) - 5, min(targets) - 1)
    b0 = max(b0, years[0])
    print(f"{args.basin}: {static.height:,} MWS | data years {years[0]}-{years[-1]} | "
          f"targets {targets} | baseline {b0}-{b1}")

    a = a.with_columns((pl.col("runoff") / pl.col("precipitation")).alias("runoff_ratio"),
                       (pl.col("delta_g") / pl.col("precipitation")).alias("recharge_ratio"))
    if {"kharif_area", "zaid_area"} <= set(opt):
        a = a.with_columns((pl.col("zaid_area") / pl.col("kharif_area")).alias("zaid_sw_retention"))
    if {"kharif_area", "rabi_area"} <= set(opt):
        a = a.with_columns((pl.col("rabi_area") / pl.col("kharif_area")).alias("rabi_sw_retention"))

    vars_ = ["precipitation", "et", "runoff", "delta_g", "runoff_ratio", "recharge_ratio"] + \
        [c for c in ["precipitation_kharif", "monsoon_onset", "dry_spell", "moderate", "severe",
                     "cropping_intensity", "doubly_cropped_area", "single_non_kharif_cropped_area",
                     "rabi_sw_retention", "zaid_sw_retention"] if c in a.columns]
    # monsoon_onset may be a date: convert to day-of-year so it can be compared
    if "monsoon_onset" in a.columns and a.schema["monsoon_onset"] in (pl.Date, pl.Datetime):
        a = a.with_columns(pl.col("monsoon_onset").dt.ordinal_day())
    elif "monsoon_onset" in a.columns and a.schema["monsoon_onset"] in (pl.Utf8, pl.String):
        a = a.with_columns(pl.col("monsoon_onset").str.to_date(strict=False).dt.ordinal_day())

    base = a.filter(pl.col("year").is_between(b0, b1)).group_by("mws_id").agg(
        *[pl.col(v).mean().alias(f"{v}_base") for v in vars_],
        *[pl.col(v).std().alias(f"{v}_sd") for v in vars_],
    )

    for ty in targets:
        print("\n" + "=" * 90 + f"\nAGRICULTURAL YEAR LABEL {ty} vs baseline {b0}-{b1}\n" + "=" * 90)
        t = a.filter(pl.col("year") == ty).join(base, on="mws_id", how="inner")
        t = t.with_columns(
            ((pl.col("precipitation") / pl.col("precipitation_base") - 1).abs() <= 0.15).alias("normal_rain"))
        print(f"MWS with normal rainfall (within +-15% of own baseline): {t['normal_rain'].sum()} of {t.height} "
              f"({t['normal_rain'].mean():.0%})")

        # H1-H5: median change vs baseline, for all MWS and for normal-rain MWS
        rows = []
        for v in vars_:
            for grp, sub in [("all", t), ("normal_rain", t.filter(pl.col("normal_rain")))]:
                d = (sub[v] - sub[f"{v}_base"]).drop_nulls()
                z = ((sub[v] - sub[f"{v}_base"]) / sub[f"{v}_sd"]).drop_nulls().drop_nans()
                rows.append({"variable": v, "group": grp, "median_target": sub[v].median(),
                             "median_baseline": sub[f"{v}_base"].median(), "median_change": d.median(),
                             "median_z": z.median(), "share_mws_increase": (d > 0).mean()})
        print(pl.DataFrame(rows).pivot(on="group", index="variable",
                                       values=["median_change", "median_z", "share_mws_increase"]))

        # Key test for "normal rain, less water": recharge in normal-rain MWS
        nr = t.filter(pl.col("normal_rain"))
        if nr.height:
            share_low = ((nr["delta_g"] - nr["delta_g_base"]) < -nr["delta_g_sd"].fill_null(0)).mean()
            print(f"\nNormal-rain MWS whose delta_g was more than 1 SD below baseline: {share_low:.0%}")
            corr_cols = [c for c in ["runoff_ratio", "et", "cropping_intensity", "single_non_kharif_cropped_area",
                                     "dry_spell", "monsoon_onset", "zaid_sw_retention"] if c in nr.columns]
            print("Spearman, across normal-rain MWS, of (change in delta_g) with (change in driver):")
            dd = nr.with_columns((pl.col("delta_g") - pl.col("delta_g_base")).alias("d_dG"),
                                 *[(pl.col(c) - pl.col(f"{c}_base")).alias(f"d_{c}") for c in corr_cols])
            for c in corr_cols:
                x = dd.select(pl.col("d_dG").rank(), pl.col(f"d_{c}").rank()).drop_nulls().drop_nans()
                if x.height >= 20:
                    r = np.corrcoef(x["d_dG"].to_numpy(), x[f"d_{c}"].to_numpy())[0, 1]
                    print(f"  d_{c:32s} rho={r:+.3f} (n={x.height})")

    # H4 carry-over: storage trajectory (area-weighted basin mean of welldepth relative to baseline start)
    print("\n" + "=" * 90 + "\nH4. Groundwater storage trajectory (basin, area-weighted)\n" + "=" * 90)
    ww = a.join(static.select("mws_id", "area_ha"), on="mws_id").group_by("year").agg(
        *[((pl.col(c) * pl.col("area_ha")).sum() / pl.col("area_ha").sum()).alias(c)
          for c in ["precipitation", "delta_g", "welldepth"]]).sort("year")
    print(ww)

    # CoRE Lens anomaly scores: delta_g in target years vs each MWS's own baseline (robust MAD)
    an = a_r.stats.anomaly("delta_g", mode="timeseries", method=AnomalyTsMethod.MAD,
                           baseline=(b0, b1), target_years=(min(targets), max(targets)), threshold=2.0).df()
    if "anomaly_score" in an.columns:
        an = year_as_int(an) if "year" in an.columns else an
        print("\nCoRE Lens MAD anomaly of delta_g (score <= -2 = unusually low recharge):")
        print(an.group_by(*(["year"] if "year" in an.columns else [])).agg(
            pl.len().alias("n"), (pl.col("anomaly_score") <= -2).mean().alias("share_strong_negative"),
            pl.col("anomaly_score").median()))

    # H1 timing: monthly rainfall, ET and soil moisture around the target years vs baseline months
    sub_cols = [c for c in ["precipitation", "et", "soil_moisture"] if c in sub_r.columns]
    if sub_cols and "sub_annual_date" in sub_r.columns:
        print("\n" + "=" * 90 + "\nH1. Monthly timing: basin mean per month, target window vs baseline\n" + "=" * 90)
        ym = sub_r.aggregate(*[pl.col(c).sum() if c != "soil_moisture" else pl.col(c).mean() for c in sub_cols],
                             by="year_month").df()
        ycol = "year_month"
        if ym.schema[ycol] in (pl.Utf8, pl.String):
            ym = ym.with_columns(pl.col(ycol).str.to_date("%Y-%m", strict=False).alias("ym_date"))
        else:
            ym = ym.with_columns(pl.col(ycol).cast(pl.Date, strict=False).alias("ym_date"))
        ym = ym.with_columns(pl.col("ym_date").dt.year().alias("cal_year"), pl.col("ym_date").dt.month().alias("month"))
        basin_m = ym.group_by("cal_year", "month").agg(*[pl.col(c).mean() for c in sub_cols])
        clim = basin_m.filter(pl.col("cal_year").is_between(b0, b1 + 1)).group_by("month") \
            .agg(*[pl.col(c).mean().alias(f"{c}_clim") for c in sub_cols])
        win = basin_m.filter(pl.col("cal_year").is_between(min(targets), max(targets) + 1)) \
            .join(clim, on="month").sort("cal_year", "month")
        win = win.with_columns(*[(pl.col(c) - pl.col(f"{c}_clim")).alias(f"{c}_anom") for c in sub_cols])
        print(win.select("cal_year", "month", *sub_cols, *[f"{c}_anom" for c in sub_cols]))
        print("(Look for: post-monsoon rain deficit (Sep-Nov), high ET in Jan-May, soil moisture falling earlier.)")


if __name__ == "__main__":
    main()
```

For each candidate year label, the pivot table shows how each variable differed from each MWS's own baseline (median change, median z-score, share of MWS that increased), for all MWS and for MWS with normal rainfall.
The explanation is supported if, in normal-rain MWS, delta_g (recharge) was clearly below baseline while runoff_ratio, ET, dry spells, late monsoon onset or dry-season cropping rose; the Spearman list shows which drivers go with the recharge drop.
The H4 table shows whether storage was already low going into the year (carry-over from earlier years); the monthly anomaly table checks whether rain came at the wrong time (e.g. a weak post-monsoon followed by high dry-season ET).
Agricultural-year labels matter: wells drying in Mar-Jun 2022 belong to the year that started in 2021, so read both blocks.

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

Question: Several farmers in the Krishna basin have reported that their wells dried up unusually early in 2022 despite normal rainfall. Can the CoreStack data help explain what happened?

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
    "concept": "well_failure",
    "hops": 3
   },
   "why": "Lists what makes wells dry up (extraction, low recharge, dry spells, cropping) with signs, contexts and indicators, to build candidate explanations."
  },
  {
   "type": "explain_link",
   "params": {
    "source": "rainfall",
    "target": "well_failure",
    "max_hops": 4
   },
   "why": "Shows the paths from rainfall to well failure, so the analysis can test whether rainfall timing (not total) or recharge explains failure despite normal totals."
  },
  {
   "type": "find_confounders",
   "params": {
    "source": "rainfall",
    "target": "well_failure",
    "hops": 2
   },
   "why": "Identifies non-rainfall causes (extraction, cropping intensity, borewell deepening) with indicators to check in 2022."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "well_failure"
   },
   "why": "Gives the indicator or nearest proxies for wells drying, since well status may not be directly observed in CoRE Stack."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "dry_spell"
   },
   "why": "Specifies how dry spells are measured, to check intra-season rainfall distribution in a year with normal total rainfall."
  }
 ],
 "notes": "Farmer reports and specific well locations are not in the KG; the code must select Krishna basin micro-watersheds and compare 2022 against prior years."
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
Question: Several farmers in the Krishna basin have reported that their wells dried up unusually early in 2022 despite normal rainfall. Can the CoreStack data help explain what happened?
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. enumerate_causes({"concept": "well_failure", "hops": 3})
Causes of Well failure (well_failure) in the KG, up to 3 causal edges away.
Well failure itself is measured by no indicator in the KG.

Hop 1 (direct causes):
- e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock] — Falling water levels dry out dug wells and push drilling deeper. Groundwater storage is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
- e054: Groundwater over-extraction --(+)--> Well failure [mechanism]. Groundwater over-extraction is measured by no indicator; it is diagnosed by the derived rule groundwater.over_extraction (describe_condition gives its signals and thresholds).

Hop 2 (further causes):
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation] — Draft in excess of recharge lowers storage. Groundwater extraction is measured by irr_share (o017, sign +).
- e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal] — Sustained ET above rainfall without canal import must come from stored water. Evapotranspiration is measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- e042: Groundwater storage --(-)--> Groundwater over-extraction [definitional] — Defines the stress. Groundwater storage is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
- e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] — Recharge fills groundwater storage. Groundwater recharge is measured by no indicator in the KG.

Hop 3 (further causes):
- e002: Rainfall --(+)--> Groundwater recharge [mechanism] — Monsoon rainfall is the main source of recharge. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] — Below-normal years give little recharge; in hard rock, storage cannot carry over between years. Monsoon variability is measured by precip_cv (o003, sign +).
- e005: Market and policy pull toward water-intensive and cash crops --(+)--> Groundwater extraction [mechanism] — Remunerative water-intensive crops and flat-rate power encourage pumping. Market and policy pull toward water-intensive and cash crops is measured by no indicator in the KG.
- e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal] — Where no canal exists, a second crop is irrigated from wells and borewells. Cropping intensity is measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).
- e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism] — Irrigation raises evapotranspiration above what rainfall alone supports. Groundwater extraction is measured by irr_share (o017, sign +).
- e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present] — Seepage from canals and fields recharges groundwater. Canal and field seepage is measured by no indicator in the KG.
- e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present] — Imported water lets ET exceed local rainfall. Canal irrigation applied is measured by et_p_ratio (o023, sign +).
- e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] — Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested. Tree and forest cover is measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).

Net sign of each cause on Well failure (product of edge signs along the path; unclear if any edge is):
- Groundwater storage: - via e010
- Groundwater over-extraction: + via e054
- Groundwater extraction: + via e007 > e010
- Evapotranspiration: + via e009 > e010
- Groundwater recharge: - via e088 > e010
- Market and policy pull toward water-intensive and cash crops: + via e005 > e007 > e010
- Cropping intensity: + via e006 > e007 > e010
- Canal irrigation applied: + via e017 > e009 > e010
- Rainfall: - via e002 > e088 > e010
- Monsoon variability: + via e003 > e088 > e010
- Canal and field seepage: - via e015 > e088 > e010
- Tree and forest cover: unclear via e027 > e088 > e010

Not measurable with CoRE Stack data (no indicator): well_failure, groundwater_recharge, market_policy_pull, canal_seepage.

6 edges hold only in some contexts (aquifer, canal); test them only in micro-watersheds of that class.

### 2. explain_link({"source": "rainfall", "target": "well_failure", "max_hops": 4})
Causal paths between Rainfall (rainfall) and Well failure (well_failure), up to 4 edges.

Paths from source to target:
- net sign -: e002: Rainfall --(+)--> Groundwater recharge [mechanism] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] ; e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock]
- net sign -: e002: Rainfall --(+)--> Groundwater recharge [mechanism] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] ; e042: Groundwater storage --(-)--> Groundwater over-extraction [definitional] ; e054: Groundwater over-extraction --(+)--> Well failure [mechanism]
- net sign unclear: e093: Rainfall --(unclear)--> Monsoon variability [structural] ; e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] ; e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock]

Edges on these paths, with mechanisms:
- e002: Monsoon rainfall is the main source of recharge.
- e088: Recharge fills groundwater storage.
- e010: Falling water levels dry out dug wells and push drilling deeper.
- e042: Defines the stress.
- e054: (no mechanism text)
- e093: variability(rainfall) is derived from rainfall.
- e003: Below-normal years give little recharge; in hard rock, storage cannot carry over between years.

How each concept on the paths is measured:
- Rainfall (rainfall): precip_mean (o001, sign +), rain_norm (o002, sign +)
- Groundwater recharge (groundwater_recharge): no indicator in the KG
- Groundwater storage (groundwater_storage): dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more
- Well failure (well_failure): no indicator in the KG
- Groundwater over-extraction (groundwater.over_extraction): no indicator; it is diagnosed by the derived rule groundwater.over_extraction (describe_condition gives its signals and thresholds)
- Monsoon variability (rainfall_variability): precip_cv (o003, sign +)
Accumulation edges (e088) link a flow to the CHANGE in a stock: compare the flow with the stock's trend, not its level.
Contexts these edges depend on: aquifer. Estimate the relationship within each class, not pooled.
Edges with unclear sign (e093): the data can be evidence about them, not a test of them.

### 3. find_confounders({"source": "rainfall", "target": "well_failure", "hops": 2})
Other causes of Well failure (well_failure) within 2 edges that do not pass through Rainfall (rainfall).
Control for the measurable ones, or stratify by the contexts they need:
- Groundwater extraction (groundwater_extraction), hop 2: e007: Groundwater extraction --(-)--> Groundwater storage [accumulation]. Measured by irr_share (o017, sign +).
- Evapotranspiration (evapotranspiration), hop 2: e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal]. Measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
Contexts to stratify by: aquifer, canal.

### 4. how_to_measure({"concept": "well_failure"})
How Well failure (well_failure) is observed in CoRE Stack data.
It has no indicator. It can only be read through measurable neighbours:
- set by its drivers (upstream; a proxy for the input, not the flow itself):
  - Groundwater storage (groundwater_storage, via e010): dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
  - Groundwater storage (groundwater_storage, via e010): dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
  - Groundwater storage (groundwater_storage, via e010): dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
  - Groundwater storage (groundwater_storage, via e010): dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`

### 5. how_to_measure({"concept": "dry_spell"})
How Dry spell (dry_spell) is observed in CoRE Stack data.
- dry_spell_mean: Dry-spell weeks (mean) (weeks/yr) = `mean(drought.dry_spell)`; observation edge o004, sign + (an increase in the concept shows as an increase), scale native.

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
- dry_spell_mean: Dry-spell weeks (mean) (weeks/yr) = `mean(drought.dry_spell)`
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

Question: Several farmers in the Krishna basin have reported that their wells dried up unusually early in 2022 despite normal rainfall. Can the CoreStack data help explain what happened?

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
#!/usr/bin/env python3
"""
Krishna basin: wells dried unusually early in 2022 despite normal rainfall. What does CoRE Stack show?

KG-grounded reasoning
  - Well failure has NO indicator. It is read through its driver groundwater storage (e010, holds only in
    HARD ROCK; how_to_measure: dg_mean, dg_late_mean, dg_share, dg_neg_frac) and via over-extraction (e054).
  - Paths from rainfall (explain_link): e002 (+) -> recharge -> e088 (+) storage -> e010 (-) well failure.
    e088 is an ACCUMULATION edge: compare the year's flows with the CHANGE in storage, and remember the
    storage level entering 2022 is the sum of earlier years (antecedent deficit).
  - Rival causes that do not go through rainfall (find_confounders): extraction (e007; irr_share, cropping
    intensity via e006 where no canal) and ET (e009; et_p_ratio, where no canal).
  - Rainfall TIMING matters even when the total is normal: dry spells (dry_spell_mean, o004) and monsoon
    variability (e003, hard rock only).
  - Estimate within aquifer x canal classes, not pooled.
  Hypotheses checked, each per context:
    H0 rainfall really was normal (precip within +-20% of the MWS baseline);
    H1 antecedent storage deficit: delta_g negative over the preceding years;
    H2 the year's storage change was unusually negative despite normal rain (anomaly vs own baseline);
    H3 demand rose: ET / ET-P ratio and cropping intensity (non-kharif share) above baseline (e007, e008, e009);
    H4 poor rainfall distribution: more dry-spell weeks, low kharif share, late onset.

Assumptions: CoRE annual 'year' is the agricultural-year label. "Early in 2022" could fall in agricultural year
labelled 2021 (summer 2022 after monsoon 2021) or 2022 (monsoon 2022 onward); --years analyses both, default
2021 and 2022. Baseline = all earlier years. canal column 'canal_n' (uncertain). Well depth ('welldepth') is
reported if present but it is modelled, not farmer observation.
"""
import argparse
import sys

import polars as pl

from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import AnomalyTsMethod


def require(df, cols, label):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        sys.exit(f"ERROR [{label}]: missing column(s) {miss}. Available: {sorted(df.columns)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Krishna")
    ap.add_argument("--years", nargs="+", type=int, default=[2021, 2022], help="agricultural-year labels to examine")
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, basin_name=args.basin).mws
    st, an_res = view.static.df(), view.annual
    an = an_res.df()
    require(an, ["mws_id", "year", "precipitation", "et", "delta_g"], "annual")
    require(st, ["mws_id"], "static")
    notes = ["Well failure has no indicator in CoRE Stack/KG: it is inferred from modelled groundwater storage (delta_g).",
             "Groundwater recharge and market/policy pull are not measurable (no indicator)."]

    cc = ["single_kharif_cropped_area", "single_non_kharif_cropped_area", "doubly_cropped_area", "triply_cropped_area"]
    if all(c in an.columns for c in cc):
        irr = pl.col(cc[1]) + pl.col(cc[2]) + pl.col(cc[3])
        an = an.with_columns(irr_share=irr / (irr + pl.col(cc[0])))            # o017 extraction proxy
    else:
        notes.append("cropped-area columns missing: irr_share (extraction proxy) not computed.")
    an = an.with_columns(et_p=pl.col("et") / pl.col("precipitation"),
                         dr_ms=(pl.col("moderate") + pl.col("severe")) if {"moderate", "severe"} <= set(an.columns) else pl.lit(None))
    if "precipitation_kharif" in an.columns:
        an = an.with_columns(kharif_share=pl.col("precipitation_kharif") / pl.col("precipitation"))

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    soge_cls = pl.col("class_name") if "class_name" in st.columns else pl.lit(None, dtype=pl.Utf8)
    ctx = st.select(["mws_id"]).with_columns(
        aquifer=(pl.when(soge_cls.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
                 .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
                 .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other")))
        if "aquifer_class" in st.columns else pl.lit("unknown"),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
    )
    if canal_col is None: notes.append("canal column missing: cannot separate e009 (no_canal) from e017 (canal).")
    if "aquifer_class" not in st.columns: notes.append("aquifer_class missing: e010 (hard rock only) cannot be isolated.")

    metrics = [c for c in ["precipitation", "et", "et_p", "delta_g", "irr_share", "cropping_intensity", "dry_spell",
                           "dr_ms", "kharif_share", "monsoon_onset", "welldepth"] if c in an.columns]

    pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(20)
    all_years = sorted(an["year"].unique().drop_nulls().to_list())
    print("=" * 100)
    print(f"Basin {args.basin}: {an['mws_id'].n_unique()} MWS, years {all_years[0]}-{all_years[-1]}")
    for n in notes: print("NOTE:", n)

    print("\n[0] Basin median by year (context for the target years)")
    print(an.group_by("year").agg([pl.col(c).median() for c in metrics] + [(pl.col("delta_g") < 0).mean().alias("share_losing")])
          .sort("year"))

    for ty in args.years:
        if ty not in all_years:
            print(f"\nYear {ty} not in data; skipped."); continue
        base = an.filter(pl.col("year") < ty)
        if base["year"].n_unique() < 3:
            print(f"\nYear {ty}: fewer than 3 baseline years; skipped."); continue
        b = base.group_by("mws_id").agg(
            [pl.col(c).mean().alias(f"{c}_base") for c in metrics]
            + [pl.col(c).std().alias(f"{c}_sd") for c in ["delta_g", "et", "precipitation"]]
            + [pl.col("delta_g").sort_by("year").tail(3).sum().alias("dg_prev3_sum"),          # H1 antecedent
               (pl.col("delta_g") < 0).mean().alias("dg_neg_frac")]                           # o034
        )
        t = an.filter(pl.col("year") == ty).select(["mws_id"] + metrics)
        d = t.join(b, on="mws_id").join(ctx, on="mws_id", how="left").with_columns(
            rain_anom_pct=100 * (pl.col("precipitation") / pl.col("precipitation_base") - 1),
            dg_z=(pl.col("delta_g") - pl.col("delta_g_base")) / pl.col("delta_g_sd"),
            et_anom_pct=100 * (pl.col("et") / pl.col("et_base") - 1),
        ).with_columns(normal_rain=pl.col("rain_anom_pct").abs() <= 20)

        print("\n" + "=" * 100)
        print(f"TARGET agricultural year {ty} (baseline {all_years[0]}-{ty - 1})")
        print(f"H0 normal rainfall (+-20% of own baseline): {100 * d['normal_rain'].mean():.0f}% of MWS; "
              f"median anomaly {d['rain_anom_pct'].median():+.1f}%")
        nd = d.filter(pl.col("normal_rain"))
        print(f"Analysis restricted to the {nd.height} MWS with normal rainfall, by aquifer x canal "
              "(e010 holds in hard rock; e009 only where no canal):")
        agg = [pl.len().alias("n"),
               pl.col("rain_anom_pct").median().alias("rain_anom%"),
               (pl.col("dg_prev3_sum") < 0).mean().alias("H1_prior3y_deficit_share"),
               pl.col("dg_prev3_sum").median().alias("H1_prior3y_dg_mm"),
               pl.col("delta_g").median().alias("dg_mm"),
               pl.col("dg_z").median().alias("H2_dg_z"),
               (pl.col("dg_z") < -1).mean().alias("H2_share_dg_z<-1"),
               pl.col("et_anom_pct").median().alias("H3_et_anom%"),
               (pl.col("et_p") - pl.col("et_p_base")).median().alias("H3_d_et_p")]
        if "irr_share" in metrics:
            agg.append((pl.col("irr_share") - pl.col("irr_share_base")).median().alias("H3_d_irr_share"))
        if "cropping_intensity" in metrics:
            agg.append((pl.col("cropping_intensity") - pl.col("cropping_intensity_base")).median().alias("H3_d_ci"))
        if "dry_spell" in metrics:
            agg.append((pl.col("dry_spell") - pl.col("dry_spell_base")).median().alias("H4_d_dry_spell_wk"))
        if "kharif_share" in metrics:
            agg.append((pl.col("kharif_share") - pl.col("kharif_share_base")).median().alias("H4_d_kharif_share"))
        if "monsoon_onset" in metrics:
            agg.append((pl.col("monsoon_onset") - pl.col("monsoon_onset_base")).median().alias("H4_d_onset"))
        if "welldepth" in metrics:
            agg.append((pl.col("welldepth") - pl.col("welldepth_base")).median().alias("d_welldepth"))
        print(nd.group_by(["aquifer", "canal"]).agg(agg).sort(["aquifer", "canal"]))

        # Which explanation dominates among normal-rain MWS that lost storage abnormally?
        bad = nd.filter(pl.col("dg_z") < -1)
        if bad.height:
            flags = bad.with_columns(
                antecedent=pl.col("dg_prev3_sum") < 0,
                demand=(pl.col("et_anom_pct") > 10) | ((pl.col("irr_share") - pl.col("irr_share_base")) > 0.05
                                                       if "irr_share" in metrics else pl.lit(False)),
                timing=((pl.col("dry_spell") - pl.col("dry_spell_base")) >= 1) if "dry_spell" in metrics else pl.lit(False),
            )
            print(f"Among {bad.height} normal-rain MWS with abnormal storage loss (dg_z < -1), share showing each factor:")
            print(flags.group_by("aquifer").agg(n=pl.len(), antecedent_deficit=pl.col("antecedent").mean(),
                                                demand_rise=pl.col("demand").mean(), rain_timing=pl.col("timing").mean()))

        # Cross-check with the CoRE Lens anomaly detector (timeseries MAD against each MWS's own baseline)
        try:
            anom = an_res.stats.anomaly("delta_g", mode="timeseries", method=AnomalyTsMethod.MAD,
                                        baseline=(all_years[0], ty - 1), target_years=(ty, ty), threshold=2.0)
            ad = anom.df() if hasattr(anom, "df") else anom
            if "anomaly_score" in ad.columns:
                print(f"CoRE Lens MAD anomaly on delta_g in {ty}: median score {ad['anomaly_score'].median():.2f}; "
                      f"share |score|>2: {(ad['anomaly_score'].abs() > 2).mean():.2f}")
        except Exception as exc:
            print(f"(CoRE Lens anomaly check skipped: {exc})")

    print("\n[5] Within-season rainfall distribution (sub-annual), months of 2021-2022 vs climatology")
    try:
        sub = view.sub_annual.df()
        if {"sub_annual_date", "precipitation"} <= set(sub.columns):
            vals = [c for c in ["precipitation", "et", "soil_moisture"] if c in sub.columns]
            s = sub.with_columns(dt=pl.col("sub_annual_date").cast(pl.Date)).with_columns(
                yr=pl.col("dt").dt.year(), mo=pl.col("dt").dt.month())
            clim = s.filter(pl.col("yr") < 2021).group_by("mo").agg([pl.col(v).median().alias(f"{v}_clim") for v in vals])
            recent = s.filter(pl.col("yr").is_in([2021, 2022])).group_by(["yr", "mo"]).agg([pl.col(v).median() for v in vals])
            print(recent.join(clim, on="mo").sort(["yr", "mo"]))
            print("  Normal annual totals can hide a monsoon that ended early or fell in a few heavy events "
                  "(more runoff, less recharge, e002); compare Sep-Nov rain and soil moisture with climatology.")
    except Exception as exc:
        print(f"  sub-annual data unavailable ({exc})")

    print("\nInterpretation guide: H1 (prior deficit) + normal rain => storage started low (accumulation, e088); "
          "H3 => extraction/ET outpaced recharge (e007/e009, no-canal MWS); H4 => rain timing cut recharge. "
          "Expect the clearest signal in hard rock (e010, e003).")


if __name__ == "__main__":
    main()
```
[0] gives the basin-wide yearly context. In each TARGET block, first check H0: did most MWS really get normal rainfall?
In the aquifer x canal table, H1_prior3y_dg_mm < 0 means storage entered the year already depleted. H2_dg_z < 0 means the year's storage change was worse than usual. H3 columns > 0 mean water demand (ET, irrigated share, cropping intensity) was higher than the baseline. H4 columns show changes in rainfall timing (more dry-spell weeks, later onset, a lower kharif share).
The flags table shows which explanation is most common among the normal-rain MWS that lost unusually much storage. Hard-rock rows matter most for well failure (e010).
Both 2021 and 2022 are analysed because the agricultural-year label for "early 2022" is ambiguous. Well failure itself is never observed; it is inferred from modelled storage.

````

## KGLens call 1: enumerate_causes

Parameters (LLM): `{"concept": "well_failure", "hops": 3}`

Causes of Well failure (well_failure) in the KG, up to 3 causal edges away.
Well failure itself is measured by no indicator in the KG.

Hop 1 (direct causes):
- e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock] — Falling water levels dry out dug wells and push drilling deeper. Groundwater storage is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
- e054: Groundwater over-extraction --(+)--> Well failure [mechanism]. Groundwater over-extraction is measured by no indicator; it is diagnosed by the derived rule groundwater.over_extraction (describe_condition gives its signals and thresholds).

Hop 2 (further causes):
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation] — Draft in excess of recharge lowers storage. Groundwater extraction is measured by irr_share (o017, sign +).
- e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal] — Sustained ET above rainfall without canal import must come from stored water. Evapotranspiration is measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- e042: Groundwater storage --(-)--> Groundwater over-extraction [definitional] — Defines the stress. Groundwater storage is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
- e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] — Recharge fills groundwater storage. Groundwater recharge is measured by no indicator in the KG.

Hop 3 (further causes):
- e002: Rainfall --(+)--> Groundwater recharge [mechanism] — Monsoon rainfall is the main source of recharge. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] — Below-normal years give little recharge; in hard rock, storage cannot carry over between years. Monsoon variability is measured by precip_cv (o003, sign +).
- e005: Market and policy pull toward water-intensive and cash crops --(+)--> Groundwater extraction [mechanism] — Remunerative water-intensive crops and flat-rate power encourage pumping. Market and policy pull toward water-intensive and cash crops is measured by no indicator in the KG.
- e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal] — Where no canal exists, a second crop is irrigated from wells and borewells. Cropping intensity is measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).
- e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism] — Irrigation raises evapotranspiration above what rainfall alone supports. Groundwater extraction is measured by irr_share (o017, sign +).
- e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present] — Seepage from canals and fields recharges groundwater. Canal and field seepage is measured by no indicator in the KG.
- e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present] — Imported water lets ET exceed local rainfall. Canal irrigation applied is measured by et_p_ratio (o023, sign +).
- e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] — Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested. Tree and forest cover is measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).

Net sign of each cause on Well failure (product of edge signs along the path; unclear if any edge is):
- Groundwater storage: - via e010
- Groundwater over-extraction: + via e054
- Groundwater extraction: + via e007 > e010
- Evapotranspiration: + via e009 > e010
- Groundwater recharge: - via e088 > e010
- Market and policy pull toward water-intensive and cash crops: + via e005 > e007 > e010
- Cropping intensity: + via e006 > e007 > e010
- Canal irrigation applied: + via e017 > e009 > e010
- Rainfall: - via e002 > e088 > e010
- Monsoon variability: + via e003 > e088 > e010
- Canal and field seepage: - via e015 > e088 > e010
- Tree and forest cover: unclear via e027 > e088 > e010

Not measurable with CoRE Stack data (no indicator): well_failure, groundwater_recharge, market_policy_pull, canal_seepage.

6 edges hold only in some contexts (aquifer, canal); test them only in micro-watersheds of that class.

## KGLens call 2: explain_link

Parameters (LLM): `{"source": "rainfall", "target": "well_failure", "max_hops": 4}`

Causal paths between Rainfall (rainfall) and Well failure (well_failure), up to 4 edges.

Paths from source to target:
- net sign -: e002: Rainfall --(+)--> Groundwater recharge [mechanism] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] ; e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock]
- net sign -: e002: Rainfall --(+)--> Groundwater recharge [mechanism] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] ; e042: Groundwater storage --(-)--> Groundwater over-extraction [definitional] ; e054: Groundwater over-extraction --(+)--> Well failure [mechanism]
- net sign unclear: e093: Rainfall --(unclear)--> Monsoon variability [structural] ; e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] ; e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock]

Edges on these paths, with mechanisms:
- e002: Monsoon rainfall is the main source of recharge.
- e088: Recharge fills groundwater storage.
- e010: Falling water levels dry out dug wells and push drilling deeper.
- e042: Defines the stress.
- e054: (no mechanism text)
- e093: variability(rainfall) is derived from rainfall.
- e003: Below-normal years give little recharge; in hard rock, storage cannot carry over between years.

How each concept on the paths is measured:
- Rainfall (rainfall): precip_mean (o001, sign +), rain_norm (o002, sign +)
- Groundwater recharge (groundwater_recharge): no indicator in the KG
- Groundwater storage (groundwater_storage): dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more
- Well failure (well_failure): no indicator in the KG
- Groundwater over-extraction (groundwater.over_extraction): no indicator; it is diagnosed by the derived rule groundwater.over_extraction (describe_condition gives its signals and thresholds)
- Monsoon variability (rainfall_variability): precip_cv (o003, sign +)
Accumulation edges (e088) link a flow to the CHANGE in a stock: compare the flow with the stock's trend, not its level.
Contexts these edges depend on: aquifer. Estimate the relationship within each class, not pooled.
Edges with unclear sign (e093): the data can be evidence about them, not a test of them.

## KGLens call 3: find_confounders

Parameters (LLM): `{"source": "rainfall", "target": "well_failure", "hops": 2}`

Other causes of Well failure (well_failure) within 2 edges that do not pass through Rainfall (rainfall).
Control for the measurable ones, or stratify by the contexts they need:
- Groundwater extraction (groundwater_extraction), hop 2: e007: Groundwater extraction --(-)--> Groundwater storage [accumulation]. Measured by irr_share (o017, sign +).
- Evapotranspiration (evapotranspiration), hop 2: e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal]. Measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
Contexts to stratify by: aquifer, canal.

## KGLens call 4: how_to_measure

Parameters (LLM): `{"concept": "well_failure"}`

How Well failure (well_failure) is observed in CoRE Stack data.
It has no indicator. It can only be read through measurable neighbours:
- set by its drivers (upstream; a proxy for the input, not the flow itself):
  - Groundwater storage (groundwater_storage, via e010): dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
  - Groundwater storage (groundwater_storage, via e010): dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
  - Groundwater storage (groundwater_storage, via e010): dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
  - Groundwater storage (groundwater_storage, via e010): dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`

## KGLens call 5: how_to_measure

Parameters (LLM): `{"concept": "dry_spell"}`

How Dry spell (dry_spell) is observed in CoRE Stack data.
- dry_spell_mean: Dry-spell weeks (mean) (weeks/yr) = `mean(drought.dry_spell)`; observation edge o004, sign + (an increase in the concept shows as an increase), scale native.

## Clarification sent with the KG-guided prompt

## Grounded clarification from the knowledge graph
Question: Several farmers in the Krishna basin have reported that their wells dried up unusually early in 2022 despite normal rainfall. Can the CoreStack data help explain what happened?
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. enumerate_causes({"concept": "well_failure", "hops": 3})
Causes of Well failure (well_failure) in the KG, up to 3 causal edges away.
Well failure itself is measured by no indicator in the KG.

Hop 1 (direct causes):
- e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock] — Falling water levels dry out dug wells and push drilling deeper. Groundwater storage is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
- e054: Groundwater over-extraction --(+)--> Well failure [mechanism]. Groundwater over-extraction is measured by no indicator; it is diagnosed by the derived rule groundwater.over_extraction (describe_condition gives its signals and thresholds).

Hop 2 (further causes):
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation] — Draft in excess of recharge lowers storage. Groundwater extraction is measured by irr_share (o017, sign +).
- e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal] — Sustained ET above rainfall without canal import must come from stored water. Evapotranspiration is measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- e042: Groundwater storage --(-)--> Groundwater over-extraction [definitional] — Defines the stress. Groundwater storage is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
- e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] — Recharge fills groundwater storage. Groundwater recharge is measured by no indicator in the KG.

Hop 3 (further causes):
- e002: Rainfall --(+)--> Groundwater recharge [mechanism] — Monsoon rainfall is the main source of recharge. Rainfall is measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] — Below-normal years give little recharge; in hard rock, storage cannot carry over between years. Monsoon variability is measured by precip_cv (o003, sign +).
- e005: Market and policy pull toward water-intensive and cash crops --(+)--> Groundwater extraction [mechanism] — Remunerative water-intensive crops and flat-rate power encourage pumping. Market and policy pull toward water-intensive and cash crops is measured by no indicator in the KG.
- e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal] — Where no canal exists, a second crop is irrigated from wells and borewells. Cropping intensity is measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).
- e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism] — Irrigation raises evapotranspiration above what rainfall alone supports. Groundwater extraction is measured by irr_share (o017, sign +).
- e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present] — Seepage from canals and fields recharges groundwater. Canal and field seepage is measured by no indicator in the KG.
- e017: Canal irrigation applied --(+)--> Evapotranspiration [mechanism; holds only where canal = canal_present] — Imported water lets ET exceed local rainfall. Canal irrigation applied is measured by et_p_ratio (o023, sign +).
- e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] — Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested. Tree and forest cover is measured by f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +).

Net sign of each cause on Well failure (product of edge signs along the path; unclear if any edge is):
- Groundwater storage: - via e010
- Groundwater over-extraction: + via e054
- Groundwater extraction: + via e007 > e010
- Evapotranspiration: + via e009 > e010
- Groundwater recharge: - via e088 > e010
- Market and policy pull toward water-intensive and cash crops: + via e005 > e007 > e010
- Cropping intensity: + via e006 > e007 > e010
- Canal irrigation applied: + via e017 > e009 > e010
- Rainfall: - via e002 > e088 > e010
- Monsoon variability: + via e003 > e088 > e010
- Canal and field seepage: - via e015 > e088 > e010
- Tree and forest cover: unclear via e027 > e088 > e010

Not measurable with CoRE Stack data (no indicator): well_failure, groundwater_recharge, market_policy_pull, canal_seepage.

6 edges hold only in some contexts (aquifer, canal); test them only in micro-watersheds of that class.

### 2. explain_link({"source": "rainfall", "target": "well_failure", "max_hops": 4})
Causal paths between Rainfall (rainfall) and Well failure (well_failure), up to 4 edges.

Paths from source to target:
- net sign -: e002: Rainfall --(+)--> Groundwater recharge [mechanism] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] ; e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock]
- net sign -: e002: Rainfall --(+)--> Groundwater recharge [mechanism] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] ; e042: Groundwater storage --(-)--> Groundwater over-extraction [definitional] ; e054: Groundwater over-extraction --(+)--> Well failure [mechanism]
- net sign unclear: e093: Rainfall --(unclear)--> Monsoon variability [structural] ; e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation] ; e010: Groundwater storage --(-)--> Well failure [mechanism; holds only where aquifer = hard_rock]

Edges on these paths, with mechanisms:
- e002: Monsoon rainfall is the main source of recharge.
- e088: Recharge fills groundwater storage.
- e010: Falling water levels dry out dug wells and push drilling deeper.
- e042: Defines the stress.
- e054: (no mechanism text)
- e093: variability(rainfall) is derived from rainfall.
- e003: Below-normal years give little recharge; in hard rock, storage cannot carry over between years.

How each concept on the paths is measured:
- Rainfall (rainfall): precip_mean (o001, sign +), rain_norm (o002, sign +)
- Groundwater recharge (groundwater_recharge): no indicator in the KG
- Groundwater storage (groundwater_storage): dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more
- Well failure (well_failure): no indicator in the KG
- Groundwater over-extraction (groundwater.over_extraction): no indicator; it is diagnosed by the derived rule groundwater.over_extraction (describe_condition gives its signals and thresholds)
- Monsoon variability (rainfall_variability): precip_cv (o003, sign +)
Accumulation edges (e088) link a flow to the CHANGE in a stock: compare the flow with the stock's trend, not its level.
Contexts these edges depend on: aquifer. Estimate the relationship within each class, not pooled.
Edges with unclear sign (e093): the data can be evidence about them, not a test of them.

### 3. find_confounders({"source": "rainfall", "target": "well_failure", "hops": 2})
Other causes of Well failure (well_failure) within 2 edges that do not pass through Rainfall (rainfall).
Control for the measurable ones, or stratify by the contexts they need:
- Groundwater extraction (groundwater_extraction), hop 2: e007: Groundwater extraction --(-)--> Groundwater storage [accumulation]. Measured by irr_share (o017, sign +).
- Evapotranspiration (evapotranspiration), hop 2: e009: Evapotranspiration --(-)--> Groundwater storage [mechanism; holds only where canal = no_canal]. Measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
Contexts to stratify by: aquifer, canal.

### 4. how_to_measure({"concept": "well_failure"})
How Well failure (well_failure) is observed in CoRE Stack data.
It has no indicator. It can only be read through measurable neighbours:
- set by its drivers (upstream; a proxy for the input, not the flow itself):
  - Groundwater storage (groundwater_storage, via e010): dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
  - Groundwater storage (groundwater_storage, via e010): dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
  - Groundwater storage (groundwater_storage, via e010): dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
  - Groundwater storage (groundwater_storage, via e010): dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`

### 5. how_to_measure({"concept": "dry_spell"})
How Dry spell (dry_spell) is observed in CoRE Stack data.
- dry_spell_mean: Dry-spell weeks (mean) (weeks/yr) = `mean(drought.dry_spell)`; observation edge o004, sign + (an increase in the concept shows as an increase), scale native.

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
- dry_spell_mean: Dry-spell weeks (mean) (weeks/yr) = `mean(drought.dry_spell)`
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
