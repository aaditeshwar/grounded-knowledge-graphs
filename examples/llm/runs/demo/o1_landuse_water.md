# o1_landuse_water: I'm a researcher studying the impact of land use change on water availability in peninsular India. What can the CoreStack data tell me about this relationship? Give me a thorough exploratory analysis.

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

Question: I'm a researcher studying the impact of land use change on water availability in peninsular India. What can the CoreStack data tell me about this relationship? Give me a thorough exploratory analysis.

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
"""
Exploratory analysis: land-use change and water availability in peninsular India (CoRE Stack via CoRE Lens).

Questions explored
 A. What land-use change happened? (annual LULC trends per micro-watershed (MWS): built-up, tree/forest,
    shrub/scrub, barren, surface water; cropping intensity; static change layers: tree-cover loss,
    urbanisation, degradation)
 B. What happened to water? (groundwater: delta_g and welldepth trend; surface water: swb area by season)
 C. Are they related? Cross-sectional Spearman correlations between land-use trends and water trends,
    controlling for rainfall trend, and within aquifer classes; plus within-MWS (year-to-year) correlations.

Assumptions
- "Peninsular India" = states south of roughly the Narmada (editable with --states).
- LULC areas and swb areas are in hectares; normalised by area_ha to % of MWS so MWS of different size compare.
- precipitation, et, runoff, delta_g in mm/yr; welldepth = cumulative delta_g (mm): negative slope = depletion.
- Trends are OLS slopes per year over the full record (CoRE Lens stats.change TREND).
- Year column is an agricultural-year label castable to its start year.
- Correlation is association only; many tests are run, so a Benjamini-Hochberg correction is applied.
"""
import argparse
import sys

import numpy as np
import polars as pl
from scipy import stats as ss
from core_lens import AoI
from core_lens.entities import MWSEntity
from core_lens.base.namespaces.stats import ChangeMethod

DEFAULT_STATES = ["Maharashtra", "Karnataka", "Telangana", "Andhra Pradesh", "Tamil Nadu",
                  "Kerala", "Goa", "Odisha", "Chhattisgarh"]
LULC = ["built_up_area", "tree_forest_area", "shrub_scrub_area", "barrenlands_area",
        "k_water_area", "kr_water_area", "krz_water_area"]
CROP = ["cropping_intensity", "doubly_cropped_area", "single_cropped_area"]
WATER_A = ["delta_g", "welldepth", "precipitation", "et", "runoff"]
SWB = ["total_area", "rabi_area", "zaid_area"]
STATIC_CHANGE = ["total_tree_cover_decrease_area", "forest_to_farm_area", "total_tree_cover_increase_area",
                 "total_urbanization_area", "tree_farm_to_built_up_area", "total_degradation_area",
                 "farm_to_barren_area"]


def year_as_int(df):
    if df.schema["year"] in (pl.Utf8, pl.String):
        return df.with_columns(pl.col("year").str.extract(r"(\d{4})").cast(pl.Int32))
    return df.with_columns(pl.col("year").cast(pl.Int32))


def present(cols_avail, wanted, label, required=()):
    missing_req = [c for c in required if c not in cols_avail]
    if missing_req:
        sys.exit(f"[{label}] required columns missing: {missing_req}. Available: {sorted(cols_avail)}")
    miss = [c for c in wanted if c not in cols_avail]
    if miss:
        print(f"  note [{label}]: columns not found, skipped: {miss}")
    return [c for c in wanted if c in cols_avail]


