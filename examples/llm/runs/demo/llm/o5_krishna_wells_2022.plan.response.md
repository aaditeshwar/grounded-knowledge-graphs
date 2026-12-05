{
 "queries": [
  {
   "type": "enumerate_causes",
   "params": {
    "concept": "well_failure",
    "hops": 3
   },
   "why": "Lists what makes wells dry up (extraction, low recharge, dry spells, cropping) with signs, contexts and indicators, to build candidate explanations."
  },
  {
   "type": "explain_link",
   "params": {
    "source": "rainfall",
    "target": "well_failure",
    "max_hops": 4
   },
   "why": "Shows the paths from rainfall to well failure, so the analysis can test whether rainfall timing (not total) or recharge explains failure despite normal totals."
  },
  {
   "type": "find_confounders",
   "params": {
    "source": "rainfall",
    "target": "well_failure",
    "hops": 2
   },
   "why": "Identifies non-rainfall causes (extraction, cropping intensity, borewell deepening) with indicators to check in 2022."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "well_failure"
   },
   "why": "Gives the indicator or nearest proxies for wells drying, since well status may not be directly observed in CoRE Stack."
  },
  {
   "type": "how_to_measure",
   "params": {
    "concept": "dry_spell"
   },
   "why": "Specifies how dry spells are measured, to check intra-season rainfall distribution in a year with normal total rainfall."
  }
 ],
 "notes": "Farmer reports and specific well locations are not in the KG; the code must select Krishna basin micro-watersheds and compare 2022 against prior years."
}
