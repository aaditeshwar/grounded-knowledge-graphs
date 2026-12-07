"""datadoc: prompt text about the data, generated from coredata (core-seft's schema and coredata's docstrings).

Nothing here is written by hand about column names: the API section is the docstrings of coredata's
public functions, and the column section is coredata.schema() for each grain. A name the prompt
shows is therefore a name the data has.

    api_text()                 how to load data (coredata functions, one worked example)
    columns_text(grains)       compact column list per grain; conditions one line per rule
    columns_detail(names)      full entries (unit, label, values, definition) for chosen columns
    all_column_names()         every column on any grain (for JSON-schema enums and audits)
"""
from __future__ import annotations

import inspect
import pathlib
import sys

EX = pathlib.Path(__file__).resolve().parent.parent
if str(EX) not in sys.path:
    sys.path.insert(0, str(EX))
import coredata  # noqa: E402

PUBLIC = ("table", "places", "schema", "need", "corr", "stand_in")
COND_SUFFIXES = ("__holds", "__status", "__intensity", "__severity", "__posterior")

EXAMPLE = '''```python
import polars as pl
import coredata as cd

t = cd.table("Pune")                                  # entity grain: one row per micro-watershed
cd.need(t, "ctx_aquifer", "dg_share", "ci_mean")      # stops with valid alternatives if a name is wrong
print(t.group_by("ctx_aquifer").agg(pl.len(), pl.col("dg_share").median(), pl.corr("ci_mean", "dg_share")))

y = cd.table("Pune", grain="year")                    # one row per micro-watershed and agricultural year
cd.need(y, "year", "hydro.precipitation")
print(y.filter(pl.col("year") == 2019).select("mws_id", "hydro.precipitation").describe())
```'''


def api_text() -> str:
    L = ["## Data API: `import coredata as cd` (core-seft tables as Polars DataFrames)", ""]
    for name in PUBLIC:
        fn = getattr(coredata, name)
        sig = str(inspect.signature(fn)).replace("polars.dataframe.frame.DataFrame", "pl.DataFrame")
        doc = inspect.getdoc(fn) or ""
        L += [f"### cd.{name}{sig}", doc, ""]
    L += ["Places in the cache (cd.places()); another place resolves to the cached district that matches its contexts best:"]
    p = coredata.places()
    for (st, d, b), g in p.group_by(["state", "district", "basin"], maintain_order=True):
        L.append(f"- {d} district ({st}" + (f"; {b} basin" if b else "") + f"): tehsils {', '.join(sorted(g['tehsil'].drop_nulls().to_list()))}")
    L += ["", "Example:", EXAMPLE, "",
          "Use Polars as documented (import polars as pl): pl.corr for correlations, with_columns, group_by(...).agg(...). "
          "A column created in a with_columns call can be used only in a later call."]
    return "\n".join(L)


def _cond_rules(sc: list[dict]) -> dict[str, str]:
    rules: dict[str, str] = {}
    for c in sc:
        if c.get("group") == "condition" and c["name"].endswith("__holds"):
            rid = c["name"][: -len("__holds")]
            rules[rid] = (c.get("label") or "").split(":")[0] or rid
    return rules


def _entry(c: dict, values: bool = True) -> str:
    s = c["name"]
    if c.get("unit"):
        s += f" [{c['unit']}]"
    if c.get("label"):
        s += f" {c['label']}"
    if values and c.get("values"):
        s += " = " + " | ".join(map(str, c["values"]))
    return s


def _compact(cols: list[dict]) -> list[str]:
    """Series that share a label prefix ('Water balance, yearly (...): et') are listed once under it."""
    out, by_prefix = [], {}
    for c in cols:
        lab = c.get("label") or ""
        if ": " in lab and "." in c["name"] and not c.get("values"):
            by_prefix.setdefault((lab.split(": ")[0], c.get("unit")), []).append(c["name"])
        else:
            out.append(_entry(c))
    for (pre, unit), names in by_prefix.items():
        out.append(f"{pre}" + (f" [{unit}]" if unit else "") + ": " + ", ".join(names))
    return out


