"""kglens: let CoRE Lens code cite, compute and check against the grounded KG.

The examples in this folder answer questions with CoRE Lens. Wherever the grounded
knowledge graph decides something (which concept a phrase means, which indicator
observes it, which edges connect it, in which context an edge holds, which sign to
expect, which rule defines a condition), the code asks this module, and the module
prints a citation line, so a run leaves a trace of every KG element it relied on.

    kg = KG()                                  # loads grounded-kg/ and derived/
    e = kg.edge("e027", why="does tree cover raise recharge?")
    table = kg.indicator_table(annual, static, ["f_forest", "dg_share"])
    flags = kg.evaluate_rule(table, "groundwater.over_extraction")
    kg.report()                                # every KG element the run used

Nothing here writes to the KG. Column names in CoRE Lens are resolved through
columns.json, which maps CoRE Stack fields to candidate CoRE Lens column names; check
it against your data before trusting a run.
"""
from __future__ import annotations

import ast
import json
import math
import pathlib
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

import polars as pl

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
SIGN = {"+": 1, "-": -1}
CAUSAL_KINDS = ("mechanism", "accumulation", "definitional", "structural")


def _load(p: pathlib.Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


class KGColumnError(KeyError):
    """A KG indicator needs a CoRE field that is not in the CoRE Lens result."""


@dataclass
class Citation:
    ref: str
    kind: str
    summary: str
    why: str


@dataclass
class KG:
    repo: pathlib.Path = REPO
    columns_file: pathlib.Path = HERE / "columns.json"
    contexts_file: pathlib.Path = HERE / "support" / "contexts.json"
    verbose: bool = True
    cited: list[Citation] = field(default_factory=list)

    def __post_init__(self) -> None:
        g, d = self.repo / "grounded-kg", self.repo / "derived"
        self.concepts = {c["id"]: c for c in _load(g / "concepts.json")["concepts"] + _load(g / "waterbody" / "concepts.json")["concepts"]}
        edges = _load(g / "edges.json")["edges"] + _load(g / "waterbody" / "edges.json")["edges"]
        self.edges = {e["id"]: e for e in edges}
        self.indicators = {i["id"]: i for i in _load(g / "indicators.json")["indicators"]}
        self.rules = {r["id"]: r for r in _load(d / "rules.json")["rules"]}
        self.signals = {s["id"]: s for s in _load(d / "signals.json")["signals"]}
        cols = _load(self.columns_file)
        self.fields = cols["fields"]
        self.scope_keys = cols.get("scope", {})
        self.contexts = _load(self.contexts_file)["dimensions"]

    # ------------------------------------------------------------------ citing
    def cite(self, ref: str, why: str = "", kind: str | None = None) -> dict:
        """Record that the run relied on a KG element; return the element."""
        if kind == "rule" or (kind is None and ref in self.rules and ref not in self.concepts):
            obj, kind = self.rules[ref], "rule"
            summ = f"{obj['label']} (derived rule; asserts {obj['asserts']}; grounding: {obj['grounding']})"
        elif kind == "indicator":
            obj = self.indicators[ref]
            summ = f"{obj.get('label', ref)} = {obj.get('expr')}"
        elif ref in self.edges:
            e = self.edges[ref]
            kind = "edge"
            if e["kind"] == "observation":
                summ = f"{self.label(e['from'])} is observed by indicator {e['to']} (sign {e['sign']}, scale {e.get('scale')})"
            else:
                ctx = [e["applies_in"]] if e.get("applies_in") else []
                ctx += [f"{c['effect']} where {c['context']}" for c in e.get("context_effects") or []]
                summ = f"{self.label(e['from'])} --({e['sign']})--> {self.label(e['to'])} [{e['kind']}]" + (f"; {'; '.join(ctx)}" if ctx else "")
            obj = e
        elif ref in self.concepts:
            obj, kind = self.concepts[ref], "concept"
            summ = f"{obj['label']} [{obj['kind']}, {obj.get('entity_type')}]"
        elif ref in self.signals:
            obj, kind = self.signals[ref], "signal"
            summ = f"{obj.get('label', ref)} ({obj.get('link_status')})"
        elif kind == "indicator" or ref in self.indicators:
            obj, kind = self.indicators[ref], "indicator"
            summ = f"{obj.get('label', ref)} = {obj.get('expr')}"
        else:
            raise KeyError(f"{ref} is not in the grounded KG or the derived artefacts")
        self.cited.append(Citation(ref, kind, summ, why))
        if self.verbose:
            print(f"[KG] {ref}: {summ}" + (f"  <- {why}" if why else ""))
        return obj

    def label(self, cid: str) -> str:
        return self.concepts.get(cid, {}).get("label", cid)

    def edge(self, eid: str, why: str = "") -> dict:
        return self.cite(eid, why)

    def concept(self, cid: str, why: str = "") -> dict:
        return self.cite(cid, why)

    def rule(self, rid: str, why: str = "") -> dict:
        return self.cite(rid, why, kind="rule")

    # ------------------------------------------------------------------ structure
    def into(self, cid: str, why: str = "") -> list[dict]:
        """Causal edges into a concept (observation edges excluded), each cited."""
        out = [e for e in self.edges.values() if e["to"] == cid and e["kind"] != "observation"]
        for e in out:
            self.cite(e["id"], why or f"what drives {self.label(cid)}")
        return out

    def out_of(self, cid: str, why: str = "") -> list[dict]:
        out = [e for e in self.edges.values() if e["from"] == cid and e["kind"] != "observation"]
        for e in out:
            self.cite(e["id"], why or f"what {self.label(cid)} drives")
        return out

    def observed_by(self, cid: str, why: str = "") -> list[dict]:
        """Observation edges from a concept to its indicators, each cited."""
        out = [e for e in self.edges.values() if e["from"] == cid and e["kind"] == "observation"]
        for e in out:
            self.cite(e["id"], why or f"how {self.label(cid)} is measured")
        if not out and self.verbose:
            print(f"[KG gap] {cid} ({self.label(cid)}) has no indicator in the KG")
        return out

    def paths(self, src: str, dst: str, max_hops: int = 4) -> list[list[dict]]:
        """All simple causal paths from src to dst up to max_hops (not cited)."""
        res: list[list[dict]] = []

        def walk(node: str, path: list[dict], seen: set[str]) -> None:
            if len(path) > max_hops:
                return
            if node == dst and path:
                res.append(path)
                return
            for e in self.edges.values():
                if e["from"] == node and e["kind"] != "observation" and e["to"] not in seen:
                    walk(e["to"], path + [e], seen | {e["to"]})

        walk(src, [], {src})
        return res

    @staticmethod
    def path_sign(edges: Iterable[dict]) -> int:
        """Product of edge signs; 0 if any sign is unclear."""
        s = 1
        for e in edges:
            s *= SIGN.get(e.get("sign"), 0)
        return s

    @staticmethod
    def contexts_of(e: dict) -> list[str]:
        out = [e["applies_in"]] if e.get("applies_in") else []
        return out + [c["context"] for c in e.get("context_effects") or []]

    # ------------------------------------------------------------------ entry points
    def suggest(self, text: str, k: int = 5, kinds: Iterable[str] = ("concept", "rule", "indicator", "edge"),
                entity_type: str | None = None, scorer: "Scorer | None" = None) -> list["Match"]:
        """Candidate KG entry points for a phrase, best first. Nothing is cited.

        The default scorer matches words (lower-cased, lightly stemmed) against ids, labels,
        aliases and descriptions of concepts; labels of rules and indicators; and the mechanism
        text of edges. Each match says what it matched on. Indicators, rules and edges also
        name the concepts they lead to (match.concepts), so a caller can start a traversal there.
        Pass another scorer (for example an embedding scorer) with the same interface to swap
        the method without changing the callers.
        """
        docs = self._search_docs()
        docs = [d for d in docs if d.kind in set(kinds) and (entity_type is None or d.entity_type in (entity_type, None))]
        hits = (scorer or self._scorer()).score(text, docs)[:k]
        if self.verbose:
            shown = ", ".join(f"{m.id} ({m.kind}, {m.score:.2f}: {'; '.join(m.matched[:2])})" for m in hits) or "nothing"
            print(f"[KG suggest] {text!r} -> {shown}")
        return hits

    def _scorer(self) -> "Scorer":
        if getattr(self, "_default_scorer", None) is None:
            self._default_scorer = KeywordScorer()
        return self._default_scorer

    def _search_docs(self) -> list["SearchDoc"]:
        if getattr(self, "_docs", None) is not None:
            return self._docs
        docs: list[SearchDoc] = []
        for c in self.concepts.values():
            f = {"id": [c["id"].replace(".", " ").replace("_", " ")], "label": [c["label"]],
                 "alias": c.get("aliases") or [], "description": [c["description"]] if c.get("description") else []}
            docs.append(SearchDoc(c["id"], "concept", c["label"], f, [c["id"]], c.get("entity_type")))
        for r in self.rules.values():
            docs.append(SearchDoc(r["id"], "rule", r["label"], {"label": [r["label"]], "description": [r.get("interpretation") or ""]},
                                  [r["asserts"]] if r.get("asserts") else [], r.get("entity_type")))
        obs = {}
        for e in self.edges.values():
            if e["kind"] == "observation":
                obs.setdefault(e["to"], []).append(e["from"])
        for i in self.indicators.values():
            docs.append(SearchDoc(i["id"], "indicator", i.get("label") or i["id"],
                                  {"label": [i.get("label") or ""], "id": [i["id"].replace("_", " ")]},
                                  obs.get(i["id"], []), i.get("entity_type")))
        for e in self.edges.values():
            if e["kind"] == "observation":
                continue
            txt = f"{self.label(e['from'])} {e.get('relation', '')} {self.label(e['to'])}"
            docs.append(SearchDoc(e["id"], "edge", txt, {"label": [txt], "description": [e.get("mechanism") or ""]},
                                  [e["from"], e["to"]], self.concepts.get(e["from"], {}).get("entity_type")))
        self._docs = docs
        return docs

    # ------------------------------------------------------------------ traversal
    def neighbourhood(self, seeds: str | Iterable[str], direction: str = "up", hops: int = 2,
                      edge_kinds: Iterable[str] = CAUSAL_KINDS, signs: Iterable[str] | None = None,
                      context: dict[str, str] | None = None, keep_conditional: bool = True,
                      exclude_flags: Iterable[str] = (), min_confidence: str | None = None,
                      entity_type: str | None = None, stop_at_kinds: Iterable[str] = (),
                      node_filter: Callable[[dict], bool] | None = None) -> "Subgraph":
        """The part of the KG within `hops` edges of the seed concepts, following edges
        upstream (causes), downstream (effects) or both. Nothing is cited until sg.cite().

        Filters:
          edge_kinds      mechanism, accumulation, definitional, structural (observation edges are
                          reached through sg.indicators(), not traversed)
          signs           keep only edges with these signs ('+', '-', 'unclear')
          context         e.g. {'aquifer': 'hard_rock', 'canal': 'no_canal'}: an edge whose applies_in
                          contradicts it is dropped; one that cannot be decided from it is kept and
                          marked conditional (or dropped if keep_conditional=False)
          exclude_flags   drop edges with any of these flags (shortcut, resigned, added, ...)
          min_confidence  'low' < 'medium' < 'high' (SEFT's confidence; edges without one are kept)
          entity_type     stay on 'mws' or 'waterbody' concepts
          stop_at_kinds   reach concepts of these kinds but do not expand beyond them
          node_filter     any other test on a concept record; failing nodes are not entered
        """
        seeds = [seeds] if isinstance(seeds, str) else list(seeds)
        for s in seeds:
            if s not in self.concepts:
                raise KeyError(f"{s} is not a KG concept; kg.suggest() finds candidates")
        if direction not in ("up", "down", "both"):
            raise ValueError("direction is 'up', 'down' or 'both'")
        kinds, flags = set(edge_kinds) - {"observation"}, set(exclude_flags)
        conf_rank = {"low": 0, "medium": 1, "high": 2}
        sg = Subgraph(self, seeds, direction, hops, context or {})
        for s in seeds:
            sg.nodes[s] = {"hop": 0, "dir": "seed"}
        frontier = [(s, d) for s in seeds for d in (("up", "down") if direction == "both" else (direction,))]
        for hop in range(1, hops + 1):
            nxt = []
            for node, d in frontier:
                if hop > 1 and self.concepts[node]["kind"] in set(stop_at_kinds):
                    continue
                cand = [e for e in self.edges.values() if (e["to"] == node if d == "up" else e["from"] == node)]
                for e in cand:
                    other = e["from"] if d == "up" else e["to"]
                    why = None
                    if e["kind"] not in kinds:
                        continue
                    if signs is not None and (e.get("sign") or "unclear") not in set(signs):
                        why = f"sign {e.get('sign')}"
                    elif flags & set(e.get("flags") or []):
                        why = f"flag {sorted(flags & set(e.get('flags') or []))}"
                    elif min_confidence and e.get("confidence_seft") and conf_rank[e["confidence_seft"]] < conf_rank[min_confidence]:
                        why = f"confidence {e['confidence_seft']}"
                    elif other not in self.concepts:
                        why = "not a concept"
                    elif entity_type and self.concepts[other].get("entity_type") != entity_type:
                        why = f"entity {self.concepts[other].get('entity_type')}"
                    elif node_filter and not node_filter(self.concepts[other]):
                        why = "node_filter"
                    holds = _ctx_holds(e.get("applies_in"), sg.context)
                    if why is None and holds is False:
                        why = f"context: applies in {e['applies_in']}"
                    if why is None and holds is None and not keep_conditional:
                        why = f"conditional: applies in {e['applies_in']}"
                    if why:
                        sg.dropped.append({"edge": e["id"], "reason": why})
                        continue
                    if e["id"] not in sg.edges:
                        sg.edges[e["id"]] = {**e, "hop": hop, "dir": d, "conditional": holds is None,
                                             "effects": [c for c in e.get("context_effects") or []]}
                    if other not in sg.nodes:
                        sg.nodes[other] = {"hop": hop, "dir": d}
                        nxt.append((other, d))
            frontier = nxt
        return sg

    def upstream(self, cid: str, hops: int = 1, **kw: Any) -> "Subgraph":
        """Causes of a concept within `hops` (see neighbourhood for filters)."""
        return self.neighbourhood(cid, "up", hops, **kw)

    def downstream(self, cid: str, hops: int = 1, **kw: Any) -> "Subgraph":
        """Effects of a concept within `hops` (see neighbourhood for filters)."""
        return self.neighbourhood(cid, "down", hops, **kw)

    def drivers_of(self, cid: str, hops: int = 4, **kw: Any) -> list[str]:
        """Upstream concepts with no causal edge into them in the traversed graph (root causes)."""
        sg = self.upstream(cid, hops, **kw)
        return [n for n in sg.nodes if n != cid and not any(e["to"] == n for e in sg.edges.values())]

    def effects_of(self, cid: str, hops: int = 4, **kw: Any) -> list[str]:
        """Downstream concepts with no causal edge out of them in the traversed graph (end effects)."""
        sg = self.downstream(cid, hops, **kw)
        return [n for n in sg.nodes if n != cid and not any(e["from"] == n for e in sg.edges.values())]

    def measurable(self, cid: str, hops: int = 2, direction: str = "both", **kw: Any) -> list[dict]:
        """The nearest concepts that have an indicator, with their observation edges, nearest first."""
        sg = self.neighbourhood(cid, direction, hops, **kw)
        return sorted(sg.indicators(), key=lambda r: sg.nodes[r["concept"]]["hop"])

    def rules_about(self, cid: str) -> list[str]:
        """Derived rules that assert this concept or use it in their derivation."""
        return [r["id"] for r in self.rules.values()
                if r.get("asserts") == cid or cid in (r.get("derivation") or {}).get("concepts", [])]

    # ------------------------------------------------------------------ CoRE Lens bridge
    def base_field(self, ind: str) -> str | None:
        """The CoRE Stack field an indicator summarises, when the indicator is one aggregation of
        one field (mean(hydro.et) -> hydro.et) or the field itself; otherwise None."""
        expr = (self.indicators[ind].get("expr") or "").strip()
        m = re.fullmatch(r"(?:(?:mean|sum|min|max|std|cv|slope|first|last)\()?([a-z_]+\.[a-z_0-9]+)\)?", expr)
        return m.group(1) if m and expr.count("(") == expr.count(")") else None

    def column(self, ref: str, result: Any) -> str:
        """CoRE Lens column for a CoRE Stack field or for an indicator that aggregates one field."""
        cols = result.columns if hasattr(result, "columns") else list(result)
        field_name = self.base_field(ref) if ref in self.indicators else ref
        if field_name is None:
            raise KGColumnError(f"{ref} is not a single-field indicator; compute it with kg.indicator_table")
        return self.field_column(field_name, cols)

    def as_result(self, table: pl.DataFrame, like: Any) -> Any:
        """Wrap a per-MWS table (e.g. from indicator_table) as a CoRE Lens Result, so its stats
        namespace (correlate, similarity, test, describe) runs on KG indicators. `like` is any
        Result of the same entity. Uses Result's constructor; see CORE_LENS_ISSUES.md (I1)."""
        from core_lens.base.result import Result
        from core_lens.schema.profile import Resolution
        return Result(table, Resolution.STATIC, False, like.key_cols, like.entity_name, like.entity)


    # ------------------------------------------------------------------ scope
    def scope_kwargs(self, **kw: str) -> dict:
        """Translate scope words (district, basin, state, tehsil) to AoI keyword columns."""
        return {self.scope_keys.get(k, k): v for k, v in kw.items()}

    # ------------------------------------------------------------------ indicators
    def field_column(self, field_name: str, available: Iterable[str]) -> str:
        """Resolve a CoRE Stack field (e.g. hydro.delta_g) to a CoRE Lens column name."""
        spec = self.fields.get(field_name)
        avail = set(available)
        cands = spec["candidates"] if spec else [field_name.split(".")[-1], field_name.replace(".", "_")]
        for c in cands:
            if c in avail:
                return c
        raise KGColumnError(
            f"CoRE field {field_name!r} is needed but none of {cands} is a column of the CoRE Lens result. "
            f"Add its CoRE Lens name to examples/columns.json.")

    def indicator_table(self, annual: pl.DataFrame | None, static: pl.DataFrame,
                        indicator_ids: Iterable[str], key: str = "mws_id", year: str = "year",
                        why: str = "") -> pl.DataFrame:
        """One row per entity with each KG indicator computed from its registry expression.

        The indicator expressions are SEFT's (grounded-kg/indicators.json): aggregations such as
        mean, slope, cv, late over the annual series, and arithmetic over static fields.
        """
        static_cols = [c for c in static.columns if c not in ("geometry",)]
        if annual is not None and len(annual):
            base = annual.join(static.select(static_cols), on=key, how="left", suffix="_static")
        else:
            base = static.select(static_cols).with_columns(pl.lit(0).alias(year))
        comp = _Compiler(self, base.columns, year)
        exprs, missing = [], []
        for ind in dict.fromkeys(indicator_ids):
            self.cite(ind, why or "computed from its registry expression", kind="indicator")
            try:
                ex, agg = comp.compile_indicator(ind)
            except KGColumnError as err:
                missing.append(ind)
                print(f"[data] {ind} not computed: {err}")
                continue
            exprs.append((ex.first() if agg is False else ex).alias(ind))
        out = base.group_by(key).agg(exprs)
        return out.with_columns([pl.lit(None, dtype=pl.Float64).alias(m) for m in missing]) if missing else out

    def context_inputs(self, dims: Iterable[str] = ("aquifer", "rainfall", "terrain", "canal")) -> list[str]:
        """Indicators the context classes of these dimensions are defined on."""
        need = set()
        for d in self.contexts:
            if d["id"] in dims:
                for c in d["classes"]:
                    need |= {n for n in _idents(c["expr"]) if n in self.indicators}
        return sorted(need)

    def add_contexts(self, table: pl.DataFrame, dims: Iterable[str] = ("aquifer", "rainfall", "terrain", "canal")) -> pl.DataFrame:
        """Add ctx_<dim> columns (context classes) from the context registry."""
        comp = _Compiler(self, table.columns, None, row_level=True)
        out = table
        for d in self.contexts:
            if d["id"] not in dims:
                continue
            lacking = sorted(set(self.context_inputs([d["id"]])) - set(table.columns))
            if lacking:
                print(f"[data] context ctx.{d['id']} not added: compute {lacking} first (kg.context_inputs)")
                continue
            ex = pl.lit(None, dtype=pl.Utf8)
            for c in reversed(d["classes"]):
                ex = pl.when(comp.row(c["expr"])).then(pl.lit(c["id"])).otherwise(ex)
            out = out.with_columns(ex.alias(f"ctx_{d['id']}"))
            if self.verbose:
                print(f"[KG] context ctx.{d['id']}: classes {[c['id'] for c in d['classes']]}")
        return out

    # ------------------------------------------------------------------ signals and rules
    def grade_signal(self, table: pl.DataFrame, sid: str) -> pl.Expr:
        """SEFT grading: 0 below threshold, 0.5 at it, rising to 1 at the severe threshold."""
        s = self.signals[sid]
        comp = _Compiler(self, table.columns, None, row_level=True)
        if "expr" in s:
            return comp.row(s["expr"]).cast(pl.Float64).alias(sid)
        v = pl.col(s["var"]).cast(pl.Float64)
        hi = s.get("direction") == "high"
        vals = table[s["var"]].drop_nulls().cast(pl.Float64)
        pf = s.get("percentile_fallback") or s.get("pool") or {}
        pct, spct = pf.get("pct", 75 if hi else 25), pf.get("severe_pct", 90 if hi else 10)
        if hi:
            pthr, psev = vals.quantile(pct / 100), vals.quantile(spct / 100)
        else:
            pthr, psev = vals.quantile(pct / 100), vals.quantile(spct / 100)
        thr, sev = pl.lit(pthr), pl.lit(psev)
        if s.get("use_absolute", True) is not False:
            ths = s.get("thresholds") or ([{"when": "True", "value": s["value"], "severe": s["severe"]}] if "value" in s else [])
            for th in reversed(ths):
                cond = comp.row(th.get("when", "True"))
                thr = pl.when(cond).then(pl.lit(float(th["value"]))).otherwise(thr)
                sev = pl.when(cond).then(pl.lit(float(th["severe"]))).otherwise(sev)
        crossed = (v >= thr) if hi else (v <= thr)
        ramp = ((v - thr) / (sev - thr)) if hi else ((thr - v) / (thr - sev))
        ramp = ramp.clip(0, 1).fill_nan(1)
        return pl.when(v.is_null()).then(None).when(crossed).then(0.5 + 0.5 * ramp).otherwise(0.0).alias(sid)

    def evaluate_rule(self, table: pl.DataFrame, rid: str, why: str = "") -> pl.DataFrame:
        """Add <rule>__holds and <rule>__intensity using the derived rule (SEFT's trigger and intensity).

        Signals whose indicator or context is missing from the table are reported and left null;
        the system gate (archetype shares) is skipped if the shares are not in the table.
        """
        r = self.rule(rid, why or "rule defines the condition")
        sigs = [s for role in ("system", "stress", "context") for s in r["signals"].get(role, [])]
        sigs += sorted(_idents(r.get("trigger", "") + " " + str(r.get("intensity", ""))) & set(self.signals) - set(sigs))
        out, missing = table, []
        for s in sigs:
            need = _idents(self.signals[s].get("expr", "")) | ({self.signals[s]["var"]} if "var" in self.signals[s] else set())
            need = {n for n in need if n not in _FUNCS and n not in ("ctx", "True", "False")}
            ctx_need = {f"ctx_{d}" for d in _ctx_dims(self.signals[s].get("expr", "") + " ".join(t.get("when", "") for t in self.signals[s].get("thresholds") or []))}
            if (need | ctx_need) - set(out.columns):
                missing.append((s, sorted((need | ctx_need) - set(out.columns))))
                out = out.with_columns(pl.lit(None, dtype=pl.Float64).alias(s))
            else:
                out = out.with_columns(self.grade_signal(out, s))
        for s, m in missing:
            print(f"[KG gap] {rid}: signal {s} not evaluated, missing {m}")
        refs = _idents(" ".join(str(r.get(k) or "") for k in ("trigger", "intensity", "systems")))
        unknown = sorted(u for u in refs - set(out.columns) - _FUNCS - {"ntrue", "nknown", "avg", "True", "False", "ctx"}
                         if not (u.endswith("_g") and u[:-2] in out.columns))
        for u in unknown:
            print(f"[KG gap] {rid}: {u} is used by the rule but is neither a derived signal nor an indicator column")
            out = out.with_columns(pl.lit(None, dtype=pl.Float64).alias(u))
        sigs = sigs + [u for u in unknown if u not in sigs]
        comp = _Compiler(self, out.columns, None, row_level=True, signal_ids=set(sigs))
        holds = comp.row(r["trigger"], as_bool_signals=True)
        sys_expr = r.get("systems")
        if sys_expr and all(s in out.columns and s not in dict(missing) for s in _idents(sys_expr) & set(sigs)):
            holds = holds & comp.row(sys_expr, as_bool_signals=True)
        elif sys_expr:
            print(f"[KG gap] {rid}: system gate {sys_expr!r} not applied (archetype shares are SEFT definitions not yet in the KG)")
        inten = comp.row(r["intensity"]) if r.get("intensity") else pl.lit(None)
        return out.with_columns(holds.alias(f"{rid}__holds"), inten.cast(pl.Float64).alias(f"{rid}__intensity"))

    def inputs_for(self, *rids: str) -> tuple[list[str], list[str]]:
        """Indicators and context dimensions the derived rules' signals need."""
        inds, dims = set(), set()
        for rid in rids:
            r = self.rules[rid]
            sigs = {s for v in r["signals"].values() for s in v}
            sigs |= _idents(r.get("trigger", "") + " " + str(r.get("intensity", ""))) & set(self.signals)
            for sid in sigs:
                s = self.signals[sid]
                names = _idents(s.get("expr", "")) | ({s["var"]} if "var" in s else set())
                inds |= {n for n in names if n in self.indicators}
                dims |= _ctx_dims(s.get("expr", "") + " " + " ".join(t.get("when", "") for t in s.get("thresholds") or []))
        for d in self.contexts:
            if d["id"] in dims:
                for c in d["classes"]:
                    inds |= {n for n in _idents(c["expr"]) if n in self.indicators}
        return sorted(inds), sorted(dims)

    def explain(self, rid: str, on_signals: Iterable[str]) -> list[str]:
        """Sentences from a derived rule's derivation for the signals that fired."""
        r, lines = self.rules[rid], []
        for sid in on_signals:
            links = [l for l in r["derivation"]["links"] if l.get("signal") == sid]
            lab = self.signals.get(sid, {}).get("label", sid)
            for l in links or [{}]:
                if l.get("consistency") == "consistent":
                    path = ", ".join(l.get("path", [])) or "direct"
                    lines.append(f"{lab} ({sid}): observes {self.label(l['concept'])}, a {l['relation']} of {self.label(r['asserts'])} in the KG (path {path}, sign agrees)")
                elif l.get("consistency"):
                    lines.append(f"{lab} ({sid}): NOT linked to {self.label(r['asserts'])} in the KG ({l['consistency']}); SEFT's rule uses it anyway")
                elif l.get("relation"):
                    lines.append(f"{lab} ({sid}): {l['relation']}")
        return lines

    # ------------------------------------------------------------------ checks
    def check_sign(self, observed: float | None, edges: list[dict] | dict, label: str = "") -> str:
        """Compare an observed association with the sign the KG expects along edges."""
        es = edges if isinstance(edges, list) else [edges]
        exp = self.path_sign(es)
        ids = "-".join(e["id"] for e in es)
        if observed is None or exp == 0:
            verdict = "KG sign unclear: the result is evidence, not a check" if exp == 0 else "no estimate"
        else:
            verdict = "agrees with the KG" if observed * exp > 0 else "disagrees with the KG"
        if self.verbose:
            shown = {1: "+", -1: "-", 0: "unclear"}[exp]
            print(f"[KG check] {label or ids}: observed {observed if observed is None else round(observed, 3)}, KG sign {shown} along {ids} -> {verdict}")
        return verdict

    def caveats(self, *obs_edge_ids: str) -> list[str]:
        """Known biases and scale mismatches recorded on observation edges."""
        notes = []
        for oid in obs_edge_ids:
            e = self.edges[oid]
            if e.get("scale") and e["scale"] != "native":
                notes.append(f"{oid}: scale {e['scale']}")
            if e.get("note"):
                notes.append(f"{oid}: {e['note']}")
        for n in notes:
            print(f"[KG caveat] {n}")
        return notes

    def report(self) -> pl.DataFrame:
        """Every KG element this run relied on, in order of first use."""
        seen, rows = set(), []
        for c in self.cited:
            if c.ref not in seen:
                seen.add(c.ref)
                rows.append({"ref": c.ref, "kind": c.kind, "summary": c.summary, "why": c.why})
        return pl.DataFrame(rows)


# ---------------------------------------------------------------------- expression compiler
_FUNCS = {"mean", "sum", "min", "max", "cv", "slope", "late", "early", "first", "last", "count",
          "frac", "div", "nz", "std", "abs"}


def _idents(expr: str) -> set[str]:
    try:
        tree = ast.parse(expr.replace("\n", " "), mode="eval")
    except SyntaxError:
        return set()
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}


