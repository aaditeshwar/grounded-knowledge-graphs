{
 "queries": [
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "groundwater_storage",
    "hops": 2
   },
   "why": "Lists what drives groundwater levels (recharge, extraction, rainfall, land cover, waterbodies) with indicators, so recovery can be attributed to intervention-related drivers rather than rainfall alone."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "groundwater_storage"
   },
   "why": "Specifies the CoRE Stack indicator, unit and biases for groundwater level so 'recovery' can be computed as a trend over time."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["terrain", "aquifer", "rainfall", "canal", "gw_category"]
   },
   "why": "Defines terrain, aquifer, rainfall regime, canal and groundwater category classes as indicator expressions, giving the features to match Luni micro-watersheds with similar ones elsewhere."
  },
  {
   "type": "find_confounders",
   "params": {
    "source": "groundwater_recharge",
    "target": "groundwater_storage",
    "hops": 2
   },
   "why": "Identifies non-intervention causes of groundwater change (rainfall variability, canal inflow, reduced extraction) to control for when selecting genuine recovery cases."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.recharge_opportunity"
   },
   "why": "Shows how recharge potential is diagnosed, which helps characterise the Luni target and which intervention types fit similar settings."
  }
 ],
 "notes": "The KG does not record specific watershed interventions or basin boundaries; identifying what interventions occurred in recovering micro-watersheds (e.g. new waterbodies, tree cover gain) must be inferred from data changes or external records."
}