def columns_text(grains: tuple[str, ...] = ("entity", "year", "season"), conditions: bool = True) -> str:
    """Every column per grain, compact: name [unit] label (= values). Conditions as one line per rule."""
    L = ["## Columns of cd.table(place, grain=...) (generated from core-seft's schema; no other names exist)"]
    seen: set[str] = set()
    for g in grains:
        sc = coredata.schema(g, conditions=(conditions and g == "entity"))
        L.append(f"\n### grain='{g}'" + (" (default)" if g == "entity" else ""))
        if seen:
            L.append("Also every column of the grains above, repeated on each row. Entity columns are long-run summaries "
                     "(the same value in every year and season): for one year's value use the yearly columns, and compare a "
                     "year with the micro-watershed's other years. On the season table, yearly columns are the same in every "
                     "season of a year (do not sum them over seasons); one season's value is in the seasonal columns below.")
        groups: dict[str, list[dict]] = {}
        for c in sc:
            if c["name"] in seen or c.get("group") == "condition" or c["name"] == "signals_on":
                continue
            groups.setdefault(c.get("group") or "other", []).append(c)
        for grp, cols in groups.items():
            L.append(f"- {grp}: " + "; ".join(_compact(cols)))
        rules = _cond_rules(sc)
        if rules:
            L.append(f"- conditions (only with conditions=True): for each rule R below, columns R__holds (bool), "
                     f"R__intensity (0-100), R__status, R__severity, R__posterior; and signals_on (the signals that fired). Rules:")
            L.append("  " + ", ".join(rid if lab == rid else f"{rid} ({lab})" for rid, lab in rules.items()))
        seen |= {c["name"] for c in sc}
    return "\n".join(L)


def columns_detail(names: list[str]) -> str:
    """Full schema entries for chosen columns: grain, unit, label, values, definition."""
    out = []
    for n in names:
        hit = None
        for g in coredata.GRAINS:
            for c in coredata.schema(g, conditions=(g == "entity")):
                if c["name"] == n:
                    hit = (g, c)
                    break
            if hit:
                break
        if not hit:
            out.append(f"- {n}: not a column on any grain. " + "; ".join(coredata.suggest(n)))
            continue
        g, c = hit
        s = f"- {_entry(c)} (grain='{g}')"
        if c.get("expr") and c["expr"] != n:
            s += f"; defined as {c['expr']}"
        if c.get("description"):
            s += f". {c['description'][:300]}"
        out.append(s)
    return "\n".join(out)


def all_column_names(conditions: bool = True) -> list[str]:
    names: dict[str, None] = {}
    for g in coredata.GRAINS:
        for c in coredata.schema(g, conditions=(conditions and g == "entity")):
            names[c["name"]] = None
    return list(names)


if __name__ == "__main__":
    a, c = api_text(), columns_text()
    print(a, "\n\n", c)
    print(f"\n[api {len(a)} chars, columns {len(c)} chars, ~{(len(a) + len(c)) // 4} tokens]", file=sys.stderr)


def topics_text(max_chars: int = 5000) -> str:
    """What the data covers, by column group: the labels only, for routing (no column names)."""
    groups: dict[str, list[str]] = {}
    for g in coredata.GRAINS:
        for c in coredata.schema(g):
            if c.get("group") in (None, "identity", "condition") or c["name"].startswith(("share_", "ctx_")):
                continue
            lab = (c.get("label") or c["name"]).split(" (")[0].split(":")[0].strip()
            if lab not in groups.setdefault(c["group"], []):
                groups[c["group"]].append(lab)
    lines = [f"- {g}: " + "; ".join(v) for g, v in groups.items()]
    out = "\n".join(lines)
    return out if len(out) <= max_chars else out[:max_chars].rsplit(";", 1)[0] + " ..."


def api_brief() -> str:
    """Signatures and first docstring line of the coredata functions: for repair prompts."""
    L = []
    for name in PUBLIC:
        fn = getattr(coredata, name)
        L.append(f"- cd.{name}{inspect.signature(fn)}: {(inspect.getdoc(fn) or '').splitlines()[0]}")
    L.append("- The year and season tables also carry every entity (per-watershed) column.")
    return "\n".join(L)


def columns_names_text() -> str:
    """Column names only, per grain (the compact fallback when the prompt budget is tight)."""
    L, seen = ["## Column names of cd.table(place, grain=...) (names only)"], set()
    for g in coredata.GRAINS:
        sc = coredata.schema(g)
        names = [c["name"] for c in sc if c["name"] not in seen and c.get("group") != "condition"]
        L.append(f"- grain='{g}'" + (" (plus every column of the grains above; entity columns are constant across years, yearly ones across seasons)" if seen else "") + ": " + ", ".join(names))
        seen |= {c["name"] for c in sc}
    L.append("- conditions=True adds R__holds / R__intensity for each SEFT rule R.")
    return "\n".join(L)
