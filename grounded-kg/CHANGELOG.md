# Changelog: SEFT causal graph to CoRE KG schema v0.1

Generated 2026-12-04 by `code/seft_to_grounded_kg/transform_seft.py` from SEFT `knowledge/causal_graph.json` version 0.3, commit `a77407d93914`. SEFT files are not changed.

## Updates

- 2026-12-03, SEFT `dbe1173`: First transformation of SEFT causal_graph.json v0.3.
- 2026-12-04, SEFT `bd487f5`: Moved to SEFT commit bd487f5 (waterbody-atlas branch), which replaces the modelled water-level trend (wl_trend) with the groundwater balance as a share of rainfall (dg_share). groundwater_storage now observes dg_share; shallow_water_table (relabelled 'Groundwater surplus') observes dg_share instead of wl_trend; groundwater_depth has no indicator. wl_trend stays in the indicator registry as a SEFT reference variable but observes nothing. Ground-truth labels re-read from the 1 Dec 2026 file.
- 2026-12-04, SEFT `a77407d`: Moved to SEFT commit a77407d (waterbody-atlas branch). It re-tunes rules and signals on the 1 Dec 2026 CoRE Stack data (kharif drought, unstable sowing, rabi water shortfall, declining intensity, forest fringe) and adds a context signal ctx_flat that gates rabi water shortfall. No causal-graph node, edge or indicator list changed, so concepts and edges are unchanged; rule triggers live in SEFT's rules, which are derived artefacts outside this graph.
- 2026-12-04, SEFT `a77407d`: Added the rule derivation (now code/seft_rules_to_derived/derive_rules.py, writing derived/): SEFT's 113 MWS signals, 28 stress and opportunity rules, 20 waterbody signals and 11 waterbody rules re-expressed as derived artefacts of the KG. Thresholds, triggers and intensities are SEFT's, unchanged; each signal and rule now carries a derivation (indicators, concepts, edges, contexts, archetypes), a check of whether the KG supports each evidence signal's direction, and a list of gaps. The graph itself is unchanged.
- 2026-12-04, SEFT `a77407d`: Moved into the grounded-knowledge-graphs repository: the grounded KG is in grounded-kg/, derived rules and signals in derived/, instance records in entity-data/, and the two scripts with the mapping spec in code/. Both scripts now take the path to a SEFT checkout (--seft). Content unchanged.
- 2026-12-04, SEFT `a77407d`: Added an 'aliases' field to concepts (schema v0.1, Variables > Identity): other names people, agencies and datasets use for a concept, including common Hindi terms, hand-authored in code/seft_to_grounded_kg/aliases.json for all 78 concepts. Aliases help find a concept from a phrase (kglens suggest); they do not establish identity. Concepts and edges are otherwise unchanged.

## Summary

- SEFT: 36 nodes, 87 edges, 28 rules.
- KG (MWS): 75 concepts (35 condition, 6 event, 17 flow, 4 ratio, 2 static_context, 11 stock), of which 28 are rule conditions; 157 edges (4 accumulation, 18 definitional, 71 mechanism, 63 observation, 1 structural).
- KG (waterbody): 3 concepts, 4 edges and 9 observation edges; 3 MWS-waterbody links.
- Indicators in the registry: 171; referenced but not found in SEFT's variables files: 0.
- Edges re-signed: 8; re-routed to a split node: 13; kind set by hand: 5; SEFT edges turned into context effects: 2; added: 7.
- Ground-truth labels converted to instance records: 145.

## Node splits and retyping

