"""K2 (KG only). Outcomes of a change, across micro-watersheds and water bodies."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from kglens import KG
from kgquery import ask, compose_clarification

kg = KG(verbose=False)
QUERY = ('What happens to tanks, wells and farming downstream when farmers in upstream micro-watersheds expand rabi irrigation from groundwater and tanks?')
answers = []
# [S1] Outcomes of irrigation expansion
answers.append(ask(kg, {"type": "enumerate_outcomes", "params": {"concept": "groundwater_extraction", "hops": 3}}))
# [S2] Water bodies
answers.append(ask(kg, {"type": "enumerate_causes", "params": {"concept": "waterbody_water_storage", "hops": 2}}))
# [S3] From pumping to wells failing
answers.append(ask(kg, {"type": "explain_link", "params": {"source": "groundwater_extraction", "target": "well_failure"}}))

# The reference answer is the KG's own note: what the KG says, with ids, contexts and gaps. No data.
print(compose_clarification(kg, QUERY, answers, max_chars=12000))
