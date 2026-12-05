# e3_godavari_forest_recharge: In the Godavari basin, do microwatersheds with more forest cover show better groundwater recharge? Has this relationship changed over the past decade?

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

Question: In the Godavari basin, do microwatersheds with more forest cover show better groundwater recharge? Has this relationship changed over the past decade?

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
"""
Godavari basin: do micro-watersheds (MWS) with more forest cover show better groundwater recharge,
and has that relationship changed over the past decade?

Approach
- Forest cover = tree_forest_area (annual LULC, ha) / area_ha, as a % of the MWS.
- Recharge = delta_g (annual net groundwater change, mm). Because rainfall drives recharge and forested
  MWS may get more rain, we also use recharge efficiency = delta_g / precipitation, and a partial
  correlation that removes the effect of rainfall.
- For every year: Spearman correlation across MWS between forest % and recharge.
  The change over the decade = trend of the yearly correlations + a comparison of an early and a late period
  (Fisher z test on the period-mean correlations).
- Geology matters (hard rock vs alluvium), so the correlation is also computed within aquifer classes.

Assumptions
- precipitation, delta_g in mm/yr; tree_forest_area and area_ha in hectares.
- The year column is an agricultural-year label castable to its start year.
- Correlation is cross-sectional association, not causation (terrain, soils and land use co-vary with forest).
"""
import argparse
import math
import sys

import numpy as np
import polars as pl
from scipy import stats as ss
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import CorrelateMethod


def require(result, cols, label):
    missing = [c for c in cols if c not in result.columns]
    if missing:
        sys.exit(f"[{label}] missing columns {missing}. Available: {sorted(result.columns)}")


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def spearman(x, y):
    m = ~(np.isnan(x) | np.isnan(y))
    if m.sum() < 10:
        return np.nan, np.nan, int(m.sum())
    r, p = ss.spearmanr(x[m], y[m])
    return float(r), float(p), int(m.sum())


