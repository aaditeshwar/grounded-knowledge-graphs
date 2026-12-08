"""codecheck: generic checks of a generated analysis script, with valid alternatives for every error.

Two passes, no hand-made lists of bad names:

  static_check(src)   parse the script (ast) and check, against what exists:
                        - names used but never defined or imported;
                        - attributes of modules (pl.*, cd.*) and methods of Polars objects (DataFrame,
                          Expr, Series, GroupBy and the Expr/Series namespaces), by introspecting the
                          installed polars and coredata;
                        - calls to coredata and polars functions, by binding the arguments to the
                          function's signature;
                        - column names in pl.col(...), cd.need(...), df["..."] and column-taking methods,
                          against coredata.schema() for the grains the script loads, minus the names the
                          script creates itself (alias, keyword columns, rename);
                        - places passed to cd.table, against cd.places() and the stand-ins.
  dry_run(src)        run it (the data is cached and fast) and turn the traceback into an issue.

Every issue carries suggestions from the schema (coredata.suggest: the other grain, a category value,
definitions that use the name, spelling, label words) or from the object's real attributes (difflib).
`check()` runs both; `repair_text()` formats the issues for a repair prompt.

Issue categories (for measuring failures by type):
  place/API      place not in the cache, coredata misuse (unknown function, wrong arguments)
  grain          a column that exists on another grain than the one loaded (snapshot vs year)
  column         a column on no grain (invented)
  python/polars  syntax, undefined names, Polars methods that do not exist, other runtime errors
"""
from __future__ import annotations

import ast
import builtins
import difflib
import inspect
import json
import os
import pathlib
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from types import ModuleType
from typing import Any

import polars as pl

EX = pathlib.Path(__file__).resolve().parent.parent
if str(EX) not in sys.path:
    sys.path.insert(0, str(EX))
import coredata  # noqa: E402

CATEGORIES = ("place/API", "grain", "column", "python/polars", "result")


@dataclass
class Issue:
    kind: str                 # syntax | undefined | module_attr | method | call | column | grain | place | runtime
    category: str             # one of CATEGORIES
    message: str
    line: int | None = None
    name: str | None = None
    suggestions: list[str] = field(default_factory=list)
    stage: str = "static"     # static | run

    def to_dict(self) -> dict:
        return asdict(self)


# ----------------------------------------------------------------------------- polars introspection
def _polars_types() -> dict[str, type]:
    df = pl.DataFrame({"a": [1], "s": ["x"], "d": [None]})
    e = pl.col("a")
    t = {"DataFrame": pl.DataFrame, "LazyFrame": pl.LazyFrame, "Series": pl.Series, "Expr": pl.Expr,
         "GroupBy": type(df.group_by("a"))}
    for ns in ("str", "dt", "list", "arr", "struct", "cat", "name", "bin", "meta"):
        try:
            t[f"Expr.{ns}"] = type(getattr(e, ns))
        except Exception:
            pass
        try:
            t[f"Series.{ns}"] = type(getattr(df["a"], ns))
        except Exception:
            pass
    return t


PTYPES = _polars_types()
RENAMES = json.loads((pathlib.Path(__file__).resolve().parent / "polars_renames.json").read_text(encoding="utf-8"))


def elsewhere(owner: str, name: str) -> list[str]:
    """A method missing on one Polars type that exists on another (describe on an Expr, agg on a DataFrame)."""
    homes = [k for k in ("DataFrame", "Series", "Expr", "GroupBy", "LazyFrame") if k != owner and hasattr(PTYPES.get(k), name)]
    how = {"DataFrame": "a DataFrame (e.g. df.select(...))", "Series": "a Series (e.g. df['col'])", "Expr": "an expression (pl.col(...))",
           "GroupBy": "a group_by(...) result: df.group_by(...).agg(...)", "LazyFrame": "a LazyFrame (df.lazy())"}
    return [f".{name} is a method of {' and of '.join(how[h] for h in homes[:2])}, not of {owner}"] if homes else []


def renamed(owner: str, name: str) -> list[str]:
    """Polars' own rename of an old method or function (polars_renames.json), as a suggestion."""
    new = RENAMES.get(owner, {}).get(name) or (RENAMES.get(owner.replace("Series.", "Expr."), {}).get(name) if owner else None)
    return [f"renamed in Polars 1.0: .{name} is now .{new}" if owner != "polars" else f"renamed in Polars 1.0: pl.{name} is now pl.{new}"] if new else []
_RET = {"DataFrame": "DataFrame", "LazyFrame": "LazyFrame", "Series": "Series", "Expr": "Expr", "GroupBy": "GroupBy"}


def _returns(obj: Any) -> str | None:
    """The Polars type a callable returns, from its annotation."""
    if obj is pl.col:
        return "Expr"
    try:
        ann = inspect.signature(obj).return_annotation
    except (TypeError, ValueError):
        return None
    s = ann if isinstance(ann, str) else getattr(ann, "__name__", str(ann))
    for k in ("DataFrame", "LazyFrame", "Series", "Expr", "GroupBy"):
        if re.search(rf"\b{k}\b", s or ""):
            return k
    return None


def _tuple_elems(obj: Any) -> list[str] | None:
    """Element types of a callable annotated as returning tuple[...]: ['DataFrame', 'str']."""
    try:
        ann = inspect.signature(obj).return_annotation
    except (TypeError, ValueError):
        return None
    s = ann if isinstance(ann, str) else str(ann)
    m = re.match(r"\s*tuple\[(.*)\]\s*$", s or "")
    if not m:
        return None
    out = []
    for part in m.group(1).split(","):
        p = part.strip()
        out.append(next((k for k in ("DataFrame", "Series", "Expr") if k in p), p.split(".")[-1]))
    return out


def doc_example(fn: Any, max_lines: int = 8) -> list[str]:
    """The first example in a function's docstring (the '>>>' lines), as a suggestion for a wrong call."""
    doc = inspect.getdoc(fn) or ""
    ex = [l.strip()[4:] for l in doc.splitlines() if l.strip().startswith((">>> ", "... "))]
    name = getattr(fn, "__name__", "")
    at = next((i for i, l in enumerate(ex) if f"{name}(" in l), None)
    if at is None:
        return []
    start = max(0, at - 2)
    return ["example from the docstring:\n    " + "\n    ".join(ex[start:start + max_lines])]


def _close(name: str, options: list[str], n: int = 3) -> list[str]:
    return difflib.get_close_matches(name, [o for o in options if not o.startswith("_")], n=n, cutoff=0.6)


# ----------------------------------------------------------------------------- static check
COLUMN_METHODS = {"select", "group_by", "sort", "drop", "drop_nulls", "partition_by", "unique", "get_column", "explode",
                  "fill_null", "is_duplicated", "unnest", "rename", "join", "item", "with_columns", "agg"}
COLUMN_KW = {"on", "left_on", "right_on", "by", "subset", "columns", "index", "values", "every"}
CREATING_KW_METHODS = {"with_columns", "agg", "select", "group_by"}
LENIENT = {"pivot", "unpivot", "melt", "transpose", "to_dummies", "json_normalize", "read_csv", "read_parquet", "DataFrame", "from_dicts"}


