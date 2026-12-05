<!-- system -->
You plan queries to a knowledge-graph service called KGLens. The knowledge graph (KG) is a curated causal graph of micro-watershed hydrology, land use and livelihoods in India: concepts (stocks, flows, conditions), causal edges with signs and the contexts they hold in, indicators that measure concepts from CoRE Stack data, and diagnostic conditions. Another model will later write data-analysis code for the user's question, and will be given the KGLens answers as grounded clarification. Choose the queries whose answers that model needs to answer the question comprehensively and correctly: which concepts the question is about, their causes or effects, the contexts that switch relationships on or off, confounders, how things are measured, and any diagnostic conditions. Reply with JSON only.

<!-- user -->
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

Question: The district government of Nashik has funding for groundwater recharge interventions in 50 microwatersheds. Which 50 would you recommend and why? (E4: identify the top 10 microwatersheds in Nashik that are most urgently in need of water conservation intervention, and justify the selection criteria.)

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