def partial_spearman(x, y, z):
    """Spearman correlation of x and y after removing the linear effect of z on the ranks."""
    m = ~(np.isnan(x) | np.isnan(y) | np.isnan(z))
    if m.sum() < 10:
        return np.nan, np.nan
    rx, ry, rz = (ss.rankdata(v[m]) for v in (x, y, z))
    res = lambda a: a - np.polyval(np.polyfit(rz, a, 1), rz)
    r, p = ss.pearsonr(res(rx), res(ry))
    return float(r), float(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Godavari")
    ap.add_argument("--years", type=int, default=10, help="length of the 'past decade' window")
    args = ap.parse_args()

    AoI.register(MWSEntity)
    aoi = AoI(args.data, basin_name=args.basin)
    view = aoi.mws
    static_r, annual_r = view.static, view.annual
    require(static_r, ["mws_id", "area_ha"], "static")
    require(annual_r, ["mws_id", "year", "tree_forest_area", "delta_g", "precipitation"], "annual")

    keep = ["mws_id", "area_ha"] + [c for c in ["aquifer_class", "district"] if c in static_r.columns]
    static = static_r.df().select(keep)
    df = (
        year_as_int(annual_r.df())
        .select("mws_id", "year", "tree_forest_area", "delta_g", "precipitation")
        .join(static, on="mws_id", how="left")
        .filter(pl.col("area_ha") > 0)
        .with_columns(
            (100 * pl.col("tree_forest_area") / pl.col("area_ha")).clip(0, 100).alias("forest_pct"),
            (pl.col("delta_g") / pl.col("precipitation")).alias("recharge_eff"),
        )
    )
    last = df["year"].max()
    first = max(df["year"].min(), last - args.years + 1)
    df = df.filter(pl.col("year").is_between(first, last))
    years = sorted(df["year"].unique().to_list())
    print(f"{args.basin}: {df['mws_id'].n_unique():,} MWS, years {first}-{last}")

    pl.Config.set_tbl_rows(40)
    pl.Config.set_float_precision(3)

    # --- 1. Whole-decade picture with CoRE Lens: MWS means, pooled correlation ------------------
    decade = (
        annual_r.derive("forest_pct", 100 * pl.col("tree_forest_area") / pl.col("area_ha"))
        if "area_ha" in annual_r.columns else None
    )
    if decade is not None:
        means = decade.aggregate(pl.col("forest_pct").mean(), pl.col("delta_g").mean(), by=None)
        print("\n=== 1a. CoRE Lens pooled Spearman, MWS means over all years ===")
        print(means.stats.correlate(["forest_pct", "delta_g"], method=CorrelateMethod.SPEARMAN).df())

    mws_mean = df.group_by("mws_id").agg(
        pl.col("forest_pct").mean(), pl.col("delta_g").mean(), pl.col("precipitation").mean(),
        pl.col("recharge_eff").mean(), *[pl.col(c).first() for c in keep if c not in ("mws_id",)],
    )
    print("\n=== 1b. Recharge by forest-cover quintile (decade means per MWS, medians) ===")
    q = mws_mean.with_columns(pl.col("forest_pct").qcut(5, labels=["Q1 low", "Q2", "Q3", "Q4", "Q5 high"],
                                                         allow_duplicates=True).alias("forest_quintile"))
    print(q.group_by("forest_quintile").agg(
        pl.len().alias("n_mws"), pl.col("forest_pct").median(), pl.col("precipitation").median(),
        pl.col("delta_g").median().alias("dG_mm"), pl.col("recharge_eff").median(),
        (pl.col("delta_g") > 0).mean().alias("share_positive_dG"),
    ).sort("forest_quintile"))

    x, y, z = (mws_mean[c].to_numpy().astype(float) for c in ("forest_pct", "delta_g", "precipitation"))
    r, p, n = spearman(x, y)
    pr, pp = partial_spearman(x, y, z)
    r2, p2, _ = spearman(x, mws_mean["recharge_eff"].to_numpy().astype(float))
    print(f"forest% vs dG: rho={r:.3f} (p={p:.2g}, n={n}); controlling rainfall: rho={pr:.3f} (p={pp:.2g}); "
          f"forest% vs dG/P: rho={r2:.3f} (p={p2:.2g})")

    if "aquifer_class" in mws_mean.columns:
        print("\n=== 1c. Within aquifer classes (decade means) ===")
        rows = []
        for cls, g in mws_mean.group_by("aquifer_class"):
            gx, gy, gz = (g[c].to_numpy().astype(float) for c in ("forest_pct", "delta_g", "precipitation"))
            rr, rp, rn = spearman(gx, gy)
            prr, _ = partial_spearman(gx, gy, gz)
            rows.append({"aquifer_class": cls[0], "n_mws": rn, "rho": rr, "p": rp, "partial_rho_rain": prr})
        print(pl.DataFrame(rows).sort("n_mws", descending=True))

    # --- 2. Year-by-year correlation: has the relationship changed? -----------------------------
    rows = []
    for yr in years:
        g = df.filter(pl.col("year") == yr)
        gx, gy, gz = (g[c].to_numpy().astype(float) for c in ("forest_pct", "delta_g", "precipitation"))
        rr, rp, rn = spearman(gx, gy)
        prr, prp = partial_spearman(gx, gy, gz)
        rows.append({"year": yr, "n_mws": rn, "rho_forest_dG": rr, "p": rp, "partial_rho_rain": prr,
                     "partial_p": prp, "median_forest_pct": float(np.nanmedian(gx)),
                     "median_P_mm": float(np.nanmedian(gz))})
    yearly = pl.DataFrame(rows)
    print("\n=== 2. Cross-sectional Spearman(forest %, delta_g) per year ===")
    print(yearly)

    ok = yearly.drop_nans(subset=["rho_forest_dG"]).drop_nulls(subset=["rho_forest_dG"])
    if ok.height >= 4:
        t = ss.linregress(ok["year"].to_numpy(), ok["rho_forest_dG"].to_numpy())
        tp = ss.linregress(ok["year"].to_numpy(), ok["partial_rho_rain"].fill_nan(None).fill_null(strategy="mean").to_numpy())
        print(f"Trend in yearly rho: {t.slope:+.4f}/yr (p={t.pvalue:.2g}); "
              f"rain-controlled: {tp.slope:+.4f}/yr (p={tp.pvalue:.2g})")

    # Early vs late half of the decade, on MWS means within each half (Fisher z test)
    mid = years[len(years) // 2]
    out = []
    for name, lo, hi in [("early", years[0], mid - 1), ("late", mid, years[-1])]:
        g = df.filter(pl.col("year").is_between(lo, hi)).group_by("mws_id").agg(
            pl.col("forest_pct").mean(), pl.col("delta_g").mean())
        rr, rp, rn = spearman(*(g[c].to_numpy().astype(float) for c in ("forest_pct", "delta_g")))
        out.append((name, lo, hi, rr, rp, rn))
    print("\n=== 3. Early vs late period ===")
    for name, lo, hi, rr, rp, rn in out:
        print(f"{name:5s} {lo}-{hi}: rho={rr:.3f} (p={rp:.2g}, n={rn})")
    (_, _, _, r1, _, n1), (_, _, _, r2_, _, n2) = out
    if all(np.isfinite([r1, r2_])) and min(n1, n2) > 3:
        zdiff = (math.atanh(r2_) - math.atanh(r1)) / math.sqrt(1 / (n1 - 3) + 1 / (n2 - 3))
        print(f"Fisher z for change in rho: z={zdiff:.2f}, p={2 * (1 - ss.norm.cdf(abs(zdiff))):.2g} "
              "(approximate: Fisher z assumes Pearson-like sampling)")

    # Did MWS that gained forest also gain recharge?
    ch = df.group_by("mws_id").agg(
        pl.col("forest_pct").filter(pl.col("year") >= mid).mean().sub(
            pl.col("forest_pct").filter(pl.col("year") < mid).mean()).alias("d_forest_pct"),
        pl.col("delta_g").filter(pl.col("year") >= mid).mean().sub(
            pl.col("delta_g").filter(pl.col("year") < mid).mean()).alias("d_dG_mm"),
    )
    rr, rp, rn = spearman(*(ch[c].to_numpy().astype(float) for c in ("d_forest_pct", "d_dG_mm")))
    print(f"Change in forest % vs change in dG (late minus early): rho={rr:.3f} (p={rp:.2g}, n={rn})")


if __name__ == "__main__":
    main()
```

Section 1 answers "more forest, better recharge?": look at the quintile table (does median dG or dG/P rise from Q1 to Q5?) and at the rho after controlling for rainfall.
Section 1c checks whether the link holds within each aquifer class or is only a geology/rainfall effect.
Sections 2-3 answer "has it changed": the yearly rho series, its trend per year, and the early-vs-late Fisher z test.
The last line tests whether MWS that gained forest also gained recharge, which is closer to a causal check than the cross-sectional rho.
With thousands of MWS, small rho values can be significant: judge the effect size (rho, quintile gaps in mm), not only the p-values.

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

Question: In the Godavari basin, do microwatersheds with more forest cover show better groundwater recharge? Has this relationship changed over the past decade?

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
   "type": "explain_link",
   "params": {
    "source": "tree_cover",
    "target": "groundwater_recharge",
    "max_hops": 4
   },
   "why": "Gives the causal paths from forest cover to recharge, their expected signs and the contexts each edge needs, so the observed association can be checked against theory."
  },
  {
   "type": "find_confounders",
   "params": {
    "source": "tree_cover",
    "target": "groundwater_recharge",
    "hops": 2
   },
   "why": "Identifies other drivers of recharge (rainfall, terrain, aquifer type, etc.) with indicators so the analysis can control or stratify for them."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "groundwater_recharge"
   },
   "why": "Specifies the CoRE Stack indicator, unit and biases for recharge, the outcome variable."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "tree_cover"
   },
   "why": "Specifies the CoRE Stack indicator for forest cover and its time coverage, needed for the decadal comparison."
  },
  {
   "type": "describe_contexts",
   "params": {
    "concept": "groundwater_recharge"
   },
   "why": "Shows which contexts (aquifer, terrain, rainfall regime) switch the forest-recharge edges on or off, so results can be stratified."
  }
 ],
 "notes": "The KG does not define the Godavari basin boundary or the decade time windows; the analysis code must select Godavari micro-watersheds and split the period (e.g. early vs late years) itself."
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
Question: In the Godavari basin, do microwatersheds with more forest cover show better groundwater recharge? Has this relationship changed over the past decade?
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. explain_link({"source": "tree_cover", "target": "groundwater_recharge", "max_hops": 4})
Causal paths between Tree and forest cover (tree_cover) and Groundwater recharge (groundwater_recharge), up to 4 edges.

Paths from source to target:
- net sign unclear: e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism]

Edges on these paths, with mechanisms:
- e027: Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested.

How each concept on the paths is measured:
- Tree and forest cover (tree_cover): f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +)
- Groundwater recharge (groundwater_recharge): no indicator in the KG
Edges with unclear sign (e027): the data can be evidence about them, not a test of them.

### 2. find_confounders({"source": "tree_cover", "target": "groundwater_recharge", "hops": 2})
Other causes of Groundwater recharge (groundwater_recharge) within 2 edges that do not pass through Tree and forest cover (tree_cover).
Control for the measurable ones, or stratify by the contexts they need:
- Rainfall (rainfall), hop 1: e002: Rainfall --(+)--> Groundwater recharge [mechanism]; e093: Rainfall --(unclear)--> Monsoon variability [structural]. Measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- Monsoon variability (rainfall_variability), hop 1: e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock]. Measured by precip_cv (o003, sign +).
- Canal and field seepage (canal_seepage), hop 1: e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present]. Measured by no indicator in the KG.
- Water held in the waterbody (waterbody_water_storage), hop 1: w003: Water held in the waterbody --(+)--> Groundwater recharge [mechanism]. Measured by waterbody:k_mean (o064, sign +), waterbody:kr_mean (o065, sign +), waterbody:krz_mean (o066, sign +) and 2 more.
- Clearing of tree cover (deforestation), hop 2: e025: Clearing of tree cover --(-)--> Tree and forest cover [accumulation]. Measured by forest_to_farm_frac (o024, sign +), tcd_frac (o025, sign +).
- Siltation of the waterbody (waterbody_siltation), hop 2: w001: Siltation of the waterbody --(-)--> Water held in the waterbody [accumulation]. Measured by waterbody:late_to_early (o069, sign +), waterbody:rel_late_to_early (o070, sign +).
- Groundwater storage (groundwater_storage), hop 2: w004: Groundwater storage --(+)--> Water held in the waterbody [mechanism]. Measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
Contexts to stratify by: aquifer, canal.

### 3. how_to_measure({"concept": "groundwater_recharge"})
How Groundwater recharge (groundwater_recharge) is observed in CoRE Stack data.
It has no indicator. It can only be read through measurable neighbours:
- seen through what it changes (downstream; usually the better proxy):
  - Stage of groundwater extraction (stage_of_extraction, via e091): soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
  - Stage of groundwater extraction (stage_of_extraction, via e091): soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
  - Groundwater storage (groundwater_storage, via e088): dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
  - Groundwater storage (groundwater_storage, via e088): dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- set by its drivers (upstream; a proxy for the input, not the flow itself):
  - Rainfall (rainfall, via e002): precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
  - Rainfall (rainfall, via e002): rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
  - Monsoon variability (rainfall_variability, via e003): precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
  - Tree and forest cover (tree_cover, via e027): f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`

### 4. how_to_measure({"concept": "tree_cover"})
How Tree and forest cover (tree_cover) is observed in CoRE Stack data.
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`; observation edge o042, sign + (an increase in the concept shows as an increase), scale native.
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`; observation edge o043, sign + (an increase in the concept shows as an increase), scale native.
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`; observation edge o044, sign + (an increase in the concept shows as an increase), scale native.

### 5. describe_contexts({"concept": "groundwater_recharge"})
Context classes (each micro-watershed falls in the first class whose condition holds):
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

### Indicator definitions (computed per micro-watershed over its years)
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- waterbody:k_mean: Kharif fill (mean) (%) = `None`
- waterbody:kr_mean: Rabi water (mean) (%) = `None`
- waterbody:krz_mean: Summer water (mean) (%) = `None`
- waterbody:retention_kr: Water kept into rabi (ratio) = `None`
- waterbody:retention_krz: Water kept into summer (ratio) = `None`
- forest_to_farm_frac: Forest converted to farm (share) = `div(tcd.forest_to_farm_area, area)`
- tcd_frac: Tree cover lost (share) = `div(tcd.total_tree_cover_decrease_area, area)`
- waterbody:late_to_early: Recent ÷ early kharif fill (ratio) = `None`
- waterbody:rel_late_to_early: Recent ÷ early relative fill (ratio) = `None`
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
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

Question: In the Godavari basin, do microwatersheds with more forest cover show better groundwater recharge? Has this relationship changed over the past decade?

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
#!/usr/bin/env python3
"""
Godavari basin: do micro-watersheds (MWS) with more forest cover show better groundwater recharge,
and has that relationship changed over the past decade?

What the KG says (and therefore what is computed):
  - Tree cover -> groundwater recharge is edge e027 with UNCLEAR sign (infiltration vs. transpiration).
    The data can be evidence about it, not a test of it.
  - Groundwater recharge has NO indicator in CoRE Stack. It is read through what it changes:
    groundwater storage via e088 (dg_mean o031, dg_late_mean o032, dg_share o033) and the block
    stage of extraction via e091 (soge_stage). These are proxies, not recharge itself.
  - Tree cover is measured by f_forest (o042), net_tree_frac (o043), tree_slope_pp (o044).
  - Confounders to control: rainfall (e002, +; precip_mean / rain_norm), monsoon variability
    (e003, -, hard rock only; precip_cv); canal seepage (e015, canal_present only; unmeasurable,
    so stratify by canal); waterbody storage (w003; MWS-level waterbody indicators are not available
    here, so it is NOT controlled and this is reported). Stratify by aquifer and canal.

Method:
  A. Cross-section over all years: partial Spearman of f_forest vs dg_share controlling for
     precip_mean and precip_cv, pooled and within aquifer x canal strata.
  B. Change over time: the same partial correlation computed year by year (forest share of that year vs
     delta_g/precipitation of that year), its OLS trend, and an early vs late window comparison.
  C. Does tree-cover change go with storage change? tree_slope_pp and net_tree_frac vs dg_late_mean - dg_early.

Assumptions: lulc areas and area_ha are in hectares; canal count column is 'canal_n' (uncertain);
"past decade" = the last 10 agricultural years present in the data.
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


def partial_spearman(df: pl.DataFrame, x: str, y: str, controls: list[str]):
    """Spearman partial correlation: correlate rank residuals of x and y after regressing on ranked controls."""
    d = df.drop_nulls([x, y] + controls)
    n = d.height
    if n < max(15, len(controls) + 5):
        return np.nan, np.nan, n
    rx = sps.rankdata(d[x].to_numpy()); ry = sps.rankdata(d[y].to_numpy())
    if controls:
        Z = np.column_stack([np.ones(n)] + [sps.rankdata(d[c].to_numpy()) for c in controls])
        rx = rx - Z @ np.linalg.lstsq(Z, rx, rcond=None)[0]
        ry = ry - Z @ np.linalg.lstsq(Z, ry, rcond=None)[0]
    r, _ = sps.pearsonr(rx, ry)
    dof = n - 2 - len(controls)
    t = r * np.sqrt(dof / max(1e-12, 1 - r * r))
    p = 2 * sps.t.sf(abs(t), dof)
    return r, p, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--basin", default="Godavari")
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, basin_name=args.basin).mws
    static = view.static.df()
    annual = view.annual.df()

    require(annual, ["mws_id", "year", "precipitation", "delta_g", "tree_forest_area"], "annual")
    require(static, ["mws_id", "area_ha"], "static")
    canal_col = next((c for c in ["canal_n", "n_canals"] if c in static.columns), None)
    notes = []
    if canal_col is None:
        notes.append("canal count column missing: cannot stratify by canal (e015 confounding uncontrolled).")
    if "aquifer_class" not in static.columns:
        notes.append("aquifer_class missing: cannot stratify by aquifer; e003 control only pooled.")

    years = sorted(annual["year"].unique().drop_nulls().to_list())
    last10 = years[-10:]
    ann = annual.filter(pl.col("year").is_in(last10)).join(
        static.select(["mws_id", "area_ha"]), on="mws_id", how="left"
    ).with_columns(
        forest_share=pl.col("tree_forest_area") / pl.col("area_ha"),
        dg_over_p=pl.col("delta_g") / pl.col("precipitation"),
    )

    k = min(3, max(1, len(last10) // 3))
    early_y, late_y = last10[:k], last10[-k:]
    xc = pl.col("year") - pl.col("year").mean()
    per = ann.group_by("mws_id").agg(
        f_forest=pl.col("forest_share").mean(),                                      # o042
        tree_slope_pp=100 * (xc * (pl.col("forest_share") - pl.col("forest_share").mean())).sum() / (xc * xc).sum(),  # o044
        precip_mean=pl.col("precipitation").mean(),                                  # o001
        precip_cv=pl.col("precipitation").std() / pl.col("precipitation").mean(),   # o003
        dg_mean=pl.col("delta_g").mean(),                                            # o031
        dg_share=pl.col("delta_g").mean() / pl.col("precipitation").mean(),          # o033
        dg_early=pl.col("delta_g").filter(pl.col("year").is_in(early_y)).mean(),
        dg_late_mean=pl.col("delta_g").filter(pl.col("year").is_in(late_y)).mean(),  # o032
        n_years=pl.len(),
    ).with_columns(dg_change=pl.col("dg_late_mean") - pl.col("dg_early"))

    scols = ["mws_id", "area_ha"] + [c for c in ["aquifer_class", "class_name", "soge_dev", canal_col,
                                                 "total_tree_cover_increase_area", "total_tree_cover_decrease_area",
                                                 "rain_factor"] if c and c in static.columns]
    df = per.join(static.select(scols), on="mws_id", how="left")
    if {"total_tree_cover_increase_area", "total_tree_cover_decrease_area"} <= set(df.columns):
        df = df.with_columns(net_tree_frac=(pl.col("total_tree_cover_increase_area")
                                            - pl.col("total_tree_cover_decrease_area")) / pl.col("area_ha"))  # o043
    df = df.with_columns(
        aquifer=(pl.when(pl.col("class_name").is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
                 .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
                 .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock"))
                 .otherwise(pl.lit("other"))) if "aquifer_class" in df.columns and "class_name" in df.columns
        else (pl.col("aquifer_class") if "aquifer_class" in df.columns else pl.lit("unknown")),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
    )

    pl.Config.set_tbl_rows(30)
    print("=" * 90)
    print(f"Basin {args.basin}: {df.height} MWS; years used {last10[0]}-{last10[-1]} "
          f"(early window {early_y}, late window {late_y})")
    for n in notes:
        print("NOTE:", n)
    print("NOTE: groundwater RECHARGE has no indicator in CoRE Stack/KG. 'Better recharge' is read through "
          "modelled storage change (dg_share, dg_mean; e088) and block soge_stage (e091). These also reflect "
          "extraction (e007), so they are not recharge itself.")
    print("NOTE: e027 (tree cover -> recharge) has UNCLEAR sign in the KG: results are evidence, not a test.")
    print("NOTE: waterbody storage (w003) is a confounder that is not controlled here.")

    print("\n[A] Cross-section, last decade: f_forest vs storage proxies (partial Spearman, controls: precip_mean, precip_cv)")
    for y in ["dg_share", "dg_mean"] + (["soge_dev"] if "soge_dev" in df.columns else []):
        r, p, n = partial_spearman(df, "f_forest", y, ["precip_mean", "precip_cv"])
        sign_note = "(higher soge_dev = MORE stress)" if y == "soge_dev" else ""
        print(f"  pooled  f_forest ~ {y:9s}: r={r:+.3f} p={p:.2g} n={n} {sign_note}")
    print("  by aquifer x canal stratum (dg_share); precip_cv kept as control only where it matters (e003 hard rock):")
    rows = []
    for (aq, cn), sub in df.group_by(["aquifer", "canal"]):
        ctrls = ["precip_mean", "precip_cv"] if aq == "hard_rock" else ["precip_mean"]
        r, p, n = partial_spearman(sub, "f_forest", "dg_share", ctrls)
        rows.append({"aquifer": aq, "canal": cn, "n": n, "partial_r": r, "p": p,
                     "f_forest_median": sub["f_forest"].median()})
    print(pl.DataFrame(rows).sort(["aquifer", "canal"]))

    print("\n  forest quintiles (pooled) - raw medians to eyeball the shape:")
    print(df.drop_nulls("f_forest").with_columns(
        forest_q=pl.col("f_forest").qcut(5, labels=["Q1 low", "Q2", "Q3", "Q4", "Q5 high"], allow_duplicates=True)
    ).group_by("forest_q").agg(n=pl.len(), f_forest=pl.col("f_forest").median(),
                               precip=pl.col("precip_mean").median(), dg_share=pl.col("dg_share").median(),
                               dg_mean=pl.col("dg_mean").median()).sort("forest_q"))

    print("\n[B] Has the relationship changed? Year-by-year partial Spearman(forest_share, delta_g/P | precipitation)")
    yr_rows = []
    for y in last10:
        sub = ann.filter(pl.col("year") == y).join(df.select(["mws_id", "aquifer", "canal"]), on="mws_id")
        r, p, n = partial_spearman(sub, "forest_share", "dg_over_p", ["precipitation"])
        r_hr, _, n_hr = partial_spearman(sub.filter(pl.col("aquifer") == "hard_rock"),
                                         "forest_share", "dg_over_p", ["precipitation"])
        yr_rows.append({"year": y, "n": n, "partial_r": r, "p": p, "partial_r_hard_rock": r_hr, "n_hard_rock": n_hr})
    yr = pl.DataFrame(yr_rows)
    print(yr)
    ok = yr.drop_nulls("partial_r").filter(pl.col("partial_r").is_not_nan())
    if ok.height >= 4:
        res = sps.linregress(ok["year"].to_numpy(), ok["partial_r"].to_numpy())
        print(f"  trend in the correlation: {res.slope:+.4f} per year (p={res.pvalue:.2g}, {ok.height} years)")
        e, l = ok.head(k)["partial_r"].mean(), ok.tail(k)["partial_r"].mean()
        print(f"  mean partial r early {early_y}: {e:+.3f}  late {late_y}: {l:+.3f}  difference {l - e:+.3f}")

    print("\n[C] Tree-cover change vs storage change (late - early delta_g), partial on precip_mean")
    for x in ["tree_slope_pp"] + (["net_tree_frac"] if "net_tree_frac" in df.columns else []):
        r, p, n = partial_spearman(df, x, "dg_change", ["precip_mean"])
        print(f"  {x:14s} ~ dg_change: r={r:+.3f} p={p:.2g} n={n}")

    print("\nReading: KG sign for e027 is unclear; a positive partial r favours the infiltration story, "
          "a negative one the transpiration story; only consistent signs across strata and years are meaningful.")


if __name__ == "__main__":
    main()
```
[A]: a positive partial r between f_forest and dg_share or dg_mean means MWS with more forest gain (or lose less) storage at the same rainfall. For soge_dev the sign is reversed, since a higher value means more stress.
Check whether the sign holds across the aquifer x canal strata. The KG gives e027 an unclear sign, so treat this as evidence, not a test.
[B]: a non-zero trend in the yearly partial r, or a clear early-vs-late difference, means the forest-storage association changed over the decade.
[C]: tests whether MWS that gained tree cover also improved their storage balance.
Recharge itself is never observed. All results use modelled storage-change proxies, which also reflect extraction.

````

## KGLens call 1: explain_link

Parameters (LLM): `{"source": "tree_cover", "target": "groundwater_recharge", "max_hops": 4}`

Causal paths between Tree and forest cover (tree_cover) and Groundwater recharge (groundwater_recharge), up to 4 edges.

Paths from source to target:
- net sign unclear: e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism]

Edges on these paths, with mechanisms:
- e027: Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested.

How each concept on the paths is measured:
- Tree and forest cover (tree_cover): f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +)
- Groundwater recharge (groundwater_recharge): no indicator in the KG
Edges with unclear sign (e027): the data can be evidence about them, not a test of them.

