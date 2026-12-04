"""Schema discovery for the no-KG baselines: pick a column by words in its name.

The baselines model an agent that knows CoRE Lens and the CoRE Stack columns but not the
knowledge graph, so they find columns the way such an agent would: by name.
"""
import polars as pl


def find(df: pl.DataFrame, *words: str) -> str:
    """First column whose name contains all the words (case-insensitive)."""
    for c in df.columns:
        if all(w.lower() in c.lower() for w in words):
            return c
    raise KeyError(f"no column matching {words}; columns are {df.columns[:40]}...")
