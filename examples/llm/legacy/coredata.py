"""Legacy coredata API (live-chat before the core-seft 0.5.5 rewrite), mapped onto the new coredata.

Used only to re-check scripts generated with the old prompts (runs/qwen25-14b*, runs/live) so that the
checker is evaluated on their real mistakes, not on the API change. Not shown to any model.
"""
import importlib.util
import pathlib
import sys

import polars as pl

_p = pathlib.Path(__file__).resolve().parents[2] / "coredata.py"
_spec = importlib.util.spec_from_file_location("coredata_new", _p)
new = importlib.util.module_from_spec(_spec)
sys.modules["coredata_new"] = new
_spec.loader.exec_module(new)

UnknownColumn, UnknownPlace = new.UnknownColumn, new.UnknownPlace
need, schema, places, session = new.need, new.schema, new.places, new.session
# The old hand-written stand-ins (before context matching), as the old scripts expect them.
STAND_IN = {"Krishna": ("Maharashtra", "Pune", "Krishna stand-in"), "Godavari": ("Jharkhand", "Godda", "Godavari stand-in"),
            "Nashik": ("Maharashtra", "Pune", "Nashik stand-in"), "Barmer": ("Jharkhand", "Godda", "Barmer stand-in"),
            "Luni": ("Jharkhand", "Godda", "Luni stand-in"), "Pune": ("Maharashtra", "Pune", "Pune"), "Godda": ("Jharkhand", "Godda", "Godda")}
__all__ = ["mws_table", "for_place", "need", "pearson", "group_means", "mws_year_table", "mws_ids", "row", "year_panel"]


def mws_table(places=None, *, fetch=False, data_dir=None, detail=False) -> pl.DataFrame:
    return new.table(list(places) if places else None)


def for_place(name: str, table: pl.DataFrame | None = None) -> tuple[pl.DataFrame, str]:
    t = table if table is not None else mws_table()
    if name not in STAND_IN:
        return t, f"All example tehsils (Godda, Pune). Unknown place {name!r}."
    state, district, note = STAND_IN[name]
    return t.filter((pl.col("state") == state) & (pl.col("district") == district)), note


def pearson(df: pl.DataFrame, a: str, b: str) -> float:
    need(df, a, b)
    sub = df.select(a, b).drop_nulls()
    if sub.height < 3:
        raise ValueError(f"pearson({a}, {b}): fewer than 3 non-null pairs")
    return float(sub.select(pl.corr(a, b)).item())


def group_means(df: pl.DataFrame, col: str, group: str) -> pl.DataFrame:
    return df.group_by(group).agg(pl.len().alias("n"), pl.col(col).mean().alias("mean"), pl.col(col).median().alias("median"))


def mws_year_table(places=None, *, data_dir=None) -> pl.DataFrame:
    return new.table(list(places) if places else None, grain="year")


def mws_ids(state, district, tehsil=None, *, fetch=False):
    t = new.table((state, district) if tehsil is None else (state, district, tehsil))
    return [(r["tehsil"], r["mws_id"]) for r in t.select("tehsil", "mws_id").iter_rows(named=True)]


def row(kind, state, district, tehsil, eid, *, fetch=False, detail=False) -> dict:
    t = new.table((state, district, tehsil))
    return t.filter(pl.col("mws_id") == eid).row(0, named=True)


def year_panel(detail_row: dict) -> pl.DataFrame:
    return new.table(grain="year").filter(pl.col("mws_id") == detail_row.get("mws_id"))

# for codecheck: functions that return a table, and its grain (conditions included)
TABLE_GRAINS = {"mws_table": ("entity", True), "for_place": ("entity", True), "mws_year_table": ("year", False)}