## KGLens call 2: find_confounders

Parameters (LLM): `{"source": "tree_cover", "target": "groundwater_recharge", "hops": 2}`

Other causes of Groundwater recharge (groundwater_recharge) within 2 edges that do not pass through Tree and forest cover (tree_cover).
Control for the measurable ones, or stratify by the contexts they need:
- Rainfall (rainfall), hop 1: e002: Rainfall --(+)--> Groundwater recharge [mechanism]; e093: Rainfall --(unclear)--> Monsoon variability [structural]. Measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- Monsoon variability (rainfall_variability), hop 1: e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock]. Measured by precip_cv (o003, sign +).
- Canal and field seepage (canal_seepage), hop 1: e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present]. Measured by no indicator in the KG.
- Water held in the waterbody (waterbody_water_storage), hop 1: w003: Water held in the waterbody --(+)--> Groundwater recharge [mechanism]. Measured by waterbody:k_mean (o064, sign +), waterbody:kr_mean (o065, sign +), waterbody:krz_mean (o066, sign +) and 2 more.
- Clearing of tree cover (deforestation), hop 2: e025: Clearing of tree cover --(-)--> Tree and forest cover [accumulation]. Measured by forest_to_farm_frac (o024, sign +), tcd_frac (o025, sign +).
- Siltation of the waterbody (waterbody_siltation), hop 2: w001: Siltation of the waterbody --(-)--> Water held in the waterbody [accumulation]. Measured by waterbody:late_to_early (o069, sign +), waterbody:rel_late_to_early (o070, sign +).
- Groundwater storage (groundwater_storage), hop 2: w004: Groundwater storage --(+)--> Water held in the waterbody [mechanism]. Measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
Contexts to stratify by: aquifer, canal.