def _ctx_dims(expr: str) -> set[str]:
    try:
        tree = ast.parse(expr or "True", mode="eval")
    except SyntaxError:
        return set()
    return {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "ctx"}


class _Compiler:
    """Compile SEFT's expression language (indicator, context, signal, rule expressions) to Polars."""

    AGG1 = {"mean": lambda x: x.mean(), "sum": lambda x: x.sum(), "std": lambda x: x.std(),
            "cv": lambda x: x.std() / x.mean(), "count": lambda x: x.cast(pl.Int64).sum(),
            "frac": lambda x: x.cast(pl.Float64).mean()}

    def __init__(self, kg: KG, columns: Iterable[str], year: str | None, row_level: bool = False,
                 signal_ids: set[str] | None = None):
        self.kg, self.cols, self.year, self.row_level = kg, list(columns), year, row_level
        self.signal_ids = signal_ids or set()
        self._bool_signals = False

    # -- entry points
    def compile_indicator(self, ind: str) -> tuple[pl.Expr, bool]:
        expr = self.kg.indicators[ind].get("expr") or ""
        if not expr:
            raise KGColumnError(f"indicator {ind} has no expression in the registry")
        return self._c(ast.parse(expr, mode="eval").body)

    def row(self, expr: str, as_bool_signals: bool = False) -> pl.Expr:
        self._bool_signals = as_bool_signals
        ex, _ = self._c(ast.parse(expr.replace("\n", " "), mode="eval").body)
        return ex

    # -- helpers
    def _first(self, ex: pl.Expr, agg: bool | None) -> pl.Expr:
        return ex if (agg is not False or self.row_level) else ex.first()

    def _merge(self, l: pl.Expr, la: bool | None, r: pl.Expr, ra: bool | None) -> tuple[pl.Expr, pl.Expr, bool | None]:
        """Align an aggregated and a per-row operand: per-row static values are taken once."""
        if la is None:
            return l, r, ra
        if ra is None or la == ra or self.row_level:
            return l, r, la
        return self._first(l, la), self._first(r, ra), True

    def _name(self, name: str) -> tuple[pl.Expr, bool]:
        if name in ("True", "False"):
            return pl.lit(name == "True"), None
        if name == "nan":
            return pl.lit(None, dtype=pl.Float64), None
        if name in self.signal_ids:
            col = pl.col(name)
            return ((col >= 0.5) if self._bool_signals else col), True
        if name.endswith("_g") and name[:-2] in self.signal_ids:   # SEFT: <signal>_g is the signal's grade
            return pl.col(name[:-2]), True
        if self.row_level:
            if name in self.cols:
                return pl.col(name), True
            raise KGColumnError(f"{name!r} is needed but is not a column of the indicator table; compute it with kg.indicator_table")
        if name in self.kg.indicators and self.kg.indicators[name].get("expr"):
            return self.compile_indicator(name)
        col = self.kg.field_column(name, self.cols)
        return pl.col(col), False

    def _c(self, n: ast.AST) -> tuple[pl.Expr, bool]:
        if isinstance(n, ast.Constant):
            return pl.lit(n.value), None  # a constant goes with either side
        if isinstance(n, ast.Name):
            return self._name(n.id)
        if isinstance(n, ast.Attribute):
            if isinstance(n.value, ast.Name) and n.value.id == "ctx":
                return pl.col(f"ctx_{n.attr}"), True
            fname = f"{ast.unparse(n.value)}.{n.attr}"
            if self.row_level:
                return pl.col(fname if fname in self.cols else n.attr), True
            return pl.col(self.kg.field_column(fname, self.cols)), False
        if isinstance(n, ast.IfExp):
            (t, ta), (b, ba), (o, oa) = self._c(n.test), self._c(n.body), self._c(n.orelse)
            flags = [f for f in (ta, ba, oa) if f is not None]
            mixed = not self.row_level and True in flags and False in flags
            if mixed:
                t, b, o = self._first(t, ta), self._first(b, ba), self._first(o, oa)
            return pl.when(t).then(b).otherwise(o), (True if mixed else (flags[0] if flags else None))
        if isinstance(n, ast.BoolOp):
            parts = [self._c(v) for v in n.values]
            ex, f = parts[0]
            for p, pa in parts[1:]:
                ex, p, f = self._merge(ex, f, p, pa)
                ex = (ex & p) if isinstance(n.op, ast.And) else (ex | p)
            return ex, f
        if isinstance(n, ast.UnaryOp):
            ex, a = self._c(n.operand)
            return (~ex if isinstance(n.op, ast.Not) else -ex), a
        if isinstance(n, ast.BinOp):
            (l, la), (r, ra) = self._c(n.left), self._c(n.right)
            l, r, f = self._merge(l, la, r, ra)
            ops = {ast.Add: lambda: l + r, ast.Sub: lambda: l - r, ast.Mult: lambda: l * r, ast.Div: lambda: l / r}
            return ops[type(n.op)](), f
        if isinstance(n, ast.Compare):
            l, la = self._c(n.left)
            ex = None
            for op, comp in zip(n.ops, n.comparators):
                r, ra = self._c(comp)
                l2, r2, f = self._merge(l, la, r, ra)
                part = {ast.Lt: l2 < r2, ast.LtE: l2 <= r2, ast.Gt: l2 > r2, ast.GtE: l2 >= r2, ast.Eq: l2 == r2, ast.NotEq: l2 != r2}[type(op)]
                ex = part if ex is None else ex & part
                l, la = r, ra
            return ex, f
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            f, args = n.func.id, n.args
            if f in self.AGG1 and len(args) == 1:
                x, a = self._c(args[0])
                return (x if self.row_level else self.AGG1[f](x)), True
            if f in ("min", "max"):
                xs = [self._c(a) for a in args]
                if len(xs) == 1:
                    x, _ = xs[0]
                    return (x if self.row_level else (x.min() if f == "min" else x.max())), True
                flags = [a for _, a in xs if a is not None]
                mixed = not self.row_level and (True in flags) and (False in flags)
                exs = [self._first(x, a) if mixed else x for x, a in xs]
                return (pl.min_horizontal(exs) if f == "min" else pl.max_horizontal(exs)), (True if mixed else (flags[0] if flags else None))
            if f == "div":
                (a, aa), (b, ba) = self._c(args[0]), self._c(args[1])
                a, b, f2 = self._merge(a, aa, b, ba)
                res = pl.when(b == 0).then(self._c(args[2])[0] if len(args) > 2 else None).otherwise(a / b)
                return res, f2
            if f in ("ntrue", "nknown", "avg"):
                prev = self._bool_signals
                self._bool_signals = (f == "ntrue")
                xs = [self._c(a)[0] for a in args]
                self._bool_signals = prev
                if f == "ntrue":
                    return pl.sum_horizontal([x.fill_null(False).cast(pl.Int32) for x in xs]), True
                if f == "nknown":
                    return pl.sum_horizontal([x.is_not_null().cast(pl.Int32) for x in xs]), True
                return pl.mean_horizontal(xs), True
            if f in ("known", "is_text"):
                x, a = self._c(args[0])
                return x.is_not_null(), a
            if f == "nz":
                x, a = self._c(args[0])
                return x.fill_null(0), a
            if f == "abs":
                x, a = self._c(args[0])
                return x.abs(), a
            if f in ("slope", "late", "early", "first", "last") and not self.row_level:
                x, _ = self._c(args[0])
                yr = pl.col(self.year)
                if f == "slope":
                    return pl.cov(yr.cast(pl.Float64), x.cast(pl.Float64)) / yr.cast(pl.Float64).var(), True
                k = int(args[1].value) if len(args) > 1 else 1
                srt = x.sort_by(yr)
                return {"late": srt.tail(k).mean(), "early": srt.head(k).mean(), "first": srt.first(), "last": srt.last()}[f], True
        raise KGColumnError(f"unsupported expression for the examples' compiler: {ast.unparse(n)}")