def bh(p):
    p = np.asarray(p, float)
    out = np.full_like(p, np.nan)
    ok = ~np.isnan(p)
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * len(pv) / (np.arange(len(pv)) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    res = np.empty_like(pv)
    res[order] = np.minimum(q, 1)
    out[ok] = res
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--states", nargs="+", default=DEFAULT_STATES)
    args = ap.parse_args()

    pl.Config.set_tbl_cols(30)
    pl.Config.set_tbl_rows(80)
    pl.Config.set_float_precision(3)

    AoI.register(MWSEntity)
    view = AoI(args.data, state=args.states).mws
    s_r, a_r = view.static, view.annual
    print("Checking columns")
    present(s_r.columns, [], "static", required=["mws_id", "area_ha", "state"])
    lulc = present(a_r.columns, LULC, "annual lulc", required=["mws_id", "year", "delta_g", "precipitation"])
    crop = present(a_r.columns, CROP, "annual ci")
    water = present(a_r.columns, WATER_A, "annual hydro")
    swb = present(a_r.columns, SWB, "annual swb")
    schg = present(s_r.columns, STATIC_CHANGE, "static change layers")
    extra = present(s_r.columns, ["aquifer_class", "district", "class_name"], "static context")

    static = s_r.df().select("mws_id", "state", "area_ha", *extra, *schg).filter(pl.col("area_ha") > 0)
    annual = year_as_int(a_r.df())
    years = sorted(annual["year"].unique().to_list())
    y0, y1 = years[0], years[-1]
    print(f"\n{static.height:,} MWS in {len(args.states)} states; years {y0}-{y1}")

    # Express areas as % of MWS area (row by row with CoRE Lens derive needs area_ha in annual; do it in Polars)
    area_cols = [c for c in lulc + swb + ["doubly_cropped_area", "single_cropped_area"] if c in annual.columns]
    annual = annual.join(static.select("mws_id", "area_ha"), on="mws_id", how="inner").with_columns(
        [(100 * pl.col(c) / pl.col("area_ha")).alias(c + "_pct") for c in area_cols])

    # --- A/B. Trends per MWS --------------------------------------------------------------------
    # CoRE Lens TREND for raw columns; same OLS slope in Polars for derived % columns.
    def ols_slope(col):
        x = pl.col("year").cast(pl.Float64)
        y = pl.col(col)
        m = y.is_not_null()
        xm, ym = x.filter(m), y.filter(m)
        return (((xm - xm.mean()) * (ym - ym.mean())).sum() / ((xm - xm.mean()) ** 2).sum()).alias(f"{col}_slope")

    trend_cols = [c + "_pct" for c in area_cols] + [c for c in crop if c == "cropping_intensity"] + water
    trends = annual.group_by("mws_id").agg([ols_slope(c) for c in trend_cols],
                                           pl.col("delta_g").mean().alias("dG_mean_mm"),
                                           pl.col("precipitation").mean().alias("P_mean_mm"))
    # Cross-check one slope with the CoRE Lens implementation
    lens_wd = a_r.stats.change("welldepth", y0, y1, method=ChangeMethod.TREND).df() if "welldepth" in water else None
    if lens_wd is not None:
        chk = trends.join(lens_wd.select("mws_id", "slope"), on="mws_id")
        print(f"check: median |Polars - CoRE Lens| welldepth slope = "
              f"{(chk['welldepth_slope'] - chk['slope']).abs().median():.4g}")

    data = trends.join(static, on="mws_id", how="inner").with_columns(
        [(100 * pl.col(c) / pl.col("area_ha")).alias(c + "_pct") for c in schg])

    print("\n=== A. Land-use change: distribution of per-MWS trends (percentage points of MWS area per year) ===")
    lu_trend = [c + "_pct_slope" for c in lulc if c + "_pct_slope" in data.columns] + \
               (["cropping_intensity_slope"] if "cropping_intensity_slope" in data.columns else [])
    print(data.select(lu_trend).describe())
    print("\nStatic change layers (% of MWS area):")
    print(data.select([c + "_pct" for c in schg]).describe())

    print("\n=== B. Water: per-MWS trends and means ===")
    w_trend = [c + "_slope" for c in water] + [c + "_pct_slope" for c in swb if c + "_pct_slope" in data.columns]
    print(data.select(w_trend + ["dG_mean_mm", "P_mean_mm"]).describe())
    print(f"share of MWS with falling groundwater storage (welldepth slope < 0): "
          f"{(data['welldepth_slope'] < 0).mean():.2f}" if "welldepth_slope" in data.columns else "")

    print("\nBy state (medians):")
    print(data.group_by("state").agg(pl.len().alias("n_mws"),
                                     *[pl.col(c).median() for c in lu_trend[:4] + w_trend[:2]]).sort("state"))

    # --- C1. Cross-sectional associations between land-use trends and water trends -------------
    drivers = lu_trend + [c + "_pct" for c in schg]
    outcomes = [c for c in ["welldepth_slope", "delta_g_slope", "dG_mean_mm", "et_slope", "runoff_slope",
                            "total_area_pct_slope", "rabi_area_pct_slope", "zaid_area_pct_slope"] if c in data.columns]
    rows = []
    P_tr = data["precipitation_slope"].to_numpy().astype(float) if "precipitation_slope" in data.columns else None
    for d in drivers:
        for o in outcomes:
            x, y = data[d].to_numpy().astype(float), data[o].to_numpy().astype(float)
            m = ~(np.isnan(x) | np.isnan(y))
            if P_tr is not None:
                m &= ~np.isnan(P_tr)
            if m.sum() < 30:
                continue
            r, p = ss.spearmanr(x[m], y[m])
            pr = np.nan
            if P_tr is not None:  # partial Spearman, removing rainfall trend
                rx, ry, rz = ss.rankdata(x[m]), ss.rankdata(y[m]), ss.rankdata(P_tr[m])
                res = lambda a: a - np.polyval(np.polyfit(rz, a, 1), rz)
                pr = ss.pearsonr(res(rx), res(ry))[0]
            rows.append({"driver": d, "outcome": o, "n": int(m.sum()), "rho": r, "p": p, "partial_rho_rain": pr})
    corr = pl.DataFrame(rows)
    if corr.height:
        corr = corr.with_columns(pl.Series("q_BH", bh(corr["p"].to_numpy())))
        print("\n=== C1. Spearman: land-use change vs water change across MWS (|rho| >= 0.1 and q < 0.05) ===")
        print(corr.filter((pl.col("rho").abs() >= 0.1) & (pl.col("q_BH") < 0.05))
              .sort(pl.col("rho").abs(), descending=True))
        print("(full matrix of rho:)")
        print(corr.pivot(on="outcome", index="driver", values="rho"))

    # --- C2. Same relations within aquifer classes (geology confounds both) ---------------------
    if "aquifer_class" in data.columns and "welldepth_slope" in data.columns:
        print("\n=== C2. Within aquifer classes: rho(driver, welldepth slope) ===")
        rows = []
        for (cls,), g in data.group_by("aquifer_class"):
            if g.height < 50:
                continue
            for d in drivers:
                x, y = g[d].to_numpy().astype(float), g["welldepth_slope"].to_numpy().astype(float)
                m = ~(np.isnan(x) | np.isnan(y))
                if m.sum() >= 30:
                    r, p = ss.spearmanr(x[m], y[m])
                    rows.append({"aquifer_class": cls, "driver": d, "n": int(m.sum()), "rho": r, "p": p})
        if rows:
            print(pl.DataFrame(rows).pivot(on="aquifer_class", index="driver", values="rho"))

    # --- C3. Within-MWS, year-to-year: are years with more built-up / cropping / forest wetter or drier
    # for groundwater, once each MWS's own mean and the regional year effect are removed? ----------
    print("\n=== C3. Within-MWS panel correlations (two-way demeaned: MWS and year effects removed) ===")
    panel_vars = [c for c in ["built_up_area_pct", "tree_forest_area_pct", "shrub_scrub_area_pct",
                              "barrenlands_area_pct", "cropping_intensity", "delta_g", "et", "total_area_pct"]
                  if c in annual.columns]
    dm = annual.select("mws_id", "year", *panel_vars).with_columns(
        [(pl.col(c) - pl.col(c).mean().over("mws_id") - pl.col(c).mean().over("year") + pl.col(c).mean())
         .alias(c) for c in panel_vars]).drop_nulls()
    rows = []
    for d in [c for c in panel_vars if c not in ("delta_g", "et", "total_area_pct")]:
        for o in [c for c in ("delta_g", "et", "total_area_pct") if c in panel_vars]:
            r, p = ss.pearsonr(dm[d].to_numpy(), dm[o].to_numpy())
            rows.append({"driver": d, "outcome": o, "r_within": r, "p": p, "n_mws_years": dm.height})
    if rows:
        print(pl.DataFrame(rows))

    # --- C4. Contrast groups: strongly urbanising / deforesting MWS vs the rest -----------------
    print("\n=== C4. Groundwater outcome by land-use-change group (median welldepth slope, mm/yr) ===")
    for d in [c for c in ["built_up_area_pct_slope", "tree_forest_area_pct_slope", "cropping_intensity_slope",
                          "total_tree_cover_decrease_area_pct", "total_urbanization_area_pct"] if c in data.columns]:
        g = data.with_columns(pl.col(d).qcut(5, labels=["Q1", "Q2", "Q3", "Q4", "Q5"], allow_duplicates=True).alias("q"))
        print(f"\n{d} quintiles:")
        print(g.group_by("q").agg(pl.len().alias("n"), pl.col(d).median().alias("driver_median"),
                                  *[pl.col(c).median() for c in ["welldepth_slope", "dG_mean_mm", "et_slope"]
                                    if c in g.columns]).sort("q"))


if __name__ == "__main__":
    main()
```

Part A summarises what land use did (slopes in percentage points of MWS area per year), and part B what water did (welldepth/delta_g trends and seasonal surface-water area).
C1 is the main result: land-use-change vs water-change correlations that survive the multiple-testing correction, with partial_rho_rain showing whether they hold once rainfall trends are removed.
C2 checks whether the relations hold within each aquifer class, and C3 checks them within MWS over time (two-way demeaned), which is less exposed to geography confounding.
C4 gives quintile tables in physical units (mm/yr) that are easy to read and check.
Treat all of this as hypothesis-generating: LULC classification noise and co-varying factors (irrigation, rainfall) can drive the correlations.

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

Question: I'm a researcher studying the impact of land use change on water availability in peninsular India. What can the CoreStack data tell me about this relationship? Give me a thorough exploratory analysis.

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
   "type": "find_concepts",
   "params": {
    "text": "land use change",
    "entity_type": "mws",
    "k": 10
   },
   "why": "Maps the broad phrase 'land use change' to KG concepts (deforestation, urban conversion, cropping intensity, commons, mining) that the analysis should examine."
  },
  {
   "type": "find_concepts",
   "params": {
    "text": "water availability",
    "entity_type": "mws",
    "k": 8
   },
   "why": "Maps 'water availability' to KG stocks (groundwater, surface water, soil moisture) to use as outcome variables."
  },
  {
   "type": "explain_link",
   "params": {
    "source": "tree_cover",
    "target": "groundwater_storage",
    "max_hops": 4
   },
   "why": "Gives causal paths, expected signs and required contexts linking land cover to groundwater, so correlations can be interpreted."
  },
  {
   "type": "enumerate_outcomes",
   "params": {
    "concept": "cropping_intensity",
    "hops": 2
   },
   "why": "Shows how agricultural intensification affects extraction, ET and water stocks, the main land-use-water channel in peninsular India."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["aquifer", "rainfall", "terrain", "canal"]
   },
   "why": "Defines context classes for stratifying the exploratory analysis, since land use-water edges differ between hard rock vs alluvium, rainfall regimes and canal commands."
  }
 ],
 "notes": "The KG does not define 'peninsular India' as a region; the code must select states or basins. Confounders for each specific land-use/water pair should be checked once concrete pairs are chosen."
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
Question: I'm a researcher studying the impact of land use change on water availability in peninsular India. What can the CoreStack data tell me about this relationship? Give me a thorough exploratory analysis.
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. find_concepts({"text": "land use change", "entity_type": "mws", "k": 10})
Concepts matching 'land use change':
- deforestation (flow): Clearing of tree cover; also called deforestation, tree felling, forest clearing, forest loss; measured by forest_to_farm_frac (o024, sign +), tcd_frac (o025, sign +)
- urban_conversion (flow): Conversion to built-up; also called urbanisation, urbanization, built-up expansion, land conversion; measured by farm_to_built_frac (o027, sign +), urb_frac (o028, sign +), built_slope_pp (o029, sign +)
- cropping_intensity (ratio): Cropping intensity; also called cropping intensity, double cropping, area cropped more than once, land use intensity; measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +)
- productivity.farmland_abandonment (condition): Farmland going out of use; also called fallow land, farmland abandonment, land going out of cultivation, current fallows; measured by no indicator; it is diagnosed by the derived rule productivity.farmland_abandonment (describe_condition gives its signals and thresholds)
- soil_health (stock): Soil and land condition; also called soil health, land degradation, soil condition, degraded land; measured by degr_frac (o047, sign -), farm_to_barren_scrub_frac (o048, sign -)
- groundwater.water_balance_deficit (condition): Water use exceeds rainfall; also called water balance, water balance deficit, water use exceeds rainfall, water budget deficit; measured by no indicator; it is diagnosed by the derived rule groundwater.water_balance_deficit (describe_condition gives its signals and thresholds)
- groundwater_extraction (flow): Groundwater extraction; also called groundwater use, pumping, over-pumping, borewell irrigation; measured by irr_share (o017, sign +)
- productivity.farmland_abandonment (condition): Farmland going out of use; grounding partly grounded
- commons_area (stock): Area of commons; also called commons, common lands, village commons, gauchar; measured by f_commons (o045, sign +)
- evapotranspiration (flow): Evapotranspiration; also called evapotranspiration, ET, crop water use, evaporation; measured by et_p_ratio (o040, sign +), et_slope (o041, sign +)

### 2. find_concepts({"text": "water availability", "entity_type": "mws", "k": 8})
Concepts matching 'water availability':
- surface_water_storage (stock): Surface water storage; also called surface water, tanks and ponds, water bodies, surface water availability; measured by swb_frac (o035, sign +), swb_rabi_persist (o036, sign +), swb_rabi_slope_pct (o037, sign +)
- groundwater_storage (stock): Groundwater storage; also called groundwater, groundwater level, water table, groundwater availability; measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more
- livestock_water_scarcity (condition): Water scarcity for livestock; also called livestock water scarcity, water for cattle, drinking water for animals; measured by no indicator; it is diagnosed by the derived rule livestock_water_scarcity (describe_condition gives its signals and thresholds)
- groundwater.water_balance_deficit (condition): Water use exceeds rainfall; also called water balance, water balance deficit, water use exceeds rainfall, water budget deficit; measured by no indicator; it is diagnosed by the derived rule groundwater.water_balance_deficit (describe_condition gives its signals and thresholds)
- drinking_water_insecurity (condition): Drinking-water scarcity and quality risk; also called drinking water, drinking water scarcity, water quality, fluoride; measured by no indicator in the KG
- drinking_water.scarcity (condition): Drinking water scarcity; also called drinking water scarcity, drinking water shortage, tanker dependence; measured by no indicator; it is diagnosed by the derived rule drinking_water.scarcity (describe_condition gives its signals and thresholds)
- drinking_water.mining (condition): Mining near water sources; also called mining near water sources, mining pollution, water contamination from mining; measured by no indicator; it is diagnosed by the derived rule drinking_water.mining (describe_condition gives its signals and thresholds)
- livestock_water_fodder_stress (condition): Livestock water and fodder stress; also called fodder scarcity, livestock stress, fodder shortage, cattle water shortage; measured by tlu_per_ha (o062, sign +)

### 3. explain_link({"source": "tree_cover", "target": "groundwater_storage", "max_hops": 4})
Causal paths between Tree and forest cover (tree_cover) and Groundwater storage (groundwater_storage), up to 4 edges.

Paths from source to target:
- net sign unclear: e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation]

Edges on these paths, with mechanisms:
- e027: Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested.
- e088: Recharge fills groundwater storage.

How each concept on the paths is measured:
- Tree and forest cover (tree_cover): f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +)
- Groundwater recharge (groundwater_recharge): no indicator in the KG
- Groundwater storage (groundwater_storage): dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more
Accumulation edges (e088) link a flow to the CHANGE in a stock: compare the flow with the stock's trend, not its level.
Edges with unclear sign (e027): the data can be evidence about them, not a test of them.

### 4. enumerate_outcomes({"concept": "cropping_intensity", "hops": 2})
Outcomes of Cropping intensity (cropping_intensity) in the KG, up to 2 causal edges away.
Cropping intensity itself is measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).

Hop 1 (direct outcomes):
- e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal] — Where no canal exists, a second crop is irrigated from wells and borewells. Groundwater extraction is measured by irr_share (o017, sign +).
- e043: Cropping intensity --(+)--> Irrigation expanding on a depleting aquifer [definitional] — Defines the stress (with S_gw). Irrigation expanding on a depleting aquifer is measured by no indicator; it is diagnosed by the derived rule groundwater.irrigation_expansion (describe_condition gives its signals and thresholds).

Hop 2 (further outcomes):
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation] — Draft in excess of recharge lowers storage. Groundwater storage is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
- e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism] — Irrigation raises evapotranspiration above what rainfall alone supports. Evapotranspiration is measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- e090: Groundwater extraction --(+)--> Stage of groundwater extraction [definitional] — Stage of extraction = extraction / extractable recharge x 100. Stage of groundwater extraction is measured by soge_stage (o018, sign +, block_to_mws), soge_class (o019, sign +, block_to_mws).

1 edges hold only in some contexts (canal); test them only in micro-watersheds of that class.

### 5. describe_contexts({"dimensions": ["aquifer", "rainfall", "terrain", "canal"]})
Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- terrain (Terrain): hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25`
  edges that hold only in some terrain classes: e016
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

### Indicator definitions (computed per micro-watershed over its years)
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- irr_share: Non-kharif cropped share of cropland (share) = `mean(div(irr_ts, crop_ts))`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
- soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- double_slope_pp: Trend in double-cropped area (pp of MWS per yr) = `slope(div(dbl_ts, area)) * 100`
- ci_slope: Cropping intensity trend (per yr) = `slope(ci.cropping_intensity)`
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- et_slope: ET trend (mm/yr per yr) = `slope(hydro.et)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- aquifer_class: Aquifer class (class) = `aquifer.aquifer_class`
- f_hill: Hill-slope + ridge share (share) = `div(terrain.hill_slope_area + terrain.ridge_area, 100)`
- f_plain: Plain share (share) = `div(terrain.plain_area, 100)`
- n_canals: Canals intersecting MWS (count) = `canal.n`

### Context class definitions
- rainfall: semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300` (first match wins)
- aquifer: saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'` (first match wins)
- terrain: hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25` (first match wins)
- canal: canal_present if `n_canals >= 1`; no_canal if `n_canals == 0` (first match wins)

### Expression language used for indicators and context classes (SEFT's):
- `hydro.delta_g`, `lulc.tree_forest_area` ...: a CoRE Stack field (dataset.field); in CoRE Lens the column is usually the field name without the dataset prefix (check the column list).
- `mean, sum, min, max, std, cv, count`: over a micro-watershed's years; `frac(cond)`: share of years where cond holds; `slope(x)`: OLS trend per year; `late(x, k)` / `early(x, k)`: mean of the last / first k years; `first`, `last`.
- `div(a, b, d)`: a / b, or d when b is 0; `nz(x)`: null as 0; `a if c else b`; comparisons and `and / or / not` as in Python.
- `ctx.aquifer == 'hard_rock'`: the micro-watershed's class in a context dimension (see context class definitions).
- Signals are graded 0 below the threshold, 0.5 at it, rising to 1 at the severe threshold; a direction 'low' signal fires when the value is at or below the threshold.

Use the grounded clarification above to decide what to compute, where (which contexts) and what result to expect. Cite the KG ids (edges like e006, indicators like dg_share) in comments where the code relies on them. Where the clarification says something cannot be measured, say so in the output instead of substituting silently.

Question: I'm a researcher studying the impact of land use change on water availability in peninsular India. What can the CoreStack data tell me about this relationship? Give me a thorough exploratory analysis.

Return the script in a single ```python code block, followed by at most five lines on how to read its output.
````

### Response

````text
```python
#!/usr/bin/env python3
"""
Exploratory analysis: land use change vs water availability in peninsular India (CoRE Stack via CoRE Lens).

KG framing (find_concepts / explain_link / enumerate_outcomes):
  Land use change concepts and indicators
    - deforestation: forest_to_farm_frac (o024), tcd_frac (o025)
    - urban_conversion: farm_to_built_frac (o027), urb_frac (o028), built_slope_pp (o029)
    - cropping_intensity: ci_mean (o020), double_slope_pp (o021), ci_slope (o022)
    - soil_health (sign -): degr_frac (o047), farm_to_barren_scrub_frac (o048)
    - tree_cover: f_forest (o042), net_tree_frac (o043), tree_slope_pp (o044)
  Water availability concepts and indicators
    - groundwater_storage: dg_mean (o031), dg_late_mean (o032), dg_share (o033), dg_neg_frac (o034, sign -)
    - surface_water_storage: swb_frac (o035), swb_rabi_persist (o036), swb_rabi_slope_pct (o037)
    - evapotranspiration: et_p_ratio (o040), et_slope (o041); stage of extraction soge_stage (o018, block level)
  Expected signs to check:
    H1 cropping intensity -> +extraction -> -groundwater storage (e006, e007), ONLY where canal = no_canal
    H2 cropping intensity -> +ET (e006 -> e008): ci vs et_p_ratio / et_slope positive
    H3 cropping intensity -> +stage of extraction (e090 via e006/e007): ci_mean vs soge_stage positive (block-level, coarse)
    H4 tree cover -> recharge -> storage (e027 unclear, e088 +): evidence only, no sign expected
  e007/e088 are ACCUMULATION edges: compare flows/drivers with the CHANGE of storage (dg trend, late-early),
  not with its level. All context-bound edges are tested within the context class.
  Rainfall (e002) confounds everything: partial correlations control for rain_norm.

Assumptions: peninsular India = states in --states; lulc/static areas in ha; terrain areas in % of MWS;
canal column 'canal_n' (uncertain); irr_share proxy = non-kharif cropped share of cropped area.
NOT measurable (no KG indicator): groundwater recharge, farmland abandonment (only a derived rule),
drinking-water conditions. They are not substituted.
"""
import argparse
import sys

import numpy as np
import polars as pl
from scipy import stats as sps

from core_lens import AoI
from core_lens.entities import MWSEntity

PENINSULAR = ["Maharashtra", "Karnataka", "Telangana", "Andhra Pradesh", "Tamil Nadu", "Kerala", "Goa", "Odisha"]


def require(df, cols, label):
    miss = [c for c in cols if c not in df.columns]
    if miss:
        sys.exit(f"ERROR [{label}]: missing column(s) {miss}. Available: {sorted(df.columns)}")


def has(df, *cols):
    return all(c in df.columns for c in cols)


def slope_expr(y):
    xc = pl.col("year") - pl.col("year").mean()
    return (xc * (y - y.mean())).sum() / (xc * xc).sum()


def pspear(d, x, y, controls=()):
    d = d.select([x, y, *controls]).drop_nulls()
    d = d.filter(pl.all_horizontal([pl.col(c).is_finite() for c in d.columns]))
    n = d.height
    if n < 20:
        return np.nan, np.nan, n
    rx, ry = sps.rankdata(d[x]), sps.rankdata(d[y])
    if controls:
        Z = np.column_stack([np.ones(n)] + [sps.rankdata(d[c]) for c in controls])
        rx = rx - Z @ np.linalg.lstsq(Z, rx, rcond=None)[0]
        ry = ry - Z @ np.linalg.lstsq(Z, ry, rcond=None)[0]
    r = np.corrcoef(rx, ry)[0, 1]
    dof = n - 2 - len(controls)
    p = 2 * sps.t.sf(abs(r * np.sqrt(dof / max(1e-12, 1 - r * r))), dof)
    return r, p, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="DATA_ROOT")
    ap.add_argument("--states", nargs="+", default=PENINSULAR)
    args = ap.parse_args()

    AoI.register(MWSEntity)
    view = AoI(args.data, state=args.states).mws
    st, an = view.static.df(), view.annual.df()
    require(an, ["mws_id", "year", "precipitation", "et", "delta_g", "cropping_intensity", "tree_forest_area"], "annual")
    require(st, ["mws_id", "area_ha", "rain_factor"], "static")
    skipped = []

    years = sorted(an["year"].unique().drop_nulls().to_list())
    k = 3
    early, late = years[:k], years[-k:]
    an = an.join(st.select(["mws_id", "area_ha"]), on="mws_id", how="left")

    aggs = [
        pl.col("precipitation").mean().alias("precip_mean"),
        pl.col("delta_g").mean().alias("dg_mean"),                                                   # o031
        (pl.col("delta_g").mean() / pl.col("precipitation").mean()).alias("dg_share"),               # o033
        (pl.col("delta_g") < 0).mean().alias("dg_neg_frac"),                                         # o034
        pl.col("delta_g").filter(pl.col("year").is_in(late)).mean().alias("dg_late_mean"),           # o032
        (pl.col("delta_g").filter(pl.col("year").is_in(late)).mean()
         - pl.col("delta_g").filter(pl.col("year").is_in(early)).mean()).alias("dg_change"),
        slope_expr(pl.col("delta_g")).alias("dg_slope"),
        (pl.col("et").sum() / pl.col("precipitation").sum()).alias("et_p_ratio"),                    # o040
        slope_expr(pl.col("et")).alias("et_slope"),                                                  # o041
        pl.col("cropping_intensity").mean().alias("ci_mean"),                                        # o020
        slope_expr(pl.col("cropping_intensity")).alias("ci_slope"),                                  # o022
        (pl.col("tree_forest_area") / pl.col("area_ha")).mean().alias("f_forest"),                   # o042
        (100 * slope_expr(pl.col("tree_forest_area") / pl.col("area_ha"))).alias("tree_slope_pp"),   # o044
    ]
    if has(an, "doubly_cropped_area"):
        aggs.append((100 * slope_expr(pl.col("doubly_cropped_area") / pl.col("area_ha"))).alias("double_slope_pp"))  # o021
    if has(an, "built_up_area"):
        aggs.append((100 * slope_expr(pl.col("built_up_area") / pl.col("area_ha"))).alias("built_slope_pp"))  # o029
    else:
        skipped.append("built_slope_pp (built_up_area missing)")
    crop_cols = ["single_kharif_cropped_area", "single_non_kharif_cropped_area", "doubly_cropped_area", "triply_cropped_area"]
    if has(an, *crop_cols):
        irr = pl.col("single_non_kharif_cropped_area") + pl.col("doubly_cropped_area") + pl.col("triply_cropped_area")
        crop = irr + pl.col("single_kharif_cropped_area")
        aggs.append((irr / crop).mean().alias("irr_share"))                                         # o017 (extraction proxy)
    else:
        skipped.append("irr_share (cropped-area columns missing)")
    if has(an, "total_area", "rabi_area", "kharif_area"):
        aggs += [(pl.col("total_area") / pl.col("area_ha")).mean().alias("swb_frac"),               # o035
                 (pl.col("rabi_area") / pl.col("kharif_area")).mean().alias("swb_rabi_persist"),     # o036
                 (100 * slope_expr(pl.col("rabi_area")) / pl.col("rabi_area").mean()).alias("swb_rabi_slope_pct")]  # o037
    else:
        skipped.append("surface water indicators (swb columns missing)")
    per = an.group_by("mws_id").agg(aggs)

    canal_col = next((c for c in ["canal_n", "n_canals"] if c in st.columns), None)
    keep = [c for c in ["mws_id", "state", "area_ha", "rain_factor", "aquifer_class", "class_name", "soge_dev",
                        "hill_slope_area", "ridge_area", "plain_area", canal_col, "forest_to_farm_area",
                        "total_tree_cover_decrease_area", "total_tree_cover_increase_area", "tree_farm_to_built_up_area",
                        "total_urbanization_area", "total_degradation_area", "farm_to_barren_area",
                        "farm_to_scrub_land_area"] if c and c in st.columns]
    df = per.join(st.select(keep), on="mws_id", how="left")
    A = pl.col("area_ha")
    derived = {
        "forest_to_farm_frac": ("forest_to_farm_area",), "tcd_frac": ("total_tree_cover_decrease_area",),
        "farm_to_built_frac": ("tree_farm_to_built_up_area",), "urb_frac": ("total_urbanization_area",),
        "degr_frac": ("total_degradation_area",),
    }
    for name, (src,) in derived.items():
        if src in df.columns:
            df = df.with_columns((pl.col(src) / A).alias(name))
        else:
            skipped.append(f"{name} ({src} missing)")
    if has(df, "farm_to_barren_area", "farm_to_scrub_land_area"):
        df = df.with_columns(((pl.col("farm_to_barren_area") + pl.col("farm_to_scrub_land_area")) / A)
                             .alias("farm_to_barren_scrub_frac"))                                    # o048
    if has(df, "total_tree_cover_increase_area", "total_tree_cover_decrease_area"):
        df = df.with_columns(((pl.col("total_tree_cover_increase_area") - pl.col("total_tree_cover_decrease_area")) / A)
                             .alias("net_tree_frac"))                                                # o043
    df = df.with_columns(rain_norm=pl.col("precip_mean") * pl.col("rain_factor"))                   # o002
    soge = pl.col("class_name") if "class_name" in df.columns else pl.lit(None, dtype=pl.Utf8)
    df = df.with_columns(
        rainfall=pl.when(pl.col("rain_norm") < 900).then(pl.lit("semi_arid"))
        .when(pl.col("rain_norm") < 1300).then(pl.lit("dry_subhumid")).otherwise(pl.lit("humid")),
        aquifer=pl.when(soge.is_in(["Saline", "Salinity"])).then(pl.lit("saline"))
        .when(pl.col("aquifer_class") == "Alluvium").then(pl.lit("alluvium"))
        .when(pl.col("aquifer_class") == "Hard Rock").then(pl.lit("hard_rock")).otherwise(pl.lit("other"))
        if "aquifer_class" in df.columns else pl.lit("unknown"),
        canal=(pl.when(pl.col(canal_col) >= 1).then(pl.lit("canal_present")).otherwise(pl.lit("no_canal"))
               if canal_col else pl.lit("unknown")),
    )
    if has(df, "hill_slope_area", "ridge_area", "plain_area"):
        fh = (pl.col("hill_slope_area") + pl.col("ridge_area")) / 100
        df = df.with_columns(terrain=pl.when(fh >= 0.25).then(pl.lit("hilly"))
                             .when(pl.col("plain_area") / 100 < 0.6).then(pl.lit("undulating")).otherwise(pl.lit("plain")))
    else:
        df = df.with_columns(terrain=pl.lit("unknown")); skipped.append("terrain context")
    if canal_col is None:
        skipped.append("canal context (H1 cannot be restricted to no_canal)")

    pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(20)
    print("=" * 95)
    print(f"Peninsular India ({', '.join(args.states)}): {df.height} MWS, years {years[0]}-{years[-1]}; "
          f"early {early} vs late {late}")
    for s in skipped:
        print("SKIPPED/MISSING:", s)
    print("NOT MEASURABLE: groundwater recharge (no indicator; only via storage, e088), farmland abandonment "
          "(derived rule only), drinking-water conditions. Not substituted.")

    luc = [c for c in ["ci_mean", "ci_slope", "double_slope_pp", "irr_share", "f_forest", "tree_slope_pp", "net_tree_frac",
                       "forest_to_farm_frac", "tcd_frac", "urb_frac", "farm_to_built_frac", "built_slope_pp",
                       "degr_frac", "farm_to_barren_scrub_frac"] if c in df.columns]
    water = [c for c in ["dg_mean", "dg_share", "dg_change", "dg_slope", "dg_neg_frac", "et_p_ratio", "et_slope",
                         "swb_frac", "swb_rabi_persist", "swb_rabi_slope_pct", "soge_dev"] if c in df.columns]

    print("\n[1] Descriptive statistics")
    print(df.select(luc + water + ["rain_norm"]).describe())
    print("\n[2] Context mix")
    for c in ["state", "rainfall", "aquifer", "terrain", "canal"]:
        if c in df.columns:
            print(f"  {c}:", dict(df.group_by(c).len().sort("len", descending=True).iter_rows()))

    print("\n[3] Land-use change x water indicators: partial Spearman controlling rain_norm (pooled)")
    rows = []
    for x in luc:
        for y in water:
            r, p, n = pspear(df, x, y, ["rain_norm"])
            rows.append({"land_use": x, "water": y, "r": r, "p": p, "n": n})
    mat = pl.DataFrame(rows)
    print(mat.pivot(on="water", index="land_use", values="r").with_columns(pl.selectors.numeric().round(2)))
    print("  strongest pairs (|r|, p<0.01):")
    print(mat.filter(pl.col("p") < 0.01).with_columns(absr=pl.col("r").abs()).sort("absr", descending=True).head(15))

    print("\n[4] KG hypotheses, tested in the contexts where the edges hold (partial on rain_norm)")
    tests = [
        ("H1 e006>e007 ci_mean -> dg_change (accumulation: use CHANGE)", "ci_mean", "dg_change", "-", "canal", "no_canal"),
        ("H1 e006>e007 ci_slope -> dg_slope", "ci_slope", "dg_slope", "-", "canal", "no_canal"),
        ("H1 contrast: canal_present (edge not expected)", "ci_mean", "dg_change", "~0", "canal", "canal_present"),
        ("H2 e006>e008 ci_mean -> et_p_ratio", "ci_mean", "et_p_ratio", "+", None, None),
        ("H2 e008 ci_slope -> et_slope", "ci_slope", "et_slope", "+", None, None),
        ("H3 e090 ci_mean -> soge_dev (block level)", "ci_mean", "soge_dev", "+", None, None),
        ("H4 e027>e088 f_forest -> dg_change (sign unclear)", "f_forest", "dg_change", "?", None, None),
        ("H4 e027>e088 tree_slope_pp -> dg_slope (sign unclear)", "tree_slope_pp", "dg_slope", "?", None, None),
    ]
    for label, x, y, exp, dim, cls in tests:
        if x not in df.columns or y not in df.columns:
            print(f"  {label}: skipped (missing {x} or {y})"); continue
        sub = df.filter(pl.col(dim) == cls) if dim else df
        r, p, n = pspear(sub, x, y, ["rain_norm"])
        ok = ("consistent" if (exp == "+" and r > 0 and p < 0.05) or (exp == "-" and r < 0 and p < 0.05)
              else "not supported" if exp in "+-" else "evidence only")
        print(f"  {label:58s} [{cls or 'all'}] r={r:+.3f} p={p:.2g} n={n} expect {exp}: {ok}")
    if "aquifer" in df.columns:
        print("  H1 by aquifer within no_canal (hard rock should respond faster):")
        for aq in ["hard_rock", "alluvium"]:
            r, p, n = pspear(df.filter((pl.col("canal") == "no_canal") & (pl.col("aquifer") == aq)),
                             "ci_mean", "dg_change", ["rain_norm"])
            print(f"    {aq:10s} r={r:+.3f} p={p:.2g} n={n}")

    print("\n[5] Stratified view: median water indicators by cropping-intensity tercile and canal class")
    print(df.drop_nulls("ci_mean").with_columns(
        ci_tercile=pl.col("ci_mean").qcut(3, labels=["low", "mid", "high"], allow_duplicates=True)
    ).group_by(["canal", "ci_tercile"]).agg(
        [pl.len().alias("n")] + [pl.col(c).median() for c in ["dg_share", "dg_change", "et_p_ratio"] + (["soge_dev"] if "soge_dev" in df.columns else [])]
    ).sort(["canal", "ci_tercile"]))

    print("\n[6] By rainfall regime x terrain: medians of land-use change and storage change")
    print(df.group_by(["rainfall", "terrain"]).agg(
        [pl.len().alias("n")] + [pl.col(c).median() for c in ["ci_slope", "tree_slope_pp", "dg_change", "et_slope"]]
        + ([pl.col("urb_frac").median()] if "urb_frac" in df.columns else [])
    ).sort(["rainfall", "terrain"]))

    print("\n[7] Did land use and storage shift together over time? Paired early vs late window (Wilcoxon)")
    w = an.filter(pl.col("year").is_in(early + late)).with_columns(
        period=pl.when(pl.col("year").is_in(late)).then(pl.lit("late")).otherwise(pl.lit("early"))
    ).group_by(["mws_id", "period"]).agg(ci=pl.col("cropping_intensity").mean(), dg=pl.col("delta_g").mean(),
                                          et=pl.col("et").mean(), p=pl.col("precipitation").mean())
    wide = w.pivot(on="period", index="mws_id", values=["ci", "dg", "et", "p"]).drop_nulls()
    for v in ["ci", "et", "dg", "p"]:
        a, b = wide[f"{v}_early"].to_numpy(), wide[f"{v}_late"].to_numpy()
        stat, p = sps.wilcoxon(a, b) if len(a) > 10 else (np.nan, np.nan)
        print(f"  {v:3s}: median early {np.median(a):9.3f} late {np.median(b):9.3f}  p={p:.2g}")


if __name__ == "__main__":
    main()
```
Section [3] is an exploratory map of how each land-use change indicator moves with each water indicator, net of rainfall. Read it together with [4], where the edges are tested only in the contexts where they hold.
In [4], H1 (cropping intensity lowering storage through e006 and e007) should come out negative only in no_canal MWS, and most strongly in hard rock. H2 and H3 should be positive. H4 (tree cover) is evidence only, because the KG gives e027 an unclear sign.
Storage is always compared through its change (dg_change, dg_slope), as the accumulation edges require.
[5]–[6] show the same patterns as medians by tercile and context, so they can be checked by eye. [7] shows whether cropping intensity, ET and storage shifted between the early and late windows, with rainfall given alongside as the confounder.
Groundwater recharge and farmland abandonment have no indicator, so they are reported as not measurable rather than substituted.

````

## KGLens call 1: find_concepts

Parameters (LLM): `{"text": "land use change", "entity_type": "mws", "k": 10}`

Concepts matching 'land use change':
- deforestation (flow): Clearing of tree cover; also called deforestation, tree felling, forest clearing, forest loss; measured by forest_to_farm_frac (o024, sign +), tcd_frac (o025, sign +)
- urban_conversion (flow): Conversion to built-up; also called urbanisation, urbanization, built-up expansion, land conversion; measured by farm_to_built_frac (o027, sign +), urb_frac (o028, sign +), built_slope_pp (o029, sign +)
- cropping_intensity (ratio): Cropping intensity; also called cropping intensity, double cropping, area cropped more than once, land use intensity; measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +)
- productivity.farmland_abandonment (condition): Farmland going out of use; also called fallow land, farmland abandonment, land going out of cultivation, current fallows; measured by no indicator; it is diagnosed by the derived rule productivity.farmland_abandonment (describe_condition gives its signals and thresholds)
- soil_health (stock): Soil and land condition; also called soil health, land degradation, soil condition, degraded land; measured by degr_frac (o047, sign -), farm_to_barren_scrub_frac (o048, sign -)
- groundwater.water_balance_deficit (condition): Water use exceeds rainfall; also called water balance, water balance deficit, water use exceeds rainfall, water budget deficit; measured by no indicator; it is diagnosed by the derived rule groundwater.water_balance_deficit (describe_condition gives its signals and thresholds)
- groundwater_extraction (flow): Groundwater extraction; also called groundwater use, pumping, over-pumping, borewell irrigation; measured by irr_share (o017, sign +)
- productivity.farmland_abandonment (condition): Farmland going out of use; grounding partly grounded
- commons_area (stock): Area of commons; also called commons, common lands, village commons, gauchar; measured by f_commons (o045, sign +)
- evapotranspiration (flow): Evapotranspiration; also called evapotranspiration, ET, crop water use, evaporation; measured by et_p_ratio (o040, sign +), et_slope (o041, sign +)