## KGLens call 3: how_to_measure

Parameters (LLM): `{"concept": "groundwater_recharge"}`

How Groundwater recharge (groundwater_recharge) is observed in CoRE Stack data.
It has no indicator. It can only be read through measurable neighbours:
- seen through what it changes (downstream; usually the better proxy):
  - Stage of groundwater extraction (stage_of_extraction, via e091): soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
  - Stage of groundwater extraction (stage_of_extraction, via e091): soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
  - Groundwater storage (groundwater_storage, via e088): dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
  - Groundwater storage (groundwater_storage, via e088): dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- set by its drivers (upstream; a proxy for the input, not the flow itself):
  - Rainfall (rainfall, via e002): precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
  - Rainfall (rainfall, via e002): rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
  - Monsoon variability (rainfall_variability, via e003): precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
  - Tree and forest cover (tree_cover, via e027): f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`

## KGLens call 4: how_to_measure

Parameters (LLM): `{"concept": "tree_cover"}`

How Tree and forest cover (tree_cover) is observed in CoRE Stack data.
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`; observation edge o042, sign + (an increase in the concept shows as an increase), scale native.
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`; observation edge o043, sign + (an increase in the concept shows as an increase), scale native.
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`; observation edge o044, sign + (an increase in the concept shows as an increase), scale native.

