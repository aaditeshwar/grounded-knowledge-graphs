"""K3 (KG only). A context that switches a causal link on or off."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from kglens import KG
from kgquery import ask, compose_clarification

kg = KG(verbose=False)
QUERY = ('How does access to canal irrigation change the way rainfall variability affects cropping intensity?')
answers = []
# [S1] Rainfall variability to cropping
answers.append(ask(kg, {"type": "explain_link", "params": {"source": "rainfall_variability", "target": "cropping_intensity"}}))
# [S2] Canal context
answers.append(ask(kg, {"type": "describe_contexts", "params": {"dimensions": ["canal"], "concept": "cropping_intensity"}}))
# [S3] What canal water does
answers.append(ask(kg, {"type": "enumerate_outcomes", "params": {"concept": "canal_irrigation", "hops": 2}}))

# The reference answer is the KG's own note: what the KG says, with ids, contexts and gaps. No data.
print(compose_clarification(kg, QUERY, answers, max_chars=12000))
