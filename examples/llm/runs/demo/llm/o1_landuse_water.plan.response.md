{
 "queries": [
  {
   "type": "find_concepts",
   "params": {
    "text": "land use change",
    "entity_type": "mws",
    "k": 10
   },
   "why": "Maps the broad phrase 'land use change' to KG concepts (deforestation, urban conversion, cropping intensity, commons, mining) that the analysis should examine."
  },
  {
   "type": "find_concepts",
   "params": {
    "text": "water availability",
    "entity_type": "mws",
    "k": 8
   },
   "why": "Maps 'water availability' to KG stocks (groundwater, surface water, soil moisture) to use as outcome variables."
  },
  {
   "type": "explain_link",
   "params": {
    "source": "tree_cover",
    "target": "groundwater_storage",
    "max_hops": 4
   },
   "why": "Gives causal paths, expected signs and required contexts linking land cover to groundwater, so correlations can be interpreted."
  },
  {
   "type": "enumerate_outcomes",
   "params": {
    "concept": "cropping_intensity",
    "hops": 2
   },
   "why": "Shows how agricultural intensification affects extraction, ET and water stocks, the main land-use-water channel in peninsular India."
  },
  {
   "type": "describe_contexts",
   "params": {
    "dimensions": ["aquifer", "rainfall", "terrain", "canal"]
   },
   "why": "Defines context classes for stratifying the exploratory analysis, since land use-water edges differ between hard rock vs alluvium, rainfall regimes and canal commands."
  }
 ],
 "notes": "The KG does not define 'peninsular India' as a region; the code must select states or basins. Confounders for each specific land-use/water pair should be checked once concrete pairs are chosen."
}
