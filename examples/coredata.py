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
import json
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
__all__ = ["table", "places", "schema", "need", "corr", "stand_in", "resolve_place", "suggest", "UnknownColumn", "UnknownPlace", "GRAINS"]
GRAINS = ("entity", "year", "season")

PLACES_FILE = HERE / "support" / "places.json"
CONTEXTS_FILE = HERE / "support" / "contexts.json"
_PLACES = json.loads(PLACES_FILE.read_text(encoding="utf-8"))
# Basin of each district (core-seft does not carry basin); hand-kept in support/places.json.
BASIN = {(st, d): b for b, ds in _PLACES["basins"].items() for st, d in ds}
CTX_DIMS = {d["id"]: [c["id"] for c in d["classes"]] for d in json.loads(CONTEXTS_FILE.read_text(encoding="utf-8"))["dimensions"]}
ENV_PLACES = "COREDATA_PLACES"      # JSON {name: resolution} set by the caller so scripts use the same stand-ins

_SESSION: Session | None = None
_SCHEMA: dict[tuple, list[dict]] = {}
_NOTED: set[str] = set()
_RESOLVED: dict[str, dict] = {}
_PROFILES: dict[tuple, dict] | None = None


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
def _cached() -> pl.DataFrame:
    return session().places(as_="polars").filter(pl.col("mws"))


def places() -> pl.DataFrame:
    """Every cached tehsil with its district, state and basin. Other places resolve to these (resolve_place)."""
    return _cached().with_columns(
        pl.struct("state", "district").map_elements(lambda r: BASIN.get((r["state"], r["district"])), return_dtype=pl.Utf8).alias("basin"))


def reference_script(folder: pathlib.Path) -> pathlib.Path:
    """An example's reference code: kg_guided.py when it uses the KG, reference.py when it answers from data only."""
    folder = pathlib.Path(folder)
    return folder / "kg_guided.py" if (folder / "kg_guided.py").exists() else folder / "reference.py"


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\b(basin|district|tehsil|block|state|river|region)\b", "", str(s).lower())).strip()


def district_profiles() -> dict[tuple, dict]:
    """For each cached district: the share of its micro-watersheds in each context class, {(state, district): {dim: {class: share}}}."""
    global _PROFILES
    if _PROFILES is None:
        _PROFILES = {}
        for (st, d), _ in _cached().group_by(["state", "district"], maintain_order=True):
            t = session().table("mws", (st, d), grain="entity", as_="polars")
            prof = {}
            for dim in CTX_DIMS:
                col = f"ctx_{dim}"
                if col in t.columns and t.height:
                    vc = t[col].value_counts()
                    prof[dim] = {r[col]: r["count"] / t.height for r in vc.iter_rows(named=True) if r[col] is not None}
            _PROFILES[(st, d)] = prof
    return _PROFILES


def match_profile(profile: dict) -> list[dict]:
    """Cached districts ranked by how well their micro-watersheds match a context profile {dim: class}.
    Score = mean over the given dimensions of the share of micro-watersheds in that class."""
    dims = {k: v for k, v in (profile or {}).items() if k in CTX_DIMS and v in CTX_DIMS[k]}
    out = []
    for key, prof in district_profiles().items():
        per = {k: round(prof.get(k, {}).get(v, 0.0), 2) for k, v in dims.items()}
        out.append({"used": key, "score": round(sum(per.values()) / len(per), 2) if per else 0.0, "per_context": per})
    return sorted(out, key=lambda r: -r["score"])


def _registered() -> dict[str, dict]:
    reg = dict(_RESOLVED)
    raw = os.environ.get(ENV_PLACES)
    if raw:
        try:
            for k, v in json.loads(raw).items():
                reg.setdefault(_norm(k), v)
        except json.JSONDecodeError:
            pass
    return reg


PLACE_TYPES = {"district", "basin", "tehsil", "block", "state", "region", "sub-basin", "subbasin", "river basin", "taluka"}


