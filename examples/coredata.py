"""Load scored CoRE Stack entities through core-seft Session.data().

Default .data() is one scalar dict per MWS (variables.json ids, ctx_*, share_*).
.data(..., detail=True) adds yearly series (aligned with `years`), seasonal
hseas series, and dataset namespaces (drought, hydro, …) using the same names
as SEFT rule/signal expressions (drought.moderate, hydro.precipitation).

Cache: env CORE_SEFT_DATA, else the sibling SEFT checkout
social-ecological-functional-types/v2-reconciled/data.
"""
from __future__ import annotations

import ast
import os
import pathlib
import re
import sys
from typing import Any, Iterable

import polars as pl

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent


def _load_env() -> None:
    src = os.environ.get("CORE_SEFT_SRC")
    env_path = REPO / ".env"
    try:
        from dotenv import load_dotenv
        load_dotenv(env_path)
    except ImportError:
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, _, v = s.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    src = os.environ.get("CORE_SEFT_SRC", src)
    if src:
        p = str(pathlib.Path(src))
        if p not in sys.path:
            sys.path.insert(0, p)


_load_env()
from core_seft import Session  # noqa: E402

DEFAULT_DATA = pathlib.Path(
    os.environ.get(
        "CORE_SEFT_DATA",
        str(REPO.parent / "social-ecological-functional-types" / "v2-reconciled" / "data"),
    )
)

EXAMPLE_TEHSILS = [
    ("Jharkhand", "Godda", "Basantrai"),
    ("Jharkhand", "Godda", "Mahagama"),
    ("Jharkhand", "Godda", "Pathargama"),
    ("Jharkhand", "Godda", "Sundarpahari"),
    ("Maharashtra", "Pune", "Baramati"),
    ("Maharashtra", "Pune", "Bhor"),
    ("Maharashtra", "Pune", "Daund"),
]

STAND_IN = {
    "Krishna": ("Maharashtra", "Pune", "Pune tehsils (Bhima / Krishna); not the whole basin."),
    "Godavari": ("Jharkhand", "Godda", "STAND-IN: Godda (Ganga) labelled as the place named in the question."),
    "Nashik": ("Maharashtra", "Pune", "STAND-IN: Pune tehsils labelled as Nashik (both Maharashtra hard-rock Deccan)."),
    "Barmer": ("Jharkhand", "Godda", "STAND-IN: Godda labelled as Barmer. Humid vs arid: test of the code only."),
    "Luni": ("Jharkhand", "Godda", "STAND-IN: Godda labelled as Luni; Pune rows are the other-basin candidates."),
    "Pune": ("Maharashtra", "Pune", "Real Pune example tehsils."),
    "Godda": ("Jharkhand", "Godda", "Real Godda example tehsils."),
}

# Wrong names that used to crash generated code → the name that actually exists.
COLUMN_ALIASES = {
    "class_name": "soge_class (scalar) or soge['class_name'] (detail). ctx_gw_category uses safe/semi_critical/critical.",
    "canal_n": "n_canals (scalar) or canal['n'] (detail). Group with ctx_canal (no_canal / canal_present).",
    "aquifer_class == 'Hard Rock'": "ctx_aquifer == 'hard_rock' (or aquifer_class == 'Hard Rock' on the snapshot row, never after .select(['mws_id'])).",
    "moderate": "On the snapshot: dr_modsev_mean. For a year: drought.moderate from detail=True (list aligned with years).",
    "precipitation": "On the snapshot: precip_mean. For a year: hydro.precipitation from detail=True.",
    "delta_g": "On the snapshot: dg_mean / dg_share. For a year: hydro.delta_g from detail=True.",
    "et": "On the snapshot: et_mean / et_p_ratio. For a year: hydro.et from detail=True.",
    "dry_spell": "On the snapshot: dry_spell_mean. For a year: drought.dry_spell from detail=True.",
    "cropping_intensity": "ci_mean (snapshot) or ci['cropping_intensity'] (detail, yearly).",
    "view.annual": "Session.data(..., detail=True) then year_panel / mws_year_table. There is no core_lens AoI.",
}

