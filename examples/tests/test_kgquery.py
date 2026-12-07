"""Smoke test for the KGLens query interface: every query type, lenient parameters, composition."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from kglens import KG  # noqa: E402
from kgquery import CATALOG, ask, compose_clarification, heuristic_params, resolve_context  # noqa: E402

kg = KG(verbose=False)
cases = [
    ("find_concepts", {"text": "tank siltation"}),
    ("enumerate_causes", {"concept": "wells drying up", "context": "hard rock, no canal", "hops": 3}),
    ("enumerate_outcomes", {"concept": "deforestation"}),
    ("explain_link", {"source": ["deforestation", "urban_conversion"], "target": "groundwater_storage"}),
    ("find_confounders", {"source": "tree_cover", "target": "groundwater_storage"}),
    ("how_to_measure", {"concept": "groundwater recharge"}),
    ("list_conditions", {"about": "groundwater storage"}),
    ("describe_condition", {"condition": "groundwater over-extraction"}),
    ("describe_contexts", {"dimensions": ["aquifer", "canal"]}),
    ("causes", {"concept": "well_failure"}),                     # alias of a query type
]
answers = []
for t, p in cases:
    a = ask(kg, {"type": t, "params": p})
    assert a.note and not a.warnings, (t, a.warnings)
    assert all(x in kg.concepts or x in kg.edges or x in kg.indicators or x in kg.rules for x in a.element_ids()), t
    answers.append(a)
assert {c["type"] for c in CATALOG} == {a.type for a in answers}
assert resolve_context(kg, "basalt aquifer without canal, semi-arid")[0] == {"aquifer": "hard_rock", "canal": "no_canal", "rainfall": "semi_arid"}
assert heuristic_params(kg, "explain_link", "do microwatersheds with more forest cover show better groundwater recharge?")["source"] == "forest cover"
text = compose_clarification(kg, "test", answers)
assert "Indicator definitions" in text and "`ctx_aquifer`" in text and "Where these are in the data" in text
print(f"ok: {len(answers)} queries, clarification {len(text) // 4} tokens")
