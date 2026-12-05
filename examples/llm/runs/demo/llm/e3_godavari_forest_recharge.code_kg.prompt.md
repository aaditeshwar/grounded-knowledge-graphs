<!-- system -->
You are an expert Python data analyst who writes code with the CoRE Lens library and Polars to answer questions about Indian micro-watersheds from CoRE Stack data. Write one complete, runnable Python script. Use the CoRE Lens API as documented; do not invent other libraries or data. Explain the reasoning briefly in comments, state the assumptions you make, and print the answer in a form a domain expert can check.

<!-- user -->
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