## KGLens call 2: find_concepts

Parameters (LLM): `{"text": "water availability", "entity_type": "mws", "k": 8}`

Concepts matching 'water availability':
- surface_water_storage (stock): Surface water storage; also called surface water, tanks and ponds, water bodies, surface water availability; measured by swb_frac (o035, sign +), swb_rabi_persist (o036, sign +), swb_rabi_slope_pct (o037, sign +)
- groundwater_storage (stock): Groundwater storage; also called groundwater, groundwater level, water table, groundwater availability; measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more
- livestock_water_scarcity (condition): Water scarcity for livestock; also called livestock water scarcity, water for cattle, drinking water for animals; measured by no indicator; it is diagnosed by the derived rule livestock_water_scarcity (describe_condition gives its signals and thresholds)
- groundwater.water_balance_deficit (condition): Water use exceeds rainfall; also called water balance, water balance deficit, water use exceeds rainfall, water budget deficit; measured by no indicator; it is diagnosed by the derived rule groundwater.water_balance_deficit (describe_condition gives its signals and thresholds)
- drinking_water_insecurity (condition): Drinking-water scarcity and quality risk; also called drinking water, drinking water scarcity, water quality, fluoride; measured by no indicator in the KG
- drinking_water.scarcity (condition): Drinking water scarcity; also called drinking water scarcity, drinking water shortage, tanker dependence; measured by no indicator; it is diagnosed by the derived rule drinking_water.scarcity (describe_condition gives its signals and thresholds)
- drinking_water.mining (condition): Mining near water sources; also called mining near water sources, mining pollution, water contamination from mining; measured by no indicator; it is diagnosed by the derived rule drinking_water.mining (describe_condition gives its signals and thresholds)
- livestock_water_fodder_stress (condition): Livestock water and fodder stress; also called fodder scarcity, livestock stress, fodder shortage, cattle water shortage; measured by tlu_per_ha (o062, sign +)