# ---------------------------------------------------------------------- context conditions
def _ctx_holds(cond: str | None, ctx: dict[str, str]) -> bool | None:
    """Does an edge's applies_in condition hold in this context? None if it cannot be decided."""
    if not cond:
        return True
    dims = _ctx_dims(cond)
    if not dims or not dims <= set(ctx):
        return None
    try:
        tree = ast.parse(cond, mode="eval")
    except SyntaxError:
        return None

    def ev(n: ast.AST) -> Any:
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "ctx":
            return ctx[n.attr]
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
            return [ev(x) for x in n.elts]
        if isinstance(n, ast.BoolOp):
            vals = [ev(v) for v in n.values]
            return all(vals) if isinstance(n.op, ast.And) else any(vals)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            return not ev(n.operand)
        if isinstance(n, ast.Compare) and len(n.ops) == 1:
            l, r, op = ev(n.left), ev(n.comparators[0]), n.ops[0]
            return {ast.Eq: lambda: l == r, ast.NotEq: lambda: l != r, ast.In: lambda: l in r,
                    ast.NotIn: lambda: l not in r}[type(op)]()
        raise ValueError(ast.unparse(n))

    try:
        return bool(ev(tree))
    except (ValueError, KeyError):
        return None


# ---------------------------------------------------------------------- traversal result
@dataclass
class Subgraph:
    """A traversed part of the KG. Nodes carry their hop distance and direction from the seeds;
    edges carry hop, direction and whether their context condition was undecided ('conditional')."""
    kg: KG
    seeds: list[str]
    direction: str
    hops: int
    context: dict[str, str]
    nodes: dict[str, dict] = field(default_factory=dict)
    edges: dict[str, dict] = field(default_factory=dict)
    dropped: list[dict] = field(default_factory=list)

    def node_ids(self, kind: str | None = None, hop: int | None = None, seeds: bool = False) -> list[str]:
        return [n for n, v in self.nodes.items() if (seeds or v["dir"] != "seed")
                and (kind is None or self.kg.concepts[n]["kind"] == kind) and (hop is None or v["hop"] == hop)]

    def edge_ids(self, conditional: bool | None = None) -> list[str]:
        return [e for e, v in self.edges.items() if conditional is None or v["conditional"] == conditional]

    def paths(self, to: str | None = None) -> list[list[dict]]:
        """Paths inside the subgraph from each upstream node to a seed (or from a seed to each
        downstream node); with `to`, only paths ending (upstream) or starting (downstream) there."""
        out = []
        ups = [e for e in self.edges.values() if e["dir"] == "up"]
        downs = [e for e in self.edges.values() if e["dir"] == "down"]
        for s in self.seeds:
            if ups:
                for n in self.nodes:
                    if n != s and (to is None or to == s):
                        out += _walk(ups, n, s, self.hops)
            if downs:
                for n in self.nodes:
                    if n != s and (to is None or to == n):
                        out += _walk(downs, s, n, self.hops)
        return out

    def indicators(self, nodes: Iterable[str] | None = None) -> list[dict]:
        """Observation edges from the subgraph's concepts: concept, edge, indicator, sign, scale."""
        ns = set(nodes) if nodes is not None else set(self.nodes)
        return [{"concept": e["from"], "edge": e["id"], "indicator": e["to"], "sign": e.get("sign"), "scale": e.get("scale")}
                for e in self.kg.edges.values() if e["kind"] == "observation" and e["from"] in ns]

    def indicator_ids(self, nodes: Iterable[str] | None = None) -> list[str]:
        return list(dict.fromkeys(r["indicator"] for r in self.indicators(nodes)))

    def gaps(self) -> list[str]:
        """Concepts in the subgraph that no indicator observes."""
        seen = {r["concept"] for r in self.indicators()}
        return [n for n in self.nodes if n not in seen]

    def rules(self) -> list[str]:
        """Derived rules that assert, or are derived through, a concept in the subgraph."""
        return list(dict.fromkeys(r for n in self.nodes for r in self.kg.rules_about(n)))

    def context_dims(self) -> list[str]:
        """Context dimensions the subgraph's conditional edges depend on (for kg.add_contexts)."""
        return sorted({d for e in self.edges.values() for d in _ctx_dims(e.get("applies_in") or "")}
                      | {d for e in self.edges.values() for c in e["effects"] for d in _ctx_dims(c.get("context", ""))})

    def cite(self, why: str = "", edges: bool = True, nodes: bool = False, observation: bool = False) -> "Subgraph":
        """Record the subgraph's elements as used by the run (prints [KG] lines)."""
        for n in (self.nodes if nodes else []):
            self.kg.cite(n, why, kind="concept")
        for e in (self.edges if edges else []):
            self.kg.cite(e, why)
        for r in (self.indicators() if observation else []):
            self.kg.cite(r["edge"], why)
        return self

    def table(self) -> pl.DataFrame:
        return pl.DataFrame([{"edge": e["id"], "from": e["from"], "sign": e.get("sign"), "to": e["to"], "kind": e["kind"],
                              "hop": e["hop"], "dir": e["dir"], "applies_in": e.get("applies_in"),
                              "conditional": e["conditional"]} for e in self.edges.values()],
                            schema={"edge": pl.Utf8, "from": pl.Utf8, "sign": pl.Utf8, "to": pl.Utf8, "kind": pl.Utf8,
                                    "hop": pl.Int64, "dir": pl.Utf8, "applies_in": pl.Utf8, "conditional": pl.Boolean})

    def show(self) -> None:
        """Print the subgraph hop by hop."""
        lab = self.kg.label
        print(f"[KG traverse] {self.direction} from {self.seeds}, {self.hops} hops"
              + (f", context {self.context}" if self.context else "")
              + f": {len(self.nodes)} concepts, {len(self.edges)} edges, {len(self.dropped)} dropped")
        for e in sorted(self.edges.values(), key=lambda e: (e["hop"], e["id"])):
            cond = f"  [only where {e['applies_in']}]" if e.get("applies_in") else ""
            print(f"  hop {e['hop']} {e['id']}: {lab(e['from'])} --({e.get('sign')})--> {lab(e['to'])}{cond}")

    def __repr__(self) -> str:
        return f"Subgraph({self.direction} from {self.seeds}, {len(self.nodes)} concepts, {len(self.edges)} edges)"