def resolve_place(place: str | tuple, profile: dict | None = None) -> dict:
    """How a place a question names maps to cached data.

    Returns {asked, kind, used: [(state, district[, tehsil]) ...], note, match}. kind is
      cached    a cached tehsil, district or state;
      basin     a basin whose districts (support/places.json) are cached;
      stand_in  a place outside the cache: the cached district whose micro-watersheds best match the place's
                contexts (profile, or support/places.json 'profiles'); `match` gives the score per context.
    Raises UnknownPlace when there is no cached match and no profile to match on.
    """
    if isinstance(place, (tuple, list)) and len(place) == 1:
        return resolve_place(str(place[0]), profile)       # ('Nashik',) is the name 'Nashik'
    if isinstance(place, (tuple, list)):
        c = _cached()
        t = tuple(place)
        cols = ("state", "district", "tehsil")[: len(t)]
        if not c.filter(pl.all_horizontal([pl.col(k) == v for k, v in zip(cols, t)])).height:
            # ('Nashik', 'district') or ('Krishna', 'basin'): a name and its type, not (state, district); try the names
            names = [str(x) for x in t if str(x).strip().lower() not in PLACE_TYPES]
            for n in (names if len(names) < len(t) else []):
                try:
                    return resolve_place(n, profile)
                except UnknownPlace:
                    pass
            raise UnknownPlace(f"{t} is not cached; pass a place name as a string, e.g. cd.table('Pune'). Cached districts: "
                               + ", ".join(sorted({f"{d} ({s})" for s, d in c.select("state", "district").iter_rows()})))
        return {"asked": place, "kind": "cached", "used": [t], "note": None, "match": None}
    key = _norm(re.sub(r"\([^)]*\)", "", str(place)))      # "Amaravati district (Maharashtra, ...)" -> "amaravati"
    reg = _registered()
    if key in reg:
        r = dict(reg[key])
        r["used"] = [tuple(u) for u in r["used"]]
        return r
    c = _cached()
    for col in ("tehsil", "district", "state"):
        hit = c.filter(pl.col(col).str.to_lowercase() == key)
        if hit.height:
            used = sorted({(r["state"], r["district"], r["tehsil"]) if col == "tehsil" else (r["state"], r["district"])
                           for r in hit.iter_rows(named=True)})          # a state is its cached districts
            return {"asked": place, "kind": "cached", "used": used, "note": None, "match": None}
    for col in ("tehsil", "district"):                 # a cached name written inside a longer one ("Pune district area")
        names = sorted({str(x) for x in c[col].drop_nulls().to_list()}, key=len, reverse=True)
        hit_name = next((x for x in names if re.search(rf"\b{re.escape(x.lower())}\b", key)), None)
        if hit_name and not any(re.search(rf"\b{re.escape(_norm(b))}\b", key) for b in _PLACES["basins"]):
            return resolve_place(hit_name)
    have = {(r["state"], r["district"]) for r in c.iter_rows(named=True)}
    for b, ds in _PLACES["basins"].items():
        if key == _norm(b):
            used = [tuple(d) for d in ds if tuple(d) in have]
            if used:
                return {"asked": place, "kind": "basin", "used": used, "match": None,
                        "note": f"{place}: the cached districts in this basin ({', '.join(d for _, d in used)}), not the whole basin."}
    stored = next((v for k, v in _PLACES["profiles"].items() if _norm(k) == key), None)
    prof = {**(profile or {}), **(stored or {})} or None       # the curated profile wins; the question's contexts fill gaps
    if prof:
        ranked = match_profile(prof)
        if ranked and ranked[0]["score"] > 0:
            best = ranked[0]
            st, d = best["used"]
            detail = ", ".join(f"{k} {prof[k]}: {v:.0%}" for k, v in best["per_context"].items())
            src = ("support/places.json" + (" and the question's contexts" if profile and set(profile) - set(stored) else "")) if stored \
                else "the question's place profile (an assumption)"
            return {"asked": place, "kind": "stand_in", "used": [(st, d)], "match": best,
                    "note": f"STAND-IN: {place} is not cached; {d} district ({st}) is used because its micro-watersheds match "
                            f"{place}'s contexts best (score {best['score']:.2f}; share of micro-watersheds in each context: {detail}; "
                            f"contexts from {src})."}
    raise UnknownPlace(f"{place!r} is not cached and has no context profile to choose a stand-in. Cached districts: "
                       + ", ".join(sorted({f"{d} ({s})" for s, d in have})) + "; basins: " + ", ".join(_PLACES["basins"]))