class _Static(ast.NodeVisitor):
    def __init__(self, src: str, cd: ModuleType):
        self.src, self.cd = src, cd
        self.issues: list[Issue] = []
        self.mods: dict[str, ModuleType] = {}            # local alias -> module
        self.funcs: dict[str, Any] = {}                   # from X import f
        self.bound: set[str] = set(dir(builtins)) | {"__file__", "__name__"}
        self.types: dict[str, str] = {}                   # variable -> Polars type name
        self.cols_used: list[tuple[str, int, tuple | None]] = []
        self.need_cols: list[tuple[str, int]] = []         # names checked with cd.need: must be data columns
        self.created: set[str] = {"len"}             # the column GroupBy.len() and pl.len() name by default
        self.grains: set[tuple[str, bool]] = set()
        self.lenient = False
        self.vgrain: dict[str, tuple] = {}
        self.places: dict[str, str] | None = None         # the question's place names (normalised -> as given)
        self.consts: dict[str, ast.AST] = {}              # NAME = {...} / [...] literals, for rename(NAME) and loops
        self.created_patterns: list[re.Pattern] = []
        self.created_before: set[str] = set()
        self.str_values: list[tuple[ast.Call, str]] = []  # .then("x") / .otherwise("x"): Polars reads a string there as a column      # alias(f"{k}_base") creates any name matching .*_base
        self.gstack: list[tuple[str, bool] | None] = []

    # -- bookkeeping passes
    def collect(self, tree: ast.AST) -> None:
        for n in ast.walk(tree):
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    local = (a.asname or a.name).split(".")[0]
                    self.bound.add(local)
                    if isinstance(n, ast.Import):
                        self._import(a.name, local, n.lineno)
                    else:
                        self._import_from(n.module or "", a.name, local, n.lineno)
            elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
                self.bound.add(n.id)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                self.bound.add(n.name)
            elif isinstance(n, ast.arg):
                self.bound.add(n.arg)
            elif isinstance(n, ast.ExceptHandler) and n.name:
                self.bound.add(n.name)
            elif isinstance(n, (ast.Global, ast.Nonlocal)):
                self.bound.update(n.names)
            elif isinstance(n, ast.MatchAs) and n.name:
                self.bound.add(n.name)

    def ensure_polars(self) -> None:
        """Analyse pl.* even when the script forgot to import polars (that is reported as undefined)."""
        self.mods.setdefault("pl", pl)

    def _import(self, name: str, local: str, line: int) -> None:
        if name == "coredata":
            self.mods[local] = self.cd
            return
        try:
            self.mods[local] = __import__(name)
        except Exception as e:
            self.issues.append(Issue("call", "place/API" if "core" in name else "python/polars",
                                     f"import {name} fails: {e}", line, name,
                                     ["the data API is `import coredata as cd`"] if "core" in name else []))

    def _import_from(self, module: str, name: str, local: str, line: int) -> None:
        mod = self.cd if module == "coredata" else None
        if mod is None:
            try:
                mod = __import__(module, fromlist=[name])
            except Exception as e:
                self.issues.append(Issue("call", "place/API" if "core" in module else "python/polars",
                                         f"from {module} import {name} fails: {e}", line, name))
                return
        if not hasattr(mod, name):
            pub = [n for n in dir(mod) if not n.startswith("_")]
            self.issues.append(Issue("module_attr", "place/API" if mod is self.cd else "python/polars",
                                     f"{module} has no {name}", line, name,
                                     _close(name, pub) or [f"{module} provides: {', '.join(getattr(mod, '__all__', pub)[:15])}"]))
        else:
            self.funcs[local] = getattr(mod, name)

    # -- types of expressions
    def _fn(self, n: ast.Call) -> Any:
        f = n.func
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in self.mods:
            return getattr(self.mods[f.value.id], f.attr, None)
        if isinstance(f, ast.Name):
            return self.funcs.get(f.id)
        return None

    def typeof(self, n: ast.AST) -> str | None:
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            return "str"
        if isinstance(n, ast.Name):
            return self.types.get(n.id)
        if isinstance(n, ast.Subscript):
            t = self.typeof(n.value)
            return "Series" if t == "DataFrame" and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str) else t if t == "DataFrame" else None
        if isinstance(n, ast.Attribute):
            t = self.typeof(n.value)
            if t in ("Expr", "Series") and f"{t}.{n.attr}" in PTYPES:
                return f"{t}.{n.attr}"
            return None
        if isinstance(n, ast.BinOp | ast.UnaryOp | ast.Compare):
            parts = [getattr(n, "left", None), getattr(n, "right", None), getattr(n, "operand", None)] + list(getattr(n, "comparators", []))
            ts = {self.typeof(p) for p in parts if p is not None}
            return "Expr" if "Expr" in ts else "Series" if "Series" in ts else None
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Attribute):
                if isinstance(f.value, ast.Name) and f.value.id in self.mods:
                    obj = getattr(self.mods[f.value.id], f.attr, None)
                    if self._is_table(n):
                        return "DataFrame" if f.attr != "for_place" else None
                    return _returns(obj) if obj is not None else None
                t = self.typeof(f.value)
                if t and t in PTYPES:
                    r = _returns(getattr(PTYPES[t], f.attr, None))
                    return r or (t if t.startswith("Expr.") else None)
            if _tuple_elems(self._fn(n)):
                return "tuple"
            if isinstance(f, ast.Name) and f.id in self.funcs:
                tfn = self._table_fn(n)
                return ("DataFrame" if tfn != "for_place" else None) if tfn else _returns(self.funcs[f.id])
        return None

    # -- visitors
    def visit_Assign(self, n: ast.Assign) -> None:
        self.generic_visit(n)                              # check the right-hand side with the old types
        t = self.typeof(n.value)
        g = self.grain_of(n.value)
        if isinstance(n.value, (ast.Dict, ast.List, ast.Tuple, ast.Set)):
            for tgt in n.targets:
                if isinstance(tgt, ast.Name):
                    self.consts[tgt.id] = n.value
        if g is None and isinstance(n.value, ast.Call) and not self._is_table(n.value) and t is None:
            # a table passed through a function of the script or another library: its columns are no longer known
            if any(self.typeof(a) == "DataFrame" for a in n.value.args):
                t, g = "DataFrame", ("opaque", False)
        if isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
            for tgt in n.targets:
                if isinstance(tgt, ast.Name):
                    self.consts[tgt.id] = n.value
        elems = _tuple_elems(self._fn(n.value)) if isinstance(n.value, ast.Call) else None
        for tgt in n.targets:
            if isinstance(tgt, ast.Tuple) and elems and len(elems) == len(tgt.elts):
                for e, et in zip(tgt.elts, elems):           # (table, note) = for_place(...): types from the annotation
                    if isinstance(e, ast.Name):
                        self.types[e.id] = et
                        if et == "DataFrame" and g:
                            self.vgrain[e.id] = g
                        else:
                            self.vgrain.pop(e.id, None)
            if isinstance(tgt, ast.Name):
                if t in _RET or t in ("str", "tuple"):
                    self.types[tgt.id] = t
                else:
                    self.types.pop(tgt.id, None)
                if g:
                    self.vgrain[tgt.id] = g
                else:
                    self.vgrain.pop(tgt.id, None)

    def grain_of(self, n: ast.AST) -> tuple[str, bool] | None:
        """(grain, conditions) of the table an expression derives from: a cd.table call or a variable holding one."""
        while True:
            if isinstance(n, ast.Name):
                return self.vgrain.get(n.id)
            if isinstance(n, ast.Call):
                f = n.func
                if self._is_table(n):
                    return self._table_grain(n)
                if isinstance(f, ast.Attribute) and f.attr in ("join", "vstack", "hstack"):
                    return None                            # a mix of tables: check against the union
                n = f.value if isinstance(f, ast.Attribute) else None
            elif isinstance(n, (ast.Attribute, ast.Subscript)):
                n = n.value
            else:
                return None

    def visit_For(self, n: ast.For) -> None:
        it = n.iter
        if isinstance(n.target, ast.Name) and isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute) \
                and it.func.attr == "partition_by" and self.typeof(it.func.value) == "DataFrame":
            self.types[n.target.id] = "DataFrame"
        self.generic_visit(n)

    def visit_Name(self, n: ast.Name) -> None:
        if isinstance(n.ctx, ast.Load) and n.id not in self.bound:
            self.issues.append(Issue("undefined", "python/polars", f"name {n.id!r} is used but never defined or imported",
                                     n.lineno, n.id, _close(n.id, sorted(self.bound - set(dir(builtins))))
                                     or (["import polars as pl"] if n.id == "pl" else ["import coredata as cd"] if n.id == "cd" else [])))

    def visit_Attribute(self, n: ast.Attribute) -> None:
        self.visit_Attribute_dtype(n)
        if isinstance(n.value, ast.Name) and n.value.id in self.mods:
            mod = self.mods[n.value.id]
            if not hasattr(mod, n.attr):
                pub = [x for x in dir(mod) if not x.startswith("_")]
                is_cd = mod is self.cd
                sug = (renamed("polars", n.attr) if mod is pl else []) + _close(n.attr, pub)
                if is_cd:
                    sug = sug or [f"coredata provides: {', '.join(getattr(mod, '__all__', pub))}"]
                self.issues.append(Issue("module_attr", "place/API" if is_cd else "python/polars",
                                         f"{n.value.id}.{n.attr} does not exist", n.lineno, n.attr, sug))
        else:
            t = self.typeof(n.value)
            if t in PTYPES and not hasattr(PTYPES[t], n.attr):
                self.issues.append(Issue("method", "python/polars", f"Polars {t} has no attribute {n.attr!r}",
                                         n.lineno, n.attr, renamed(t, n.attr) + elsewhere(t, n.attr) + _close(n.attr, dir(PTYPES[t]))))
        self.generic_visit(n)

    def visit_Call(self, n: ast.Call) -> None:
        self.created_before = set(self.created)
        f = n.func
        fn, owner, label = None, None, None
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in self.mods:
            owner = self.mods[f.value.id]
            fn, label = getattr(owner, f.attr, None), f"{f.value.id}.{f.attr}"
        elif isinstance(f, ast.Name) and f.id in self.funcs:
            fn, label = self.funcs[f.id], f.id
            owner = self.cd if fn is getattr(self.cd, f.id, None) else None
        if isinstance(f, ast.Attribute) and fn is None:          # a method of a Polars object: bind its signature too
            t = self.typeof(f.value)
            meth = getattr(PTYPES.get(t), f.attr, None) if t in PTYPES else None
            if callable(meth) and not any(isinstance(a, ast.Starred) for a in n.args) and not any(k.arg is None for k in n.keywords):
                try:
                    sig = inspect.signature(meth)
                    params = list(sig.parameters.values())
                    if params and params[0].name == "self":
                        sig = sig.replace(parameters=params[1:])
                    sig.bind(*n.args, **{k.arg: k.value for k in n.keywords})
                except TypeError as e:
                    self.issues.append(Issue("call", "python/polars", f".{f.attr}{sig}: {e}", n.lineno, f.attr, doc_example(meth)))
                except ValueError:
                    pass
        if fn is not None and callable(fn) and owner in (self.cd, pl) and not any(isinstance(a, ast.Starred) for a in n.args) \
                and not any(k.arg is None for k in n.keywords):
            try:
                sig = inspect.signature(fn)
            except (TypeError, ValueError):
                sig = None
            if sig is not None:
                try:
                    ba = sig.bind(*n.args, **{k.arg: k.value for k in n.keywords})
                except TypeError as e:
                    self.issues.append(Issue("call", "place/API" if owner is self.cd else "python/polars",
                                             f"{label}{sig}: {e}", n.lineno, label, doc_example(fn)))
                else:
                    for pname, node in ba.arguments.items():
                        ann = str(sig.parameters[pname].annotation)
                        got = self.typeof(node) if isinstance(node, ast.AST) else None
                        if "DataFrame" in ann and "str" not in ann and got in ("str", "tuple"):
                            what = ast.unparse(node)
                            self.issues.append(Issue("call", "place/API" if owner is self.cd else "python/polars",
                                                     f"{label}: argument {pname} must be a DataFrame, but {what} is a {got}",
                                                     n.lineno, label, [f"{label}{sig}"]))
        name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
        if name in LENIENT:
            self.lenient = True
        if self._is_table(n):
            self._table_call(n)
        recv_g = self.grain_of(f.value) if isinstance(f, ast.Attribute) and not (isinstance(f.value, ast.Name) and f.value.id in self.mods) else None
        if owner is self.cd and name in ("need", "corr") and n.args:
            recv_g = self.grain_of(n.args[0])
        self.gstack.append(recv_g or (self.gstack[-1] if self.gstack else None))
        self._columns_in_call(n, f, owner, name)
        self.generic_visit(n)
        self.gstack.pop()

    def _table_fn(self, n: ast.Call) -> str | None:
        """Name of the coredata function a call reaches when that function returns a table."""
        f = n.func
        tf = set(getattr(self.cd, "TABLE_GRAINS", {})) | {"table"}
        if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and self.mods.get(f.value.id) is self.cd:
            return f.attr if f.attr in tf else None
        if isinstance(f, ast.Name) and f.id in self.funcs:
            return next((t for t in tf if self.funcs[f.id] is getattr(self.cd, t, None)), None)
        return None

    def _is_table(self, n: ast.Call) -> bool:
        return self._table_fn(n) is not None

    def _table_grain(self, n: ast.Call) -> tuple[str, bool] | None:
        fixed = getattr(self.cd, "TABLE_GRAINS", {}).get(self._table_fn(n))
        if fixed:
            return fixed
        kw = {k.arg: k.value for k in n.keywords}
        g = kw.get("grain", n.args[1] if len(n.args) > 1 else None)
        grain = g.value if isinstance(g, ast.Constant) else "entity" if g is None else None
        cond = kw.get("conditions")
        conditions = bool(cond.value) if isinstance(cond, ast.Constant) else cond is not None
        return (grain, conditions) if grain in coredata.GRAINS else None

    def _table_call(self, n: ast.Call) -> None:
        fixed = getattr(self.cd, "TABLE_GRAINS", {}).get(self._table_fn(n))
        kw = {k.arg: k.value for k in n.keywords}
        if fixed:
            self.grains.add(fixed)
            first = kw.get("places", kw.get("name", n.args[0] if n.args else None))
            for p in (first.elts if isinstance(first, ast.List) else [first]):
                v = self._const(p)
                if isinstance(v, str):
                    self._check_place(v, n.lineno)
                elif isinstance(p, ast.Tuple):
                    vals = [self._const(e) for e in p.elts]
                    if all(isinstance(x, str) for x in vals):
                        self._check_place(tuple(vals), n.lineno)
            return
        g = kw.get("grain", n.args[1] if len(n.args) > 1 else None)
        grain = g.value if isinstance(g, ast.Constant) else "entity" if g is None else None
        cond = kw.get("conditions")
        conditions = bool(cond.value) if isinstance(cond, ast.Constant) else cond is not None
        if grain is None:                                  # grain from a variable: allow all
            self.grains |= {(gg, True) for gg in coredata.GRAINS}
        else:
            if grain not in coredata.GRAINS:
                self.issues.append(Issue("call", "place/API", f"grain={grain!r} is not one of {coredata.GRAINS}", n.lineno, str(grain)))
            self.grains.add((grain, conditions))
        place = kw.get("place", n.args[0] if n.args else None)
        for p in (place.elts if isinstance(place, ast.List) else [place]):
            if isinstance(p, ast.Constant) and isinstance(p.value, str):
                self._check_place(p.value, n.lineno)
            elif isinstance(p, ast.Tuple):
                vals = [self._const(e) for e in p.elts]
                if all(isinstance(v, str) for v in vals):
                    self._check_place(tuple(vals), n.lineno)
            elif isinstance(p, ast.Name) and isinstance(self._const(p), str):
                self._check_place(self._const(p), n.lineno)

    def _const(self, e: ast.AST) -> Any:
        if isinstance(e, ast.Constant):
            return e.value
        if isinstance(e, ast.Name) and isinstance(self.consts.get(e.id), ast.Constant):
            return self.consts[e.id].value
        return None

    def _check_place(self, place: str | tuple, line: int) -> None:
        try:
            coredata.resolve_place(place)
        except coredata.UnknownPlace as e:
            known = coredata.places()
            names = sorted({str(x) for c in ("state", "district", "tehsil") for x in known[c].drop_nulls().to_list()})
            self.issues.append(Issue("place", "place/API", f"place {place!r} cannot be resolved: {str(e).strip(chr(34))}", line, str(place),
                                     _close(str(place), names) + ["use the place names given in the prompt"]))
        if self.places is not None and isinstance(place, str) and coredata._norm(place) not in self.places:
            names = sorted(self.places.values())
            self.issues.append(Issue("place", "place/API", f"cd.table({place!r}): the question's places are {names}",
                                     line, str(place), [f"cd.table({p!r})" for p in names]))

    def _columns_in_call(self, n: ast.Call, f: ast.AST, owner: Any, name: str) -> None:
        g = self.gstack[-1] if self.gstack else None
        strs = lambda nodes: [(a.value, a.lineno, g) for a in nodes if isinstance(a, ast.Constant) and isinstance(a.value, str)]  # noqa: E731
        flat = [x for a in n.args for x in ((a.elts if isinstance(a, (ast.List, ast.Tuple)) else [a]))]
        if owner is pl and name in ("col", "corr", "cov", "spearman_rank_corr", "sum", "mean", "max", "min", "first", "last",
                                    "median", "std", "n_unique", "count", "concat_str", "struct", "sum_horizontal",
                                    "max_horizontal", "min_horizontal", "mean_horizontal", "any_horizontal", "all_horizontal"):
            self.cols_used += strs(flat)
        elif owner is self.cd and name in ("need", "corr"):
            self.cols_used += strs(flat[1:])
            if name == "need":
                self.need_cols += [(v, ln) for v, ln, _ in strs(flat[1:])]
        elif isinstance(f, ast.Attribute) and self.typeof(f.value) in ("DataFrame", "GroupBy", "LazyFrame"):
            if name in COLUMN_METHODS and name not in ("rename", "with_columns", "agg"):
                self.cols_used += strs(flat)
            self.cols_used += [(k.value.value, k.value.lineno, g) for k in n.keywords
                               if k.arg in COLUMN_KW and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str)]
        if name == "alias" or name in ("suffix", "prefix"):
            self.created |= {v for v, _, _ in strs(n.args)}
            for a in n.args:
                if isinstance(a, ast.JoinedStr):
                    pat = "".join(re.escape(v.value) if isinstance(v, ast.Constant) else ".*" for v in a.values)
                    self.created_patterns.append(re.compile(f"^{pat}$"))
        if name in CREATING_KW_METHODS:
            self.created |= {k.arg for k in n.keywords if k.arg}
        if name in ("with_columns", "select", "agg") and isinstance(f, ast.Attribute):
            self._same_call(n)
        if name in ("then", "otherwise") and isinstance(f, ast.Attribute):
            self.str_values.append((n, name))
        if name == "rename" and n.args:
            d = self.consts.get(n.args[0].id) if isinstance(n.args[0], ast.Name) else n.args[0]
            if isinstance(d, ast.Dict):
                self.created |= {v.value for v in d.values if isinstance(v, ast.Constant)}
            elif d is None:
                self.created_patterns.append(re.compile(".*"))   # renamed by a mapping built at run time
        if owner is pl and name in ("Series", "lit") and n.args:
            if name == "Series":
                self.created |= {v for v, _, _ in strs(n.args[:1])}

    def _same_call(self, n: ast.Call) -> None:
        """A name created by alias in one with_columns/select call and read by pl.col in the same call."""
        made, used = {}, {}
        for a in list(n.args) + [k.value for k in n.keywords]:
            for x in ast.walk(a):
                if isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute):
                    arg0 = x.args[0] if x.args else None
                    if x.func.attr == "alias" and isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                        made.setdefault(arg0.value, ast.unparse(a)[:0] or a)
                    if x.func.attr == "col" and isinstance(x.func.value, ast.Name) and self.mods.get(x.func.value.id) is pl \
                            and isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                        used.setdefault(arg0.value, a)
            for k in n.keywords:
                if k.arg:
                    made.setdefault(k.arg, k.value)
        allc = {c["name"] for g in coredata.GRAINS for c in coredata.schema(g, conditions=(g == "entity"))}
        for name in set(made) & set(used):
            if made[name] is not used[name] and name not in allc and name not in self.created_before:
                self.issues.append(Issue("method", "python/polars",
                                         f"{name!r} is created and read in the same .{n.func.attr}() call; Polars evaluates every "
                                         f"expression of one call on the input table", n.lineno, name,
                                         [f"create {name!r} in one .with_columns() call and use it in a later call"]))

    def visit_Attribute_dtype(self, n: ast.Attribute) -> None:
        """pl.col('year').dt / pl.col('x').str on a column whose dtype has no such namespace."""
        v = n.value
        if n.attr not in ("dt", "str") or not (isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr == "col"
                                               and v.args and isinstance(v.args[0], ast.Constant)):
            return
        name = v.args[0].value
        col = next((c for g in coredata.GRAINS for c in coredata.schema(g, conditions=(g == "entity")) if c["name"] == name), None)
        if col is None or not col.get("dtype"):
            return
        dt = col["dtype"]
        ok = ("date" in dt or "time" in dt) if n.attr == "dt" else dt in ("string", "large_string", "utf8", "str")
        if not ok:
            self.issues.append(Issue("method", "python/polars", f"pl.col({name!r}).{n.attr}: column {name!r} is {dt}, which has no "
                                     f".{n.attr} namespace", n.lineno, name,
                                     [f"{name!r} ({col.get('label') or ''}) is {dt}: use it as a {dt} value"]))

    def visit_Subscript(self, n: ast.Subscript) -> None:
        if self.typeof(n.value) == "DataFrame" and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str):
            self.cols_used.append((n.slice.value, n.lineno, self.grain_of(n.value)))
        if isinstance(n.ctx, ast.Store) and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str):
            self.created.add(n.slice.value)
        self.generic_visit(n)

    def finish(self) -> None:
        allnames = {c["name"] for g in coredata.GRAINS for c in coredata.schema(g, conditions=True)}
        for v, ln in self.need_cols:                     # cd.need on a name the script makes itself
            if v not in allnames and (v in self.created or any(p.match(v) for p in self.created_patterns)):
                self.issues.append(Issue("need_created", "column",
                                         f"cd.need(..., {v!r}): cd.need checks columns of the table as loaded, and {v!r} is "
                                         f"created later by this script", ln, v,
                                         [f"remove {v!r} from cd.need (check only data columns); it exists after the step that creates it"]))
        for n, meth in self.str_values:
            for a in n.args[:1]:
                if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value not in allnames and a.value not in self.created:
                    self.issues.append(Issue("method", "python/polars",
                                             f".{meth}({a.value!r}): Polars reads a string here as a column name, and there is no column {a.value!r}",
                                             n.lineno, a.value, [f".{meth}(pl.lit({a.value!r})) for the text value"]))
        grains = self.grains or {("entity", False)}
        here = {c["name"] for g, cond in grains for c in coredata.schema(g, conditions=cond)}
        allg = {g: {c["name"] for c in coredata.schema(g, conditions=True)} for g in coredata.GRAINS}
        loaded = sorted({g for g, _ in grains})
        seen: set[str] = set()
        cache: dict[tuple, set[str]] = {}
        for name, line, gk in self.cols_used:
            if gk:
                if gk[0] == "opaque":
                    continue
                if gk not in cache:
                    cache[gk] = {c["name"] for c in coredata.schema(gk[0], conditions=gk[1])}
                avail, loaded_here = cache[gk], [gk[0]]
            else:
                avail, loaded_here = here, loaded
            if gk and gk[0] == "opaque":
                continue
            if name in avail or name in self.created or (name, gk) in seen or any(p.match(name) for p in self.created_patterns):
                continue
            seen.add((name, gk))
            other = [g for g in coredata.GRAINS if name in allg[g]]
            g0 = loaded_here[0]
            if other and any(g in loaded_here for g in other):    # a condition column without conditions=True
                self.issues.append(Issue("call", "place/API", f"{name!r} is a condition column: load it with "
                                         f"cd.table(..., grain='{g0}', conditions=True) (keep the grain)", line, name,
                                         [f"cd.table(<place>, grain='{g0}', conditions=True)"]))
            elif other:
                self.issues.append(Issue("grain", "grain", f"column {name!r} is on grain {other}, but this table is grain {loaded_here}",
                                         line, name, coredata.suggest(name, g0)))
            elif not self.lenient:
                self.issues.append(Issue("column", "column", f"column {name!r} is not on any grain of the data",
                                         line, name, coredata.suggest(name, g0)))


