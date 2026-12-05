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
