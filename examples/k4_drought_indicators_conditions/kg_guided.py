"""K4 (KG only). Measurement and diagnostic rules, without data."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from kglens import KG
from kgquery import ask, compose_clarification

kg = KG(verbose=False)
QUERY = ('Which indicators would show that a micro-watershed is heading towards agricultural drought, and which conditions does the system use to diagnose it?')
answers = []
# [S1] How drought is observed
answers.append(ask(kg, {"type": "how_to_measure", "params": {"concept": "drought"}}))
# [S2] Conditions about drought
answers.append(ask(kg, {"type": "list_conditions", "params": {"about": "drought"}}))
# [S3] How the drought condition is computed
answers.append(ask(kg, {"type": "describe_condition", "params": {"condition": "drought.kharif_drought"}}))

# The reference answer is the KG's own note: what the KG says, with ids, contexts and gaps. No data.
print(compose_clarification(kg, QUERY, answers, max_chars=12000))
