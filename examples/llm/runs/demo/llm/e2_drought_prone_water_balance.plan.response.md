{
 "queries": [
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.water_balance_deficit"
   },
   "why": "Gives the diagnostic rule, indicators and thresholds for water use exceeding rainfall, the core of a water balance analysis."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "drought.kharif_drought"
   },
   "why": "Defines how drought-prone micro-watersheds are identified so the analysis can select the drought-prone regions."
  },
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "groundwater_storage",
    "hops": 2
   },
   "why": "Lists the inflows (rainfall, recharge, canal seepage) and outflows (extraction, evapotranspiration) that make up the water balance, with signs, contexts and indicators."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "evapotranspiration"
   },
   "why": "Specifies the CoRE Stack fields and units for water use, needed to compute the balance against rainfall."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["rainfall", "aquifer", "canal"]
   },
   "why": "Defines rainfall regimes, aquifer types and canal presence so results can be stratified and drought-prone areas delineated."
  }
 ],
 "notes": "The KG has no explicit 'drought-prone region' concept; it is approximated by the recurrent kharif drought condition and semi-arid rainfall context. National-scale aggregation and time-series trend choices are left to the analysis code."
}