def static_check(src: str, cd: ModuleType = coredata, places: list[str] | None = None) -> list[Issue]:
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [Issue("syntax", "python/polars", f"SyntaxError: {e.msg}", e.lineno, None)]
    v = _Static(src, cd)
    v.places = {coredata._norm(p): p for p in places} if places else None
    v.collect(tree)
    v.ensure_polars()
    v.visit(tree)
    v.finish()
    out, seen = [], set()
    for i in v.issues + constant_issues(tree):
        key = (i.kind, i.name, i.message)
        if key not in seen:
            seen.add(key)
            out.append(i)
    return sorted(out, key=lambda i: (i.line or 0))


def _native_grains() -> dict[str, str]:
    """The grain each column varies on: entity columns are repeated in every year (and season) row, yearly columns in
    every season row."""
    out: dict[str, str] = {}
    for g in coredata.GRAINS:
        for c in coredata.schema(g, conditions=True):
            out.setdefault(c["name"], g)
    return out


def _finer_alternatives(name: str, grain: str, k: int = 4) -> list[str]:
    """Columns that vary on `grain` and measure what `name` summarises: first those its definition is computed from
    (dg_mean = mean(hydro.delta_g) -> hydro.delta_g by year, hseas.delta_g by season), then label words."""
    nat = _native_grains()
    info = {c["name"]: c for c in coredata.schema(grain, conditions=True)}
    out: list[str] = []
    expr = (info.get(name) or {}).get("expr") or ""
    for t in dict.fromkeys(re.findall(r"[A-Za-z_][\w]*\.[\w]+", expr)):
        if nat.get(t) == grain:
            out.append(t)
        elif grain == "season" and nat.get(t) == "year":
            out += [n for n in info if nat.get(n) == "season" and n.split(".")[-1] == t.split(".")[-1]]
    if not out:
        w = coredata._words(f"{name.replace('_', ' ')} {(info.get(name) or {}).get('label') or ''}")
        scored = sorted(((len(w & coredata._words(f"{n.replace('_', ' ').replace('.', ' ')} {c.get('label') or ''}")), n)
                         for n, c in info.items() if nat.get(n) == grain and n not in ("year", "season")), reverse=True)
        out = [n for sc, n in scored[:k] if sc]
    return [f"`{n}` ({(info[n].get('label') or '').split('): ')[-1]}, one value per micro-watershed and {grain}"
            + (f"; `{name}` = {expr}" if expr else "") + ")" for n in list(dict.fromkeys(out))[:k]]