## KGLens call 3: explain_link

Parameters (LLM): `{"source": "tree_cover", "target": "groundwater_storage", "max_hops": 4}`

Causal paths between Tree and forest cover (tree_cover) and Groundwater storage (groundwater_storage), up to 4 edges.

Paths from source to target:
- net sign unclear: e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation]

Edges on these paths, with mechanisms:
- e027: Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested.
- e088: Recharge fills groundwater storage.

How each concept on the paths is measured:
- Tree and forest cover (tree_cover): f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +)
- Groundwater recharge (groundwater_recharge): no indicator in the KG
- Groundwater storage (groundwater_storage): dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more
Accumulation edges (e088) link a flow to the CHANGE in a stock: compare the flow with the stock's trend, not its level.
Edges with unclear sign (e027): the data can be evidence about them, not a test of them.

## KGLens call 4: enumerate_outcomes

Parameters (LLM): `{"concept": "cropping_intensity", "hops": 2}`

Outcomes of Cropping intensity (cropping_intensity) in the KG, up to 2 causal edges away.
Cropping intensity itself is measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).

Hop 1 (direct outcomes):
- e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal] — Where no canal exists, a second crop is irrigated from wells and borewells. Groundwater extraction is measured by irr_share (o017, sign +).
- e043: Cropping intensity --(+)--> Irrigation expanding on a depleting aquifer [definitional] — Defines the stress (with S_gw). Irrigation expanding on a depleting aquifer is measured by no indicator; it is diagnosed by the derived rule groundwater.irrigation_expansion (describe_condition gives its signals and thresholds).