def register_place(place: str, resolution: dict) -> None:
    """Fix how `place` resolves in this process (the caller passes the same to scripts through COREDATA_PLACES)."""
    _RESOLVED[_norm(place)] = resolution


def stand_in(place: str | tuple) -> dict:
    """{asked, used, note, basin, kind}: which cached data table(place) uses, and the note to report."""
    r = resolve_place(place)
    basins = sorted({BASIN.get(tuple(u[:2])) for u in r["used"] if len(u) >= 2} - {None})
    return {**r, "note": r["note"] or f"{place}: cached data, no stand-in.", "basin": ", ".join(basins) or None}


_PL_DTYPES = {"double": pl.Float64, "float": pl.Float64, "int64": pl.Int64, "string": pl.Utf8, "bool": pl.Boolean}


def _harmonise(df: pl.DataFrame, grain: str, conditions: bool, kind: str) -> pl.DataFrame:
    """Cast columns to the schema's dtype, so tables of different places always stack (core-seft can return Int64
    for a double column when every value in a district is whole)."""
    want = {c["name"]: _PL_DTYPES.get(str(c.get("dtype"))) for c in schema(grain, conditions=conditions, kind=kind)}
    casts = [pl.col(c).cast(t, strict=False) for c, t in want.items() if t is not None and c in df.columns and df.schema[c] != t]
    return df.with_columns(casts) if casts else df


def _load(kind: str, target: tuple, grain: str, conditions: bool) -> pl.DataFrame:
    try:
        df = session().table(kind, target, grain=grain, conditions=(conditions and grain == "entity"), as_="polars")
        if grain == "season":                  # every yearly column, joined on mws_id and year
            yr = session().table(kind, target, grain="year", as_="polars")
            yr = yr.select("mws_id", "year", *[c for c in yr.columns if c not in df.columns])
            df = df.join(yr, on=["mws_id", "year"], how="left")
        if grain != "entity":                  # every per-watershed column, joined on mws_id
            ent = session().table(kind, target, grain="entity", conditions=conditions, as_="polars")
            ent = ent.select("mws_id", *[c for c in ent.columns if c not in df.columns])
            df = df.join(ent, on="mws_id", how="left")
        return _harmonise(df, grain, conditions, kind)
    except CacheMiss as e:
        raise UnknownPlace(f"{e}\ncoredata.places() lists the cached places.") from None


