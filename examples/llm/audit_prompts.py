#!/usr/bin/env python3
"""Audit the prompts the code model sees: every name written in `backticks` (the notation the prompts use
for data columns and expressions over them) must be a column of some grain, a category value, or a
coredata/Polars function. Reports any other name. No model is called: the KGLens plan is the keyword plan.

    python audit_prompts.py [--ids o5,e3]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import coredata  # noqa: E402
import datadoc  # noqa: E402
import kg_assist as ka  # noqa: E402
from kglens import KG  # noqa: E402
from kgquery import ask, compose_clarification, heuristic_params  # noqa: E402

FUNCS = {"mean", "sum", "min", "max", "cv", "slope", "late", "div", "and", "or", "not", "if", "else", "True", "False", "None"}


def known_names() -> set[str]:
    names = set(datadoc.all_column_names())
    for g in coredata.GRAINS:
        for c in coredata.schema(g, conditions=(g == "entity")):
            names |= {str(v) for v in c.get("values") or []}
    return names | set(coredata.__all__) | FUNCS


def audit(text: str, names: set[str]) -> list[str]:
    bad = []
    for span in re.findall(r"`([^`\n]+)`", text):
        if span.startswith(("cd.", "pl.", "coredata.", "import ")) or "(" in span and span.split("(")[0] in ("cd.table", "pl.col"):
            continue
        s = re.sub(r"'[^']*'|\"[^\"]*\"", "", span)
        for ident in re.findall(r"[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_0-9]+)*", s):
            if ident not in names and not ident.isdigit():
                bad.append(f"{ident}  (in `{span[:60]}`)")
    return bad


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default=None)
    a = ap.parse_args()
    kg = KG(verbose=False)
    names = known_names()
    qs = [json.loads(p.read_text()) for p in sorted(HERE.parent.glob("*/example.json"))]
    if a.ids:
        qs = [q for q in qs if q["id"] in a.ids.split(",")]
    total = 0
    base = audit(ka.data_text(), names)
    print(f"data text (API + columns): {len(base)} unknown names" + "".join(f"\n  {b}" for b in base))
    total += len(base)
    for q in qs:
        answers = [ask(kg, {"type": p["type"], "params": heuristic_params(kg, p["type"], q["query"])}) for p in ka.keyword_plan(q["query"])]
        clar = compose_clarification(kg, q["query"], answers, max_chars=int(16384 * 4 * 0.3))
        bad = audit(clar, names)
        total += len(bad)
        print(f"{q['id']}: clarification {len(clar)} chars, {len(bad)} unknown names" + "".join(f"\n  {b}" for b in bad))
    print(f"TOTAL unknown names: {total}")


if __name__ == "__main__":
    main()