## KGLens call 5: describe_contexts

Parameters (LLM): `{"concept": "groundwater_recharge"}`

Context classes (each micro-watershed falls in the first class whose condition holds):
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

## Clarification sent with the KG-guided prompt

## Grounded clarification from the knowledge graph
Question: In the Godavari basin, do microwatersheds with more forest cover show better groundwater recharge? Has this relationship changed over the past decade?
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. explain_link({"source": "tree_cover", "target": "groundwater_recharge", "max_hops": 4})
Causal paths between Tree and forest cover (tree_cover) and Groundwater recharge (groundwater_recharge), up to 4 edges.

Paths from source to target:
- net sign unclear: e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism]

Edges on these paths, with mechanisms:
- e027: Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested.

How each concept on the paths is measured:
- Tree and forest cover (tree_cover): f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +)
- Groundwater recharge (groundwater_recharge): no indicator in the KG
Edges with unclear sign (e027): the data can be evidence about them, not a test of them.

### 2. find_confounders({"source": "tree_cover", "target": "groundwater_recharge", "hops": 2})
Other causes of Groundwater recharge (groundwater_recharge) within 2 edges that do not pass through Tree and forest cover (tree_cover).
Control for the measurable ones, or stratify by the contexts they need:
- Rainfall (rainfall), hop 1: e002: Rainfall --(+)--> Groundwater recharge [mechanism]; e093: Rainfall --(unclear)--> Monsoon variability [structural]. Measured by precip_mean (o001, sign +), rain_norm (o002, sign +).
- Monsoon variability (rainfall_variability), hop 1: e003: Monsoon variability --(-)--> Groundwater recharge [mechanism; holds only where aquifer = hard_rock]. Measured by precip_cv (o003, sign +).
- Canal and field seepage (canal_seepage), hop 1: e015: Canal and field seepage --(+)--> Groundwater recharge [mechanism; holds only where canal = canal_present]. Measured by no indicator in the KG.
- Water held in the waterbody (waterbody_water_storage), hop 1: w003: Water held in the waterbody --(+)--> Groundwater recharge [mechanism]. Measured by waterbody:k_mean (o064, sign +), waterbody:kr_mean (o065, sign +), waterbody:krz_mean (o066, sign +) and 2 more.
- Clearing of tree cover (deforestation), hop 2: e025: Clearing of tree cover --(-)--> Tree and forest cover [accumulation]. Measured by forest_to_farm_frac (o024, sign +), tcd_frac (o025, sign +).
- Siltation of the waterbody (waterbody_siltation), hop 2: w001: Siltation of the waterbody --(-)--> Water held in the waterbody [accumulation]. Measured by waterbody:late_to_early (o069, sign +), waterbody:rel_late_to_early (o070, sign +).
- Groundwater storage (groundwater_storage), hop 2: w004: Groundwater storage --(+)--> Water held in the waterbody [mechanism]. Measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
Contexts to stratify by: aquifer, canal.

