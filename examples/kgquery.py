"""kgquery: a small query language over the grounded KG, for LLMs to call.

An LLM reads a user's question, picks one or more queries from CATALOG and fills in
their parameters as JSON. `ask()` runs each query against the KG and returns a KGAnswer:
structured results (concepts, edges, indicators, rules, contexts, gaps) and a note in
plain Markdown that another LLM can read as grounded clarification before writing code.

    from kglens import KG
    from kgquery import ask, compose_clarification
    kg = KG(verbose=False)
    a = ask(kg, {"type": "enumerate_causes", "params": {"concept": "wells dried up", "context": "hard rock"}})
    print(a.note)

Parameters are lenient on purpose, because LLMs will fill them:
  - a concept can be a KG id ("well_failure") or a phrase ("wells drying up"); phrases are
    resolved with kg.suggest() and the resolution is reported in the answer;
  - a context can be {"aquifer": "hard_rock"} or text ("hard rock, no canal, semi-arid");
  - unknown parameters are ignored with a warning; missing ones get defaults.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable

from kglens import KG, _ctx_dims

# ---------------------------------------------------------------------------- catalogue
CATALOG: list[dict] = [
    {"type": "find_concepts", "params": {"text": "phrase from the question", "entity_type": "mws | waterbody (optional)", "k": "int, default 8"},
     "use": "Find the KG concepts (variables, stocks, flows, conditions) a phrase refers to, with ids, labels and aliases. Use first when unsure of ids."},
    {"type": "enumerate_causes", "params": {"concept": "id or phrase", "context": "optional, e.g. 'hard rock, no canal' or {\"aquifer\": \"hard_rock\"}", "hops": "1-4, default 2", "entity_type": "optional"},
     "use": "What drives a concept: upstream causes with signs, mechanisms, the contexts each edge holds in, and how each cause is measured. Use for 'why did X happen', 'what explains X', 'what affects X'."},
    {"type": "enumerate_outcomes", "params": {"concept": "id or phrase", "context": "optional", "hops": "1-4, default 2", "entity_type": "optional"},
     "use": "What a concept leads to: downstream effects with signs, mechanisms and contexts. Use for 'what happens if X changes', 'impact of X', 'what does X affect'."},
    {"type": "explain_link", "params": {"source": "id or phrase", "target": "id or phrase", "context": "optional", "max_hops": "1-5, default 4"},
     "use": "All causal paths between two concepts, the expected sign of each path, the contexts each edge needs, and which ends can be measured. Use for 'is there a relationship between X and Y', 'does X affect Y'."},
    {"type": "find_confounders", "params": {"source": "id or phrase", "target": "id or phrase", "hops": "1-3, default 2"},
     "use": "Other causes of the target that do not pass through the source, with their indicators, so code can control or stratify for them. Use with explain_link when testing a relationship."},
    {"type": "how_to_measure", "params": {"concept": "id or phrase"},
     "use": "Indicators that observe a concept: expression over CoRE Stack fields, unit, sign, scale and known biases; or the nearest measurable proxies if it has none."},
    {"type": "list_conditions", "params": {"about": "id or phrase (optional)", "text": "optional phrase", "entity_type": "optional"},
     "use": "Derived stress or opportunity conditions (diagnostic rules) about a concept or matching a phrase, with label and grounding. Use for 'which areas are stressed', 'prioritise', 'where is X a problem'."},
    {"type": "describe_condition", "params": {"condition": "rule id or phrase"},
     "use": "How a condition is diagnosed: trigger and intensity, each signal's indicator and thresholds (with context-dependent values), context gates, grounding in the KG and known gaps."},
    {"type": "describe_contexts", "params": {"dimensions": "optional list, e.g. ['aquifer','canal']", "concept": "optional id or phrase: contexts that switch edges around it"},
     "use": "Context classes (aquifer, canal, rainfall regime, terrain, groundwater category, cropping) with their definitions as expressions over indicators. Use when results must be stratified or an edge holds only in some places."},
]

PLAN_SCHEMA = {
    "queries": [{"type": "one of the query types", "params": {"...": "..."}, "why": "one line: what this query contributes to answering the question"}],
    "notes": "optional: anything in the question the KG queries will not cover",
}

FUNCS = {"mean", "sum", "min", "max", "cv", "slope", "late", "early", "first", "last", "count", "frac", "frac_below",
         "frac_below_nz", "nz", "div", "cumsum", "doy", "known", "if", "else", "and", "or", "not", "nan", "is_text", "True", "False"}


class Binding:
    """The names a note may give as data columns, from coredata.schema() (core-seft's own schema).

    Every name a KGLens note presents as a column is looked up here: on the entity grain (one row per
    micro-watershed), the year grain (yearly series) or the season grain. A name on none of them is
    written as "not in the data", never as a column."""

    def __init__(self, schemas: dict[str, list[dict]] | None):
        self.schemas = schemas or {}
        self.cols = {g: {c["name"]: c for c in sc} for g, sc in self.schemas.items()}

    def grain_of(self, name: str) -> str | None:
        for g in ("entity", "year", "season"):
            if name in self.cols.get(g, {}):
                return g
        return None

    def col(self, name: str) -> dict:
        g = self.grain_of(name)
        return self.cols[g][name] if g else {}

    def ref(self, name: str) -> str:
        """`name` with where it lives: 'dg_share (column)', 'hydro.et (column of grain='year')', or not in the data."""
        g = self.grain_of(name)
        if g == "entity":
            return f"`{name}`"
        if g:
            return f"`{name}` (column of grain='{g}')"
        return f"{name} (not in the data)"

    def idents(self, expr: str) -> list[str]:
        return [n for n in dict.fromkeys(re.findall(r"[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_0-9]+)?", re.sub(r"'[^']*'", "", expr or "")))
                if n not in FUNCS and not n.isdigit()]

    def bound(self, expr: str) -> bool:
        """True when every name in a definition is a column, so the definition can be shown as code."""
        return bool(self.schemas) and all(self.grain_of(n) for n in self.idents(expr))

    def built_from(self, expr: str, skip: str = "") -> list[str]:
        return [self.ref(n) for n in self.idents(expr) if n != skip and self.grain_of(n)]


_BINDING: Binding | None = None


def set_binding(schemas: dict[str, list[dict]] | None) -> Binding:
    """Bind notes to a data schema: {grain: coredata.schema(grain)}. None unbinds (names are shown as KG ids)."""
    global _BINDING
    _BINDING = Binding(schemas)
    return _BINDING


def binding() -> Binding:
    """The current binding; on first use, coredata's schema when coredata can be imported."""
    global _BINDING
    if _BINDING is None:
        try:
            import coredata
            set_binding({g: coredata.schema(g, conditions=(g == "entity")) for g in coredata.GRAINS})
        except Exception:                                  # no data: notes name KG ids only
            set_binding(None)
    return _BINDING


ENTITY_WORDS = {"waterbody": ["waterbody", "waterbodies", "tank", "tanks", "pond", "ponds", "lake", "lakes", "reservoir"],
                "mws": ["mws", "micro-watershed", "microwatershed", "micro watershed", "watershed"]}

CONTEXT_SYNONYMS = {
    ("aquifer", "hard_rock"): ["hard rock", "hard-rock", "hardrock", "basalt", "granite", "crystalline", "deccan trap"],
    ("aquifer", "alluvium"): ["alluvium", "alluvial", "sedimentary"],
    ("aquifer", "saline"): ["saline aquifer", "saline groundwater", "brackish"],
    ("canal", "no_canal"): ["no canal", "without canal", "without canals", "non-canal", "rainfed", "no canals", "outside canal command"],
    ("canal", "canal_present"): ["canal", "canals", "canal command", "canal-irrigated", "canal irrigated", "with canal"],
    ("rainfall", "semi_arid"): ["semi-arid", "semi arid", "arid", "dry region", "low rainfall", "drought-prone"],
    ("rainfall", "dry_subhumid"): ["dry sub-humid", "dry subhumid", "sub-humid"],
    ("rainfall", "humid"): ["humid", "high rainfall", "wet region"],
    ("terrain", "hilly"): ["hilly", "hills", "hill", "mountainous", "steep"],
    ("terrain", "plain"): ["plain", "plains", "flat"],
    ("terrain", "undulating"): ["undulating", "rolling"],
    ("gw_category", "over_exploited"): ["over-exploited", "over exploited", "overexploited", "dark zone", "dark block"],
    ("gw_category", "critical"): ["critical block"],
    ("gw_category", "semi_critical"): ["semi-critical", "semi critical"],
    ("gw_category", "safe"): ["safe block"],
    ("cropping", "intensive"): ["intensive cropping", "double cropped", "double cropping", "intensively cropped"],
    ("cropping", "single_season"): ["single season", "single-season", "mono-cropped", "one crop"],
}


def _dims(kg: KG) -> list[dict]:
    return kg.contexts["dimensions"] if isinstance(kg.contexts, dict) else kg.contexts


# ---------------------------------------------------------------------------- answer
@dataclass
class KGAnswer:
    type: str
    params: dict
    resolved: dict = field(default_factory=dict)
    concepts: list[dict] = field(default_factory=list)
    edges: list[dict] = field(default_factory=list)
    indicators: list[str] = field(default_factory=list)
    rules: list[dict] = field(default_factory=list)
    contexts: dict = field(default_factory=dict)
    gaps: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    def element_ids(self) -> list[str]:
        """Every KG element this answer cites (for the trace and the browser)."""
        ids = [c["id"] for c in self.concepts] + [e["id"] for e in self.edges] + self.indicators + [r["id"] for r in self.rules]
        return list(dict.fromkeys(ids))


# ---------------------------------------------------------------------------- resolution
def resolve_concept(kg: KG, ref: Any, entity_type: str | None = None, kinds=("concept", "rule", "indicator")) -> tuple[str | None, dict]:
    """A KG concept id for an id or a phrase, and a record of how it was resolved."""
    if ref is None or ref == "":
        return None, {"input": ref, "id": None, "how": "missing"}
    if isinstance(ref, dict):
        ref = ref.get("id") or ref.get("concept") or ref.get("text")
    ref = str(ref).strip()
    if ref in kg.concepts:
        return ref, {"input": ref, "id": ref, "how": "id"}
    if ref.replace(" ", "_").lower() in kg.concepts:
        cid = ref.replace(" ", "_").lower()
        return cid, {"input": ref, "id": cid, "how": "id (normalised)"}
    if ref in kg.indicators:                                    # an indicator: the concept it observes
        obs = [e["from"] for e in kg.edges.values() if e["kind"] == "observation" and e["to"] == ref]
        if obs:
            return obs[0], {"input": ref, "id": obs[0], "how": f"indicator {ref} observes {obs[0]}"}
    verbose, kg.verbose = kg.verbose, False
    try:
        ms = kg.suggest(ref, k=5, kinds=kinds, entity_type=entity_type)
    finally:
        kg.verbose = verbose
    ms = [m for m in ms if m.concepts]
    if not ms:
        return None, {"input": ref, "id": None, "how": "no match"}
    m = ms[0]
    cid = m.id if m.kind == "concept" else m.concepts[0]
    rec = {"input": ref, "id": cid, "how": f"matched {m.kind} {m.id} on {'; '.join(m.matched[:2])}",
           "alternatives": [{"id": (x.id if x.kind == 'concept' else x.concepts[0]), "label": x.label, "score": x.score}
                            for x in ms[1:4] if x.score >= 0.5]}
    return cid, rec


def resolve_context(kg: KG, spec: Any) -> tuple[dict[str, str], list[str]]:
    """{dimension: class} from a dict, a list of 'dim=class' strings, or free text."""
    warn: list[str] = []
    if not spec:
        return {}, warn
    dims = {d["id"]: {c["id"] for c in d["classes"]} for d in _dims(kg)}
    out: dict[str, str] = {}
    if isinstance(spec, dict):
        for k, v in spec.items():
            k2 = str(k).replace("ctx_", "").replace("ctx.", "")
            v2 = str(v).strip().lower().replace(" ", "_").replace("-", "_")
            if k2 in dims and v2 in dims[k2]:
                out[k2] = v2
            else:
                sub, w = resolve_context(kg, f"{k} {v}")
                out.update(sub)
                if not sub:
                    warn.append(f"context {k}={v} not understood; classes are {dims}")
        return out, warn
    text = " ".join(spec) if isinstance(spec, (list, tuple)) else str(spec)
    t = " " + re.sub(r"[^a-z0-9\- ]", " ", text.lower()) + " "
    for (dim, cls), words in sorted(CONTEXT_SYNONYMS.items(), key=lambda kv: -max(len(w) for w in kv[1])):
        if dim in out:
            continue
        for w in sorted(words, key=len, reverse=True):
            if f" {w} " in t:
                out[dim] = cls
                t = t.replace(f" {w} ", " ")
                break
    for m in re.finditer(r"([a-z_]+)\s*(?:=|==)\s*'?([a-z_]+)'?", text.lower()):
        if m.group(1) in dims and m.group(2) in dims[m.group(1)]:
            out[m.group(1)] = m.group(2)
    if not out:
        warn.append(f"context '{text}' not understood; ignored")
    return out, warn


def infer_entity_type(text: str) -> str | None:
    t = f" {text.lower()} "
    for et, words in ENTITY_WORDS.items():
        if any(f" {w} " in t or f" {w}s " in t for w in words):
            return et
    return None


# ---------------------------------------------------------------------------- formatting
def _ctx_txt(cond: str | None) -> str:
    """SEFT `ctx.rainfall == 'semi_arid'` → Polars `ctx_rainfall == 'semi_arid'` (not a column named rainfall)."""
    if not cond:
        return ""
    t = re.sub(r"ctx\.([a-z_]+)\s*==\s*'([a-z_]+)'", r"ctx_\1 == '\2'", cond)
    return re.sub(r"\bctx\.([a-z_]+)\b", r"ctx_\1", t)


def context_line(kg: KG, d: dict) -> str:
    """A context dimension as its ctx_* column: the values present in the data, and each class's definition
    when every name in it is a column."""
    B = binding()
    col = f"ctx_{d['id']}"
    present = B.col(col).get("values")
    parts = []
    for c in d["classes"]:
        if B.schemas and present is not None and c["id"] not in present:
            continue
        e = _ctx_txt(c.get("expr"))
        parts.append(f"{c['id']} (`{e}`)" if e and B.bound(e) else c["id"])
    absent = [c["id"] for c in d["classes"] if B.schemas and present is not None and c["id"] not in present]
    s = f"`{col}` ({d.get('label')}): " + " | ".join(parts)
    if absent:
        s += f"; not present in the cached data: {', '.join(absent)}"
    if B.schemas and not B.grain_of(col):
        s = f"{col} (not in the data): " + " | ".join(c["id"] for c in d["classes"])
    return s


def edge_line(kg: KG, e: dict, with_mech: bool = True) -> str:
    L = kg.label
    bits = [e["kind"]]
    if e.get("applies_in"):
        bits.append(f"holds only where {_ctx_txt(e['applies_in'])}")
    for c in e.get("context_effects") or []:
        bits.append(f"{c.get('effect', 'changes')} where {_ctx_txt(c.get('context'))}")
    s = f"{e['id']}: {L(e['from'])} --({e.get('sign') or 'unclear'})--> {L(e['to'])} [{'; '.join(bits)}]"
    if with_mech and e.get("mechanism"):
        s += f" — {e['mechanism'].strip().rstrip('.')}"
    return s


def indicator_line(kg: KG, iid: str) -> str:
    """An indicator as the data has it: its column and grain, or 'not in the data'; never a raw source field."""
    B = binding()
    i = kg.indicators.get(iid, {})
    c = B.col(iid)
    unit = c.get("unit") or i.get("unit")
    head = f"{B.ref(iid)}: {c.get('label') or i.get('label', iid)}" + (f" ({unit})" if unit else "")
    if not B.schemas:
        return head
    src = B.built_from(i.get("expr") or c.get("expr") or "", skip=iid)
    return head + (f"; built from {', '.join(src)}" if src else "")


def measures(kg: KG, cid: str) -> list[dict]:
    return [{"edge": e["id"], "indicator": e["to"], "sign": e.get("sign"), "scale": e.get("scale"), "note": e.get("note")}
            for e in kg.edges.values() if e["kind"] == "observation" and e["from"] == cid]


def measure_txt(kg: KG, cid: str) -> str:
    ms = measures(kg, cid)
    if not ms and cid in kg.rules:
        return f"no indicator; it is diagnosed by the derived rule {cid} (describe_condition gives its signals and thresholds)"
    if not ms:
        return "no indicator in the KG"
    out = []
    for m in ms[:3]:
        s = f"{m['indicator']} ({m['edge']}, sign {m['sign']}"
        if m.get("scale") and m["scale"] != "native":
            s += f", {m['scale']}"
        out.append(s + ")")
    return ", ".join(out) + (f" and {len(ms) - 3} more" if len(ms) > 3 else "")


def _concept_rec(kg: KG, cid: str, **extra: Any) -> dict:
    c = kg.concepts[cid]
    return {"id": cid, "label": c["label"], "kind": c["kind"], "measured_by": [m["indicator"] for m in measures(kg, cid)], **extra}


def _edge_rec(e: dict) -> dict:
    return {k: e.get(k) for k in ("id", "from", "to", "kind", "sign", "applies_in", "context_effects", "mechanism", "hop", "dir")}


def _resolution_txt(res: dict) -> str:
    out = []
    for k, r in res.items():
        if isinstance(r, dict) and r.get("how") not in ("id", None):
            alt = "; alternatives: " + ", ".join(a["id"] for a in r.get("alternatives", [])) if r.get("alternatives") else ""
            out.append(f"'{r['input']}' was read as {r['id']} ({r['how']}{alt}).")
    return " ".join(out)


# ---------------------------------------------------------------------------- queries
def _p(params: dict, *names: str, default: Any = None) -> Any:
    for n in names:
        if n in params and params[n] not in (None, ""):
            return params[n]
    return default


def q_find_concepts(kg: KG, P: dict, A: KGAnswer) -> None:
    text = _p(P, "text", "phrase", "query", "concept", default="")
    et = _p(P, "entity_type") or infer_entity_type(text)
    k = int(_p(P, "k", default=8))
    verbose, kg.verbose = kg.verbose, False
    ms = kg.suggest(text, k=k, kinds=("concept", "rule"), entity_type=et)
    kg.verbose = verbose
    lines = [f"Concepts matching '{text}':"]
    for m in ms:
        if m.kind == "concept":
            c = kg.concepts[m.id]
            A.concepts.append(_concept_rec(kg, m.id, score=m.score, matched=m.matched))
            al = ", ".join((c.get("aliases") or [])[:4])
            lines.append(f"- {m.id} ({c['kind']}): {c['label']}" + (f"; also called {al}" if al else "") + f"; measured by {measure_txt(kg, m.id)}")
        else:
            A.rules.append({"id": m.id, "label": m.label, "asserts": kg.rules[m.id].get("asserts"), "score": m.score})
            lines.append(f"- {m.id} (condition): {m.label}; grounding {kg.rules[m.id].get('grounding')}")
    A.note = "\n".join(lines)


def _traverse(kg: KG, P: dict, A: KGAnswer, direction: str) -> None:
    et = _p(P, "entity_type")
    cid, res = resolve_concept(kg, _p(P, "concept", "target", "outcome", "of", "text"), et)
    A.resolved["concept"] = res
    if not cid:
        A.warnings.append(f"no concept found for {res['input']!r}; try find_concepts")
        A.note = A.warnings[-1]
        return
    ctx, w = resolve_context(kg, _p(P, "context", "contexts", "where"))
    A.warnings += w
    hops = max(1, min(4, int(_p(P, "hops", "depth", default=2))))
    sg = kg.neighbourhood(cid, direction, hops, context=ctx, entity_type=et or kg.concepts[cid].get("entity_type"))
    A.contexts = {"given": ctx, "needed": sg.context_dims()}
    word = "causes" if direction == "up" else "outcomes"
    head = f"{word.capitalize()} of {kg.label(cid)} ({cid}) in the KG, up to {hops} causal edges away"
    head += f", in context {ctx}" if ctx else ""
    lines = [head + ".", _resolution_txt(A.resolved)] if _resolution_txt(A.resolved) else [head + "."]
    lines.append(f"{kg.label(cid)} itself is measured by {measure_txt(kg, cid)}.")
    by_hop: dict[int, list[dict]] = {}
    for e in sg.edges.values():
        by_hop.setdefault(e["hop"], []).append(e)
        A.edges.append(_edge_rec(e))
    for n, v in sg.nodes.items():
        A.concepts.append(_concept_rec(kg, n, hop=v["hop"]))
    for h in sorted(by_hop):
        lines.append(f"\nHop {h} ({'direct' if h == 1 else 'further'} {word}):")
        for e in sorted(by_hop[h], key=lambda e: e["id"]):
            other = e["from"] if direction == "up" else e["to"]
            lines.append(f"- {edge_line(kg, e)}. {kg.label(other)} is measured by {measure_txt(kg, other)}.")
    paths = sg.paths()
    if paths and direction == "up":
        lines.append("\nNet sign of each cause on " + kg.label(cid) + " (product of edge signs along the path; unclear if any edge is):")
        seen = set()
        for p in sorted(paths, key=len):
            src = p[0]["from"]
            if src in seen:
                continue
            seen.add(src)
            sgn = {1: "+", -1: "-", 0: "unclear"}[kg.path_sign(p)]
            lines.append(f"- {kg.label(src)}: {sgn} via {' > '.join(e['id'] for e in p)}")
    unmeasured = [n for n in sg.gaps() if n not in kg.rules]
    A.gaps = [f"{kg.label(n)} ({n}) has no indicator" for n in unmeasured if n != cid]
    if unmeasured:
        lines.append("\nNot measurable with CoRE Stack data (no indicator): " + ", ".join(unmeasured) + ".")
    cond = [e for e in sg.edges.values() if e["conditional"]]
    if cond:
        lines.append(f"\n{len(cond)} edges hold only in some contexts ({', '.join(A.contexts['needed'])}); test them only in micro-watersheds of that class.")
    ctx_drops = [d for d in sg.dropped if d["reason"].startswith("context")]
    if ctx_drops:
        lines.append(f"{len(sg.dropped)} edges were left out because the given context rules them out: "
                     + ", ".join(f"{d['edge']} ({d['reason']})" for d in ctx_drops[:6]) + ".")
    A.indicators = sg.indicator_ids()
    A.note = "\n".join(lines)


def q_enumerate_causes(kg: KG, P: dict, A: KGAnswer) -> None:
    _traverse(kg, P, A, "up")


def q_enumerate_outcomes(kg: KG, P: dict, A: KGAnswer) -> None:
    _traverse(kg, P, A, "down")


def q_explain_link(kg: KG, P: dict, A: KGAnswer) -> None:
    s, rs = resolve_concept(kg, _p(P, "source", "from", "x", "cause"))
    t, rt = resolve_concept(kg, _p(P, "target", "to", "y", "effect", "outcome"))
    A.resolved = {"source": rs, "target": rt}
    if not s or not t:
        A.note = "Could not resolve both ends; try find_concepts."
        A.warnings.append(A.note)
        return
    ctx, w = resolve_context(kg, _p(P, "context", "where"))
    A.warnings += w
    mh = max(1, min(5, int(_p(P, "max_hops", "hops", default=4))))
    fwd = kg.paths(s, t, max_hops=mh)
    back = kg.paths(t, s, max_hops=mh)
    lines = [f"Causal paths between {kg.label(s)} ({s}) and {kg.label(t)} ({t}), up to {mh} edges."]
    if _resolution_txt(A.resolved):
        lines.append(_resolution_txt(A.resolved))
    if not fwd and not back:
        lines.append("The KG has no causal path between them in either direction within that length: any association in the data is not explained by the KG (a shared cause, or a missing edge).")
    from kglens import _ctx_holds
    for label, ps in (("from source to target", fwd), ("from target back to source", back)):
        if not ps:
            continue
        lines.append(f"\nPaths {label}:")
        for p in sorted(ps, key=len):
            ok = [_ctx_holds(e.get("applies_in"), ctx) for e in p]
            if ctx and False in ok:
                continue
            sgn = {1: "+", -1: "-", 0: "unclear"}[kg.path_sign(p)]
            lines.append(f"- net sign {sgn}: " + " ; ".join(edge_line(kg, e, with_mech=False) for e in p))
            for e in p:
                if e["id"] not in {x["id"] for x in A.edges}:
                    A.edges.append(_edge_rec(e))
    lines.append("\nEdges on these paths, with mechanisms:")
    for e in A.edges:
        lines.append(f"- {e['id']}: {(e.get('mechanism') or '').strip() or '(no mechanism text)'}")
    nodes = list(dict.fromkeys([x for e in A.edges for x in (e["from"], e["to"])] or [s, t]))
    lines.append("\nHow each concept on the paths is measured:")
    for n in nodes:
        A.concepts.append(_concept_rec(kg, n))
        lines.append(f"- {kg.label(n)} ({n}): {measure_txt(kg, n)}")
    acc = [e for e in A.edges if e["kind"] == "accumulation"]
    if acc:
        lines.append("Accumulation edges (" + ", ".join(e["id"] for e in acc) + ") link a flow to the CHANGE in a stock: compare the flow with the stock's trend, not its level.")
    dims = sorted({d for e in A.edges for d in _ctx_dims(" ".join([e.get("applies_in") or ""] + [c.get("context", "") for c in e.get("context_effects") or []]))})
    A.contexts = {"given": ctx, "needed": dims}
    if dims:
        lines.append(f"Contexts these edges depend on: {', '.join(dims)}. Estimate the relationship within each class, not pooled.")
    unclear = [e["id"] for e in A.edges if (e.get("sign") or "unclear") == "unclear"]
    if unclear:
        lines.append(f"Edges with unclear sign ({', '.join(unclear)}): the data can be evidence about them, not a test of them.")
    A.gaps = [f"{kg.label(n)} ({n}) has no indicator" for n in nodes if not measures(kg, n)]
    A.indicators = list(dict.fromkeys(i for n in nodes for i in (m["indicator"] for m in measures(kg, n))))
    A.note = "\n".join(lines)


def q_find_confounders(kg: KG, P: dict, A: KGAnswer) -> None:
    s, rs = resolve_concept(kg, _p(P, "source", "from", "x", "cause"))
    t, rt = resolve_concept(kg, _p(P, "target", "to", "y", "effect", "outcome"))
    A.resolved = {"source": rs, "target": rt}
    if not s or not t:
        A.note = "Could not resolve both ends; try find_concepts."
        return
    hops = max(1, min(3, int(_p(P, "hops", default=2))))
    on_path = {x for p in kg.paths(s, t, max_hops=4) for e in p for x in (e["from"], e["to"])} | {s}
    sg = kg.upstream(t, hops)
    lines = [f"Other causes of {kg.label(t)} ({t}) within {hops} edges that do not pass through {kg.label(s)} ({s}).",
             "Control for the measurable ones, or stratify by the contexts they need:"]
    if _resolution_txt(A.resolved):
        lines.insert(1, _resolution_txt(A.resolved))
    for n, v in sorted(sg.nodes.items(), key=lambda kv: kv[1]["hop"]):
        if n in on_path or n == t:
            continue
        via = [e for e in sg.edges.values() if e["from"] == n]
        A.concepts.append(_concept_rec(kg, n, hop=v["hop"]))
        for e in via:
            A.edges.append(_edge_rec(e))
        lines.append(f"- {kg.label(n)} ({n}), hop {v['hop']}: {'; '.join(edge_line(kg, e, False) for e in via)}. Measured by {measure_txt(kg, n)}.")
    dims = sg.context_dims()
    A.contexts = {"needed": dims}
    if dims:
        lines.append(f"Contexts to stratify by: {', '.join(dims)}.")
    A.indicators = list(dict.fromkeys(i for c in A.concepts for i in c["measured_by"]))
    A.gaps = [f"{c['label']} ({c['id']}) has no indicator: it cannot be controlled for" for c in A.concepts if not c["measured_by"]]
    A.note = "\n".join(lines)


def q_how_to_measure(kg: KG, P: dict, A: KGAnswer) -> None:
    cid, res = resolve_concept(kg, _p(P, "concept", "text", "of"))
    A.resolved["concept"] = res
    if not cid:
        A.note = f"No concept found for {res['input']!r}."
        return
    A.concepts.append(_concept_rec(kg, cid))
    lines = [f"How {kg.label(cid)} ({cid}) is observed in CoRE Stack data."]
    if _resolution_txt(A.resolved):
        lines.append(_resolution_txt(A.resolved))
    ms = measures(kg, cid)
    for m in ms:
        A.indicators.append(m["indicator"])
        lines.append(f"- {indicator_line(kg, m['indicator'])}; observation edge {m['edge']}, sign {m['sign']} "
                     f"(an increase in the concept shows as {'an increase' if m['sign'] == '+' else 'a decrease'}), scale {m.get('scale') or 'native'}."
                     + (f" Caveat: {m['note']}" if m.get("note") else ""))
    if not ms:
        A.gaps.append(f"{cid} has no indicator")
        lines.append("It has no indicator. It can only be read through measurable neighbours:")
        for label, d in (("seen through what it changes (downstream; usually the better proxy)", "down"),
                         ("set by its drivers (upstream; a proxy for the input, not the flow itself)", "up")):
            near = [r for r in kg.measurable(cid, hops=2, direction=d) if r["concept"] != cid][:4]
            if near:
                lines.append(f"- {label}:")
                for r in near:
                    A.indicators.append(r["indicator"])
                    path = [e["id"] for p in (kg.paths(cid, r["concept"], 2) if d == "down" else kg.paths(r["concept"], cid, 2))[:1] for e in p]
                    lines.append(f"  - {kg.label(r['concept'])} ({r['concept']}, via {' > '.join(path)}): {indicator_line(kg, r['indicator'])}")
    A.note = "\n".join(lines)


def q_list_conditions(kg: KG, P: dict, A: KGAnswer) -> None:
    about = _p(P, "about", "concept")
    text = _p(P, "text", "phrase")
    et = _p(P, "entity_type")
    rids: list[str] = []
    if about:
        cid, res = resolve_concept(kg, about, et)
        A.resolved["about"] = res
        if cid:
            rids += kg.rules_about(cid)
            rids += [r for r in kg.neighbourhood(cid, "both", 1).rules() if r not in rids]
    if text or not rids:
        verbose, kg.verbose = kg.verbose, False
        rids += [m.id for m in kg.suggest(text or str(about), k=6, kinds=("rule",), entity_type=et) if m.id not in rids]
        kg.verbose = verbose
    lines = ["Derived diagnostic conditions (SEFT rules linked to the KG):"]
    if _resolution_txt(A.resolved):
        lines.append(_resolution_txt(A.resolved))
    for rid in rids[:10]:
        r = kg.rules[rid]
        A.rules.append({"id": rid, "label": r["label"], "type": r.get("type"), "asserts": r.get("asserts"), "grounding": r.get("grounding")})
        lines.append(f"- {rid} ({r.get('type')}): {r['label']}. {r.get('interpretation') or ''} Grounding: {r.get('grounding')}.")
    lines.append("Use describe_condition for how any of these is computed.")
    A.note = "\n".join(lines)


def q_describe_condition(kg: KG, P: dict, A: KGAnswer) -> None:
    ref = _p(P, "condition", "rule", "id", "text")
    rid = ref if ref in kg.rules else None
    if not rid:
        verbose, kg.verbose = kg.verbose, False
        ms = kg.suggest(str(ref), k=3, kinds=("rule",))
        kg.verbose = verbose
        rid = ms[0].id if ms else None
        A.resolved["condition"] = {"input": ref, "id": rid, "how": f"matched rule on {'; '.join(ms[0].matched[:2])}" if ms else "no match"}
    if not rid:
        A.note = f"No condition found for {ref!r}; try list_conditions."
        return
    r = kg.rules[rid]
    A.rules.append({"id": rid, "label": r["label"], "grounding": r.get("grounding"), "trigger": r.get("trigger"), "intensity": r.get("intensity")})
    lines = [f"Condition {rid}: {r['label']} ({r.get('type')}, grounding {r.get('grounding')})."]
    if _resolution_txt(A.resolved):
        lines.append(_resolution_txt(A.resolved))
    if r.get("interpretation"):
        lines.append(r["interpretation"])
    B = binding()
    if B.grain_of(f"{rid}__holds"):
        lines.append(f"In the data: `{rid}__holds` (true where it holds) and `{rid}__intensity` (0-100), columns of "
                     f"coredata.table(place, conditions=True); `signals_on` lists the signals that fired.")
    lines.append(f"SEFT logic, over the signal ids below (signal ids are not columns): holds when {r.get('trigger')}; "
                 f"intensity (0-100, severe at {r.get('severe_at')}) = {r.get('intensity')}")
    lines.append("Signals:")
    for group, sids in (r.get("signals") or {}).items():
        for sid in sids:
            s = kg.signals.get(sid, {})
            A.edges += []
            if "expr" in s:
                e = _ctx_txt(s["expr"])
                txt = f"`{e}`" if B.bound(e) else "a SEFT definition over source fields not in the data"
                lines.append(f"- signal {sid} [{group}]: {s.get('label')} — true when {txt}")
            else:
                th = "; ".join(f"{'always' if t.get('when') in ('True', None) else 'where ' + _ctx_txt(t['when'])}: fires at {t['value']}, severe at {t['severe']}"
                               for t in s.get("thresholds") or [])
                pf = s.get("percentile_fallback") or {}
                mode = "absolute thresholds" if s.get("use_absolute", True) is not False else f"pooled percentiles ({pf.get('pct')}th, severe {pf.get('severe_pct')}th) of the area, limited by {s.get('pool_limit')}"
                lines.append(f"- signal {sid} [{group}]: {s.get('label')} — indicator {B.ref(s.get('var')) if s.get('var') else '?'} (direction {s.get('direction')}); {th}; uses {mode}.")
                if s.get("var"):
                    A.indicators.append(s["var"])
    d = r.get("derivation") or {}
    A.edges += [_edge_rec(kg.edges[e]) for e in d.get("edges", []) if e in kg.edges]
    A.concepts += [_concept_rec(kg, c) for c in d.get("concepts", []) if c in kg.concepts]
    if d.get("edges"):
        lines.append("KG edges this condition rests on:")
        lines += [f"- {edge_line(kg, kg.edges[e], with_mech=False)}" for e in d["edges"] if e in kg.edges]
    A.gaps = list(r.get("gaps") or [])
    if A.gaps:
        lines.append("Gaps (parts of the rule the KG does not account for): " + "; ".join(A.gaps))
    sys_sig = (r.get("signals") or {}).get("system")
    if sys_sig:
        lines.append(f"System gate {sys_sig}: needs irrigation-source shares that may not be in the data; if missing, skip the gate and say so.")
    A.note = "\n".join(lines)


def q_describe_contexts(kg: KG, P: dict, A: KGAnswer) -> None:
    dims = _p(P, "dimensions", "dims", default=None)
    if isinstance(dims, str):
        dims = [d.strip() for d in re.split(r"[,\s]+", dims) if d.strip()]
    if _p(P, "concept"):
        cid, res = resolve_concept(kg, _p(P, "concept"))
        A.resolved["concept"] = res
        if cid:
            dims = sorted(set(dims or []) | set(kg.neighbourhood(cid, "both", 2).context_dims()))
    known = [d["id"] for d in _dims(kg)]
    dims = [d for d in (dims or known) if d in known] or known
    lines = ["Context classes (each micro-watershed falls in the first class whose condition holds):"]
    for d in _dims(kg):
        if d["id"] not in dims:
            continue
        A.contexts[d["id"]] = [{"id": c["id"], "label": c.get("label"), "expr": c.get("expr")} for c in d["classes"]]
        lines.append("- " + context_line(kg, d))
        A.indicators += sorted({n for c in d["classes"] for n in re.findall(r"[a-z_][a-z_0-9]*", c.get("expr") or "") if n in kg.indicators})
        switches = [e["id"] for e in kg.edges.values() if d["id"] in _ctx_dims(e.get("applies_in") or "")]
        if switches:
            lines.append(f"  edges that hold only in some {d['id']} classes: {', '.join(switches)}")
    A.indicators = list(dict.fromkeys(A.indicators))
    A.note = "\n".join(lines)


HANDLERS = {
    "find_concepts": q_find_concepts, "enumerate_causes": q_enumerate_causes, "enumerate_outcomes": q_enumerate_outcomes,
    "explain_link": q_explain_link, "find_confounders": q_find_confounders, "how_to_measure": q_how_to_measure,
    "list_conditions": q_list_conditions, "describe_condition": q_describe_condition, "describe_contexts": q_describe_contexts,
}
TYPE_ALIASES = {"causes": "enumerate_causes", "drivers": "enumerate_causes", "outcomes": "enumerate_outcomes", "effects": "enumerate_outcomes",
                "impacts": "enumerate_outcomes", "link": "explain_link", "paths": "explain_link", "relationship": "explain_link",
                "confounders": "find_confounders", "measure": "how_to_measure", "indicators": "how_to_measure",
                "conditions": "list_conditions", "rules": "list_conditions", "condition": "describe_condition", "rule": "describe_condition",
                "contexts": "describe_contexts", "concepts": "find_concepts", "search": "find_concepts"}


def ask(kg: KG, query: dict | str, **params: Any) -> KGAnswer:
    """Run one query: ask(kg, {"type": ..., "params": {...}}) or ask(kg, "enumerate_causes", concept=...)."""
    if isinstance(query, str):
        qtype, P = query, params
    else:
        qtype = query.get("type") or query.get("query") or query.get("name") or ""
        P = dict(query.get("params") or {k: v for k, v in query.items() if k not in ("type", "query", "name", "why")})
    qtype = str(qtype).strip().lower().replace(" ", "_").replace("-", "_")
    qtype = TYPE_ALIASES.get(qtype, qtype)
    A = KGAnswer(type=qtype, params=P)
    multi = [k for k in ("concept", "source", "target", "about", "condition") if isinstance(P.get(k), (list, tuple))]
    if multi and qtype in HANDLERS:                     # one query per combination, merged into one answer
        import itertools
        combos = itertools.product(*[list(P[k]) for k in multi])
        for vals in combos:
            sub = ask(kg, qtype, **{**P, **dict(zip(multi, vals))})
            A.resolved.update({f"{k}[{v}]": r for k, v in zip(multi, vals) for r in [sub.resolved.get(k)] if r})
            for f in ("concepts", "edges", "rules"):
                seen = {x["id"] for x in getattr(A, f)}
                getattr(A, f).extend(x for x in getattr(sub, f) if x["id"] not in seen)
            A.indicators += [i for i in sub.indicators if i not in A.indicators]
            A.gaps += [g for g in sub.gaps if g not in A.gaps]
            A.warnings += sub.warnings
            A.contexts = {"given": sub.contexts.get("given", {}),
                          "needed": sorted(set(A.contexts.get("needed", [])) | set(sub.contexts.get("needed", [])))}
            A.note += ("\n\n" if A.note else "") + sub.note
        return A
    if qtype not in HANDLERS:
        A.warnings.append(f"unknown query type {qtype!r}; known: {sorted(HANDLERS)}")
        A.note = A.warnings[-1]
        return A
    HANDLERS[qtype](kg, P, A)
    return A


# ---------------------------------------------------------------------------- for prompts
def catalog_text() -> str:
    lines = ["KGLens queries (answer with JSON; parameters may be KG ids or plain phrases):"]
    for q in CATALOG:
        ps = ", ".join(f"{k}: {v}" for k, v in q["params"].items())
        lines.append(f"- {q['type']}({ps})\n  {q['use']}")
    return "\n".join(lines)


def vocabulary_text(kg: KG, aliases: int = 3, entity_type: str | None = None, rules: bool = True) -> str:
    """Trimmed concept list for a prompt: id | label | first aliases; then condition ids and labels."""
    lines = ["KG concepts (id | label | some aliases):"]
    for c in kg.concepts.values():
        if entity_type and c.get("entity_type") != entity_type:
            continue
        if c["kind"] == "condition":
            continue
        al = ", ".join((c.get("aliases") or [])[:aliases])
        lines.append(f"{c['id']} | {c['label']}" + (f" | {al}" if al else ""))
    if rules:
        lines.append("\nKG conditions (diagnostic rules; id | label):")
        for r in kg.rules.values():
            if not entity_type or r.get("entity_type") == entity_type:
                lines.append(f"{r['id']} | {r['label']}")
    lines.append("\nContext columns: " + "; ".join(context_line(kg, d) for d in _dims(kg)))
    return "\n".join(lines)


_PAIR_PATTERNS = [r"between (.+?) and (.+?)(?:\s+(?:across|in|for|over|among)\b|[?.]|$)",
                  r"(?:does|do|did|can|will) (.+?) (?:affect|influence|change|cause|improve|reduce|increase|drive|explain)s? (.+?)(?:[?.]|$)",
                  r"(?:with|having) (?:more|less|higher|lower) (.+?) (?:show|have|see) (?:better|worse|more|less|higher|lower) (.+?)(?:[?.]|$)",
                  r"(?:effect|impact|influence) of (.+?) on (.+?)(?:[?.]|$)"]


def split_pair(question: str) -> tuple[str, str] | None:
    """('forest cover', 'groundwater recharge') from 'do MWS with more forest cover show better groundwater recharge?'"""
    q = question.lower()
    for pat in _PAIR_PATTERNS:
        m = re.search(pat, q)
        if m:
            return m.group(1).strip(), m.group(2).strip()
    return None


def heuristic_params(kg: KG, qtype: str, question: str) -> dict:
    """Fill a query's parameters by string matching on the question (for planners that only pick types)."""
    et = infer_entity_type(question)
    verbose, kg.verbose = kg.verbose, False
    ms = [m for m in kg.suggest(question, k=8, kinds=("concept",), entity_type=et) if kg.concepts[m.id]["kind"] != "condition"]
    rs = kg.suggest(question, k=3, kinds=("rule",), entity_type=et)
    kg.verbose = verbose
    ctx, _ = resolve_context(kg, question)
    top = [m.id for m in ms]
    P: dict = {}
    if qtype in ("enumerate_causes", "enumerate_outcomes", "how_to_measure"):
        P = {"concept": top[0] if top else question}
    elif qtype in ("explain_link", "find_confounders"):
        pair = split_pair(question)
        if pair:
            P = {"source": pair[0], "target": pair[1]}
        else:
            P = {"source": top[1] if len(top) > 1 else question, "target": top[0] if top else question}
    elif qtype == "list_conditions":
        P = {"about": top[0] if top else None, "text": question}
    elif qtype == "describe_condition":
        P = {"condition": rs[0].id if rs else question}
    elif qtype == "describe_contexts":
        P = {"concept": top[0] if top else None}
    elif qtype == "find_concepts":
        P = {"text": question}
    if ctx and qtype in ("enumerate_causes", "enumerate_outcomes", "explain_link"):
        P["context"] = ctx
    if et:
        P["entity_type"] = et
    return P


def data_section(kg: KG, answers: list[KGAnswer]) -> list[str]:
    """Where each name the answers rely on lives in the data, from the binding: the grain to load, or not in the data."""
    B = binding()
    if not B.schemas:
        return []
    names = list(dict.fromkeys([i for a in answers for i in a.indicators] + [f"{r['id']}__holds" for a in answers for r in a.rules]))
    by: dict[str, list[str]] = {}
    for n in names:
        by.setdefault(B.grain_of(n) or "none", []).append(n)
    out = ["\n### Where these are in the data (coredata.table)"]
    if by.get("entity"):
        out.append("- entity grain, coredata.table(place" + (", conditions=True" if any(n.endswith("__holds") for n in by["entity"]) else "")
                   + "): " + ", ".join(f"`{n}`" for n in by["entity"]))
    for g in ("year", "season"):
        if by.get(g):
            out.append(f"- grain='{g}', coredata.table(place, grain='{g}'): " + ", ".join(f"`{n}`" for n in by[g]))
    if by.get("none"):
        out.append("- not in the data (a KG indicator with no column; say so rather than substituting): " + ", ".join(by["none"]))
    return out


def compose_clarification(kg: KG, question: str, answers: list[KGAnswer], max_chars: int = 16000) -> str:
    """One Markdown note from several answers: each answer's note, then the definitions every
    answer needs exactly once (indicator expressions, context classes, the expression language).
    If it is too long, the answers' notes are trimmed evenly; the definitions are always kept."""
    head = ["## Grounded clarification from the knowledge graph",
            f"Question: {question}",
            "The notes below come from a curated causal knowledge graph of micro-watershed hydrology and land use. "
            "Use them to decide what to compute, in which contexts, and what sign to expect. Edge ids (e006), observation "
            "ids (o031) and indicator ids (dg_share) can be cited in code comments. "
            "Names in backticks, like `dg_share`, are data columns of coredata.table(): on the default entity grain unless the grain is given."]
    notes = []
    for i, a in enumerate(answers, 1):
        n = f"\n### {i}. {a.type}({json.dumps(a.params, ensure_ascii=False)})\n{a.note}"
        if a.warnings:
            n += "\nWarnings: " + "; ".join(a.warnings)
        notes.append(n)
    inds = list(dict.fromkeys(i for a in answers for i in a.indicators if i in kg.indicators))
    dims = sorted({d for a in answers for d in (a.contexts.get("needed") or []) + [k for k in a.contexts if k not in ("given", "needed")]}
                  | {d for a in answers for d in (a.contexts.get("given") or {})})
    if dims:
        extra = []
        for d in _dims(kg):
            if d["id"] in dims:
                extra += [n for c in d["classes"] for n in re.findall(r"[a-z_][a-z_0-9]*", c.get("expr") or "") if n in kg.indicators]
        inds += [i for i in dict.fromkeys(extra) if i not in inds]
    defs = []
    if inds:
        defs.append("\n### Indicator definitions (computed per micro-watershed over its years)")
        defs += [f"- {indicator_line(kg, i)}" for i in inds]
    if dims and not any(a.type == "describe_contexts" for a in answers):
        defs.append("\n### Context class definitions")
        for d in _dims(kg):
            if d["id"] in dims:
                defs.append("- " + context_line(kg, d))
    defs += data_section(kg, answers)
    fixed = len("\n".join(head + defs))
    budget = max_chars - fixed
    if notes and sum(len(n) for n in notes) > budget:
        each = max(300, budget // len(notes))
        notes = [n if len(n) <= each else n[:each].rsplit("\n", 1)[0] + "\n[... trimmed to fit the context window ...]" for n in notes]
    return "\n".join(head + notes + defs)
