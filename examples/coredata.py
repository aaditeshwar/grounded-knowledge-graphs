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

# Canonical forbidden Polars / API names (audit_script, catalog_text, LLM prompts).
# Human copy of the same table: examples/llm/coreseft_columns.md § Forbidden.
FORBIDDEN = {
    "class_name": "soge_class (snapshot) or ctx_gw_category (safe/semi_critical/critical)",
    "canal_n": "n_canals or ctx_canal (no_canal / canal_present)",
    "rainfall": "ctx_rainfall (semi_arid/dry_subhumid/humid), not pl.col('rainfall'); mm on snapshot is precip_mean",
    "core_lens": "coredata.mws_table / mws_year_table (core-seft Session.data)",
    "AoI": "coredata.mws_table / mws_year_table",
    "MWSEntity": "coredata.mws_table",
    "view.annual": "mws_year_table() (Session.data detail=True)",
}
COLUMN_ALIASES = {
    **FORBIDDEN,
    "aquifer_class == 'Hard Rock'": "ctx_aquifer == 'hard_rock' (or aquifer_class == 'Hard Rock' on the snapshot row, never after .select(['mws_id'])).",
    "moderate": "On the snapshot: dr_modsev_mean. For a year: drought.moderate from detail=True (list aligned with years).",
    "precipitation": "On the snapshot: precip_mean. For a year: hydro.precipitation from detail=True.",
    "delta_g": "On the snapshot: dg_mean / dg_share. For a year: hydro.delta_g from detail=True.",
    "et": "On the snapshot: et_mean / et_p_ratio. For a year: hydro.et from detail=True.",
    "dry_spell": "On the snapshot: dry_spell_mean. For a year: drought.dry_spell from detail=True.",
    "cropping_intensity": "ci_mean (snapshot) or ci['cropping_intensity'] (detail, yearly).",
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


# Names and context classes the generated scripts may use. Snapshot vs year must not be mixed.
CTX_VALUES = {
    "ctx_aquifer": ("hard_rock", "alluvium"),
    "ctx_canal": ("no_canal", "canal_present"),
    "ctx_rainfall": ("semi_arid", "dry_subhumid", "humid"),
    "ctx_terrain": ("hilly", "undulating", "plain"),
    "ctx_gw_category": ("safe", "semi_critical", "critical", "over_exploited"),
    "ctx_cropping": ("intensive", "under_sown", "single_season", "moderate"),
}
YEAR_COLUMNS = {
    "year",
    "drought.moderate", "drought.severe", "drought.dry_spell", "drought.mild",
    "hydro.precipitation", "hydro.et", "hydro.delta_g", "hydro.runoff", "hydro.welldepth",
    "hseas.precipitation_kharif", "hseas.et_kharif", "hseas.delta_g_kharif",
    "hseas.precipitation_rabi", "hseas.et_rabi", "hseas.delta_g_rabi",
    "hseas.precipitation_zaid", "hseas.et_zaid", "hseas.delta_g_zaid",
    "ci.cropping_intensity", "lulc.tree_forest_area",
}
NAME_HINTS = {
    **FORBIDDEN,
    "hydro.precipitation": "only on mws_year_table(); snapshot name is precip_mean",
    "hydro.delta_g": "only on mws_year_table(); snapshot names are dg_mean / dg_share",
    "hydro.et": "only on mws_year_table(); snapshot names are et_mean / et_p_ratio",
    "hydro.runoff": "only on mws_year_table(); snapshot name is runoff_ratio",
    "hydro.welldepth": "only on mws_year_table(); snapshot names are wl_cum / wl_trend",
    "drought.moderate": "only on mws_year_table(); snapshot name is dr_modsev_mean",
    "year": "only on mws_year_table() (detail=True). mws_table() has no year",
    "Hard Rock": "ctx_aquifer == 'hard_rock' (not aquifer_class after a narrow .select)",
    "Alluvium": "ctx_aquifer == 'alluvium'",
    "Saline": "soge_class / ctx_gw_category, never class_name",
}


def audit_script(src: str) -> list[dict]:
    """Find column and class names that cannot exist on the table the script builds."""
    issues: list[dict] = []
    uses_year = "mws_year_table" in src or "detail=True" in src or "detail = True" in src
    uses_snap = "mws_table" in src or "for_place" in src
    names = set(re.findall(r"""(?:pl\.col\(|\[\s*)['\"]([^'\"]+)['\"]""", src))
    names |= set(re.findall(r"""need\([^)]*['\"]([^'\"]+)['\"]""", src))
    for line in src.splitlines():
        if line.strip().startswith("# columns"):
            names |= {p.strip() for p in line.split(":", 1)[-1].replace(",", " ").split() if p.strip()}
    for n in sorted(names):
        if n in ("mws_id", "state", "district", "tehsil", "id", "uid", "kind"):
            continue
        yearish = n in YEAR_COLUMNS or n.startswith("drought.") or n.startswith("hydro.") or n.startswith("hseas.")
        if yearish and uses_snap and not uses_year:
            issues.append({"name": n, "kind": "year_on_snapshot",
                           "hint": NAME_HINTS.get(n, "Use mws_year_table() for dotted SEFT expr names.")})
        if n in FORBIDDEN:
            issues.append({"name": n, "kind": "forbidden", "hint": FORBIDDEN[n]})
        if n == "year" and uses_snap and not uses_year:
            issues.append({"name": "year", "kind": "year_on_snapshot", "hint": NAME_HINTS["year"]})
    for m in re.finditer(r"need\(([^,]+),([^)]*)\)", src):
        target, rest = m.group(1).strip(), m.group(2)
        if re.search(r"year|panel|mws_year", target, re.I):
            continue
        for n in re.findall(r"['\"]([^'\"]+)['\"]", rest):
            yearish = n in YEAR_COLUMNS or n.startswith("drought.") or n.startswith("hydro.") or n.startswith("hseas.")
            if yearish:
                issues.append({"name": n, "kind": "year_on_snapshot",
                               "hint": NAME_HINTS.get(n, "That name is only on mws_year_table(), not on mws_table()/for_place.")})
    for lit, hint_key in (("Hard Rock", "Hard Rock"), ("Saline", "Saline"), ("class_name", "class_name")):
        if lit in src:
            issues.append({"name": lit, "kind": "class", "hint": NAME_HINTS[hint_key]})
    if re.search(r"""pl\.col\(['\"]rainfall['\"]\)""", src):
        issues.append({"name": "rainfall", "kind": "forbidden", "hint": NAME_HINTS["rainfall"]})
    # unique by name
    seen: set[str] = set()
    out = []
    for i in issues:
        if i["name"] in seen:
            continue
        seen.add(i["name"])
        out.append(i)
    return out


def catalog_text() -> str:
    cls = "; ".join(f"{k}={'|'.join(v)}" for k, v in CTX_VALUES.items())
    years = ", ".join(sorted(YEAR_COLUMNS))
    return (
        "Valid context classes: " + cls + ".\n"
        "Year-panel columns (mws_year_table only): " + years + ".\n"
        "Forbidden names → use instead: " + "; ".join(f"{k} → {v}" for k, v in FORBIDDEN.items()) + ".\n"
        "Snapshot uses ctx_* and indicator ids (dr_modsev_mean, precip_mean, dg_mean, soge_class, n_canals), never class_name or hydro.*.\n"
        "Start the script with comments:\n"
        "# columns_snapshot: …\n# columns_year: …\n# classes: ctx_aquifer=hard_rock|alluvium\n"
    )