### 3. how_to_measure({"concept": "groundwater_recharge"})
How Groundwater recharge (groundwater_recharge) is observed in CoRE Stack data.
It has no indicator. It can only be read through measurable neighbours:
- seen through what it changes (downstream; usually the better proxy):
  - Stage of groundwater extraction (stage_of_extraction, via e091): soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
  - Stage of groundwater extraction (stage_of_extraction, via e091): soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
  - Groundwater storage (groundwater_storage, via e088): dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
  - Groundwater storage (groundwater_storage, via e088): dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- set by its drivers (upstream; a proxy for the input, not the flow itself):
  - Rainfall (rainfall, via e002): precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
  - Rainfall (rainfall, via e002): rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
  - Monsoon variability (rainfall_variability, via e003): precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
  - Tree and forest cover (tree_cover, via e027): f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`

### 4. how_to_measure({"concept": "tree_cover"})
How Tree and forest cover (tree_cover) is observed in CoRE Stack data.
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`; observation edge o042, sign + (an increase in the concept shows as an increase), scale native.
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`; observation edge o043, sign + (an increase in the concept shows as an increase), scale native.
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`; observation edge o044, sign + (an increase in the concept shows as an increase), scale native.

### 5. describe_contexts({"concept": "groundwater_recharge"})
Context classes (each micro-watershed falls in the first class whose condition holds):
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

### Indicator definitions (computed per micro-watershed over its years)
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`
- precip_mean: Precipitation (mean) (mm/yr) = `mean(hydro.precipitation)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- precip_cv: Precipitation CV (ratio) = `cv(hydro.precipitation)`
- waterbody:k_mean: Kharif fill (mean) (%) = `None`
- waterbody:kr_mean: Rabi water (mean) (%) = `None`
- waterbody:krz_mean: Summer water (mean) (%) = `None`
- waterbody:retention_kr: Water kept into rabi (ratio) = `None`
- waterbody:retention_krz: Water kept into summer (ratio) = `None`
- forest_to_farm_frac: Forest converted to farm (share) = `div(tcd.forest_to_farm_area, area)`
- tcd_frac: Tree cover lost (share) = `div(tcd.total_tree_cover_decrease_area, area)`
- waterbody:late_to_early: Recent ÷ early kharif fill (ratio) = `None`
- waterbody:rel_late_to_early: Recent ÷ early relative fill (ratio) = `None`
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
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
