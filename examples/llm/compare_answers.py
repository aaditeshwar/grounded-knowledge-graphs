#!/usr/bin/env python3
"""Compare the without-KG and with-KG answers of a run: are the with-KG answers more grounded and logically stronger?

Two layers, reported per question and summed over the run:

1. Measured (no model): for each path's answer
   - ran: the script ran;
   - grounded_numbers: share of the answer's numbers that appear in that path's printed output (to the precision
     the answer gives); the numbers that do not are listed (figures the answer made up or computed itself);
   - flat: printed tables in which a numeric column has one value in every row of a year/season breakdown
     (an entity column grouped by year: a result that says nothing about change);
   - kg_ids: KG ids (edges e006, observations o031) the answer cites, and how many of them are in the KG note;
   - columns_vs_reference: overlap of the script's columns with the reference script's (from the run's output checks);
   - limits_stated: the answer says what the data does not hold, or that a stand-in was used, when it was.
2. Judged (optional, --judge): the same model, or another, scores both answers blind (order shuffled, labels A/B)
   on a fixed rubric, given the question, each path's printed output and, for the KG path, the KG note:
   grounding, logic, coverage, limits (1-5 each) and which answer is stronger and why.

    python compare_answers.py runs/qwen25-14b-v3                 # measured only
    python compare_answers.py runs/qwen25-14b-v3 --judge         # plus the blind judge (Ollama settings from env)
    python compare_answers.py RUN --judge --out comparison.json --md comparison.md
"""
from __future__ import annotations

import argparse
import json
import pathlib
import random
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

PATHS = (("llm_baseline", "without KG"), ("llm_kg", "with KG"))
NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?![\w])")
KGID = re.compile(r"\b[eo]\d{3}\b")


def _nums(text: str) -> list[str]:
    return [m.group(0).replace(",", "") for m in NUM.finditer(text or "")]


def _trivial(s: str) -> bool:
    """Years, list numbers and small counts say nothing about grounding."""
    try:
        v = float(s)
    except ValueError:
        return True
    return ("." not in s and (abs(v) <= 10 or 1900 <= v <= 2100))


def _in_output(s: str, out_vals: list[float]) -> bool:
    """The answer's number matches an output number to the precision the answer gives (or as a percentage of it)."""
    v = float(s)
    d = len(s.split(".")[1]) if "." in s else 0
    tol = 0.5 * 10 ** (-d) + 1e-9
    return any(abs(o - v) <= tol or abs(abs(o) * 100 - abs(v)) <= tol or abs(abs(o) - abs(v)) <= tol for o in out_vals)


def flat_tables(stdout: str) -> int:
    """Printed Polars tables with a year or season column in which some numeric column has the same value in every
    row (more than two rows)."""
    n = 0
    for block in re.split(r"\nshape: ", "\n" + (stdout or ""))[1:]:
        rows = [l for l in block.splitlines() if l.startswith("│")]
        if len(rows) < 4:
            continue
        cells = [[c.strip() for c in r.strip("│").split("┆")] for r in rows]
        head = cells[0]
        body = cells[3:] if cells[1] and cells[1][0] == "---" else cells[1:]
        if len(body) < 3 or not any(h in ("year", "season") for h in head):
            continue
        for j, h in enumerate(head):
            if h in ("year", "season", "mws_id", "statistic"):
                continue
            col = [r[j] for r in body if j < len(r)]
            if col and all(NUM.fullmatch(x) for x in col) and len(set(col)) == 1:
                n += 1
                break
    return n


def measure(rec: dict, key: str) -> dict:
    ans = (rec.get("answers") or {}).get(key) or ""
    run = (rec.get("outputs") or {}).get(key) or {}
    out = run.get("stdout") or ""
    if not ans:
        return {"answered": False}
    if not run and (rec.get("route") or {}).get("kind") == "kg_only":   # no script: numbers come from the KG note, if any
        clar0 = rec.get("clarification") or ""
        out = (clar0 if isinstance(clar0, str) else json.dumps(clar0)) if key == "llm_kg" else ""
    out_vals = []
    for s in _nums(out):
        try:
            out_vals.append(float(s))
        except ValueError:
            pass
    nums = [s for s in _nums(ans) if not _trivial(s)]
    ungrounded = [s for s in nums if not _in_output(s, out_vals)]
    clar = rec.get("clarification") or ""
    clar = clar if isinstance(clar, str) else json.dumps(clar)
    ids = sorted(set(KGID.findall(ans)))
    oc = ((rec.get("output_checks") or {}).get(key) or {})
    standin = "STAND-IN" in out or "stand-in" in out
    low = ans.lower()
    return {
        "answered": True,
        "ran": run.get("exit") == 0,
        "numbers": len(nums),
        "grounded_numbers": round(1 - len(ungrounded) / len(nums), 2) if nums else None,
        "ungrounded": ungrounded[:12],
        "flat_tables": flat_tables(out),
        "kg_ids": ids,
        "kg_ids_in_note": sum(1 for i in ids if i in clar),
        "columns_vs_reference": (oc.get("reference") or {}).get("column_overlap"),
        "plan_columns_used": oc.get("plan_columns_used"),
        "limits_stated": bool(re.search(r"not (available )?in the (provided )?data|not in the data|does not (provide|contain|include)|"
                                        r"not possible to determine|no data", low)),
        "standin_stated": (("stand-in" in low or "stand in" in low or "proxy" in low) if standin else None),
        "words": len(ans.split()),
    }


