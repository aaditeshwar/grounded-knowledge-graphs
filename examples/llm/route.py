"""route: decide what a question needs before any code is written.

One short LLM call returns JSON (constrained by a JSON schema where the backend supports it):

    kind     kg_only       the KG answers it: how or why something works, in general or in a kind of place
             data_only     the data answers it for named places: amounts, changes, comparisons, rankings, tests
             kg_and_data   the KG decides what to compute and the data answers it for named places
             out_of_scope  neither the KG nor the data is about it
    scope    in | partly | out      ("partly": some of what it asks is in neither; listed in `missing`)
    places   [{named, role: subject | example, type, contexts: {dimension: class}}]
    missing  what the question asks for that neither the KG nor the data holds
    why      one line

Then `decide()` applies the rules that do not need a model: a question that needs data and names no
subject place becomes `needs_place`; every subject place is resolved to cached data (coredata.resolve_place),
with a stand-in chosen by matching the contexts the model gave for a place outside the cache.
What the prompt says the system covers is generated from the KG (concept labels, context classes) and the
data schema (column labels by group); nothing in it is written for particular questions.
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

EX = pathlib.Path(__file__).resolve().parent.parent
for p in (str(EX), str(EX / "llm")):
    if p not in sys.path:
        sys.path.insert(0, p)
import coredata  # noqa: E402
import datadoc  # noqa: E402

KINDS = ("kg_only", "data_only", "kg_and_data", "out_of_scope")
PLACE_TYPES = ("tehsil", "district", "state", "basin", "region", "village", "other")

ROUTE_SYSTEM = (
    "You route questions for a system about Indian micro-watersheds (about 1000 ha each). It has two sources: "
    "(1) a knowledge graph (KG) of causes and effects in hydrology, land use, farming and livelihoods, with the contexts "
    "(rainfall regime, aquifer, terrain, groundwater category, canal access, cropping) in which they hold, and diagnostic "
    "conditions; (2) data per micro-watershed for some cached places, listed below. Decide what the question needs. "
    "kg_only: it asks how or why things work, in general or in a kind of place, and needs no numbers for a particular place "
    "('how does canal access change the effect of rainfall on cropping', 'what happens downstream when upstream farmers "
    "irrigate more'). "
    "data_only: it asks for amounts, changes, comparisons, rankings or tests for places, and names the quantities "
    "directly enough that no causal reasoning is needed to choose them (rainfall in 2019, literacy by tehsil). "
    "kg_and_data: it needs numbers for places, and choosing what to compute needs causal knowledge: it asks about the "
    "impact, effects or consequences of something, its causes or reasons, what is stressed or at risk, or what to "
    "prioritise, even when it names a place and a year. "
    "out_of_scope: neither source is about it (prices, politics, health care). A place that is not cached is never a reason "
    "for out_of_scope: the system finds a stand-in. A quantity the data lacks (soil moisture, village-level values) is not "
    "either, when the KG knows how it is observed or what it relates to. Give each place as the question writes it (a basin stays a basin, a district a "
    "district), not a larger or nearby cached place: the system chooses the data. A place given only as an illustration "
    "('areas like X') has role example; "
    "a place the answer must be computed for has role subject. For each place, give the contexts you believe it has, "
    "using only the listed classes, or leave them out if unsure. Reply with JSON only."
)


def route_schema() -> dict:
    ctx = {d: {"type": "string", "enum": cls} for d, cls in coredata.CTX_DIMS.items()}
    return {"type": "object", "required": ["kind", "scope", "places"],
            "properties": {
                "kind": {"type": "string", "enum": list(KINDS)},
                "scope": {"type": "string", "enum": ["in", "partly", "out"]},
                "places": {"type": "array", "maxItems": 4, "items": {
                    "type": "object", "required": ["named", "role"],
                    "properties": {"named": {"type": "string"}, "role": {"type": "string", "enum": ["subject", "example"]},
                                   "type": {"type": "string", "enum": list(PLACE_TYPES)},
                                   "contexts": {"type": "object", "properties": ctx}}}},
                "missing": {"type": "array", "maxItems": 4, "items": {"type": "string"}},
                "why": {"type": "string"}}}


def coverage_text(kg) -> str:
    concepts = "; ".join(sorted({(c.get("label") or c["id"]) for c in kg.concepts.values()}))
    ctx = "; ".join(f"{d}: {', '.join(cls)}" for d, cls in coredata.CTX_DIMS.items())
    rules = "; ".join(sorted({(r.get("label") or r["id"]).split(":")[0] for r in kg.rules.values()}))[:1800]
    p = coredata.places()
    cached = "; ".join(f"{d} district ({st}" + (f", {b} basin" if b else "") + f"): {', '.join(sorted(g['tehsil'].drop_nulls().to_list()))}"
                       for (st, d, b), g in p.group_by(["state", "district", "basin"], maintain_order=True))
    return "\n".join([
        "## KG concepts\n" + concepts,
        "## Contexts (dimension: classes)\n" + ctx,
        "## Diagnostic conditions\n" + rules,
        "## Data per micro-watershed, by topic (yearly and seasonal series too)\n" + datadoc.topics_text(),
        "## Cached places (tehsils)\n" + cached + "\nOther places can be answered with a stand-in: the cached district whose contexts match best.",
    ])


def route_prompt(kg, question: str) -> str:
    example = {"kind": "data_only", "scope": "in",
               "places": [{"named": "<place name as written>", "role": "subject", "type": "district", "contexts": {"rainfall": "semi_arid"}}],
               "missing": [], "why": "<one line>"}
    return f"{coverage_text(kg)}\n\nQuestion: {question}\n\nReturn JSON in this form:\n{json.dumps(example)}"


def fallback_route(question: str) -> dict:
    """No model answer (timeout or unparseable): find cached or known place names in the text; assume KG and data."""
    names = set()
    p = coredata.places()
    for col in ("tehsil", "district", "state", "basin"):
        names |= {str(x) for x in p[col].drop_nulls().unique().to_list()}
    names |= set(coredata._PLACES["basins"]) | set(coredata._PLACES["profiles"])
    found = [n for n in sorted(names, key=len, reverse=True) if re.search(rf"\b{re.escape(n)}\b", question, flags=re.I)]
    return {"kind": "kg_and_data" if found else "kg_only", "scope": "in",
            "places": [{"named": n, "role": "subject"} for n in found[:3]], "missing": [], "why": "fallback: no routing answer from the model",
            "fallback": True}


def decide(route: dict | None, question: str) -> dict:
    """Normalise the model's route and apply the place rules. Returns
    {kind, scope, places: [...resolved], examples, missing, why, message, env} where kind may be needs_place."""
    r = route if isinstance(route, dict) and route.get("kind") in KINDS else fallback_route(question)
    places = [p for p in r.get("places") or [] if isinstance(p, dict) and p.get("named")]
    # a place counts only if the question names it: the model may not pick a cached place for a question that names none
    named = [p for p in places if _in_question(p["named"], question)]
    dropped = [p["named"] for p in places if p not in named]
    places = named
    subjects = [p for p in places if p.get("role") != "example"]
    out = {"kind": r["kind"], "scope": r.get("scope") or "in", "missing": list(r.get("missing") or []), "why": r.get("why") or "",
           "fallback": bool(r.get("fallback")), "places": [], "examples": [p["named"] for p in places if p.get("role") == "example"],
           "message": None, "env": {}, "dropped_places": dropped}
    if out["kind"] == "out_of_scope" or out["scope"] == "out":
        back = _back_in_scope(r, question)                   # an uncached place, or a quantity the KG knows, is in scope
        if back:
            out.update(back)
            r = {**r, "places": (r.get("places") or []) + back.pop("_places", [])}
            places = [p for p in r["places"] if isinstance(p, dict) and p.get("named") and _in_question(p["named"], question)]
            subjects = [p for p in places if p.get("role") != "example"]
    if out["kind"] == "out_of_scope" or out["scope"] == "out":
        out["kind"] = "out_of_scope"
        out["message"] = out_of_scope_message(out)
        return out
    needs_data = out["kind"] in ("data_only", "kg_and_data")
    if needs_data and not subjects and dropped:            # the model renamed a place: take the known names in the question
        subjects = fallback_route(question)["places"]
        out["places_from_text"] = [p["named"] for p in subjects]
    if needs_data and not subjects:
        if out["kind"] == "kg_and_data":                     # no place: answer from the KG, and ask for a place for the data
            out["kind"] = "kg_only"
            out["data_needs_place"] = True
            out["follow_up"] = "To compute this on data, name a place. " + needs_place_message().split("Which place should I use? ")[-1]
            return out
        out["kind"] = "needs_place"
        out["message"] = needs_place_message()
        return out
    for p in subjects if needs_data else []:
        prof = {k: v for k, v in (p.get("contexts") or {}).items() if v in coredata.CTX_DIMS.get(k, [])}
        try:
            res = coredata.resolve_place(p["named"], profile=prof or None)
        except coredata.UnknownPlace as e:
            out["places"].append({"named": p["named"], "resolved": False, "note": str(e).strip('"')})
            continue
        res = {**res, "used": [list(u) for u in res["used"]]}
        out["places"].append({"named": p["named"], "resolved": True, "kind": res["kind"], "used": res["used"], "note": res["note"],
                              "contexts_given": prof or None})
        out["env"][p["named"]] = res
    if needs_data and not any(p["resolved"] for p in out["places"]):
        out["kind"] = "needs_place"
        out["message"] = needs_place_message([p["named"] for p in out["places"]])
    return out


def _back_in_scope(r: dict, question: str) -> dict | None:
    """The model called the question out of scope because a place is not cached, or because a quantity is not in the
    data. A place in `missing` that has a context profile (support/places.json), or a question that names a KG concept,
    brings it back: kg_and_data when a place resolves, else kg_only."""
    places = []
    for m in r.get("missing") or []:
        if isinstance(m, str) and _in_question(m, question):
            try:
                coredata.resolve_place(m)
                places.append({"named": m, "role": "subject"})
            except Exception:
                pass
    concept = None
    try:
        from kglens import KG
        concept = next((h for h in KG(verbose=False).suggest(question)[:5]       # a concept named by its id, label or alias
                        if h.kind == "concept" and (h.score or 0) >= 0.5
                        and any(m.split(" ")[0] in ("id", "label", "alias") for m in h.matched)), None)
    except Exception:
        pass
    if not places and not concept:
        return None
    return {"kind": "kg_and_data" if places else "kg_only", "scope": "in", "_places": places,
            "why": (r.get("why") or "") + " [back in scope: " + ("a place with a context profile" if places else
                                                                 f"the KG knows {concept.id}") + "]",
            "missing": [m for m in r.get("missing") or [] if m not in [p["named"] for p in places]]}


GENERIC = {"other", "the", "all", "some", "any", "these", "those", "nearby", "similar", "area", "areas", "region", "regions",
           "place", "places", "micro", "microwatershed", "microwatersheds", "watershed", "watersheds", "mws", "village",
           "villages", "location", "locations", "site", "sites", "catchment", "landscape", "landscapes", "part", "parts", "india",
           "indian", "north", "south", "east", "west", "eastern", "western", "northern", "southern", "central", "upper", "lower",
           "upstream", "downstream", "neighbouring", "neighboring", "adjacent", "surrounding", "local", "rural", "farm",
           "farms", "farmers", "district", "districts", "tehsil", "tehsils", "block", "blocks", "state", "states", "basin",
           "basins", "semi", "arid", "hard", "rock", "rocky", "aquifer", "aquifers", "plateau", "plain", "plains", "hill", "hills",
           "drought", "prone", "dry", "irrigated", "rainfed", "canal", "command"}


def _in_question(name: str, question: str) -> bool:
    """True when a significant word of the place name occurs in the question. Generic words ('other microwatersheds',
    'areas', 'eastern') do not make a place name."""
    words = [w for w in re.findall(r"[a-z]+", coredata._norm(re.sub(r"\([^)]*\)", "", name))) if len(w) > 2 and w not in GENERIC]
    q = question.lower()
    return any(re.search(rf"\b{re.escape(w)}", q) for w in words)


def places_text(decision: dict) -> str:
    """For the declare, code and repair prompts: the place names to use, and what data they stand for."""
    L = ["## Places for this question: call cd.table with exactly these names"]
    for p in decision.get("places") or []:
        if p["resolved"]:
            used = "; ".join("/".join(u) for u in p["used"])
            L.append(f"- cd.table({p['named']!r}): {p['kind']}, data of {used}" + (f". {p['note']}" if p.get("note") else ""))
        else:
            L.append(f"- {p['named']}: not available ({p['note']})")
    return "\n".join(L)


def needs_place_message(unresolved: list[str] | None = None) -> str:
    p = coredata.places()
    districts = ", ".join(sorted({f"{d} ({s})" for s, d in p.select("state", "district").iter_rows()}))
    basins = sorted({b for b in p["basin"].drop_nulls().to_list()})
    head = (f"I could not match {', '.join(unresolved)} to data. " if unresolved else
            "This question needs data for a particular place, and it does not name one. ")
    return (head + f"Which place should I use? Cached districts: {districts}; basins: {', '.join(basins) or 'none'}. "
            "Another district, basin or region also works: I will use the cached district whose rainfall, aquifer and terrain match it best, and say so.")


def out_of_scope_message(decision: dict) -> str:
    return ("This question is outside what I can answer. I cover Indian micro-watersheds: water (rainfall, groundwater, "
            "surface water, evapotranspiration), land use and cropping, drought, forests, soils, livelihoods and village "
            "census data, government works (NREGA), and how these affect each other in different rainfall, aquifer and "
            "terrain settings." + (f" ({decision['why']})" if decision.get("why") else ""))