Hop 2 (further outcomes):
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation] — Draft in excess of recharge lowers storage. Groundwater storage is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
- e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism] — Irrigation raises evapotranspiration above what rainfall alone supports. Evapotranspiration is measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- e090: Groundwater extraction --(+)--> Stage of groundwater extraction [definitional] — Stage of extraction = extraction / extractable recharge x 100. Stage of groundwater extraction is measured by soge_stage (o018, sign +, block_to_mws), soge_class (o019, sign +, block_to_mws).

1 edges hold only in some contexts (canal); test them only in micro-watersheds of that class.

## KGLens call 5: describe_contexts

Parameters (LLM): `{"dimensions": ["aquifer", "rainfall", "terrain", "canal"]}`

Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- terrain (Terrain): hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25`
  edges that hold only in some terrain classes: e016
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

## Clarification sent with the KG-guided prompt

## Grounded clarification from the knowledge graph
Question: I'm a researcher studying the impact of land use change on water availability in peninsular India. What can the CoreStack data tell me about this relationship? Give me a thorough exploratory analysis.
The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation ids (o031) and indicator ids (dg_share) can be cited in code comments.

### 1. find_concepts({"text": "land use change", "entity_type": "mws", "k": 10})
Concepts matching 'land use change':
- deforestation (flow): Clearing of tree cover; also called deforestation, tree felling, forest clearing, forest loss; measured by forest_to_farm_frac (o024, sign +), tcd_frac (o025, sign +)
- urban_conversion (flow): Conversion to built-up; also called urbanisation, urbanization, built-up expansion, land conversion; measured by farm_to_built_frac (o027, sign +), urb_frac (o028, sign +), built_slope_pp (o029, sign +)
- cropping_intensity (ratio): Cropping intensity; also called cropping intensity, double cropping, area cropped more than once, land use intensity; measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +)
- productivity.farmland_abandonment (condition): Farmland going out of use; also called fallow land, farmland abandonment, land going out of cultivation, current fallows; measured by no indicator; it is diagnosed by the derived rule productivity.farmland_abandonment (describe_condition gives its signals and thresholds)
- soil_health (stock): Soil and land condition; also called soil health, land degradation, soil condition, degraded land; measured by degr_frac (o047, sign -), farm_to_barren_scrub_frac (o048, sign -)
- groundwater.water_balance_deficit (condition): Water use exceeds rainfall; also called water balance, water balance deficit, water use exceeds rainfall, water budget deficit; measured by no indicator; it is diagnosed by the derived rule groundwater.water_balance_deficit (describe_condition gives its signals and thresholds)
- groundwater_extraction (flow): Groundwater extraction; also called groundwater use, pumping, over-pumping, borewell irrigation; measured by irr_share (o017, sign +)
- productivity.farmland_abandonment (condition): Farmland going out of use; grounding partly grounded
- commons_area (stock): Area of commons; also called commons, common lands, village commons, gauchar; measured by f_commons (o045, sign +)
- evapotranspiration (flow): Evapotranspiration; also called evapotranspiration, ET, crop water use, evaporation; measured by et_p_ratio (o040, sign +), et_slope (o041, sign +)

### 2. find_concepts({"text": "water availability", "entity_type": "mws", "k": 8})
Concepts matching 'water availability':
- surface_water_storage (stock): Surface water storage; also called surface water, tanks and ponds, water bodies, surface water availability; measured by swb_frac (o035, sign +), swb_rabi_persist (o036, sign +), swb_rabi_slope_pct (o037, sign +)
- groundwater_storage (stock): Groundwater storage; also called groundwater, groundwater level, water table, groundwater availability; measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more
- livestock_water_scarcity (condition): Water scarcity for livestock; also called livestock water scarcity, water for cattle, drinking water for animals; measured by no indicator; it is diagnosed by the derived rule livestock_water_scarcity (describe_condition gives its signals and thresholds)
- groundwater.water_balance_deficit (condition): Water use exceeds rainfall; also called water balance, water balance deficit, water use exceeds rainfall, water budget deficit; measured by no indicator; it is diagnosed by the derived rule groundwater.water_balance_deficit (describe_condition gives its signals and thresholds)
- drinking_water_insecurity (condition): Drinking-water scarcity and quality risk; also called drinking water, drinking water scarcity, water quality, fluoride; measured by no indicator in the KG
- drinking_water.scarcity (condition): Drinking water scarcity; also called drinking water scarcity, drinking water shortage, tanker dependence; measured by no indicator; it is diagnosed by the derived rule drinking_water.scarcity (describe_condition gives its signals and thresholds)
- drinking_water.mining (condition): Mining near water sources; also called mining near water sources, mining pollution, water contamination from mining; measured by no indicator; it is diagnosed by the derived rule drinking_water.mining (describe_condition gives its signals and thresholds)
- livestock_water_fodder_stress (condition): Livestock water and fodder stress; also called fodder scarcity, livestock stress, fodder shortage, cattle water shortage; measured by tlu_per_ha (o062, sign +)

### 3. explain_link({"source": "tree_cover", "target": "groundwater_storage", "max_hops": 4})
Causal paths between Tree and forest cover (tree_cover) and Groundwater storage (groundwater_storage), up to 4 edges.

Paths from source to target:
- net sign unclear: e027: Tree and forest cover --(unclear)--> Groundwater recharge [mechanism] ; e088: Groundwater recharge --(+)--> Groundwater storage [accumulation]

Edges on these paths, with mechanisms:
- e027: Tree cover improves infiltration but plantations also transpire more; the net effect on recharge is contested.
- e088: Recharge fills groundwater storage.

How each concept on the paths is measured:
- Tree and forest cover (tree_cover): f_forest (o042, sign +), net_tree_frac (o043, sign +), tree_slope_pp (o044, sign +)
- Groundwater recharge (groundwater_recharge): no indicator in the KG
- Groundwater storage (groundwater_storage): dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more
Accumulation edges (e088) link a flow to the CHANGE in a stock: compare the flow with the stock's trend, not its level.
Edges with unclear sign (e027): the data can be evidence about them, not a test of them.

### 4. enumerate_outcomes({"concept": "cropping_intensity", "hops": 2})
Outcomes of Cropping intensity (cropping_intensity) in the KG, up to 2 causal edges away.
Cropping intensity itself is measured by ci_mean (o020, sign +), double_slope_pp (o021, sign +), ci_slope (o022, sign +).

Hop 1 (direct outcomes):
- e006: Cropping intensity --(+)--> Groundwater extraction [mechanism; holds only where canal = no_canal] — Where no canal exists, a second crop is irrigated from wells and borewells. Groundwater extraction is measured by irr_share (o017, sign +).
- e043: Cropping intensity --(+)--> Irrigation expanding on a depleting aquifer [definitional] — Defines the stress (with S_gw). Irrigation expanding on a depleting aquifer is measured by no indicator; it is diagnosed by the derived rule groundwater.irrigation_expansion (describe_condition gives its signals and thresholds).

Hop 2 (further outcomes):
- e007: Groundwater extraction --(-)--> Groundwater storage [accumulation] — Draft in excess of recharge lowers storage. Groundwater storage is measured by dg_mean (o031, sign +), dg_late_mean (o032, sign +), dg_share (o033, sign +) and 1 more.
- e008: Groundwater extraction --(+)--> Evapotranspiration [mechanism] — Irrigation raises evapotranspiration above what rainfall alone supports. Evapotranspiration is measured by et_p_ratio (o040, sign +), et_slope (o041, sign +).
- e090: Groundwater extraction --(+)--> Stage of groundwater extraction [definitional] — Stage of extraction = extraction / extractable recharge x 100. Stage of groundwater extraction is measured by soge_stage (o018, sign +, block_to_mws), soge_class (o019, sign +, block_to_mws).

1 edges hold only in some contexts (canal); test them only in micro-watersheds of that class.

### 5. describe_contexts({"dimensions": ["aquifer", "rainfall", "terrain", "canal"]})
Context classes (each micro-watershed falls in the first class whose condition holds):
- rainfall (Rainfall regime (rain_norm: CoRE precipitation rescaled to the district normal)): semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300`
  edges that hold only in some rainfall classes: e037
