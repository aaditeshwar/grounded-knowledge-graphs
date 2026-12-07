"""K5 (KG only). Confounders of an observed association."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from kglens import KG
from kgquery import ask, compose_clarification

kg = KG(verbose=False)
QUERY = ('Is the link between forest cover and groundwater recharge causal, or could something else explain why forested micro-watersheds seem to have better groundwater?')
answers = []
# [S1] Paths from tree cover to storage
answers.append(ask(kg, {"type": "explain_link", "params": {"source": "tree_cover", "target": "groundwater_storage"}}))
# [S2] Common causes
answers.append(ask(kg, {"type": "find_confounders", "params": {"source": "tree_cover", "target": "groundwater_storage"}}))
# [S3] How each is measured
answers.append(ask(kg, {"type": "how_to_measure", "params": {"concept": "tree_cover"}}))

# The reference answer is the KG's own note: what the KG says, with ids, contexts and gaps. No data.
print(compose_clarification(kg, QUERY, answers, max_chars=12000))