| SEFT node | SEFT type | SEFT label | New concepts (kind) |
| --- | --- | --- | --- |
| `D_rain_var` | driver | Monsoon variability and dry spells | `rainfall_variability` (flow), `dry_spell` (event), `drought` (event) **split** |
| `D_rain_amount` | driver | Rainfall amount | `rainfall` (flow) |
| `D_aquifer` | driver | Aquifer type and quality | `aquifer_type` (static_context) |
| `D_terrain` | driver | Slope and terrain | `terrain` (static_context) |
| `D_canal` | driver | Canal water import | `canal_inflow` (flow) |
| `D_flood` | driver | River floods | `river_flood` (event) |
| `D_market` | driver | Market and policy pull | `market_policy_pull` (condition) |
| `D_pop` | driver | Population and settlement growth | `population` (stock) |
| `D_livestock` | driver | Livestock numbers | `livestock_population` (stock) |
| `P_wells` | pressure | Well and borewell pumping | `groundwater_extraction` (flow), `stage_of_extraction` (ratio) **split** |
| `P_dbl` | pressure | Expansion of second-season cropping | `cropping_intensity` (ratio) |
| `P_canal` | pressure | Canal irrigation and seepage | `canal_irrigation` (flow), `canal_seepage` (flow) **split** |
| `P_forest_conv` | pressure | Clearing of tree cover | `deforestation` (flow) |
| `P_grazing` | pressure | Grazing on commons | `grazing_offtake` (flow) |
| `P_urban` | pressure | Conversion to built-up | `urban_conversion` (flow) |
| `P_tank_neglect` | pressure | Tank siltation and encroachment | `tank_siltation` (flow), `waterbody_encroachment` (flow) **split** |
| `S_gw` | state | Groundwater storage and levels | `groundwater_storage` (stock), `groundwater_depth` (ratio) **split** |
| `S_swb` | state | Surface water storage | `surface_water_storage` (stock) |
| `S_soilm` | state | Kharif soil moisture | `soil_moisture` (stock) |
| `S_et` | state | Landscape water consumption | `evapotranspiration` (flow) |
| `S_tree` | state | Tree and forest cover | `tree_cover` (stock) |
| `S_commons` | state | Condition of commons | `commons_area` (stock), `commons_vegetation` (stock) **split** |
| `S_soil` | state | Soil and land condition | `soil_health` (stock) |
| `S_wt_rise` | state | Groundwater surplus (shallow or rising water table) | `shallow_water_table` (condition) |
| `O_yield` | outcome | Crop failure and income loss | `crop_yield` (flow), `crop_failure` (event) **split** |
| `O_rabi` | outcome | Reduced rabi and summer cropping | `rabi_cropped_area` (ratio) |
| `O_wells` | outcome | Well failure, deeper drilling and debt | `well_failure` (event), `borewell_deepening` (flow), `household_debt` (condition) **split** |
| `O_drinking` | outcome | Drinking-water scarcity and quality risk | `drinking_water_insecurity` (condition) |
| `O_forest_liv` | outcome | Loss of forest-based livelihoods | `forest_livelihood_loss` (condition) |
| `O_migration` | outcome | Distress migration | `distress_migration` (flow) |
| `M_social` | state | Socio-economic deprivation | `socio_economic_deprivation` (condition) |
| `P_fire` | pressure | Forest fires | `forest_fire` (event) |
| `S_nutrients` | state | Soil nutrient status | `soil_nutrients` (stock) |
| `O_livestock` | outcome | Livestock water and fodder | `livestock_water_fodder_stress` (condition) |
| `O_fishery` | outcome | Fishery livelihoods | `fish_production` (flow) |
| `D_mining` | driver | Mining | `mining_extent` (stock) |

Added concept with no SEFT node: `groundwater_recharge` (flow).

Each of the 28 rules in `stresses` becomes a causal condition with the rule's id.

## Edges re-signed

SEFT's outcome nodes have no fixed orientation: some edges read `O_rabi` as rabi cropped area, others as reduced rabi area. In the schema every variable rises with more of the named thing, and every condition with holding. These edges were re-signed to fit that rule; the SEFT reading is kept in `seft_edge`.