def _walk(edges: list[dict], src: str, dst: str, max_hops: int) -> list[list[dict]]:
    res: list[list[dict]] = []

    def go(node: str, path: list[dict], seen: set[str]) -> None:
        if node == dst and path:
            res.append(path)
            return
        if len(path) >= max_hops:
            return
        for e in edges:
            if e["from"] == node and e["to"] not in seen:
                go(e["to"], path + [e], seen | {e["to"]})

    go(src, [], {src})
    return res


# ---------------------------------------------------------------------- entry-point search
@dataclass
class SearchDoc:
    id: str
    kind: str
    label: str
    fields: dict[str, list[str]]
    concepts: list[str]
    entity_type: str | None = None


@dataclass
class Match:
    id: str
    kind: str
    label: str
    score: float
    matched: list[str]
    concepts: list[str]


class Scorer:
    """Interface for entry-point search: score(query, docs) -> matches, best first.
    KeywordScorer is the default; an embedding or hybrid scorer can replace it."""

    def score(self, query: str, docs: list[SearchDoc]) -> list[Match]:
        raise NotImplementedError


_STOP = {"the", "a", "an", "of", "in", "on", "and", "or", "to", "for", "is", "are", "was", "were", "be", "been",
         "what", "which", "why", "how", "where", "when", "did", "do", "does", "can", "with", "by", "from", "at",
         "this", "that", "these", "those", "their", "there", "its", "it", "has", "have", "had", "despite", "data",
         "help", "explain", "happened", "unusually", "early", "reported", "several", "corestack", "core", "stack"}
