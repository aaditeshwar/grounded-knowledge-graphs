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