| Edge | SEFT | KG | Reason |
| --- | --- | --- | --- |
| e012 `groundwater_storage` -> `drinking_water_insecurity` | `S_gw` + `O_drinking` | - | SEFT sign + read O_drinking as drinking water available; O_drinking is labelled scarcity. More storage, less insecurity. |
| e022 `soil_health` -> `crop_yield` | `S_soil` - `O_yield` | + | SEFT read O_yield as crop failure; routed to crop_yield, so better soil gives more output. |
| e026 `tree_cover` -> `forest_livelihood_loss` | `S_tree` + `O_forest_liv` | - | SEFT sign + read O_forest_liv as forest livelihoods; the node is labelled loss. More tree cover, less loss. |
| e055 `groundwater.over_extraction` -> `rabi_cropped_area` | `groundwater.over_extraction` + `O_rabi` | - | SEFT O_rabi is read as rabi area by S_gw>O_rabi (+) but as reduced rabi area here (+). Fixed orientation: rabi_cropped_area; over-extraction reduces it. |
| e060 `urban_encroachment` -> `crop_yield` | `urban_encroachment` + `O_yield` | - | Loss of farmland lowers output (crop_yield). |
| e062 `irrigation.rabi_water_shortfall` -> `rabi_cropped_area` | `irrigation.rabi_water_shortfall` + `O_rabi` | - | Shortfall reduces rabi cropped area. |
| e064 `soil.nutrient_deficiency` -> `crop_yield` | `soil.nutrient_deficiency` + `O_yield` | - | Deficiency lowers output (crop_yield). |
| e067 `productivity.declining_intensity` -> `crop_yield` | `productivity.declining_intensity` + `O_yield` | - | Fewer crops a year lower output (crop_yield). |

## Edges re-routed to split nodes

| Edge | SEFT | KG | Note |
| --- | --- | --- | --- |
| e001 | `D_rain_var` -> `S_soilm` | `dry_spell` -> `soil_moisture` | A dry spell is an event and soil moisture is a stock, which in the schema changes only through flows: infiltration in, evapotranspiration and drainage out. The edge is right in substance (dry spells deplete root-zone moisture because infiltration stops while ET continues), but the flow is not named. To expand: dry_spell -> infiltration (-), infiltration -> soil_moisture (+, accumulation). Rules can use the edge as it is in the meantime. |
| e002 | `D_rain_amount` -> `S_gw` | `rainfall` -> `groundwater_recharge` | Rainfall acts on recharge; storage via accumulation edge. |
| e003 | `D_rain_var` -> `S_gw` | `rainfall_variability` -> `groundwater_recharge` |  |
| e015 | `P_canal` -> `S_gw` | `canal_seepage` -> `groundwater_recharge` |  |
| e016 | `P_canal` -> `S_wt_rise` | `canal_seepage` -> `shallow_water_table` |  |
| e027 | `S_tree` -> `S_gw` | `tree_cover` -> `groundwater_recharge` |  |
| e034 | `P_tank_neglect` -> `S_swb` | `waterbody_encroachment` -> `surface_water_storage` | Siltation and encroachment reduce storage capacity, not water directly: silt is a stock in the tank bed that displaces water. At waterbody level this is already an accumulation edge (w001, waterbody_siltation -> waterbody_water_storage). At MWS level either define storage capacity as a stock, or keep these as shortcuts, since rules work with observed storage. SEFT's single node was split, so there is one edge per new source. |
| e039 | `flood_exposure` -> `O_yield` | `flood_exposure` -> `crop_failure` |  |
| e040 | `O_yield` -> `O_migration` | `crop_failure` -> `distress_migration` | Repeated crop failure. |
| e051 | `S_commons` -> `fodder.grazing_pressure` | `commons_area` -> `fodder.grazing_pressure` |  |
| e056 | `drought.kharif_drought` -> `O_yield` | `drought.kharif_drought` -> `crop_failure` |  |
| e058 | `irrigation.waterlogging` -> `O_yield` | `irrigation.waterlogging` -> `crop_failure` |  |
| e073 | `S_commons` -> `fodder.commons_degradation` | `commons_area` -> `fodder.commons_degradation` | Shrinking and less green commons: both split nodes. |

## Modifier edges turned into context effects

Two SEFT edges described something that changes how strongly another edge acts, not a cause. They are no longer edges; each is recorded as a `context_effects` entry on the edges it modifies, with the context, the direction of the effect (amplifies or dampens), the reasoning, and the original SEFT edge and sources.

