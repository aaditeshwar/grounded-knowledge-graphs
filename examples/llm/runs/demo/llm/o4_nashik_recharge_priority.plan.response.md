{
 "queries": [
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.recharge_opportunity"
   },
   "why": "Gives the indicators, thresholds and context gates for where recharge interventions are suitable, the main selection criterion."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.over_extraction"
   },
   "why": "Defines groundwater over-extraction, used to rank micro-watersheds by urgency of need."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.water_balance_deficit"
   },
   "why": "Defines water use exceeding rainfall, a further urgency signal for ranking."
  },
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "groundwater_recharge",
    "hops": 2
   },
   "why": "Lists what drives recharge (terrain, aquifer, rainfall, land cover, waterbodies) with indicators, to justify where interventions will be effective."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["aquifer", "terrain", "gw_category"]
   },
   "why": "Defines aquifer, terrain and groundwater category classes so selection can respect where recharge works (e.g. hard rock, slope)."
  }
 ],
 "notes": "The KG does not give Nashik district boundaries, intervention costs or a ranking method; combining need and suitability into a top-50 (and top-10) list is left to the analysis code."
}