AGG_METHODS = ("mean", "median", "sum", "max", "min", "std", "quantile", "count", "n_unique")


def constant_issues(tree: ast.AST) -> list[Issue]:
    """Per-year or per-season results computed only from columns that do not vary by year or season: the year table
    repeats each micro-watershed's entity columns in every year row, so grouping them by year (or keeping one year)
    prints the same number for every year. Flagged only when every column read there is coarser than the key."""
    nat = _native_grains()
    order = {"entity": 0, "year": 1, "season": 2}
    out: list[Issue] = []
    lists: dict[str, list[str]] = {}                       # names bound to a list of column names
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) \
                and isinstance(n.value, (ast.List, ast.Tuple)):
            vals = [e.value for e in n.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if vals:
                lists[n.targets[0].id] = vals

    def strs(n: ast.AST) -> list[str]:
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            return [n.value]
        if isinstance(n, (ast.List, ast.Tuple)):
            return [x for e in n.elts for x in strs(e)]
        if isinstance(n, ast.Starred):
            return strs(n.value)
        if isinstance(n, ast.Name):
            return lists.get(n.id, [])
        return []

    def cols_read(nodes: list[ast.AST]) -> list[str]:
        found = []
        for a in nodes:
            for m in ast.walk(a):
                if isinstance(m, ast.Call) and isinstance(m.func, ast.Attribute) and m.func.attr == "col":
                    found += [x for arg in m.args for x in strs(arg)]
                elif isinstance(m, ast.Subscript):
                    found += strs(m.slice)
            found += strs(a)
        return [c for c in found if c in nat and c not in ("year", "season", "mws_id")]

    def time_filter(n: ast.AST) -> str | None:
        """'year' or 'season' when n is (or chains through) a .filter on that column."""
        for m in ast.walk(n):
            if isinstance(m, ast.Call) and isinstance(m.func, ast.Attribute) and m.func.attr == "filter":
                for c in cols_read(m.args) + [x for a in m.args for mm in ast.walk(a) if isinstance(mm, ast.Call)
                                              and isinstance(mm.func, ast.Attribute) and mm.func.attr == "col"
                                              for arg in mm.args for x in strs(arg)]:
                    if c in ("year", "season"):
                        return c
        return None

    sliced: dict[str, str] = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            k = time_filter(n.value)
            if k:
                sliced[n.targets[0].id] = k
    seen = set()
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):
            continue
        key, cols = None, []
        if n.func.attr == "agg" and isinstance(n.func.value, ast.Call) and isinstance(n.func.value.func, ast.Attribute) \
                and n.func.value.func.attr in ("group_by", "groupby"):
            keys = [x for a in n.func.value.args for x in strs(a)]
            key = "season" if "season" in keys else "year" if "year" in keys else None
            cols = cols_read(list(n.args) + [kw.value for kw in n.keywords])
        elif n.func.attr == "over":
            keys = [x for a in n.args for x in strs(a)]
            key = "season" if "season" in keys else "year" if "year" in keys else None
            cols = cols_read([n.func.value])
        elif n.func.attr in ("mean", "median", "sum", "describe", "max", "min", "std") and isinstance(n.func.value, ast.Call) \
                and isinstance(n.func.value.func, ast.Attribute) and n.func.value.func.attr == "select" \
                and isinstance(n.func.value.func.value, ast.Name) and n.func.value.func.value.id in sliced:
            key = sliced[n.func.value.func.value.id]    # one_year.select(cols).mean(): a summary of one year's rows
            cols = cols_read(list(n.func.value.args))
        elif n.func.attr in ("select", "agg") and isinstance(n.func.value, ast.Name) and n.func.value.id in sliced \
                and any(isinstance(m, ast.Call) and isinstance(m.func, ast.Attribute) and m.func.attr in AGG_METHODS
                        for a in n.args for m in ast.walk(a)):
            key = sliced[n.func.value.id]                 # one_year.select(pl.col(c).mean())
            cols = cols_read(list(n.args))
        elif n.func.attr == "corr" and n.args and isinstance(n.args[0], ast.Name) and n.args[0].id in sliced:
            key = sliced[n.args[0].id]                    # cd.corr(one_year, a, b): across watersheds, same every year
            cols = cols_read(list(n.args[1:]))
        if not key or not cols:
            continue
        if all(order[nat[c]] < order[key] for c in cols):
            for c in dict.fromkeys(cols):
                if (c, key) in seen:
                    continue
                seen.add((c, key))
                out.append(Issue("constant", "grain",
                                 f"column '{c}' does not vary by {key} (it is a {nat[c]}-level summary repeated in every {key} "
                                 f"row), so this {key}-wise result prints the same value for every {key}", n.lineno, c,
                                 _finer_alternatives(c, key) or [f"use a column that varies by {key} (see the column list)"]))
    return out


