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