JUDGE_SYSTEM = (
    "You are a strict reviewer comparing two answers, A and B, to a domain expert's question about Indian micro-watersheds. "
    "Each answer was written from the printed output of its own analysis script on CoRE Stack data; you are given both "
    "outputs, and for some answers a note from a causal knowledge graph that the answer could use. Judge only what the "
    "texts show. Score each answer 1-5 on: grounding (every figure and claim traceable to its output or note; 1 = invented "
    "figures), logic (the reasoning from the numbers to the conclusion is valid: right measures for the question, causes "
    "not read from mere co-occurrence, no figure misread, units right), coverage (answers every part of the question), "
    "limits (says what the data cannot show, and when a stand-in place is used). Then say which answer is stronger overall "
    "(A, B or tie) and why, in at most three sentences. Reply with JSON only."
)

JUDGE_SCHEMA = {
    "type": "object", "required": ["A", "B", "stronger", "why"],
    "properties": {
        **{k: {"type": "object", "required": ["grounding", "logic", "coverage", "limits"],
               "properties": {c: {"type": "integer", "minimum": 1, "maximum": 5} for c in ("grounding", "logic", "coverage", "limits")}}
           for k in ("A", "B")},
        "stronger": {"type": "string", "enum": ["A", "B", "tie"]},
        "why": {"type": "string"}}}