# ----------------------------------------------------------------------------- dry run
def run(src: str, path: pathlib.Path, timeout: int = 180, pythonpath: str | None = None, env_extra: dict | None = None) -> dict:
    path = pathlib.Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(src, encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8",
           "PYTHONPATH": (pythonpath or str(EX)) + os.pathsep + os.environ.get("PYTHONPATH", ""), **(env_extra or {})}
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, str(path)], cwd=str(EX), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=env)
        err = p.stderr or ""
        if len(err) > 8000:                      # keep the traceback head and the error tail
            err = err[:3000] + "\n[...]\n" + err[-5000:]
        return {"exit": p.returncode, "seconds": round(time.time() - t0, 1), "stdout": p.stdout or "", "stderr": err}
    except subprocess.TimeoutExpired:
        return {"exit": "timeout", "seconds": timeout, "stdout": "", "stderr": f"killed after {timeout} s"}


def runtime_issue(result: dict, script: str | None = None) -> Issue | None:
    """The traceback of a failed run as an issue, with suggestions."""
    if result.get("exit") == 0:
        return None
    err = result.get("stderr") or ""
    if result.get("exit") == "timeout":
        return Issue("runtime", "python/polars", err, None, None, stage="run")
    lines = [l for l in err.strip().splitlines() if l.strip()]
    exc_re = re.compile(r"^([A-Za-z_][\w.]*(?:Error|Exception|Miss|Column|Place|Warning|Interrupt))(?::|$)")
    idx = [i for i, l in enumerate(lines) if exc_re.match(l)]
    msg_start = idx[-1] if idx else max(len(lines) - 1, 0)
    last = lines[msg_start] if lines else ""
    exc = exc_re.match(last).group(1) if exc_re.match(last) else last.split(":")[0].strip()
    body = []
    for l in lines[msg_start:]:
        if l.startswith(("Resolved plan until failure", "\t", "Hint:")) and body:
            break
        body.append(l)
    msg = re.sub(r"valid columns: \[[^\]]{200,}\]", "valid columns: [...]", "\n".join(body))[:1500]
    line = None
    for m in re.finditer(r'File "([^"]+)", line (\d+)', err):
        if script is None or pathlib.Path(m.group(1)).name == pathlib.Path(script).name:
            line = int(m.group(2))
    short = exc.split(".")[-1]
    sug: list[str] = []
    cat = "python/polars"
    if short in ("UnknownPlace", "CacheMiss", "UnknownEntity"):
        cat = "place/API"
    elif short == "UnknownColumn":
        cat = "grain" if "column of grain=" in msg else "column"
    elif short == "ColumnNotFoundError":
        m = re.search(r'(?:unable to find column|not found:?)\s*"?([^";\n]+?)"?(?:;|\n|$)', msg) or re.search(r'ColumnNotFoundError:\s*"?([^"\n]+)"?', msg)
        name = m.group(1).strip().strip('"') if m else None
        if name:
            sug = coredata.suggest(name)
            base = re.sub(r"_(mean|sum|max|min|median|std|count|avg|total|first|last|change|diff)$", "", name)
            if base != name and any(c["name"] == base for g in coredata.GRAINS for c in coredata.schema(g, conditions=True)):
                sug.insert(0, f"`{name}` is a name built from the data column `{base}` (e.g. an alias like f'{{col}}_mean'); "
                              f"it exists only in the frame where it was created (an aggregate), not in the original table: "
                              f"filter or sort that aggregated frame, or use `{base}` on the original table")
            allg = {g for g in coredata.GRAINS if any(c["name"] == name for c in coredata.schema(g, conditions=True))}
            cat = "grain" if allg else "column"
            vm = re.search(r"valid columns:\s*\[([^\]]*)\]", msg)
            valid = [x.strip().strip('"') for x in vm.group(1).split(",")] if vm and vm.group(1).strip() not in ("", "...") else []
            datacols = {c["name"] for c in coredata.schema("entity", conditions=True)}
            if allg and valid and len(valid) < 25 and sum(v in datacols for v in valid) <= max(2, len(valid) // 3):
                # the frame is a derived one (select / group_by / agg) that did not keep the column: no grain advice
                sug = [f"this frame holds only {', '.join(valid[:12])}: it was made by a select, group_by or agg that did not "
                       f"keep `{name}`; keep it there (add pl.col('{name}') to the agg, or to the group_by keys), or read it "
                       f"from the table loaded with cd.table"] + [x for x in sug if "grain=" not in x]
                cat = "column"
            return Issue("runtime", cat, msg, line, name, sug, stage="run")
    elif short in ("TypeError",) and "coredata" in err.split(last)[0][-600:]:
        cat = "place/API"
    elif short == "AttributeError":
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", msg)
        if m:
            cls = PTYPES.get(m.group(1)) or {"module": None}.get(m.group(1))
            if cls is not None:
                sug = renamed(m.group(1), m.group(2)) + elsewhere(m.group(1), m.group(2)) + _close(m.group(2), dir(cls))
            else:
                owner = next((k for k, v in PTYPES.items() if v.__name__ == m.group(1)), None)
                sug = renamed(owner, m.group(2)) if owner else []
        m2 = re.search(r"module '(\w+)' has no attribute '(\w+)'", msg)
        if m2 and m2.group(1) == "polars":
            sug = renamed("polars", m2.group(2))
        if m2 and m2.group(1) == "coredata":
            cat = "place/API"
            sug = _close(m2.group(2), [n for n in dir(coredata) if not n.startswith("_")]) or [f"coredata provides: {', '.join(coredata.__all__)}"]
    if re.search(r"'(float|int|str|bool|NoneType)' object has no attribute '(item|to_list|to_numpy|round|alias)'", msg):
        sug.append("this value is already a plain Python value (df['col'].mean(), .item() and .row() return one): "
                   "use it as it is; call .item() only on a one-value DataFrame or Series, and round with round(x, 2)")
    m_nc = re.search(r"'(Schema|list|tuple|int|dict|OrderedDict)' object is not callable", msg)
    if m_nc:
        sug.append(f"a property was called like a method: df.schema, df.columns, df.shape, df.height and df.width take no "
                   f"parentheses (print(df.schema))")
    if "pl.count()` takes at least one argument" in msg:
        sug.append("pl.len() counts rows (pl.count() needs a column)")
    if "cannot create expression literal for value of type DataFrame" in msg:
        sug.append("a DataFrame was used inside an expression (e.g. pl.col('a') < other_df.select('a')): take one number "
                   "with .item() (other_df.select(pl.col('a').mean()).item()), or join the two tables on mws_id (and year) "
                   "and compare their columns")
    if "cannot create expression literal for value of type Series" in msg or "truth value of a Series is ambiguous" in msg:
        sug.append("a Series was used where one value is needed: reduce it first (.mean(), .max(), .item()), or use "
                   "pl.when(...) inside an expression instead of a Python if")
    if "expected Array datatype" in msg and "List" in msg:
        sug.append("the column is a List, not an Array: use the .list namespace (e.g. .list.mean(), .list.eval(...)), "
                   "or pl.mean_horizontal(...) for a row-wise mean of several columns")
    for col in dict.fromkeys(re.findall(r"""column ['"]([^'"]+)['"]""", msg)):   # what the data says about a column named in the error
        info = next((c for g in coredata.GRAINS for c in coredata.schema(g, conditions=True) if c["name"] == col), None)
        if info:
            sug.append(f"`{col}` is {info.get('dtype')}" + (f" with values {' | '.join(map(str, info['values']))}" if info.get("values") else "")
                       + (f" ({info.get('label')})" if info.get("label") else ""))
    return Issue("runtime", cat, msg, line, None, sug, stage="run")


# ----------------------------------------------------------------------------- both
def check(src: str, *, run_dir: pathlib.Path | None = None, name: str = "script.py", timeout: int = 180,
          dry: bool = True, cd: ModuleType = coredata, pythonpath: str | None = None, places: list[str] | None = None,
          env_extra: dict | None = None) -> dict:
    """{issues: [Issue...], run: result or None}. The dry run happens even when the static check finds
    issues, so the repair prompt can show the real error too."""
    issues = static_check(src, cd, places=places)
    result = None
    if dry:
        path = (run_dir or pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / "codecheck") / name
        result = run(src, path, timeout, pythonpath, env_extra)
        ri = runtime_issue(result, str(path))
        if ri:
            issues.append(ri)
        elif result.get("exit") == 0:
            issues += result_issues(result.get("stdout") or "")
    return {"issues": issues, "run": result}


def result_issues(stdout: str) -> list[Issue]:
    """A script that ran but printed an empty table: a filter matched nothing (often a context value absent there)."""
    n = len(re.findall(r"shape: \(0, \d+\)", stdout))
    if not n and stdout.strip():
        return []
    msg = (f"{n} printed table(s) have no rows: a filter matched nothing" if n else "the script printed nothing")
    return [Issue("empty", "result", msg, None, None,
                  ["before filtering on a value, print df[col].value_counts() and keep only filters whose values occur; "
                   "report an empty selection in words instead of printing an empty table"], stage="run")]


def repair_text(issues: list[Issue]) -> str:
    L = []
    for i in issues:
        where = f"line {i.line}: " if i.line else ""
        s = f"- [{i.stage}] {where}{i.message.strip()}"
        if i.suggestions:
            s += "\n  valid alternatives: " + "; ".join(i.suggestions[:5])
        L.append(s)
    return "\n".join(L)


def categories(issues: list[Issue]) -> dict[str, int]:
    out = {c: 0 for c in CATEGORIES}
    for i in issues:
        out[i.category] = out.get(i.category, 0) + 1
    return out


def script_info(src: str, cd: ModuleType = coredata) -> dict:
    """What a script loads and uses, from the static pass: column names, grains and place arguments of cd.table."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return {"columns": [], "grains": [], "places": []}
    v = _Static(src, cd)
    v.collect(tree)
    v.ensure_polars()
    v.visit(tree)
    places = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and v._is_table(n) and n.args:
            a = n.args[0]
            for p in (a.elts if isinstance(a, ast.List) else [a]):
                c = v._const(p)
                if isinstance(c, str):
                    places.append(c)
                elif isinstance(p, ast.Tuple):
                    places.append("/".join(str(v._const(e)) for e in p.elts))
    return {"columns": sorted({c for c, _, _ in v.cols_used} - v.created), "grains": sorted({g for g, _ in v.grains}),
            "places": sorted(set(places))}



# ----------------------------------------------------------------------------- deterministic fixes
SERIES_ONLY = ("to_list", "item", "value_counts", "n_unique", "to_numpy")   # used on a one-column DataFrame


def _autofix_once(src: str, cd: ModuleType = coredata) -> tuple[str, list[str]]:
    """Fix mistakes that have exactly one correct form, without asking the model, and say what was changed:

      - a Polars method or function under its pre-1.0 name (polars_renames.json), when the old name does not
        exist and the new one does: renamed;
      - a text value in .then() / .otherwise() that is not a column: wrapped in pl.lit() (Polars reads a string
        there as a column name);
      - a cd.table(..., grain=G) whose columns are on a finer grain only: the grain is moved to the finer one
        (season > year > entity; the finer tables carry every coarser column).
    Everything else is left to the check and the repair rounds."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return src, []
    v = _Static(src, cd)
    v.collect(tree)
    v.ensure_polars()
    v.visit(tree)
    v.finish()
    lines = src.splitlines(keepends=True)
    offs = [0]
    for l in lines:
        offs.append(offs[-1] + len(l))
    def pos(lineno: int, col: int) -> int:
        return offs[lineno - 1] + len(lines[lineno - 1][:col].encode("utf-8").decode("utf-8", "ignore"))
    edits: list[tuple[int, int, str, str]] = []
    allnames = {c["name"] for g in coredata.GRAINS for c in coredata.schema(g, conditions=True)}
    # 1. renames
    v2 = _Static(src, cd)
    v2.collect(tree)
    v2.ensure_polars()
    for n in ast.walk(tree):
        if not isinstance(n, ast.Attribute):
            continue
        if isinstance(n.value, ast.Name) and v2.mods.get(n.value.id) is pl:
            owner, obj = "polars", pl
        else:
            owner = None
        if owner is None:
            continue
        if not hasattr(obj, n.attr):
            new = RENAMES.get(owner, {}).get(n.attr)
            if new and "." not in new and hasattr(obj, new):
                start = pos(n.end_lineno, n.end_col_offset) - len(n.attr)
                edits.append((start, start + len(n.attr), new, f"line {n.lineno}: pl.{n.attr} -> pl.{new} (renamed in Polars 1.0)"))
    for i in v.issues:
        if i.kind == "method" and i.suggestions and i.suggestions[0].startswith("renamed in Polars 1.0"):
            m = re.match(r"renamed in Polars 1.0: \.(\w+) is now \.([\w.]+)", i.suggestions[0])
            if not m or "." in m.group(2):
                continue
            old, new = m.group(1), m.group(2)
            for n in ast.walk(tree):
                if isinstance(n, ast.Attribute) and n.attr == old and n.lineno == i.line:
                    start = pos(n.end_lineno, n.end_col_offset) - len(old)
                    edits.append((start, start + len(old), new, f"line {n.lineno}: .{old} -> .{new} (renamed in Polars 1.0)"))
    # 1b. Series methods called on a one-column DataFrame (df.select('x').unique().to_list()): go through .to_series()
    for i in v.issues:
        if i.kind == "method" and i.name in SERIES_ONLY and "DataFrame" in (i.message or ""):
            for n in ast.walk(tree):
                if isinstance(n, ast.Attribute) and n.attr == i.name and n.lineno == i.line and v.typeof(n.value) == "DataFrame":
                    start = pos(n.end_lineno, n.end_col_offset) - len(i.name)
                    edits.append((start, start + len(i.name), f"to_series().{i.name}",
                                  f"line {n.lineno}: DataFrame.{i.name} -> .to_series().{i.name} ({i.name} is a Series method)"))
    # 1c. LazyFrame / Spark habits on an eager DataFrame: df.collect() is df; df.schema() is df.schema; df.printSchema()
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and not n.args and not n.keywords):
            continue
        a, recv = n.func.attr, n.func.value
        if v.typeof(recv) != "DataFrame":
            continue
        rtxt = ast.get_source_segment(src, recv)
        if rtxt is None:
            continue
        start, end = pos(n.lineno, n.col_offset), pos(n.end_lineno, n.end_col_offset)
        if a == "collect":
            edits.append((start, end, rtxt, f"line {n.lineno}: DataFrame.collect() removed (a DataFrame is already collected)"))
        elif a in ("schema", "columns", "shape", "height", "width", "dtypes"):
            edits.append((start, end, f"{rtxt}.{a}", f"line {n.lineno}: .{a}() -> .{a} (a property, not a method)"))
        elif a in ("printSchema", "print_schema"):
            edits.append((start, end, f"print({rtxt}.schema)", f"line {n.lineno}: .{a}() -> print(df.schema)"))
    # 2. text values in then()/otherwise()
    for n, meth in v.str_values:
        a = n.args[0] if n.args else None
        if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value not in allnames and a.value not in v.created:
            s0, s1 = pos(a.lineno, a.col_offset), pos(a.end_lineno, a.end_col_offset)
            edits.append((s0, s1, f"pl.lit({src[s0:s1]})", f"line {n.lineno}: .{meth}({a.value!r}) -> .{meth}(pl.lit({a.value!r})) (text, not a column)"))
    # 3. grain: move the table a column is read from to the finer grain the column needs
    order = {"entity": 0, "year": 1, "season": 2}
    assigns = sorted(((n.lineno, t.id, n.value) for n in ast.walk(tree) if isinstance(n, ast.Assign)
                      for t in n.targets if isinstance(t, ast.Name)), key=lambda x: x[0])

    def origin(node: ast.AST, line: int, depth: int = 0):
        """The cd.table call a DataFrame expression comes from (following variables back), or None."""
        while depth < 20:
            depth += 1
            if isinstance(node, ast.Call) and v._is_table(node):
                return node
            if isinstance(node, ast.Call):
                node = node.func
            elif isinstance(node, (ast.Attribute, ast.Subscript)):
                node = node.value
            elif isinstance(node, ast.Name):
                prev = [val for ln, name, val in assigns if name == node.id and ln < line]
                if not prev:
                    return None
                line = next(ln for ln, name, val in reversed(assigns) if name == node.id and ln < line)
                node = prev[-1]
            else:
                return None
        return None

    targets: dict[int, tuple[ast.Call, str]] = {}
    for i in v.issues:
        if i.kind != "grain" or not i.line:
            continue
        m = re.search(r"is on grain \[([^\]]+)\]", i.message or "")
        if not m:
            continue
        g = min((x.strip(" '\"") for x in m.group(1).split(",")), key=lambda x: order.get(x, 0))   # the coarsest grain that has it
        for n in ast.walk(tree):                         # calls on that line that read the column: their receiver,
            if not (isinstance(n, ast.Call) and n.lineno <= i.line <= (n.end_lineno or n.lineno)):   # or a table passed
                continue                                                                              # in (cd.need(df, ...))
            cands = ([n.func.value] if isinstance(n.func, ast.Attribute) else []) + [a for a in n.args if isinstance(a, ast.Name)]
            for c in cands:
                o = origin(c, n.lineno)
                if o is not None and v._table_fn(o) == "table":
                    prev = targets.get(id(o))
                    if not prev or order.get(g, 0) > order.get(prev[1], 0):
                        targets[id(o)] = (o, g)
    for o, g in targets.values():
        kw = {k.arg: k for k in o.keywords}
        cur = kw["grain"].value.value if "grain" in kw and isinstance(kw["grain"].value, ast.Constant) else "entity"
        if order.get(g, 0) <= order.get(cur, 0):
            continue
        if "grain" in kw:
            k = kw["grain"].value
            edits.append((pos(k.lineno, k.col_offset), pos(k.end_lineno, k.end_col_offset), repr(g),
                          f"line {o.lineno}: cd.table grain {cur!r} -> {g!r} (columns it is used for are on the {g} grain)"))
        else:
            end = pos(o.end_lineno, o.end_col_offset) - 1
            edits.append((end, end, f", grain={g!r}", f"line {o.lineno}: cd.table grain 'entity' -> {g!r} "
                                                     f"(columns it is used for are on the {g} grain)"))
    # 4. condition columns read from a table loaded without conditions=True
    cond_tables: dict[int, ast.Call] = {}
    for i in v.issues:
        if i.kind == "call" and "is a condition column" in (i.message or "") and i.line:
            for n in ast.walk(tree):
                if not (isinstance(n, ast.Call) and n.lineno <= i.line <= (n.end_lineno or n.lineno)):
                    continue
                for c in ([n.func.value] if isinstance(n.func, ast.Attribute) else []) + [a for a in n.args if isinstance(a, ast.Name)]:
                    o = origin(c, n.lineno)
                    if o is not None and v._table_fn(o) == "table":
                        cond_tables[id(o)] = o
    for o in cond_tables.values():
        kw = {k.arg: k for k in o.keywords}
        if "conditions" in kw:
            k = kw["conditions"].value
            if isinstance(k, ast.Constant) and k.value is True:
                continue
            edits.append((pos(k.lineno, k.col_offset), pos(k.end_lineno, k.end_col_offset), "True",
                          f"line {o.lineno}: cd.table conditions -> True (condition columns are read from it)"))
        else:
            end = pos(o.end_lineno, o.end_col_offset) - 1
            edits.append((end, end, ", conditions=True", f"line {o.lineno}: cd.table(..., conditions=True) (condition columns are read from it)"))
    # 5. cd.need on names the script creates itself: drop them from cd.need
    drop = {(i.name, i.line) for i in v.issues if i.kind == "need_created"}
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "need" and len(n.args) > 1:
            for j, a in enumerate(n.args[1:], 1):
                if isinstance(a, ast.Constant) and (a.value, a.lineno) in drop:
                    prev = n.args[j - 1]
                    edits.append((pos(prev.end_lineno, prev.end_col_offset), pos(a.end_lineno, a.end_col_offset), "",
                                  f"line {a.lineno}: {a.value!r} removed from cd.need (the script creates it later)"))
    # 6. pl.count() with no column counts rows: pl.len()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and not n.args and not n.keywords and isinstance(n.func, ast.Attribute) and n.func.attr == "count" \
                and isinstance(n.func.value, ast.Name) and v2.mods.get(n.func.value.id) is pl:
            edits.append((pos(n.lineno, n.col_offset), pos(n.end_lineno, n.end_col_offset), f"{n.func.value.id}.len()",
                          f"line {n.lineno}: pl.count() -> pl.len() (row count)"))
    if not edits:
        return src, []
    out, notes, last = src, [], None
    for s0, s1, txt, note in sorted(set(edits), key=lambda e: -e[0]):
        if last is not None and s1 > last:
            continue                                     # overlapping edit: keep the later one
        out = out[:s0] + txt + out[s1:]
        notes.append(note)
        last = s0
    try:
        ast.parse(out)
    except SyntaxError:
        return src, []
    return out, sorted(set(notes))


def autofix(src: str, *args, **kw):
    """Deterministic fixes, repeated until nothing changes (a fix can make the next one visible: once
    `.collect()` is gone, the variable is known to be a DataFrame and `.schema()` can be fixed)."""
    notes_all: list[str] = []
    for _ in range(3):
        out, notes = _autofix_once(src, *args, **kw)
        if not notes or out == src:
            break
        notes_all += notes
        src = out
    return src, notes_all
