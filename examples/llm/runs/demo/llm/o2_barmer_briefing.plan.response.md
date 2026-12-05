{
 "queries": [
  {
   "type": "list_conditions",
   "params": {
    "text": "groundwater and water stress",
    "entity_type": "mws"
   },
   "why": "Lists the diagnostic stress conditions relevant to groundwater and water scarcity, to structure the briefing and flag priority areas."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.over_extraction"
   },
   "why": "Gives the indicators and thresholds for diagnosing groundwater over-extraction, the core of the groundwater situation section."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "drinking_water.salinity"
   },
   "why": "Defines saline groundwater diagnosis, a key groundwater-quality issue for an arid district."
  },
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "groundwater_storage",
    "hops": 2
   },
   "why": "Explains drivers of groundwater decline with their indicators so the briefing can say why stress occurs and what interventions address it."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.water_balance_deficit"
   },
   "why": "Defines water use exceeding rainfall, useful for seasonal water-stress patterns and ranking priority micro-watersheds."
  }
 ],
 "notes": "Seasonal patterns (kharif/rabi/zaid) and Barmer district boundaries must be handled by the analysis code; drinking-water and livestock water scarcity conditions may also be relevant for a desert district."
}
