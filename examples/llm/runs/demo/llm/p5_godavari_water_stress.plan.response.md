{
 "queries": [
  {
   "type": "list_conditions",
   "params": {
    "text": "water stress",
    "entity_type": "mws"
   },
   "why": "Lists the diagnostic conditions that define water stress, so the code can score and rank micro-watersheds."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "groundwater.water_balance_deficit"
   },
   "why": "Gives indicators and thresholds for water use exceeding rainfall, a core water-stress measure."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "irrigation.rabi_water_shortfall"
   },
   "why": "Defines rabi-season water shortfall, needed for the seasonal dimension of stress."
  },
  {
   "type": "describe_condition",
   "params": {
    "condition": "drought.kharif_drought"
   },
   "why": "Defines kharif drought diagnosis, covering monsoon-season stress for the seasonal comparison."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["rainfall", "aquifer", "canal"]
   },
   "why": "Defines contexts whose thresholds differ, so stress is assessed and stratified correctly across the basin."
  }
 ],
 "notes": "Godavari basin boundaries and the exact season definitions (kharif, rabi, zaid) must be handled by the analysis code."
}
