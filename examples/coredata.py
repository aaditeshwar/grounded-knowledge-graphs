"""coredata: the data API for analysis scripts, on core-seft's public tables (core-seft >= 0.5.5).

Generated and reference scripts use only these functions:

    table(place, grain="entity", conditions=False)   one Polars table for one place or a list of places
    places()                                          the places that can be asked for, with basin and stand-ins
    schema(grain="entity", conditions=False)          every column: name, unit, label, categories, definition
    need(df, *names)                                  stop with valid alternatives if a name is not a column

Everything about columns comes from core-seft's `Session.schema()`, built from the data; nothing
here lists names by hand. The only hand-kept knowledge is which cached data stands in for a place
outside the cache, and the basin of each cached district (core-seft has no basin).

Cache: env CORE_SEFT_DATA (a core-seft data folder); env CORE_SEFT_SRC puts a core-seft checkout first
on sys.path. Both can be set in the repository's .env.
"""
from __future__ import annotations

import difflib
import os
import pathlib
import re
import sys
from typing import Iterable

import polars as pl

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent


def _load_env() -> None:
    env_path = REPO / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith("#") and "=" in s:
                k, _, v = s.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    src = os.environ.get("CORE_SEFT_SRC")
    if src and src not in sys.path:
        sys.path.insert(0, src)


_load_env()
from core_seft import Session  # noqa: E402
from core_seft.errors import CacheMiss  # noqa: E402

DATA_DIR = pathlib.Path(os.environ.get("CORE_SEFT_DATA",
                                       str(REPO.parent / "social-ecological-functional-types" / "v2-reconciled" / "data")))
__all__ = ["table", "places", "schema", "need", "corr", "stand_in", "suggest", "UnknownColumn", "UnknownPlace", "GRAINS"]
GRAINS = ("entity", "year", "season")

# Basin of each cached district (core-seft does not carry basin).
BASIN = {("Maharashtra", "Pune"): "Krishna", ("Jharkhand", "Godda"): "Ganga"}

# Places outside the cache that example questions name, and the cached data that stands in for them.
# A stand-in makes code run on real numbers; it does not answer the question for the place named.
STAND_INS = {
    "krishna": (("Maharashtra", "Pune"), "Pune district (Bhima sub-basin of the Krishna) stands in for the Krishna basin."),
    "godavari": (("Jharkhand", "Godda"), "STAND-IN: Godda district (Jharkhand, Ganga basin) stands in for the Godavari basin."),
    "nashik": (("Maharashtra", "Pune"), "STAND-IN: Pune district stands in for Nashik district (both Maharashtra, Deccan basalt)."),
    "barmer": (("Jharkhand", "Godda"), "STAND-IN: Godda district (humid) stands in for Barmer (arid): a test of the code only."),
    "luni": (("Jharkhand", "Godda"), "STAND-IN: Godda district stands in for the Luni basin; Pune rows are other-basin candidates."),
}

_SESSION: Session | None = None
_SCHEMA: dict[tuple, list[dict]] = {}
_NOTED: set[str] = set()


class UnknownColumn(KeyError):
    """A name is not a column of the table. The message lists valid alternatives from the schema."""


class UnknownPlace(KeyError):
    """A place is neither cached nor a known stand-in. The message lists what can be asked for."""


def session() -> Session:
    global _SESSION
    if _SESSION is None:
        _SESSION = Session(data_dir=str(DATA_DIR))
    return _SESSION


# ----------------------------------------------------------------------------- places
def places() -> pl.DataFrame:
    """Every place a script can ask for: cached tehsils (with district, state and basin) and the stand-ins."""
    cached = session().places(as_="polars").with_columns(
        pl.struct("state", "district").map_elements(lambda r: BASIN.get((r["state"], r["district"])), return_dtype=pl.Utf8).alias("basin"),
        pl.lit(None, pl.Utf8).alias("stands_in_for"))
    rows = [{"state": s, "district": d, "tehsil": None, "mws": True, "waterbody": True, "basin": BASIN.get((s, d)), "stands_in_for": name.title()}
            for name, ((s, d), _) in STAND_INS.items()]
    return pl.concat([cached, pl.DataFrame(rows, schema=cached.schema)], how="vertical_relaxed")