_SESSION: Session | None = None
_TABLE: pl.DataFrame | None = None


class UnknownColumn(KeyError):
    """A name is not on this table. Use COLUMN_ALIASES / coreseft_columns.md; do not drop it silently."""


def session(data_dir: str | pathlib.Path | None = None) -> Session:
    global _SESSION
    path = pathlib.Path(data_dir or DEFAULT_DATA)
    if _SESSION is None or pathlib.Path(_SESSION.data_dir) != path:
        _SESSION = Session(data_dir=str(path))
    return _SESSION


def mws_ids(state: str, district: str, tehsil: str | None = None, *, fetch: bool = False) -> list[tuple[str, str]]:
    s = session()
    recs, *_ = s._district_mws(state, district)
    out = []
    for r in recs:
        t = r.get("tehsil")
        if tehsil and t != tehsil:
            continue
        out.append((t, str(r["uid"])))
    return out


def row(kind: str, state: str, district: str, tehsil: str, eid: str, *, fetch: bool = False, detail: bool = False) -> dict:
    return session().data(kind, state=state, district=district, tehsil=tehsil, id=eid, fetch=fetch, detail=detail)


def mws_table(
    places: Iterable[tuple[str, str]] | None = None,
    *,
    fetch: bool = False,
    data_dir: str | pathlib.Path | None = None,
    detail: bool = False,
) -> pl.DataFrame:
    """One row per cached MWS. Default: scalar dump_mws (same as Session.data detail=False).

    detail=True keeps nested series as object columns (use mws_year_table for a year panel).
    """
    global _TABLE
    s = session(data_dir)
    want = list(places) if places is not None else [("Jharkhand", "Godda"), ("Maharashtra", "Pune")]
    if _TABLE is not None and places is None and not detail:
        return _TABLE
    from core_seft.present import dump_mws
    s._activate()
    kn = s._knowledge()
    versions = s._versions()
    rows = []
    seen = set()
    for state, district in want:
        recs, *_ = s._district_mws(state, district)
        for rec in recs:
            uid = str(rec["uid"])
            key = (state, district, uid)
            if key in seen:
                continue
            seen.add(key)
            r = dump_mws(rec, kn["V"], kn["A"], kn["C"], versions, detail=detail)
            r["mws_id"] = r.get("id") or uid
            rows.append(r)
    table = pl.DataFrame(rows, infer_schema_length=None)
    if places is None and not detail:
        _TABLE = table
    return table


def for_place(name: str, table: pl.DataFrame | None = None) -> tuple[pl.DataFrame, str]:
    t = table if table is not None else mws_table()
    if name not in STAND_IN:
        return t, f"All example tehsils (Godda, Pune). Unknown place {name!r}."
    state, district, note = STAND_IN[name]
    return t.filter((pl.col("state") == state) & (pl.col("district") == district)), note


def need(df: pl.DataFrame, *names: str) -> None:
    """Raise if any name is missing. Do not skip the variable."""
    missing = [n for n in names if n not in df.columns]
    if not missing:
        return
    hints = []
    for n in missing:
        hint = COLUMN_ALIASES.get(n) or COLUMN_ALIASES.get(n.replace("__", "."))
        hints.append(f"  {n}: {hint}" if hint else f"  {n}: not a core-seft column (see examples/llm/coreseft_columns.md)")
    have = ", ".join(df.columns[:40]) + ("…" if df.width > 40 else "")
    raise UnknownColumn(
        "Missing column(s). Do not drop them; use the mapped name or fix the prompt.\n"
        + "\n".join(hints)
        + f"\nColumns on this frame (first 40): {have}"
    )