- **`D_aquifer>S_gw`** -> context `ctx.aquifer == 'hard_rock'`, amplifies, on e089. SEFT had an edge from aquifer type to groundwater state: the low specific yield of hard rock (1-3%) turns each millimetre of storage lost into a large fall in the water level. Aquifer type does not cause storage or depth to change; it changes how strongly depth responds to storage. It is therefore recorded as a context effect on the storage -> depth edge, which downstream uses can read as 'expect larger water-level falls per unit of storage lost in hard rock'.
- **`M_social>O_forest_liv`** -> context `socio_economic_deprivation holds`, amplifies, on e026, e057, e079, e081. SEFT had an edge from socio-economic deprivation to forest-livelihood loss, reasoning that Scheduled Tribe and other deprived households depend most on forests. Deprivation does not cause forests to be lost; it makes the same forest loss hurt livelihoods more. It is therefore recorded as a context effect on every edge into forest-livelihood loss.

## Edge kinds set by hand

- e007 `groundwater_extraction` -> `groundwater_storage`: accumulation
- e025 `deforestation` -> `tree_cover`: accumulation
- e029 `grazing_offtake` -> `commons_vegetation`: accumulation
- e065 `groundwater_storage` -> `productivity.declining_intensity`: mechanism
- e085 `socio_economic_deprivation` -> `multidimensional_vulnerability`: definitional
- SEFT edges whose mechanism reads "Defines the stress" became definitional edges (variable -> condition).
- Each entry of a SEFT node's `indicators` list became an observation edge (63 at MWS level), with a sign where the indicator runs opposite to the concept.

## Edges added

- e088 `groundwater_recharge` -> `groundwater_storage` (accumulation, +): Added with groundwater_recharge.
- e089 `groundwater_storage` -> `groundwater_depth` (definitional, -): Added by the S_gw split.
- e090 `groundwater_extraction` -> `stage_of_extraction` (definitional, +): Added by the P_wells split.
- e091 `groundwater_recharge` -> `stage_of_extraction` (definitional, -): Added by the P_wells split.
- e092 `groundwater_depth` -> `shallow_water_table` (definitional, -): Added by retyping S_wt_rise as a condition.
- e093 `rainfall` -> `rainfall_variability` (structural, None): Added by the D_rain_var split.
- e094 `drought` -> `drought.kharif_drought` (definitional, +): Added by the D_rain_var split; links the drought event to the rule condition.

## Flags for review

### Shortcut edges

In the schema a stock changes only through flows (accumulation edges). A shortcut is a mechanism edge that points straight at a stock, leaving the flow in between unnamed. Shortcuts are allowed, and rules can use them, but they hide the place where an intervention or a measurement would act. Each note says which flow is hidden and how the edge could be expanded.

- **e001 `dry_spell` -> `soil_moisture`.** A dry spell is an event and soil moisture is a stock, which in the schema changes only through flows: infiltration in, evapotranspiration and drainage out. The edge is right in substance (dry spells deplete root-zone moisture because infiltration stops while ET continues), but the flow is not named. To expand: dry_spell -> infiltration (-), infiltration -> soil_moisture (+, accumulation). Rules can use the edge as it is in the meantime.
- **e004 `rainfall_variability` -> `surface_water_storage`.** Weak or patchy monsoons leave tanks partly filled. The flow in between is runoff into the waterbody. To expand: rainfall_variability -> runoff (-), runoff -> surface_water_storage (+, accumulation). runoff_ratio is already a CoRE indicator, so this expansion is cheap and would let rules use runoff directly.
- **e009 `evapotranspiration` -> `groundwater_storage`.** SEFT's reasoning: where evapotranspiration exceeds rainfall and no canal imports water, the excess must come from stored water. ET draws on groundwater only through pumping or capillary rise from a shallow water table, so the flow hidden here is extraction (or capillary loss). Two ways to clean it up: route it as evapotranspiration <-> groundwater_extraction (irrigation demand) -> storage, or treat it as the water-balance identity CoRE already computes (change in storage = P - Q - ET), which makes it a definitional edge rather than a mechanism.
- **e013 `groundwater_storage` -> `surface_water_storage`.** Falling groundwater cuts baseflow into streams and tanks and raises seepage losses from them; the flows are baseflow (in) and seepage (out). The same relation exists at waterbody level as the cross-entity edge w004 (MWS groundwater storage -> waterbody water storage). Keep this MWS-level edge as the aggregate view, and expand it through baseflow and seepage only if a rule needs them.
- **e021 `soil.erosion` -> `soil_health`.** Erosion appears in SEFT as a rule (a condition), but physically it is a flow: topsoil lost per year. The cleaner form is a flow topsoil_loss with an accumulation edge into soil_health (-), and the soil.erosion condition defined over that flow. Kept as a shortcut until a topsoil-loss variable is added.
- **e032 `urban_conversion` -> `surface_water_storage`.** Built-up expansion encroaches waterbody beds and changes the drainage into them. Two flows hide here: loss of storage capacity (encroachment) and changed inflow. waterbody_encroachment already exists as a flow (split from tank neglect), so this edge could be re-routed as urban_conversion -> waterbody_encroachment (+).
- **e033 `tank_siltation` -> `surface_water_storage`.** Siltation and encroachment reduce storage capacity, not water directly: silt is a stock in the tank bed that displaces water. At waterbody level this is already an accumulation edge (w001, waterbody_siltation -> waterbody_water_storage). At MWS level either define storage capacity as a stock, or keep these as shortcuts, since rules work with observed storage. SEFT's single node was split, so there is one edge per new source.
- **e034 `waterbody_encroachment` -> `surface_water_storage`.** Siltation and encroachment reduce storage capacity, not water directly: silt is a stock in the tank bed that displaces water. At waterbody level this is already an accumulation edge (w001, waterbody_siltation -> waterbody_water_storage). At MWS level either define storage capacity as a stock, or keep these as shortcuts, since rules work with observed storage. SEFT's single node was split, so there is one edge per new source.