def _resolve(place: str | tuple) -> tuple[str | tuple, str | None]:
    """(core-seft place, stand-in note or None)."""
    if isinstance(place, (tuple, list)):
        return tuple(place), None
    key = re.sub(r"\b(basin|district|tehsil|block)\b", "", str(place).lower()).strip()
    if key in STAND_INS:
        return STAND_INS[key][0], STAND_INS[key][1]
    for (s, d), b in BASIN.items():                      # a cached district's basin name
        if key == b.lower():
            return (s, d), f"{d} district is the cached part of the {b} basin; not the whole basin."
    return str(place), None


def stand_in(place: str | tuple) -> dict:
    """{asked, used, note, basin}: which cached data table(place) uses for a place, and the note to report."""
    target, note = _resolve(place)
    used = target if isinstance(target, tuple) else (target,)
    basin = BASIN.get(tuple(used[:2])) if len(used) >= 2 else None
    if basin is None:                                    # a tehsil or district name: look it up
        hit = session().places(as_="polars").filter((pl.col("tehsil") == str(target)) | (pl.col("district") == str(target)))
        if hit.height:
            basin = BASIN.get((hit["state"][0], hit["district"][0]))
    return {"asked": place, "used": target, "note": note or f"{place}: cached data, no stand-in.", "basin": basin}


def table(place: str | tuple | Iterable[str | tuple] | None = None, grain: str = "entity", *,
          conditions: bool = False, kind: str = "mws") -> pl.DataFrame:
    """Rows for the place(s) a question names, as one Polars DataFrame.

    place: a basin, district, tehsil or state name, a (state, district[, tehsil]) tuple, a list of these,
      or None for every cached place. A place outside the cache uses its stand-in (printed once).
    grain: 'entity' (one row per micro-watershed), 'year' (one row per micro-watershed and agricultural
      year; integer column `year`, 2017 = 2017-18) or 'season' (micro-watershed, year and season:
      kharif / rabi / zaid).
    conditions: add SEFT condition outcomes: <condition>__holds (bool), __intensity (0-100), __status,
      __severity, and signals_on.
    Every row has `place` (the name asked for), `basin`, state, district, tehsil, the ctx_* contexts and share_*.
    """
    if grain not in GRAINS:
        raise ValueError(f"grain must be one of {GRAINS}, not {grain!r}")
    asked = [None] if place is None else (list(place) if isinstance(place, list) else [place])
    frames = []
    for p in asked:
        target, note = (None, None) if p is None else _resolve(p)
        if note and str(p) not in _NOTED:
            print(f"[data] {note}")
            _NOTED.add(str(p))
        try:
            df = session().table(kind, target, grain=grain, conditions=conditions, as_="polars")
        except CacheMiss as e:
            raise UnknownPlace(f"{e}\nStand-ins available: {', '.join(k.title() for k in STAND_INS)}. "
                               f"coredata.places() lists everything that can be asked for.") from None
        label = "all cached places" if p is None else (p if isinstance(p, str) else ", ".join(p))
        df = df.with_columns(pl.lit(label).alias("place"),
                             pl.struct("state", "district").map_elements(lambda r: BASIN.get((r["state"], r["district"])),
                                                                          return_dtype=pl.Utf8).alias("basin"))
        frames.append(df)
    return pl.concat(frames, how="diagonal_relaxed") if len(frames) > 1 else frames[0]


# ----------------------------------------------------------------------------- schema and names
def schema(grain: str = "entity", *, conditions: bool = False, kind: str = "mws") -> list[dict]:
    """Every column of table(..., grain, conditions): {name, dtype, unit, label, description, group, values, expr}.
    Adds `place` and `basin`, which coredata.table adds."""
    key = (kind, grain, conditions)
    if key not in _SCHEMA:
        sc = list(session().schema(kind, grain=grain, conditions=conditions))
        sc += [{"name": "place", "dtype": "string", "unit": None, "label": "The place name asked for in table()", "group": "identity",
                "values": None, "expr": None, "description": None},
               {"name": "basin", "dtype": "string", "unit": None, "label": "River basin of the district", "group": "identity",
                "values": sorted(set(BASIN.values())), "expr": None, "description": None}]
        _SCHEMA[key] = sc
    return _SCHEMA[key]


