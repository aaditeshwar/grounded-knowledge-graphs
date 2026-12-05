{
 "queries": [
  {
   "type": "list_conditions",
   "params": {
    "text": "hydrological stress",
    "entity_type": "mws"
   },
   "why": "Lists the stress conditions that together define hydrological health, so stress can be compared consistently across both basins."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.water_balance_deficit"
   },
   "why": "Gives the indicators and thresholds for water use exceeding rainfall, a central metric for basin-level stress."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.over_extraction"
   },
   "why": "Defines groundwater over-extraction diagnosis, another core stress metric to compute per basin over time."
  },
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "groundwater_storage",
    "hops": 2
   },
   "why": "Lists drivers of groundwater change (rainfall, extraction, cropping, canals) with indicators, needed to explain why one basin is more stressed."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["rainfall", "aquifer", "canal", "gw_category"]
   },
   "why": "Defines contexts so the basin comparison can account for differences in rainfall regime, aquifer type and canal coverage."
  }
 ],
 "notes": "Basin boundaries and the decade time window are not in the KG; the code must assign micro-watersheds to Krishna or Godavari and compute trends."
}
