# o3_krishna_godavari_health: Compare the hydrological health of the Krishna and Godavari basins over the last decade. Which basin is under more stress and why?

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

Question: Compare the hydrological health of the Krishna and Godavari basins over the last decade. Which basin is under more stress and why?

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
"""
Hydrological health of the Krishna and Godavari basins over the last decade: which is under more stress, and why?

Indicators per micro-watershed (MWS), then summarised per basin
  Supply      : precipitation (mm/yr) and its trend
  Use / loss  : ET/P (share of rain evaporated), runoff/P
  Groundwater : mean delta_g (mm/yr), share of deficit years, welldepth trend (mm/yr), CGWB stage of extraction
  Surface water: share of kharif surface-water extent still present in rabi / zaid
  Drought     : mean moderate+severe drought weeks per year
  Demand      : cropping intensity and its trend
A basin is "more stressed" if most indicators are worse. The "why" is explored by comparing the drivers
(rainfall, ET/P, cropping intensity, aquifer type) and by checking whether basin differences in groundwater
trend persist within the same aquifer class and rainfall band.

Assumptions
- precipitation, et, runoff, delta_g in mm/yr; welldepth = cumulative delta_g (mm): negative slope = depletion.
- swb seasonal areas in ha. moderate/severe = weeks in drought. Year = agricultural-year label (start year).
- "Last decade" = the 10 most recent years in the data (--years).
"""
import argparse
import sys

import numpy as np
import polars as pl
from scipy import stats as ss
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod

BASINS = ["Krishna", "Godavari"]


def require(cols_avail, cols, label):
    missing = [c for c in cols if c not in cols_avail]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(cols_avail)}")


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def ols(col):
    x, y = pl.col("year").cast(pl.Float64), pl.col(col)
    m = y.is_not_null()
    xm, ym = x.filter(m), y.filter(m)
    return (((xm - xm.mean()) * (ym - ym.mean())).sum() / ((xm - xm.mean()) ** 2).sum()).alias(f"{col}_trend")