def _clip(t: str, n: int) -> str:
    t = t or ""
    return t if len(t) <= n else t[: n // 2] + "\n[...]\n" + t[-n // 2:]


def judge_prompt(rec: dict, order: list[str], note_chars: int = 6000, out_chars: int = 5000, ref_chars: int = 4000) -> str:
    clar = rec.get("clarification") or ""
    clar = clar if isinstance(clar, str) else json.dumps(clar)
    L = [f"Question: {rec.get('question')}", ""]
    for lab, key in zip("AB", order):
        run = (rec.get("outputs") or {}).get(key) or {}
        L += [f"## Answer {lab}", (rec.get("answers") or {}).get(key) or "(no answer)", ""]
        if run:
            L += [f"### Output its script printed (exit {run.get('exit')})", "```", _clip(run.get("stdout") or run.get("stderr") or "", out_chars), "```"]
        else:
            L.append("(no data: answered from " + ("the knowledge-graph note below" if key == "llm_kg" else "the model's own knowledge") + ")")
        if key == "llm_kg" and clar:
            L += [f"### Knowledge-graph note answer {lab} could use", _clip(clar, note_chars)]
        L.append("")
    ref = ((rec.get("outputs") or {}).get("reference") or {}).get("stdout") or ""
    if ref:
        L += ["## A reference analysis of the same question, written by hand (it may use other measures; use it to judge "
              "whether each answer chose sensible measures and reasoning, not as the only right answer)", "```", _clip(ref, ref_chars), "```", ""]
    L.append('Return JSON: {"A": {"grounding": 1-5, "logic": 1-5, "coverage": 1-5, "limits": 1-5}, "B": {...}, "stronger": "A|B|tie", "why": "..."}')
    return "\n".join(L)


def judge(rec: dict, llm, seed: int = 0, key: str | None = None) -> dict | None:
    """Blind A/B scoring of the two answers. `llm(key, system, user, schema=..., max_tokens=...)` returns text."""
    from kg_assist import parse_json
    keys = [k for k, _ in PATHS]
    if not all((rec.get("answers") or {}).get(k) for k in keys):
        return None
    order = keys[:]
    random.Random(f"{seed}:{rec.get('id')}").shuffle(order)
    raw = llm(key or f"judge_{rec.get('id')}", JUDGE_SYSTEM, judge_prompt(rec, order), schema=JUDGE_SCHEMA, max_tokens=600)
    d = parse_json(raw) or {}
    if "A" not in d or "B" not in d:
        return {"error": "unparsed", "raw": raw[:500]}
    lab = dict(zip("AB", order))
    res = {lab[x]: d[x] for x in "AB"}
    res["stronger"] = lab.get(d.get("stronger"), "tie")
    res["why"] = (d.get("why") or "").replace("Answer A", f"[{lab['A']}]").replace("Answer B", f"[{lab['B']}]")
    res["order"] = order
    return res


def compare_record(rec: dict, llm=None, seed: int = 0, key: str | None = None) -> dict:
    """The comparison of one question's two answers: measured, and judged when `llm` is given."""
    row = {"id": rec.get("id"), "route": (rec.get("route") or {}).get("kind"),
           **{k: measure(rec, k) for k, _ in PATHS}}
    if llm is not None and row["route"] in ("kg_and_data", "kg_only", None):
        try:
            row["judge"] = judge(rec, llm, seed, key)
        except Exception as e:                           # a judge failure is reported, not fatal
            row["judge"] = {"error": str(e)[:300]}
    return row


def compare(run_dir: pathlib.Path, llm=None, seed: int = 0, rejudge: bool = False) -> dict:
    """Every question of a run. A question that already holds a comparison (made during the run) keeps its judge
    unless `rejudge`; the measured part is always recomputed."""
    out = {"run": run_dir.name, "questions": []}
    for p in sorted(run_dir.glob("*.json")):
        if p.name in ("log.json", "comparison.json"):
            continue
        rec = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(rec, dict) or "answers" not in rec:
            continue
        old = (rec.get("comparison") or {}).get("judge")
        old = old if isinstance(old, dict) and "stronger" in old else None
        row = compare_record(rec, None if (old and not rejudge) else llm, seed)
        if old and not rejudge:
            row["judge"] = old
        out["questions"].append(row)
    out["summary"] = summary(out["questions"])
    return out


def summary(rows: list[dict]) -> dict:
    """Per route (kg_and_data: two scripts and two answers; kg_only: an answer from the model's own knowledge vs one
    from the KG note), over the questions that have both answers."""
    out: dict = {}
    for route in ("kg_and_data", "kg_only"):
        both = [r for r in rows if r.get("route") == route
                and (r.get("llm_baseline") or {}).get("answered") and (r.get("llm_kg") or {}).get("answered")]
        if not both:
            continue
        s: dict = {"questions": len(both)}
        for k, name in PATHS:
            ms = [r[k] for r in both]
            g = [m["grounded_numbers"] for m in ms if m.get("grounded_numbers") is not None]
            s[name] = {"answers_citing_kg": sum(bool(m.get("kg_ids")) for m in ms),
                       "limits_stated": sum(bool(m.get("limits_stated")) for m in ms)}
            if route == "kg_and_data":
                s[name].update({"ran": sum(bool(m.get("ran")) for m in ms),
                                "grounded_numbers_mean": round(sum(g) / len(g), 2) if g else None,
                                "flat_tables": sum(m.get("flat_tables") or 0 for m in ms)})
        js = [r["judge"] for r in both if isinstance(r.get("judge"), dict) and "stronger" in r["judge"]]
        if js:
            s["judge"] = {"with KG stronger": sum(j["stronger"] == "llm_kg" for j in js),
                          "without KG stronger": sum(j["stronger"] == "llm_baseline" for j in js),
                          "tie": sum(j["stronger"] == "tie" for j in js)}
            for k, name in PATHS:
                s["judge"][name] = {c: round(sum(j[k][c] for j in js) / len(js), 2) for c in ("grounding", "logic", "coverage", "limits")}
        out[route] = s
    return out


def markdown(res: dict) -> str:
    L = [f"# Without KG vs with KG: {res['run']}", "", "## Summary", "", "```json", json.dumps(res["summary"], indent=1), "```", "",
         "| question | route | path | ran | numbers grounded | flat tables | KG ids | limits stated | judge (g/l/c/l) |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in res["questions"]:
        for k, name in PATHS:
            m = r.get(k) or {}
            if not m.get("answered"):
                continue
            j = (r.get("judge") or {}).get(k)
            js = "/".join(str(j[c]) for c in ("grounding", "logic", "coverage", "limits")) if j else ""
            if j and r["judge"].get("stronger") == k:
                js += " ★"
            L.append(f"| {r['id']} | {r['route']} | {name} | {'yes' if m.get('ran') else 'no'} | {m.get('grounded_numbers')} "
                     f"| {m.get('flat_tables')} | {len(m.get('kg_ids') or [])} | {'yes' if m.get('limits_stated') else 'no'} | {js} |")
    L += ["", "## Judge's reasons", ""]
    for r in res["questions"]:
        j = r.get("judge")
        if j and j.get("why"):
            L.append(f"- **{r['id']}** ({'with KG' if j['stronger'] == 'llm_kg' else 'without KG' if j['stronger'] == 'llm_baseline' else 'tie'}): {j['why']}")
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("run_dir")
    ap.add_argument("--judge", action="store_true", help="also score both answers blind with an LLM (Ollama env settings)")
    ap.add_argument("--model", help="judge model (default: OLLAMA_MODEL)")
    ap.add_argument("--seed", type=int, default=0, help="seed of the A/B order")
    ap.add_argument("--rejudge", action="store_true", help="judge again questions that were judged during the run")
    ap.add_argument("--out", help="write the JSON here (default: RUN/comparison.json)")
    ap.add_argument("--md", help="write a Markdown table here (default: RUN/comparison.md)")
    a = ap.parse_args(argv)
    run_dir = pathlib.Path(a.run_dir)
    llm = None
    if a.judge:
        import kg_assist
        args = kg_assist.ollama_args()
        if a.model:
            args.model = a.model
        llm = kg_assist.LLM(args, run_dir)
    res = compare(run_dir, llm, a.seed, a.rejudge)
    pathlib.Path(a.out or run_dir / "comparison.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    pathlib.Path(a.md or run_dir / "comparison.md").write_text(markdown(res), encoding="utf-8")
    print(json.dumps(res["summary"], indent=1))


if __name__ == "__main__":
    main()