_WEIGHT = {"alias": 3.0, "label": 2.5, "id": 1.5, "description": 1.0}


def _stem(w: str) -> str:
    for suf, rep in (("ies", "y"), ("ied", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: len(w) - len(suf)] + rep
    return w


def _tokens(text: str) -> list[str]:
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if w not in _STOP]


class KeywordScorer(Scorer):
    """Word overlap weighted by field (alias > label > id > description) and by rarity (idf),
    with a bonus when a whole alias or label appears as a phrase in the query. Scores are
    scaled to the best match (1.0)."""

    def score(self, query: str, docs: list[SearchDoc]) -> list[Match]:
        q = _tokens(query)
        if not q:
            return []
        qs, qtext = set(q), " " + " ".join(q) + " "
        df: dict[str, int] = {}
        toks = []
        for d in docs:
            ft = {f: [_tokens(t) for t in ts] for f, ts in d.fields.items()}
            toks.append(ft)
            for w in {w for ts in ft.values() for t in ts for w in t}:
                df[w] = df.get(w, 0) + 1
        n = len(docs)
        out = []
        for d, ft in zip(docs, toks):
            s, why = 0.0, []
            for f, ts in ft.items():
                best, bw = 0.0, ""
                for t, raw in zip(ts, d.fields[f]):
                    hit = qs & set(t)
                    if not hit:
                        continue
                    v = sum(math.log(1 + n / df[w]) for w in hit) / max(1.0, math.sqrt(len(set(t))))
                    if len(t) > 1 and f" {' '.join(t)} " in qtext:
                        v *= 2
                    if v > best:
                        best, bw = v, f"{f} '{raw}'"
                if best:
                    s += _WEIGHT.get(f, 1.0) * best
                    why.append(bw)
            if s:
                out.append(Match(d.id, d.kind, d.label, s, why, d.concepts))
        out.sort(key=lambda m: -m.score)
        top = out[0].score if out else 1
        for m in out:
            m.score = round(m.score / top, 3)
        return out