def load(data_root, basin, n_years):
    view = AoI(data_root, basin_name=basin).mws
    s_r, a_r = view.static, view.annual
    require(s_r.columns, ["mws_id", "area_ha"], f"{basin} static")
    require(a_r.columns, ["mws_id", "year", "precipitation", "et", "runoff", "delta_g", "welldepth"], f"{basin} annual")
    opt = [c for c in ["moderate", "severe", "kharif_area", "rabi_area", "zaid_area", "cropping_intensity"]
           if c in a_r.columns]
    missing = {"moderate", "severe", "kharif_area", "rabi_area", "zaid_area", "cropping_intensity"} - set(opt)
    if missing:
        print(f"  note [{basin}]: optional columns not found: {sorted(missing)}")
    s_opt = [c for c in ["aquifer_class", "class_name", "soge_dev", "state"] if c in s_r.columns]

    static = s_r.df().select("mws_id", "area_ha", *s_opt)
    a = year_as_int(a_r.df())
    last = a["year"].max()
    first = max(a["year"].min(), last - n_years + 1)
    a = a.filter(pl.col("year").is_between(first, last))

    # cross-check: CoRE Lens TREND for welldepth over the same window
    lens = a_r.stats.change("welldepth", first, last, method=ChangeMethod.TREND).df() \
        .select("mws_id", pl.col("slope").alias("gw_trend_mm_yr"))

    agg = [
        pl.col("precipitation").mean().alias("P_mm"), ols("precipitation"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("ET_over_P"),
        (pl.col("runoff").sum() / pl.col("precipitation").sum()).alias("Q_over_P"),
        pl.col("delta_g").mean().alias("dG_mm"),
        (pl.col("delta_g") < 0).mean().alias("share_deficit_years"),
    ]
    if {"moderate", "severe"} <= set(opt):
        agg.append((pl.col("moderate").fill_null(0) + pl.col("severe").fill_null(0)).mean().alias("drought_weeks"))
    if {"kharif_area", "rabi_area"} <= set(opt):
        agg.append((pl.col("rabi_area").sum() / pl.col("kharif_area").sum()).alias("rabi_sw_retention"))
    if {"kharif_area", "zaid_area"} <= set(opt):
        agg.append((pl.col("zaid_area").sum() / pl.col("kharif_area").sum()).alias("zaid_sw_retention"))
    if "cropping_intensity" in opt:
        agg += [pl.col("cropping_intensity").mean().alias("CI"), ols("cropping_intensity")]

    per_mws = a.group_by("mws_id").agg(agg).join(lens, on="mws_id", how="left") \
        .join(static, on="mws_id", how="left").with_columns(pl.lit(basin).alias("basin"))
    yearly = a.join(static.select("mws_id", "area_ha"), on="mws_id").group_by("year").agg(
        *[((pl.col(c) * pl.col("area_ha")).sum() / pl.col("area_ha").sum()).alias(c)
          for c in ["precipitation", "et", "runoff", "delta_g"]],
        (pl.col("delta_g") < 0).mean().alias("share_mws_deficit"),
    ).with_columns(pl.lit(basin).alias("basin")).sort("year")
    return per_mws, yearly, (first, last)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--years", type=int, default=10)
    args = ap.parse_args()

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(60)
    pl.Config.set_float_precision(3)

    AoI.register(MWSEntity)
    per, yr = [], []
    for b in BASINS:
        p, y, (f, l) = load(args.data, b, args.years)
        print(f"{b}: {p.height:,} MWS, {p['area_ha'].sum():,.0f} ha, years {f}-{l}")
        per.append(p)
        yr.append(y)
    mws = pl.concat(per, how="diagonal_relaxed")
    yearly = pl.concat(yr, how="diagonal_relaxed")

    # Direction: True if a HIGHER value means MORE stress
    indicators = {
        "P_mm": False, "precipitation_trend": False, "ET_over_P": True, "Q_over_P": None,
        "dG_mm": False, "share_deficit_years": True, "gw_trend_mm_yr": False,
        "drought_weeks": True, "rabi_sw_retention": False, "zaid_sw_retention": False,
        "CI": True, "cropping_intensity_trend": True, "soge_dev": True,
    }
    indicators = {k: v for k, v in indicators.items() if k in mws.columns}

    print("\n=== 1. Indicator comparison (per-MWS medians; Mann-Whitney test between basins) ===")
    rows = []
    for ind, worse_high in indicators.items():
        k = mws.filter(pl.col("basin") == "Krishna")[ind].drop_nulls().to_numpy()
        g = mws.filter(pl.col("basin") == "Godavari")[ind].drop_nulls().to_numpy()
        k, g = k[np.isfinite(k)], g[np.isfinite(g)]
        if len(k) < 5 or len(g) < 5:
            continue
        p = ss.mannwhitneyu(k, g).pvalue
        mk, mg = float(np.median(k)), float(np.median(g))
        worse = "-" if worse_high is None or mk == mg else (
            "Krishna" if (mk > mg) == worse_high else "Godavari")
        # effect size: rank-biserial correlation
        u = ss.mannwhitneyu(k, g).statistic
        rows.append({"indicator": ind, "Krishna_median": mk, "Godavari_median": mg,
                     "effect_rank_biserial": 2 * u / (len(k) * len(g)) - 1, "p": p,
                     "more_stressed": worse})
    comp = pl.DataFrame(rows)
    print(comp)
    tally = comp.filter(pl.col("more_stressed") != "-").group_by("more_stressed").len()
    print("\nIndicators on which each basin is worse:")
    print(tally)

    print("\n=== 2. Share of MWS with falling groundwater storage, and CGWB category mix ===")
    print(mws.group_by("basin").agg(pl.len().alias("n_mws"),
                                    (pl.col("gw_trend_mm_yr") < 0).mean().alias("share_gw_falling"),
                                    (pl.col("dG_mm") < 0).mean().alias("share_mean_dG_negative")))
    if "class_name" in mws.columns:
        print(mws.group_by("basin", "class_name").agg(pl.col("area_ha").sum())
              .with_columns((pl.col("area_ha") / pl.col("area_ha").sum().over("basin")).alias("share_area"))
              .sort("basin", "class_name"))

    print("\n=== 3. Basin water balance per year (area-weighted, mm) ===")
    print(yearly.pivot(on="basin", index="year", values=["precipitation", "et", "delta_g"]).sort("year"))

    # --- 4. Why? Compare drivers, and compare like with like ------------------------------------
    print("\n=== 4. Why: is the difference in groundwater trend explained by rainfall, aquifer or cropping? ===")
    if "aquifer_class" in mws.columns:
        print("Aquifer class mix (share of MWS):")
        print(mws.group_by("basin", "aquifer_class").len()
              .with_columns((pl.col("len") / pl.col("len").sum().over("basin")).alias("share")).sort("basin", "aquifer_class"))
    banded = mws.with_columns(pl.col("P_mm").qcut(4, labels=["P_q1 dry", "P_q2", "P_q3", "P_q4 wet"],
                                                  allow_duplicates=True).alias("rain_band"))
    keys = ["rain_band"] + (["aquifer_class"] if "aquifer_class" in mws.columns else [])
    strat = banded.group_by(*keys, "basin").agg(pl.len().alias("n"), pl.col("gw_trend_mm_yr").median(),
                                                pl.col("ET_over_P").median(),
                                                *([pl.col("CI").median()] if "CI" in mws.columns else []))
    print("\nGroundwater trend within the same rainfall band (and aquifer class): if the gap between basins persists,")
    print("rainfall/geology alone does not explain it.")
    print(strat.filter(pl.col("n") >= 20).pivot(on="basin", index=keys, values="gw_trend_mm_yr").sort(keys))

    # Simple multivariable model: gw trend ~ basin + rainfall + ET/P + CI (+ aquifer dummies)
    xcols = [c for c in ["P_mm", "precipitation_trend", "ET_over_P", "CI", "cropping_intensity_trend"] if c in mws.columns]
    d = mws.select("gw_trend_mm_yr", "basin", *xcols, *(["aquifer_class"] if "aquifer_class" in mws.columns else [])).drop_nulls()
    d = d.filter(pl.all_horizontal([pl.col(c).is_finite() for c in ["gw_trend_mm_yr", *xcols]]))
    X = [np.ones(d.height), (d["basin"] == "Krishna").cast(pl.Float64).to_numpy()]
    names = ["intercept", "is_Krishna"]
    for c in xcols:
        v = d[c].to_numpy().astype(float)
        X.append((v - v.mean()) / (v.std() or 1))
        names.append(f"z_{c}")
    if "aquifer_class" in d.columns:
        for cls in d["aquifer_class"].unique().to_list()[1:]:
            X.append((d["aquifer_class"] == cls).cast(pl.Float64).to_numpy())
            names.append(f"aq_{cls}")
    X = np.column_stack(X)
    yv = d["gw_trend_mm_yr"].to_numpy().astype(float)
    beta, *_ = np.linalg.lstsq(X, yv, rcond=None)
    resid = yv - X @ beta
    dof = max(1, len(yv) - X.shape[1])
    se = np.sqrt(np.diag(np.linalg.pinv(X.T @ X)) * (resid @ resid) / dof)
    print("\nOLS: groundwater trend (mm/yr) ~ basin + drivers (standardised). "
          "Compare is_Krishna with the raw median gap in section 1:")
    print(pl.DataFrame({"term": names, "coef": beta, "se": se, "t": beta / se}))


if __name__ == "__main__":
    main()
```

Section 1 is the verdict table: for each indicator it gives the two basin medians, an effect size (rank-biserial; near 0 means no real difference) and which basin is worse; the tally counts the indicators on which each basin is worse.
Sections 2-3 show how widespread groundwater decline is and how the basin water balance varied year by year (dry years show up in both basins).
Section 4 explains the difference: if the Krishna-Godavari gap in groundwater trend remains within the same rainfall band and aquifer class, and is_Krishna stays large in the OLS, then demand (ET/P, cropping intensity) rather than rainfall is the more likely cause.
With large n, p-values will be tiny; base the conclusion on the medians and effect sizes.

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

Question: Compare the hydrological health of the Krishna and Godavari basins over the last decade. Which basin is under more stress and why?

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
    "text": "hydrological stress",
    "entity_type": "mws"
   },
   "why": "Lists the stress conditions that together define hydrological health, so stress can be compared consistently across both basins."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.water_balance_deficit"
   },
   "why": "Gives the indicators and thresholds for water use exceeding rainfall, a central metric for basin-level stress."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.over_extraction"
   },
   "why": "Defines groundwater over-extraction diagnosis, another core stress metric to compute per basin over time."
  },
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "groundwater_storage",
    "hops": 2
   },
   "why": "Lists drivers of groundwater change (rainfall, extraction, cropping, canals) with indicators, needed to explain why one basin is more stressed."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["rainfall", "aquifer", "canal", "gw_category"]
   },
   "why": "Defines contexts so the basin comparison can account for differences in rainfall regime, aquifer type and canal coverage."
  }
 ],
 "notes": "Basin boundaries and the decade time window are not in the KG; the code must assign micro-watersheds to Krishna or Godavari and compute trends."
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
Question: Compare the hydrological health of the Krishna and Godavari basins over the last decade. Which basin is under more stress and why?
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. list_conditions({"text": "hydrological stress", "entity_type": "mws"})
Derived diagnostic conditions (SEFT rules linked to the KG):
- productivity.declining_intensity (stress): Cropping intensity declining. Fewer crops per year or less land cropped; often the visible end of water or soil stress. Grounding: ungrounded.
- drought.kharif_drought (stress): Recurrent kharif drought. Kharif crops repeatedly face moisture stress. Expect yield loss, re-sowing and reliance on crop insurance and relief. Grounding: partly grounded.
- multidimensional_vulnerability (stress): Multi-sector vulnerability. Several kinds of disadvantage overlap. Raises the priority of any other stress in the MWS; check eligibility for SC/ST, housing, livelihood and financial inclusion programmes. Grounding: partly grounded.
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

### 3. describe_condition({"condition": "groundwater.over_extraction"})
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

### 5. describe_contexts({"dimensions": ["rainfall", "aquifer", "canal", "gw_category"]})
Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- gw_category (Groundwater assessment category (block, CGWB)): over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')`
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

### Indicator definitions (computed per micro-watershed over its years)
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- irr_share: Non-kharif cropped share of cropland (share) = `mean(div(irr_ts, crop_ts))`
- double_slope_pp: Trend in double-cropped area (pp of MWS per yr) = `slope(div(dbl_ts, area)) * 100`
- ci_slope: Cropping intensity trend (per yr) = `slope(ci.cropping_intensity)`
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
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
- gw_category: over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')` (first match wins)
- canal: canal_present if `n_canals >= 1`; no_canal if `n_canals == 0` (first match wins)

### Expression language used for indicators and context classes (SEFT's):
- `hydro.delta_g`, `lulc.tree_forest_area` ...: a CoRE Stack field (dataset.field); in CoRE Lens the column is usually the field name without the dataset prefix (check the column list).
- `mean, sum, min, max, std, cv, count`: over a micro-watershed's years; `frac(cond)`: share of years where cond holds; `slope(x)`: OLS trend per year; `late(x, k)` / `early(x, k)`: mean of the last / first k years; `first`, `last`.
- `div(a, b, d)`: a / b, or d when b is 0; `nz(x)`: null as 0; `a if c else b`; comparisons and `and / or / not` as in Python.
- `ctx.aquifer == 'hard_rock'`: the micro-watershed's class in a context dimension (see context class definitions).
- Signals are graded 0 below the threshold, 0.5 at it, rising to 1 at the severe threshold; a direction 'low' signal fires when the value is at or below the threshold.

Use the grounded clarification above to decide what to compute, where (which contexts) and what result to expect. Cite the KG ids (edges like e006, indicators like dg_share) in comments where the code relies on them. Where the clarification says something cannot be measured, say so in the output instead of substituting silently.

Question: Compare the hydrological health of the Krishna and Godavari basins over the last decade. Which basin is under more stress and why?

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
#!/usr/bin/env python3
"""
Krishna vs Godavari: hydrological health over the last decade. Which basin is under more stress, and why?

KG-grounded design
  Stress = derived SEFT conditions, evaluated per micro-watershed (MWS) and compared between basins:
    - groundwater.water_balance_deficit (grounded; e045, e017): et_p_ratio HIGH; fires 1.0 / severe 1.15,
      or 1.15 / 1.3 where canal_present (imported water lets ET exceed rain without mining storage).
    - groundwater.over_extraction (partly grounded; e007, e042, e089, e090, e092): soge_stage (70/100),
      dg_share LOW (pooled 25th/10th pct, limited by -0.1/-0.2), dg_neg_frac HIGH (pooled 75th/90th pct),
      contexts hard rock, high CI (ci_mean 1.5/1.8), headwater, no canal & no river.
  "Why" = drivers of groundwater storage from enumerate_causes, compared between basins IN THEIR CONTEXTS:
    rainfall (e002 +; precip_mean, rain_norm), monsoon variability (e003 -, hard rock only; precip_cv),
    extraction via cropping intensity (e006 -> e007, no_canal only; ci_mean, ci_slope, irr_share),
    ET (e009 -, no_canal only; et_p_ratio, et_slope), canal irrigation (e017). Tree cover (e027) is unclear.
  Not measurable (no indicator): groundwater recharge, canal seepage, market/policy pull.
  Pooled-percentile thresholds are computed on BOTH basins together so the comparison is fair.

Assumptions: "last decade" = the last 10 agricultural years present; canal/river columns 'canal_n'/'river_n'
(names uncertain); system gates (irrigation-source shares) skipped; cropping-share columns as listed.
"""
import argparse
import sys

import numpy as np
import polars as pl
from scipy import stats as sps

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


def load_basin(data, basin):
    view = AoI(data, basin_name=basin).mws
    st, an = view.static.df(), view.annual.df()
    require(an, ["mws_id", "year", "precipitation", "et", "delta_g"], f"{basin} annual")
    require(st, ["mws_id", "area_ha", "rain_factor"], f"{basin} static")
    return st.with_columns(basin=pl.lit(basin)), an.with_columns(basin=pl.lit(basin))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basins", nargs=2, default=["Krishna", "Godavari"])
    args = ap.parse_args()

    AoI.register(MWSEntity)
    parts = [load_basin(args.data, b) for b in args.basins]
    st = pl.concat([p[0] for p in parts], how="diagonal_relaxed")
    an = pl.concat([p[1] for p in parts], how="diagonal_relaxed")
    years = sorted(an["year"].unique().drop_nulls().to_list())[-10:]
    an = an.filter(pl.col("year").is_in(years))
    notes = ["System gates (sys_irrigated, sys_gw_users) skipped: irrigation-source shares not in CoRE Stack."]

    xc = pl.col("year") - pl.col("year").mean()
    slope = lambda e: (xc * (e - e.mean())).sum() / (xc * xc).sum()
    aggs = [
        pl.col("precipitation").mean().alias("precip_mean"),
        (pl.col("precipitation").std() / pl.col("precipitation").mean()).alias("precip_cv"),
        pl.col("delta_g").mean().alias("dg_mean"),
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),
        pl.col("delta_g").sort_by("year").tail(3).mean().alias("dg_late_mean"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),
        slope(pl.col("et")).alias("et_slope"),
    ]
    if "cropping_intensity" in an.columns:
        aggs += [pl.col("cropping_intensity").mean().alias("ci_mean"), slope(pl.col("cropping_intensity")).alias("ci_slope")]
    else:
        notes.append("cropping_intensity missing: ci drivers and ctx_high_ci skipped.")
    cc = ["single_kharif_cropped_area", "single_non_kharif_cropped_area", "doubly_cropped_area", "triply_cropped_area"]
    if all(c in an.columns for c in cc):
        irr = pl.col(cc[1]) + pl.col(cc[2]) + pl.col(cc[3])
        aggs.append((irr / (irr + pl.col(cc[0]))).mean().alias("irr_share"))
    if "tree_forest_area" in an.columns:
        aggs.append(pl.col("tree_forest_area").mean().alias("tree_ha"))
    per = an.group_by(["basin", "mws_id"]).agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    river_col = next((c for c in ["river_n", "river_present"] if c in st.columns), None)
    keep = [c for c in ["mws_id", "area_ha", "rain_factor", "aquifer_class", "class_name", "soge_dev", "n_upstream",
                        canal_col, river_col] if c and c in st.columns]
    df = per.join(st.select(keep).unique("mws_id"), on="mws_id", how="left")
    if "tree_ha" in df.columns:
        df = df.with_columns(f_forest=pl.col("tree_ha") / pl.col("area_ha"))
    soge_cls = pl.col("class_name") if "class_name" in df.columns else pl.lit(None, dtype=pl.Utf8)
    df = df.with_columns(
        rain_norm=pl.col("precip_mean") * pl.col("rain_factor"),
        aquifer=pl.when(soge_cls.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
        .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
        .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other"))
        if "aquifer_class" in df.columns else pl.lit("unknown"),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
        gw_category=soge_cls.str.replace_all("-", " ").str.to_lowercase(),
        headwater=(pl.col("n_upstream") == 0) if "n_upstream" in df.columns else pl.lit(False),
        no_river=(pl.col(river_col) == 0) if river_col else pl.lit(False),
    ).with_columns(
        rainfall=pl.when(pl.col("rain_norm") < 900).then(pl.lit("semi_arid"))
        .when(pl.col("rain_norm") < 1300).then(pl.lit("dry_subhumid")).otherwise(pl.lit("humid")),
    )
    if canal_col is None: notes.append("canal column missing: canal context unknown; 'always' ET thresholds used.")
    if river_col is None: notes.append("river column missing: ctx_no_river treated as false.")
    if "soge_dev" not in df.columns:
        notes.append("soge_dev missing: s_soge_stage cannot fire."); df = df.with_columns(soge_dev=pl.lit(None, dtype=pl.Float64))

    # ---- conditions (pooled percentiles over both basins) ----
    gw_fire, gw_sev = min(df["dg_share"].quantile(0.25), -0.1), min(df["dg_share"].quantile(0.10), -0.2)
    n_fire, n_sev = df["dg_neg_frac"].quantile(0.75), max(df["dg_neg_frac"].quantile(0.90), df["dg_neg_frac"].quantile(0.75) + 1e-6)
    cp = pl.col("canal") == "canal_present"
    df = df.with_columns(
        s_et_excess=grade(pl.col("et_p_ratio"), pl.when(cp).then(1.15).otherwise(1.0), pl.when(cp).then(1.3).otherwise(1.15)),
        s_soge_stage=grade(pl.col("soge_dev"), 70, 100),
        s_gw_deficit=grade(pl.col("dg_share"), gw_fire, gw_sev, "low"),
        s_dg_neg_years=grade(pl.col("dg_neg_frac"), n_fire, n_sev),
        ctx_high_ci=grade(pl.col("ci_mean"), 1.5, 1.8) if "ci_mean" in df.columns else pl.lit(0.0),
        ctx_hard_rock=(pl.col("aquifer") == "hard_rock").cast(pl.Float64),
    )
    p = lambda c: pl.col(c) > 0
    over = ((p("s_soge_stage") & (p("ctx_hard_rock") | p("ctx_high_ci") | pl.col("headwater")
                                   | ((pl.col("canal") == "no_canal") & pl.col("no_river")) | p("s_gw_deficit") | p("s_dg_neg_years")))
            | (p("s_gw_deficit") & p("s_dg_neg_years")))
    df = df.with_columns(
        wb_deficit=p("s_et_excess"),
        wb_deficit_int=100 * pl.col("s_et_excess") * (0.8 + 0.2 * (pl.col("canal") == "no_canal").cast(pl.Float64)),
        over_extraction=over,
        over_extraction_int=pl.when(over).then(100 * pl.max_horizontal(
            pl.col("s_soge_stage"), pl.min_horizontal("s_gw_deficit", "s_dg_neg_years"))
            * (0.75 + 0.25 * pl.max_horizontal("ctx_hard_rock", "ctx_high_ci", pl.col("headwater").cast(pl.Float64)))).otherwise(0.0),
    ).with_columns(stress_int=pl.max_horizontal("wb_deficit_int", "over_extraction_int"))

    pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(16)
    print("=" * 95)
    print(f"{args.basins[0]} vs {args.basins[1]}, years {years[0]}-{years[-1]}; MWS: "
          f"{dict(df.group_by('basin').len().iter_rows())}")
    for n in notes: print("NOTE:", n)
    print("NOT MEASURABLE (no KG indicator): groundwater recharge, canal seepage, market/policy pull.")
    print(f"Pooled thresholds: dg_share <= {gw_fire:.3f} (severe {gw_sev:.3f}); dg_neg_frac >= {n_fire:.2f} (severe {n_sev:.2f})")

    print("\n[1] Stress conditions by basin (area-weighted shares use MWS area)")
    print(df.group_by("basin").agg(
        n=pl.len(),
        wb_deficit_pct=100 * pl.col("wb_deficit").mean(),
        over_extraction_pct=100 * pl.col("over_extraction").mean(),
        over_extraction_area_pct=100 * (pl.col("over_extraction") * pl.col("area_ha")).sum() / pl.col("area_ha").sum(),
        severe_any_pct=100 * (pl.col("stress_int") >= 70).mean(),
        stress_int_mean=pl.col("stress_int").mean(),
    ).sort("basin"))
    a, b = (df.filter(pl.col("basin") == x)["stress_int"].to_numpy() for x in args.basins)
    u = sps.mannwhitneyu(a, b)
    print(f"  Mann-Whitney on stress intensity: p={u.pvalue:.2g}")

    print("\n[2] Health indicators by basin (medians)")
    ind = [c for c in ["precip_mean", "rain_norm", "precip_cv", "dg_mean", "dg_share", "dg_neg_frac", "dg_late_mean",
                       "et_p_ratio", "et_slope", "ci_mean", "ci_slope", "irr_share", "soge_dev", "f_forest"] if c in df.columns]
    print(df.group_by("basin").agg([pl.col(c).median() for c in ind]).sort("basin"))
    if "gw_category" in df.columns:
        print("  CGWB block categories (% of MWS):")
        print(df.group_by(["basin", "gw_category"]).len().with_columns(
            pct=100 * pl.col("len") / pl.col("len").sum().over("basin")).sort(["basin", "pct"], descending=[False, True]))

    print("\n[3] Trend over the decade: median delta_g, ET and share of MWS losing storage per year")
    print(an.group_by(["basin", "year"]).agg(rain=pl.col("precipitation").median(), et=pl.col("et").median(),
                                             dg=pl.col("delta_g").median(), losing=(pl.col("delta_g") < 0).mean())
          .pivot(on="basin", index="year", values=["rain", "dg", "losing"]).sort("year"))

    print("\n[4] WHY: compare drivers within the contexts where each KG edge holds")
    ctx_tab = df.group_by(["basin", "aquifer", "canal"]).len().with_columns(pct=100 * pl.col("len") / pl.col("len").sum().over("basin"))
    print("  context mix:"); print(ctx_tab.sort(["basin", "pct"], descending=[False, True]))
    drivers = [
        ("e002 rainfall (+)", "precip_mean", None),
        ("e003 monsoon variability (-) [hard rock]", "precip_cv", pl.col("aquifer") == "hard_rock"),
        ("e006>e007 cropping intensity (-) [no canal]", "ci_mean", pl.col("canal") == "no_canal"),
        ("e009 ET/P (-) [no canal]", "et_p_ratio", pl.col("canal") == "no_canal"),
        ("e017 ET/P with canal (raises ET, not storage loss)", "et_p_ratio", pl.col("canal") == "canal_present"),
    ]
    for label, col, cond in drivers:
        if col not in df.columns: continue
        sub = df.filter(cond) if cond is not None else df
        rows = []
        for bsn in args.basins:
            s = sub.filter(pl.col("basin") == bsn).drop_nulls([col, "dg_share"])
            rho = sps.spearmanr(s[col], s["dg_share"])[0] if s.height > 10 else np.nan
            rows.append(f"{bsn}: median {s[col].median() if s.height else float('nan'):.3f}, rho(dg_share)={rho:+.2f}, n={s.height}")
        print(f"  {label:50s} | " + " | ".join(rows))
    print("  Expected KG signs on storage: rainfall +, variability - (hard rock), cropping intensity - (no canal), ET/P - (no canal).")

    print("\n[5] Verdict inputs")
    summ = df.group_by("basin").agg(stress=pl.col("stress_int").mean(), dg_share=pl.col("dg_share").median()).sort("stress", descending=True)
    worse = summ["basin"][0]
    print(f"  Higher mean stress intensity: {worse}. Read [4] for which drivers differ in the relevant contexts.")


if __name__ == "__main__":
    main()
```
[1] gives the headline comparison: the share of MWS (and of area) meeting each KG stress rule and the mean stress intensity (0–100, severe at 70 or above). The Mann-Whitney p-value says whether the difference between the basins is more than noise.
[2] and [3] show which basin is drier or has been losing storage and adding ET over the decade.
[4] explains the "why". For each driver it compares the basins only in the context where the KG edge holds, for example cropping intensity in no-canal MWS and rainfall variability in hard rock. A larger driver value combined with a rho of the expected sign points to that mechanism.
Recharge is not measured. The over-extraction thresholds use percentiles pooled over both basins, so the classification is comparable between them.

````

## KGLens call 1: list_conditions

Parameters (LLM): `{"text": "hydrological stress", "entity_type": "mws"}`

Derived diagnostic conditions (SEFT rules linked to the KG):
- productivity.declining_intensity (stress): Cropping intensity declining. Fewer crops per year or less land cropped; often the visible end of water or soil stress. Grounding: ungrounded.
- drought.kharif_drought (stress): Recurrent kharif drought. Kharif crops repeatedly face moisture stress. Expect yield loss, re-sowing and reliance on crop insurance and relief. Grounding: partly grounded.
- multidimensional_vulnerability (stress): Multi-sector vulnerability. Several kinds of disadvantage overlap. Raises the priority of any other stress in the MWS; check eligibility for SC/ST, housing, livelihood and financial inclusion programmes. Grounding: partly grounded.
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

## KGLens call 5: describe_contexts

Parameters (LLM): `{"dimensions": ["rainfall", "aquifer", "canal", "gw_category"]}`

Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- gw_category (Groundwater assessment category (block, CGWB)): over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')`
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

## Clarification sent with the KG-guided prompt

## Grounded clarification from the knowledge graph
Question: Compare the hydrological health of the Krishna and Godavari basins over the last decade. Which basin is under more stress and why?
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. list_conditions({"text": "hydrological stress", "entity_type": "mws"})
Derived diagnostic conditions (SEFT rules linked to the KG):
- productivity.declining_intensity (stress): Cropping intensity declining. Fewer crops per year or less land cropped; often the visible end of water or soil stress. Grounding: ungrounded.
- drought.kharif_drought (stress): Recurrent kharif drought. Kharif crops repeatedly face moisture stress. Expect yield loss, re-sowing and reliance on crop insurance and relief. Grounding: partly grounded.
- multidimensional_vulnerability (stress): Multi-sector vulnerability. Several kinds of disadvantage overlap. Raises the priority of any other stress in the MWS; check eligibility for SC/ST, housing, livelihood and financial inclusion programmes. Grounding: partly grounded.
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

### 3. describe_condition({"condition": "groundwater.over_extraction"})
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

### 5. describe_contexts({"dimensions": ["rainfall", "aquifer", "canal", "gw_category"]})
Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- gw_category (Groundwater assessment category (block, CGWB)): over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')`
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

### Indicator definitions (computed per micro-watershed over its years)
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- irr_share: Non-kharif cropped share of cropland (share) = `mean(div(irr_ts, crop_ts))`
- double_slope_pp: Trend in double-cropped area (pp of MWS per yr) = `slope(div(dbl_ts, area)) * 100`
- ci_slope: Cropping intensity trend (per yr) = `slope(ci.cropping_intensity)`
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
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
- gw_category: over_exploited if `(soge_class == 'Over Exploited' or soge_class == 'Over-Exploited')`; critical if `soge_class == 'Critical'`; semi_critical if `(soge_class == 'Semi-Critical' or soge_class == 'Semi Critical')`; safe if `soge_class == 'Safe'`; saline_gw if `(soge_class == 'Saline' or soge_class == 'Salinity')` (first match wins)
- canal: canal_present if `n_canals >= 1`; no_canal if `n_canals == 0` (first match wins)

### Expression language used for indicators and context classes (SEFT's):
- `hydro.delta_g`, `lulc.tree_forest_area` ...: a CoRE Stack field (dataset.field); in CoRE Lens the column is usually the field name without the dataset prefix (check the column list).
- `mean, sum, min, max, std, cv, count`: over a micro-watershed's years; `frac(cond)`: share of years where cond holds; `slope(x)`: OLS trend per year; `late(x, k)` / `early(x, k)`: mean of the last / first k years; `first`, `last`.
- `div(a, b, d)`: a / b, or d when b is 0; `nz(x)`: null as 0; `a if c else b`; comparisons and `and / or / not` as in Python.
- `ctx.aquifer == 'hard_rock'`: the micro-watershed's class in a context dimension (see context class definitions).
- Signals are graded 0 below the threshold, 0.5 at it, rising to 1 at the severe threshold; a direction 'low' signal fires when the value is at or below the threshold.