def pearson(df: pl.DataFrame, a: str, b: str) -> float:
    need(df, a, b)
    if df.height < 3:
        raise ValueError(f"pearson({a}, {b}) needs at least 3 rows, got {df.height}")
    sub = df.select(a, b).drop_nulls()
    if sub.height < 3:
        raise ValueError(f"pearson({a}, {b}): fewer than 3 non-null pairs")
    return float(sub.select(pl.corr(a, b)).item())


def group_means(df: pl.DataFrame, col: str, group: str) -> pl.DataFrame:
    need(df, col, group)
    return df.group_by(group).agg(pl.len().alias("n"), pl.col(col).mean().alias("mean"), pl.col(col).median().alias("median"))


def _as_year_list(v: Any, n: int, name: str) -> list | None:
    if v is None or n <= 0:
        return None
    if hasattr(v, "tolist") and not isinstance(v, (str, bytes, dict)):
        v = v.tolist()
    if isinstance(v, list):
        return v if len(v) == n else None
    if isinstance(v, str):
        s = v.strip()
        if s.startswith("[") and s.endswith("]"):
            try:
                parsed = ast.literal_eval(s.replace(" ", ", ").replace(",,", ","))
                if isinstance(parsed, (list, tuple)) and len(parsed) == n:
                    return list(parsed)
            except (SyntaxError, ValueError):
                pass
            nums = re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", s)
            if len(nums) == n:
                return [float(x) for x in nums]
        return None
    return None


def year_panel(detail_row: dict) -> pl.DataFrame:
    """One row per year from a Session.data(..., detail=True) dict.

    Yearly lists use SEFT expression names: drought.moderate, hydro.precipitation, hseas.et_kharif.
    """
    years = detail_row.get("years")
    if not isinstance(years, list) or not years:
        raise ValueError("detail=True dump has no years list; install the core-seft that added detail=True")
    n = len(years)
    data: dict[str, list] = {
        "year": [int(y) for y in years],
        "mws_id": [str(detail_row.get("mws_id") or detail_row.get("id"))] * n,
        "state": [detail_row.get("state")] * n,
        "district": [detail_row.get("district")] * n,
        "tehsil": [detail_row.get("tehsil")] * n,
    }
    for ns in ("drought", "hydro", "hseas", "ci", "lulc", "swb", "nrega"):
        block = detail_row.get(ns)
        if not isinstance(block, dict):
            continue
        for k, v in block.items():
            if k in ("n", "area", "sum_area"):
                continue
            series = _as_year_list(v, n, f"{ns}.{k}")
            if series is None:
                continue
            data[f"{ns}.{k}"] = series
    for helper in ("crop_ts", "irr_ts", "dbl_ts"):
        series = _as_year_list(detail_row.get(helper), n, helper)
        if series is not None:
            data[helper] = series
    for ctx in ("ctx_aquifer", "ctx_canal", "ctx_rainfall", "ctx_gw_category", "soge_class", "aquifer_class"):
        if ctx in detail_row:
            data[ctx] = [detail_row[ctx]] * n
    return pl.DataFrame(data)


def mws_year_table(
    places: Iterable[tuple[str, str]] | None = None,
    *,
    data_dir: str | pathlib.Path | None = None,
) -> pl.DataFrame:
    """Long table (one row per MWS-year) from dump_mws(..., detail=True)."""
    s = session(data_dir)
    want = list(places) if places is not None else [("Jharkhand", "Godda"), ("Maharashtra", "Pune")]
    from core_seft.present import dump_mws
    s._activate()
    kn = s._knowledge()
    versions = s._versions()
    frames: list[pl.DataFrame] = []
    seen = set()
    for state, district in want:
        recs, *_ = s._district_mws(state, district)
        for rec in recs:
            uid = str(rec["uid"])
            if uid in seen:
                continue
            seen.add(uid)
            r = dump_mws(rec, kn["V"], kn["A"], kn["C"], versions, detail=True)
            r["mws_id"] = r.get("id") or uid
            frames.append(year_panel(r))
    if not frames:
        raise ValueError("mws_year_table: no scored MWS in " + str(want))
    return pl.concat(frames, how="diagonal_relaxed")
