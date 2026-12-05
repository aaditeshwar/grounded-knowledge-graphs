{
 "queries": [
  {
   "type": "explain_link",
   "params": {
    "source": "tree_cover",
    "target": "groundwater_recharge",
    "max_hops": 4
   },
   "why": "Gives the causal paths from forest cover to recharge, their expected signs and the contexts each edge needs, so the observed association can be checked against theory."
  },
  {
   "type": "find_confounders",
   "params": {
    "source": "tree_cover",
    "target": "groundwater_recharge",
    "hops": 2
   },
   "why": "Identifies other drivers of recharge (rainfall, terrain, aquifer type, etc.) with indicators so the analysis can control or stratify for them."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "groundwater_recharge"
   },
   "why": "Specifies the CoRE Stack indicator, unit and biases for recharge, the outcome variable."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "tree_cover"
   },
   "why": "Specifies the CoRE Stack indicator for forest cover and its time coverage, needed for the decadal comparison."
  },
  {
   "type": "describe_contexts",
   "params": {
    "concept": "groundwater_recharge"
   },
   "why": "Shows which contexts (aquifer, terrain, rainfall regime) switch the forest-recharge edges on or off, so results can be stratified."
  }
 ],
 "notes": "The KG does not define the Godavari basin boundary or the decade time windows; the analysis code must select Godavari micro-watersheds and split the period (e.g. early vs late years) itself."
}