def _all_columns(kind: str = "mws") -> dict[str, list[dict]]:
    """grain -> schema, with conditions included on the entity grain."""
    return {g: schema(g, conditions=(g != "season"), kind=kind) for g in GRAINS}


def _words(s: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(w) > 2}


def suggest(name: str, grain: str = "entity", *, kind: str = "mws", k: int = 4) -> list[str]:
    """Valid alternatives for a name that is not a column of `grain`, best first, each with its reason.
    Generic: other grains, category values, definitions (expr) that use the name, spelling, and label words."""
    allc = _all_columns(kind)
    here = {c["name"]: c for c in allc[grain]}
    out: list[str] = []

    def add(s: str) -> None:
        if s not in out:
            out.append(s)

    for g, sc in allc.items():                               # the column lives on another grain
        if g != grain and any(c["name"] == name for c in sc):
            add(f"`{name}` is a column of grain='{g}', not '{grain}': use coredata.table(..., grain='{g}')")
    for c in here.values():                                  # a category value, not a column
        if c.get("values") and name in c["values"]:
            add(f"`{name}` is a value of `{c['name']}`: filter pl.col('{c['name']}') == '{name}'")
    tail = name.split(".")[-1]
    for c in here.values():                                  # definitions that use the name
        e = c.get("expr") or ""
        if len(name) > 2 and (re.search(rf"(?<![\w.]){re.escape(name)}(?![\w])", e) or (len(tail) > 3 and re.search(rf"\b{re.escape(tail)}\b", e))):
            add(f"`{c['name']}` ({c.get('label') or ''}) is defined from {name}: {e}")
    for n in difflib.get_close_matches(name, list(here), n=k, cutoff=0.6):    # spelling
        add(f"`{n}` ({here[n].get('label') or ''})")
    w = _words(name.replace(".", " ").replace("_", " "))
    if w:                                                    # label words
        scored = sorted(((len(w & _words(f"{c['name'].replace('_', ' ')} {c.get('label') or ''}")), c["name"]) for c in here.values()),
                        reverse=True)
        for s, n in scored[:k]:
            if s:
                add(f"`{n}` ({here[n].get('label') or ''})")
    return out[: k + 3]


def need(df: pl.DataFrame, *names: str, grain: str | None = None) -> None:
    """Stop with valid alternatives if any name is not a column of df. Never drop a variable silently."""
    if not isinstance(df, pl.DataFrame):
        raise TypeError(f"need() takes a polars DataFrame as its first argument, not {type(df).__name__}")
    missing = [n for n in names if n not in df.columns]
    if not missing:
        return
    g = grain or ("season" if "season" in df.columns else "year" if "year" in df.columns else "entity")
    lines = [f"  {n}: not a column of this table (grain='{g}'). " + ("Valid alternatives: " + "; ".join(suggest(n, g)) if suggest(n, g)
                                                                     else "No close column; coredata.schema() lists them all.")
             for n in missing]
    raise UnknownColumn("Unknown column(s):\n" + "\n".join(lines))


def corr(df: pl.DataFrame, x: str, y: str, *, min_n: int = 5) -> float | None:
    """Pearson correlation of two columns over rows where both are present; None if fewer than min_n rows.
    Same as df.select(pl.corr(x, y)) after dropping nulls, with a sample-size guard."""
    need(df, x, y)
    d = df.select(pl.col(x).cast(pl.Float64), pl.col(y).cast(pl.Float64)).drop_nulls().drop_nans()
    if d.height < min_n:
        return None
    r = d.select(pl.corr(x, y)).item()
    return None if r is None or r != r else float(r)