- aquifer (Aquifer): saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'`
  edges that hold only in some aquifer classes: e003, e010, e018, e035, e038
- terrain (Terrain): hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25`
  edges that hold only in some terrain classes: e016
- canal (Canal access): canal_present if `n_canals >= 1`; no_canal if `n_canals == 0`
  edges that hold only in some canal classes: e006, e009, e014, e015, e017

### Indicator definitions (computed per micro-watershed over its years)
- f_forest: Tree/forest share (share) = `mean(div(lulc.tree_forest_area, area))`
- net_tree_frac: Net tree cover change (share) = `tci_frac - tcd_frac`
- tree_slope_pp: Trend in tree cover share (pp per yr) = `slope(div(lulc.tree_forest_area, area)) * 100`
- dg_mean: Groundwater storage change (mean) (mm/yr) = `mean(hydro.delta_g)`
- dg_late_mean: Groundwater change, last 3 years (mm/yr) = `late(hydro.delta_g, 3)`
- dg_share: Groundwater balance as a share of rainfall (share of rainfall) = `div(mean(hydro.delta_g), mean(hydro.precipitation))`
- dg_neg_frac: Years with net groundwater loss (share of years) = `frac(hydro.delta_g < 0)`
- irr_share: Non-kharif cropped share of cropland (share) = `mean(div(irr_ts, crop_ts))`
- soge_stage: Stage of groundwater extraction (%) = `soge.soge_dev`
- soge_class: Groundwater assessment category (block) (class) = `soge.class_name`
- ci_mean: Cropping intensity (mean) (ratio) = `mean(ci.cropping_intensity)`
- double_slope_pp: Trend in double-cropped area (pp of MWS per yr) = `slope(div(dbl_ts, area)) * 100`
- ci_slope: Cropping intensity trend (per yr) = `slope(ci.cropping_intensity)`
- et_p_ratio: ET / precipitation (ratio) = `div(sum(hydro.et), sum(hydro.precipitation))`
- et_slope: ET trend (mm/yr per yr) = `slope(hydro.et)`
- rain_norm: Rainfall rescaled to district normal (mm/yr) = `precip_mean * rain_factor`
- aquifer_class: Aquifer class (class) = `aquifer.aquifer_class`
- f_hill: Hill-slope + ridge share (share) = `div(terrain.hill_slope_area + terrain.ridge_area, 100)`
- f_plain: Plain share (share) = `div(terrain.plain_area, 100)`
- n_canals: Canals intersecting MWS (count) = `canal.n`

### Context class definitions
- rainfall: semi_arid if `rain_norm < 900`; dry_subhumid if `rain_norm >= 900 and rain_norm < 1300`; humid if `rain_norm >= 1300` (first match wins)
- aquifer: saline if `(soge_class == 'Saline' or soge_class == 'Salinity')`; alluvium if `aquifer_class == 'Alluvium'`; hard_rock if `aquifer_class == 'Hard Rock'` (first match wins)
- terrain: hilly if `f_hill >= 0.25`; undulating if `f_hill < 0.25 and f_plain < 0.6`; plain if `f_plain >= 0.6 and f_hill < 0.25` (first match wins)
- canal: canal_present if `n_canals >= 1`; no_canal if `n_canals == 0` (first match wins)

### Expression language used for indicators and context classes (SEFT's):
- `hydro.delta_g`, `lulc.tree_forest_area` ...: a CoRE Stack field (dataset.field); in CoRE Lens the column is usually the field name without the dataset prefix (check the column list).
- `mean, sum, min, max, std, cv, count`: over a micro-watershed's years; `frac(cond)`: share of years where cond holds; `slope(x)`: OLS trend per year; `late(x, k)` / `early(x, k)`: mean of the last / first k years; `first`, `last`.
- `div(a, b, d)`: a / b, or d when b is 0; `nz(x)`: null as 0; `a if c else b`; comparisons and `and / or / not` as in Python.
- `ctx.aquifer == 'hard_rock'`: the micro-watershed's class in a context dimension (see context class definitions).
- Signals are graded 0 below the threshold, 0.5 at it, rising to 1 at the severe threshold; a direction 'low' signal fires when the value is at or below the threshold.