### Shortcuts already expanded

These SEFT edges pointed at groundwater storage. They now act on the new `groundwater_recharge` flow, which reaches storage through accumulation edge e088. Nothing to decide unless the expansion is wrong.

- e002 `rainfall` -> `groundwater_recharge`
- e003 `rainfall_variability` -> `groundwater_recharge`
- e015 `canal_seepage` -> `groundwater_recharge`
- e027 `tree_cover` -> `groundwater_recharge`

### Concepts with no edges

These concepts exist (split from a SEFT node, or created from a SEFT rule) but no edge reaches them yet, so no rule pathway or what-if query can pass through them.

- **`agroforestry_opportunity`.** A SEFT opportunity rule with no causal-graph edge: its rule reads tree and farm signals directly. It needs definitional edges from the variables its rule uses (tree cover on farmland, rainfall regime) so that the rule's pathway can be traced.
- **`borewell_deepening`.** Split from SEFT's O_wells ('Well failure, deeper drilling and debt'). It has no edges yet; adding well_failure -> borewell_deepening (+) and borewell_deepening -> groundwater_extraction (+) would complete the competitive-deepening loop. No dataset observes it, but SEFT's community question gw_well_depth ('Has the depth of your borewell or dug well increased over the past 5-10 years?') answers it directly.
- **`groundwater.recharge_opportunity`.** A SEFT opportunity rule with no causal-graph edge. It should be defined over groundwater storage or depth and the contexts where recharge structures help (terrain, aquifer), so its derivation can be traced.
- **`household_debt`.** Split from O_wells ('debt'). No edges and no indicator. Candidate edges: borewell_deepening -> household_debt (+) and crop_failure -> household_debt (+). Observable only through community input.

### Variables with no indicator

No dataset column observes these variables, so a rule can only learn their value from a community input, or treat it as unknown. Each note names candidate indicators or questions.