def table(place: str | tuple | Iterable[str | tuple] | None = None, grain: str = "entity", *,
          conditions: bool = False, kind: str = "mws") -> pl.DataFrame:
    """Rows for the place(s) a question names, as one Polars DataFrame.

    place: a tehsil, district, state or basin name, a (state, district[, tehsil]) tuple, or a list of these;
      None for every cached place. A place outside the cache uses the cached district that matches its
      contexts best (a stand-in); the reason is printed once.
    grain: 'entity' (one row per micro-watershed), 'year' (one row per micro-watershed and agricultural
      year; integer column `year`, 2017 = 2017-18) or 'season' (micro-watershed, year and season:
      kharif / rabi / zaid). The year and season tables also carry every entity column, and the season table every
      yearly column. Entity columns are long-run summaries, the same in every year; yearly columns are the same in
      every season of a year. One year's value comes from the yearly columns (e.g. hydro.precipitation), one
      season's from the seasonal ones (e.g. hseas.precipitation).
    conditions: add SEFT condition outcomes: <condition>__holds (bool), __intensity (0-100), __status,
      __severity, and signals_on.
    Every row has `place` (the name asked for), `basin`, state, district, tehsil, the ctx_* contexts and share_*.
    """
    if grain not in GRAINS:
        raise ValueError(f"grain must be one of {GRAINS}, not {grain!r}")
    asked = [None] if place is None else (list(place) if isinstance(place, list) else [place])
    frames, seen = [], {}
    for p in asked:
        if p is not None:
            used = tuple(resolve_place(p)["used"])
            if used in seen and str(p) not in _NOTED:
                print(f"[data] {p} and {seen[used]} resolve to the same cached data ({', '.join('/'.join(u) for u in used)}); "
                      f"a comparison between them compares that data with itself.")
            seen.setdefault(used, p)
        if p is None:
            parts, label = [_load(kind, None, grain, conditions)], "all cached places"
        else:
            r = resolve_place(p)
            if r["note"] and str(p) not in _NOTED:
                print(f"[data] {r['note']}")
                _NOTED.add(str(p))
            parts = [_load(kind, t, grain, conditions) for t in r["used"]]
            label = p if isinstance(p, str) else ", ".join(p)
        df = pl.concat(parts, how="diagonal_relaxed") if len(parts) > 1 else parts[0]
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
        sc = list(session().schema(kind, grain=grain, conditions=(conditions and grain == "entity")))
        if grain == "season":                  # table() joins every yearly column onto the season table
            have = {c["name"] for c in sc}
            sc += [c for c in session().schema(kind, grain="year") if c["name"] not in have]
        if grain != "entity":                  # table() joins every entity column onto the year and season tables
            have = {c["name"] for c in sc}
            sc += [c for c in session().schema(kind, grain="entity", conditions=conditions) if c["name"] not in have]
        sc += [{"name": "place", "dtype": "string", "unit": None, "label": "The place name asked for in table()", "group": "identity",
                "values": None, "expr": None, "description": None},
               {"name": "basin", "dtype": "string", "unit": None, "label": "River basin of the district", "group": "identity",
                "values": sorted(set(BASIN.values())), "expr": None, "description": None}]
        _SCHEMA[key] = sc
    return _SCHEMA[key]


def _all_columns(kind: str = "mws") -> dict[str, list[dict]]:
    """grain -> schema, with conditions included."""
    return {g: schema(g, conditions=True, kind=kind) for g in GRAINS}


def _words(s: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(w) > 2}


ID_LIKE = {"entity", "entity_id", "id", "mws", "uid", "watershed", "watershed_id", "microwatershed", "microwatershed_id",
           "micro_watershed_id", "mwsid", "unit", "unit_id"}


def suggest(name: str, grain: str = "entity", *, kind: str = "mws", k: int = 4) -> list[str]:
    """Valid alternatives for a name that is not a column of `grain`, best first, each with its reason.
    Generic: other grains, category values, definitions (expr) that use the name, spelling, and label words."""
    allc = _all_columns(kind)
    here = {c["name"]: c for c in allc[grain]}
    out: list[str] = []

    def add(s: str) -> None:
        if s not in out:
            out.append(s)

    plain = {c["name"] for c in schema(grain, conditions=False, kind=kind)}
    if name in here and name not in plain:                   # a condition column: same grain, conditions=True
        add(f"`{name}` is a condition column: load the table with coredata.table(..., grain='{grain}', conditions=True)")
        return out
    if name.lower() in ID_LIKE and "mws_id" in here:         # the unit's id under another name
        add("`mws_id` is the micro-watershed id (one row per micro-watershed" + ("" if grain == "entity" else f" and {grain}")
            + "): join and group on 'mws_id'" + ("" if grain == "entity" else f" (and '{grain}'" + (", 'year'" if grain == "season" else "") + ")"))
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
