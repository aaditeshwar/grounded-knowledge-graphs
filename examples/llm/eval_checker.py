#!/usr/bin/env python3
"""Evaluate codecheck on logged generated scripts: does the static check find, before running, the error
that made each script fail, and are its suggestions the right fix?

Scripts written against the pre-0.5.5 coredata API are checked against llm/legacy/coredata.py (the old
functions mapped onto the new tables), so the evaluation measures their real mistakes, not the API change.

    python eval_checker.py RUN_DIR_OR_LOG [...] [--out report.json]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import codecheck as cc  # noqa: E402

_spec = importlib.util.spec_from_file_location("coredata_legacy", HERE / "legacy" / "coredata.py")
LEGACY = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(LEGACY)


def records(path: pathlib.Path) -> list[dict]:
    if path.is_dir() and (path / "log.json").exists() and not list(path.glob("*.json"))[1:]:
        path = path / "log.json"
    if path.is_dir():
        return [json.loads(p.read_text()) for p in sorted(path.glob("*.json")) if p.name != "log.json"]
    d = json.loads(path.read_text())
    return d.get("questions") or [d]


def evaluate(rec: dict, run_name: str, dry: bool) -> list[dict]:
    out = []
    for field, key in (("code_baseline", "llm_baseline"), ("code_kg", "llm_kg")):
        src = rec.get(field)
        if not src:
            continue
        legacy = "coredata import" in src and any(f in src for f in ("mws_table", "for_place", "pearson", "mws_year_table"))
        mod = LEGACY if legacy else cc.coredata
        orig = (rec.get("outputs") or {}).get(key) or {}
        oi = cc.runtime_issue(orig) if orig.get("exit") not in (None, 0) else None
        if oi and "UnknownColumn" in oi.message:            # the old message: classify its names with the schema
            names = re.findall(r"\\n  ([\w.]+):", oi.message) or re.findall(r"^  ([\w.]+):", oi.message, flags=re.M)
            on = [any(c["name"] == nm for g in cc.coredata.GRAINS for c in cc.coredata.schema(g, conditions=(g == "entity"))) for nm in names]
            if names:
                oi.category = "grain" if all(on) else "column"
        static = cc.static_check(src, mod)
        res = None
        if dry:
            res = cc.check(src, name=f"{run_name}.{rec['id']}.{key}.py", dry=True, cd=mod,
                           pythonpath=str(HERE / "legacy") if legacy else None)["run"]
        now = cc.runtime_issue(res) if res and res.get("exit") != 0 else None
        caught = caught_line = None
        if oi:
            caught = any(i.category == oi.category for i in static)
            frames = re.findall(r'File "([^"]+)", line (\d+)', orig.get("stderr") or "")
            mine = [int(ln) for p, ln in frames if re.search(r"[\\/]code[\\/][^\\/]+\.py$", p)]
            oline = mine[-1] if mine else None
            caught_line = bool(oline) and any(i.line == oline for i in static)
        out.append({"run": run_name, "id": rec["id"], "script": key, "legacy_api": legacy,
                    "original_exit": orig.get("exit"), "original_error": (oi.message.splitlines()[0][:200] if oi else None),
                    "original_category": oi.category if oi else None,
                    "static_issues": [i.to_dict() for i in static], "static_categories": cc.categories(static),
                    "caught_before_running": caught, "caught_same_line": caught_line,
                    "dry_run_exit": res.get("exit") if res else None,
                    "dry_run_error": (now.message.splitlines()[0][:200] if now else None), "dry_run_category": now.category if now else None})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--out", default=None)
    ap.add_argument("--no-run", action="store_true")
    a = ap.parse_args()
    rows = []
    for p in a.paths:
        p = pathlib.Path(p)
        name = p.name if p.is_dir() else p.parent.name
        for rec in records(p):
            rows += evaluate(rec, name, not a.no_run)
    failed = [r for r in rows if r["original_category"]]
    passed = [r for r in rows if r["original_exit"] == 0]
    by_cat: dict[str, list[int]] = {}
    for r in failed:
        c = by_cat.setdefault(r["original_category"], [0, 0])
        c[0] += 1
        c[1] += bool(r["caught_before_running"])
    summary = {"scripts": len(rows), "failed": len(failed), "caught_static": sum(bool(r["caught_before_running"]) for r in failed),
               "caught_static_same_line": sum(bool(r["caught_same_line"]) for r in failed),
               "caught_static_either": sum(bool(r["caught_same_line"] or r["caught_before_running"]) for r in failed),
               "by_category": {k: {"failed": v[0], "caught_static": v[1]} for k, v in by_cat.items()},
               "passed": len(passed), "passed_with_static_issues": sum(1 for r in passed if r["static_issues"]),
               "static_issue_categories_on_passed": {c: sum(r["static_categories"][c] for r in passed) for c in cc.CATEGORIES}}
    print(json.dumps(summary, indent=1))
    for r in rows:
        mark = "-" if not r["original_category"] else ("caught" if r["caught_before_running"] else "line" if r["caught_same_line"] else "MISSED")
        print(f"{r['run']:16} {r['id'][:28]:28} {r['script']:12} exit={r['original_exit']!s:4} {mark:6} "
              f"orig={r['original_category'] or '':13} static={','.join(f'{k}:{v}' for k, v in r['static_categories'].items() if v)}")
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
