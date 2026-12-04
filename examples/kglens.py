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
import pathlib
from dataclasses import dataclass, field
from typing import Any, Iterable

import polars as pl

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
SIGN = {"+": 1, "-": -1}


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