- **`borewell_deepening`.** Split from SEFT's O_wells ('Well failure, deeper drilling and debt'). It has no edges yet; adding well_failure -> borewell_deepening (+) and borewell_deepening -> groundwater_extraction (+) would complete the competitive-deepening loop. No dataset observes it, but SEFT's community question gw_well_depth ('Has the depth of your borewell or dug well increased over the past 5-10 years?') answers it directly.
- **`canal_seepage`.** Split from P_canal. No dataset measures seepage; it is usually modelled from canal presence, command area and lining. Its edges (to recharge and to a shallow water table) carry SEFT's canal reasoning.
- **`crop_failure`.** Split from O_yield. No MWS-level indicator. Candidates: a sharp drop in kharif sown area in drought years (kharif_min_ratio), district crop-loss reports, or a community question.
- **`crop_yield`.** Split from O_yield. CoRE has no yield data at MWS level. Candidates: peak-season NDVI as a proxy, district crop statistics, or community input.
- **`distress_migration`.** No CoRE indicator. Candidates: Census migration tables (old), MGNREGA demand patterns, or community input.
- **`groundwater_depth`.** No indicator since SEFT commit bd487f5, which dropped the modelled water-level trend (wl_trend) because dividing storage change by specific yield magnifies it 30-50 times in low-yield aquifers. Depth can still be observed directly from CGWB or Atal Bhujal well records, or through SEFT's community question gw_well_depth.
- **`groundwater_recharge`.** Added; SEFT had no recharge node. CoRE's water balance gives the change in storage (P - Q - ET), not recharge on its own. Recharge could be estimated as that change plus extraction, which needs an extraction estimate, so this gap is tied to the extraction gap.
- **`tank_siltation`.** Split from P_tank_neglect. A proxy exists at waterbody level (falling fill relative to early years and to the tehsil); the link in links.json aggregates it to the MWS.
- **`waterbody_encroachment`.** Split from P_tank_neglect. Could be observed from change detection: waterbody area turning into built-up or farmland.
- **`well_failure`.** No dataset; observable through SEFT's community question gw_well_depth, whose option about dug wells going dry is close to a direct observation.

### Indicators referenced but not in SEFT's variables files

These come from SEFT node `indicators` lists but are not defined in `variables.json`; most are village or flat-table columns. They are kept in the registry with `found_in_seft: false`.

none

### Evidence

Every SEFT `sources` id is carried as an evidence item with method family `unverified` and review state `raw`; SEFT's hand-set confidence is kept as `confidence_seft` until confidence is computed.

## Waterbody and cross-catalogue additions

- w001 `waterbody_siltation` (waterbody) -> `waterbody_water_storage` (waterbody), same_entity: Silt displaces storage capacity.
- w002 `waterbody_water_storage` (waterbody) -> `zoi_cropping_intensity` (zone_of_influence), zone_of_influence: Water kept into rabi supports a second crop in the command and zone of influence.
- w003 `waterbody_water_storage` (waterbody) -> `groundwater_recharge` (mws), within: Percolation from tanks and ponds recharges groundwater in the containing MWS.
- w004 `groundwater_storage` (mws) -> `waterbody_water_storage` (waterbody), contains: Falling groundwater raises seepage losses from waterbodies and cuts baseflow into them.
- link `surface_water_storage` (MWS) <-> `waterbody_water_storage` (waterbody), contains: sum over waterbodies in the MWS
- link `tank_siltation` (MWS) <-> `waterbody_siltation` (waterbody), contains: sum over tanks in the MWS
- link `cropping_intensity` (MWS) <-> `zoi_cropping_intensity` (waterbody), zone_of_influence: same variable on a sub-area of the MWS

## Derived signals and rules

Written by `code/seft_rules_to_derived/derive_rules.py` to `derived/`. SEFT's signals and stress/opportunity rules are re-expressed as derived artefacts: thresholds, triggers and intensities unchanged, each with a derivation that links it to KG indicators, concepts, edges, contexts and archetypes. Full table and gap list: `derived/REPORT.md`.

- **MWS:** 28 rules (5 grounded, 15 partly grounded, 8 ungrounded); 113 signals (39 indicator not observed by any concept, 71 linked, 3 no indicator in registry); 82 evidence links (45 consistent, 1 inconsistent, 29 no concept, 5 no path, 2 unresolved; 40 cause, 3 effect, 5 shared cause, 34 unlinked).
- **Waterbody:** 11 rules (11 no condition in KG); 20 signals (8 indicator not observed by any concept, 7 linked, 5 no indicator in registry); no evidence links, because no rule has a condition concept in the KG yet.

Grounding: *grounded* = every evidence signal reaches the asserted condition along a KG path whose sign agrees with the signal and every context is in the KG; *partly grounded* = at least one consistent link; *ungrounded* = none; *no condition in KG* = the rule's condition is not yet a KG concept (all waterbody rules).
