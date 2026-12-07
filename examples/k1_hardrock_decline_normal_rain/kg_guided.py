"""K1 (KG only). Causes of falling storage in a context, without data."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from kglens import KG
from kgquery import ask, compose_clarification

kg = KG(verbose=False)
QUERY = ('Why can groundwater keep falling in hard-rock, semi-arid micro-watersheds even in years of normal rainfall?')
answers = []
# [S1] Causes of storage decline in the context
answers.append(ask(kg, {"type": "enumerate_causes", "params": {"concept": "groundwater_storage", "context": "hard rock, semi arid", "hops": 2}}))
# [S2] Why rainfall alone does not refill it
answers.append(ask(kg, {"type": "explain_link", "params": {"source": "rainfall", "target": "groundwater_storage", "context": "hard rock, semi arid"}}))
# [S3] Which contexts switch the links
answers.append(ask(kg, {"type": "describe_contexts", "params": {"concept": "groundwater_storage"}}))

# The reference answer is the KG's own note: what the KG says, with ids, contexts and gaps. No data.
print(compose_clarification(kg, QUERY, answers, max_chars=12000))
