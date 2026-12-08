#!/usr/bin/env python3
"""KG-assisted code generation: an LLM plans KGLens queries, KGLens answers them, and an LLM
writes analysis code on core-seft tables (coredata) twice, without and with the KG's answer as clarification.

    question ──▶ [LLM: plan]  JSON list of KGLens queries (or only their types)
             ──▶ [KGLens]     answers: notes, subgraph JSON  ──▶ clarification (Markdown)
             ──▶ [LLM: declare] JSON of tables, grains, columns, filters (column names constrained to the schema)
             ──▶ [LLM: code]  script without clarification   (baseline)
             ──▶ [LLM: code]  script with clarification      (KG-guided)
             ──▶ codecheck: static check + dry run; up to 2 repair rounds with the exact errors and valid alternatives
             ──▶ run scripts on example-tehsil stand-ins ──▶ [LLM: answer]  from the script output

Everything sent and received is logged (log.json, plus one Markdown file per question).

Backends (the LLM):
  ollama     a local Ollama server            --model qwen2.5-coder:14b [--ollama-url http://localhost:11434] [--num-ctx 16384]
  anthropic  Anthropic Messages API           --model <model> [--api-key-env ANTHROPIC_API_KEY]
  openai     any OpenAI-compatible endpoint   --model <model> --base-url <url> [--api-key-env OPENAI_API_KEY]
  files      no API: each prompt is written to <run>/llm/<id>.<stage>.prompt.md, and the response is
             read from <id>.<stage>.response.md next to it. Missing responses stop that question at that
             stage; run again once they are written. Used for the demonstration in this repository.

Planning modes (--plan-mode):
  full   the LLM picks query types and fills their parameters (prompt includes the KGLens query catalogue
         and a trimmed concept list with aliases)
  types  the LLM only picks query types (catalogue only); parameters are filled by string matching
  match  no LLM for planning: types from keywords in the question, parameters by string matching
  auto   (default) full if the planning prompt fits in 60% of --context-tokens, else types, else match

Examples:
  python kg_assist.py --backend ollama --model qwen2.5-coder:14b --num-ctx 16384 --out runs/qwen14b
  python kg_assist.py --backend files --out runs/demo --ids o5,e3
  python kg_assist.py --backend anthropic --model claude-sonnet-4-5 --questions my_questions.json
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import threading
import time
import uuid
import urllib.error
import urllib.request
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
EX = HERE.parent
REPO = EX.parent
sys.path.insert(0, str(EX))
sys.path.insert(0, str(HERE))
try:
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env")
except ImportError:
    pass
_src = os.environ.get("CORE_SEFT_SRC")
if _src and _src not in sys.path:
    sys.path.insert(0, _src)
from kglens import KG  # noqa: E402
from kgquery import (CATALOG, HANDLERS, PLAN_SCHEMA, ask, catalog_text, compose_clarification,  # noqa: E402
                     heuristic_params, infer_entity_type, vocabulary_text)
import codecheck  # noqa: E402
import compare_answers  # noqa: E402
import datadoc  # noqa: E402
import route as router  # noqa: E402

TOK = 4  # characters per token, for estimates in the logs
CODE_MAX_TOKENS = 3000  # a script longer than this is a model running on; it is cut and checked
TOK_BUDGET = 3.2  # characters per token when fitting prompts into the window (code and names tokenise densely)


class StageTimeout(Exception):
    """A model call did not answer within its time limit."""


# ---------------------------------------------------------------------------- LLM backends
class Pending(Exception):
    """A files-backend response has not been written yet."""


class LLM:
    def __init__(self, args: argparse.Namespace, run_dir: pathlib.Path):
        self.a, self.run_dir = args, run_dir
        self.name = f"{args.backend}:{args.model or 'manual'}"
        self.last_timing: dict | None = None             # Ollama's own timings of the last call (load, prompt, generation)

    def __call__(self, key: str, system: str, user: str, json_mode: bool = False, schema: dict | None = None,
                 timeout: int | None = None, max_tokens: int | None = None) -> str:
        timeout = timeout or getattr(self.a, "llm_timeout", 600)
        b = self.a.backend
        if b == "files":
            return self._files(key, system, user)
        if b == "ollama":
            body = {"model": self.a.model, "stream": False, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                    "options": {"temperature": self.a.temperature, "num_ctx": self.a.num_ctx},
                    "keep_alive": getattr(self.a, "keep_alive", "30m")}
            if max_tokens:
                body["options"]["num_predict"] = max_tokens
            if schema:
                body["format"] = schema                  # Ollama structured output: names limited to the enum
            elif json_mode:
                body["format"] = "json"
            t0 = time.time()
            out = _post(f"{self.a.ollama_url.rstrip('/')}/api/chat", body, {}, timeout)
            wall = time.time() - t0
            ns = lambda k: round((out.get(k) or 0) / 1e9, 2)  # noqa: E731
            self.last_timing = {"wall_s": round(wall, 2), "load_s": ns("load_duration"), "prompt_s": ns("prompt_eval_duration"),
                                "prompt_tokens": out.get("prompt_eval_count"), "gen_s": ns("eval_duration"),
                                "gen_tokens": out.get("eval_count"),
                                # time Ollama did not spend on this request: waiting in its queue, and the network
                                "wait_s": round(max(0.0, wall - ns("total_duration")), 2)}
            return out["message"]["content"]
        if b == "anthropic":
            key_ = os.environ.get(self.a.api_key_env or "ANTHROPIC_API_KEY", "")
            body = {"model": self.a.model, "max_tokens": max_tokens or self.a.max_tokens, "temperature": self.a.temperature, "system": system,
                    "messages": [{"role": "user", "content": user}]}
            out = _post(self.a.base_url or "https://api.anthropic.com/v1/messages", body,
                        {"x-api-key": key_, "anthropic-version": "2023-06-01"}, timeout)
            return "".join(c.get("text", "") for c in out["content"])
        if b == "openai":
            key_ = os.environ.get(self.a.api_key_env or "OPENAI_API_KEY", "")
            body = {"model": self.a.model, "temperature": self.a.temperature, "max_tokens": max_tokens or self.a.max_tokens,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            if schema:
                body["response_format"] = {"type": "json_schema", "json_schema": {"name": "declaration", "schema": schema}}
            elif json_mode:
                body["response_format"] = {"type": "json_object"}
            out = _post(f"{(self.a.base_url or 'https://api.openai.com/v1').rstrip('/')}/chat/completions", body,
                        {"Authorization": f"Bearer {key_}"}, timeout)
            return out["choices"][0]["message"]["content"]
        raise ValueError(f"unknown backend {b}")

    def _files(self, key: str, system: str, user: str) -> str:
        d = self.run_dir / "llm"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{key}.prompt.md").write_text(f"<!-- system -->\n{system}\n\n<!-- user -->\n{user}\n", encoding="utf-8")
        resp = d / f"{key}.response.md"
        if not resp.exists():
            raise Pending(str(resp))
        return resp.read_text(encoding="utf-8")


def warm_up(args: argparse.Namespace) -> None:
    """Ask Ollama to load the model now (an empty request loads it and keeps it for keep_alive), so a cold load overlaps
    with the work done before the first real call. Errors are ignored."""
    if getattr(args, "backend", None) != "ollama":
        return
    try:
        _post(f"{args.ollama_url.rstrip('/')}/api/generate",
              {"model": args.model, "keep_alive": getattr(args, "keep_alive", "30m"), "options": {"num_ctx": args.num_ctx}}, {}, 120)
    except Exception:
        pass


def _post(url: str, body: dict, headers: dict, timeout: int = 600) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except (TimeoutError, socket.timeout) as e:
        raise StageTimeout(f"no answer within {timeout} s") from e
    except urllib.error.URLError as e:
        if isinstance(getattr(e, "reason", None), (TimeoutError, socket.timeout)):
            raise StageTimeout(f"no answer within {timeout} s") from e
        raise


# ---------------------------------------------------------------------------- prompts
PLAN_SYSTEM = ("You plan queries to a knowledge-graph service called KGLens. The knowledge graph (KG) is a curated causal graph "
               "of micro-watershed hydrology, land use and livelihoods in India: concepts (stocks, flows, conditions), causal edges "
               "with signs and the contexts they hold in, indicators that measure concepts from CoRE Stack data, and diagnostic "
               "conditions. Another model will later write data-analysis code for the user's question, and will be given the KGLens "
               "answers as grounded clarification. Choose the queries whose answers that model needs to answer the question "
               "comprehensively and correctly: which concepts the question is about, their causes or effects, the contexts that "
               "switch relationships on or off, confounders, how things are measured, and any diagnostic conditions. "
               "Reply with JSON only.")


def plan_prompt(kg: KG, question: str, mode: str) -> str:
    parts = [catalog_text()]
    if mode == "full":
        parts.append(vocabulary_text(kg, aliases=3))
        schema = PLAN_SCHEMA
        ask_ = ("Return JSON with 2 to 5 queries. Use KG ids from the lists where you can; a plain phrase is also accepted "
                "and will be matched. Give a context only if the question names one.")
    else:
        schema = {"queries": [{"type": "one of the query types", "why": "one line"}], "notes": "optional"}
        ask_ = "Return JSON naming 2 to 4 query types only (no parameters; they will be filled from the question)."
    parts += [f"Question: {question}", ask_, "JSON format:\n" + json.dumps(schema, indent=1)]
    return "\n\n".join(parts)


import polars as _pl  # noqa: E402

ENV_LINE = (f"Only Python's standard library, polars {_pl.__version__} and coredata are installed: no pandas, numpy, scipy or "
            f"plotting libraries. Write for the installed polars version's API.")

CODE_SYSTEM = ("You are an expert Python data analyst. Write one complete, runnable Python script that answers the "
               "question with `import coredata as cd` and `import polars as pl`. Load data only with cd.table(...), using the "
               "place names given; use only the columns listed for the grain you load, and call cd.need(df, *columns) right "
               "after loading. If a needed quantity has no column, print that it is not in the data rather than substituting "
               "another. Print the places used (stand-ins are printed by cd.table) and an answer a domain expert can read: "
               "aggregates, counts and the top rows of rankings rather than whole tables, with each value's unit (from the "
               "column list) in its label. " + ENV_LINE)

OPERATIONS = ["summarise", "compare_groups", "rank", "trend", "change_between", "correlate", "test_difference",
              "share_meeting_condition", "count"]
OPERATION_TEXT = ("Operations: summarise = typical value and spread of a column; compare_groups = one value per group "
                  "(category, place or basin) side by side; rank = order units and keep the top or bottom few; trend = "
                  "slope or direction over years; change_between = difference between two years or periods; correlate = "
                  "how two columns move together; test_difference = whether two groups differ beyond chance; "
                  "share_meeting_condition = fraction of units meeting a condition; count = number of units. Pick, for "
                  "each step, the operation the question's wording asks for (e.g. 'change from 2018 to 2023' is "
                  "change_between, 'which ... most' is rank, 'over the years' is trend).")

DECLARE_SYSTEM = ("You plan an analysis before its script is written. Reply with JSON only. First the steps: each step is one "
                  "quantity the answer needs, the few columns (from the column list) that measure it, the operation that "
                  "turns them into the answer, and what it is grouped or compared by. Then the tables (place, grain, whether "
                  "condition columns are needed), every column used (at most 15: only those the steps use), and the filters "
                  "(e.g. year == 2021). Choose columns by what they measure, as their labels and definitions say; do not add "
                  "columns just in case, and do not combine many unrelated columns into one index. " + OPERATION_TEXT)


def declare_schema(names: list[str] | None = None, places: list[str] | None = None) -> dict:
    """JSON schema of the declaration: bounded lists; columns limited to the schema's names, places to the question's."""
    names = names or datadoc.all_column_names()
    place = {"type": "string", "enum": places} if places else {"type": "string"}
    step = {"type": "object", "required": ["quantity", "columns", "operation"],
            "properties": {"quantity": {"type": "string"},
                           "columns": {"type": "array", "minItems": 1, "maxItems": 4, "items": {"type": "string", "enum": names}},
                           "operation": {"type": "string", "enum": OPERATIONS},
                           "by": {"type": "string"}}}
    return {"type": "object", "required": ["steps", "tables", "columns"],
            "properties": {
                "steps": {"type": "array", "minItems": 1, "maxItems": 5, "items": step},
                "tables": {"type": "array", "minItems": 1, "maxItems": 4,
                           "items": {"type": "object", "required": ["place", "grain"],
                                     "properties": {"place": place, "grain": {"type": "string", "enum": ["entity", "year", "season"]},
                                                    "conditions": {"type": "boolean"}}}},
                "columns": {"type": "array", "maxItems": 15, "items": {"type": "string", "enum": names}},
                "filters": {"type": "array", "maxItems": 6, "items": {"type": "string"}},
                "not_in_data": {"type": "array", "maxItems": 6, "items": {"type": "string"},
                                "description": "quantities the question needs that no column holds"}}}


def data_text(compact: bool = False) -> str:
    return datadoc.api_text() + "\n\n" + (datadoc.columns_names_text() if compact else datadoc.columns_text())


# ---------------------------------------------------------------------------- prompt budget
def tokens(text: str) -> int:
    return int(len(text) / TOK_BUDGET) + 1


def assemble(sections: list[dict], limit: int, notes: list | None = None) -> str:
    """Join prompt sections in order, shrinking until the prompt fits `limit` tokens.

    Each section: {"name", "text", "alts": [shorter versions, best first], "shrink": order (lower shrinks first)}.
    The question and instructions are the last sections and are never shrunk, so a prompt the server still
    cuts loses the least important text first (servers drop the beginning)."""
    cur = {s["name"]: 0 for s in sections}
    def text() -> str:
        return "\n\n".join(([s["text"]] + s.get("alts", []))[cur[s["name"]]] for s in sections
                            if ([s["text"]] + s.get("alts", []))[cur[s["name"]]])
    order = sorted((s for s in sections if s.get("alts")), key=lambda s: s.get("shrink", 9))
    while tokens(text()) > limit:
        nxt = next((s for s in order if cur[s["name"]] < len(s["alts"])), None)
        if nxt is None:
            break
        cur[nxt["name"]] += 1
        if notes is not None:
            notes.append(f"{nxt['name']}: shortened (version {cur[nxt['name']]}) to fit {limit} tokens")
    out = text()
    if notes is not None and tokens(out) > limit:
        notes.append(f"still about {tokens(out)} tokens after shortening; limit {limit}")
    return out


def declare_prompt(question: str, clar_versions: list[str] | None, places_txt: str, limit: int, notes: list) -> str:
    example = json.dumps({"steps": [{"quantity": "<what the answer needs>", "columns": ["<column>"],
                                     "operation": "<the operation the question asks for>", "by": "<column or year/season>"}],
                          "tables": [{"place": "<a place name from the list>", "grain": "entity", "conditions": False}],
                          "columns": ["..."], "filters": ["..."], "not_in_data": ["..."]})
    return assemble([
        {"name": "data", "text": data_text(), "alts": [data_text(compact=True)], "shrink": 2},
        {"name": "clarification", "text": (clar_versions or [""])[0], "alts": (clar_versions or [""])[1:] + [""], "shrink": 1},
        {"name": "places", "text": places_txt},
        {"name": "question", "text": f"Question: {question}\n\nReturn JSON: {example}"},
    ], limit, notes)


def check_declaration(decl: dict | None, places: list[str] | None = None) -> dict:
    """The declaration checked against the schema and the question's places, with alternatives."""
    decl = decl or {}
    tables = [t for t in decl.get("tables") or [] if isinstance(t, dict)]
    grains = {(t.get("grain") or "entity", bool(t.get("conditions"))) for t in tables} or {("entity", False)}
    steps = [st for st in decl.get("steps") or [] if isinstance(st, dict)][:5]
    out = {"tables": tables, "columns": [], "problems": [], "not_in_data": list(decl.get("not_in_data") or [])[:6],
           "filters": list(decl.get("filters") or [])[:6], "steps": steps}
    step_cols = [str(c) for st in steps for c in st.get("columns") or []]
    decl = {**decl, "columns": list(dict.fromkeys(list(decl.get("columns") or []) + step_cols))}
    for t in tables:
        if places and t.get("place") not in places:
            out["problems"].append({"name": str(t.get("place")), "suggestions": [f"use one of the places {places}"]})
    # a filter or column that exists only on the year or season grain moves the tables to that grain
    # (those grains also carry every per-watershed column)
    ent = {c["name"] for c in codecheck.coredata.schema("entity", conditions=True)}
    yr = {c["name"] for c in codecheck.coredata.schema("year")}
    only = {"season": {c["name"] for c in codecheck.coredata.schema("season")} - yr - ent, "year": yr - ent}
    text = " ".join(map(str, out["filters"])) + " " + " ".join(map(str, decl.get("columns") or []))
    for g in ("season", "year"):                         # season only for a column no other grain has
        if any(re.search(rf"(?<![\w.]){re.escape(n)}(?![\w])", text) for n in only[g]):
            for t in tables:
                if (t.get("grain") or "entity") == "entity" or (g == "season" and t.get("grain") == "year"):
                    out.setdefault("adjusted", []).append(f"{t.get('place')}: grain {t.get('grain', 'entity')} -> {g}")
                    t["grain"] = g
            grains = {(t.get("grain") or "entity", bool(t.get("conditions"))) for t in tables}
            break
    for c in list(dict.fromkeys(str(x) for x in decl.get("columns") or []))[:20]:
        on = [g for g, cond in grains if any(s["name"] == c for s in codecheck.coredata.schema(g, conditions=cond))]
        if on:
            out["columns"].append(c)
        else:
            out["problems"].append({"name": c, "suggestions": codecheck.coredata.suggest(c, sorted(grains)[0][0])})
    # a step over years or seasons whose columns are per-watershed summaries: they repeat in every year row,
    # so the step would print one value for every year; name the columns that vary there
    nat = codecheck._native_grains()
    rank = {"entity": 0, "year": 1, "season": 2}
    for st in steps:
        by = str(st.get("by") or "").lower()
        key = "season" if "season" in by else "year" if ("year" in by or st.get("operation") in ("trend", "change_between")) else None
        exprs = {c["name"]: c.get("expr") or "" for c in codecheck.coredata.schema("entity", conditions=True)}
        cols = [str(c) for c in st.get("columns") or [] if str(c) in nat]
        if not ("year" in by or "season" in by):         # a trend or change per unit: a column that is already one is fine
            cols = [c for c in cols if not (exprs.get(c, "").startswith(("slope(", "trend(")) or re.search(r"_(trend|slope)", c))]
        if key and cols and all(rank[nat[c]] < rank[key] for c in cols):
            for c in cols:
                out["problems"].append({"name": c, "message": f"does not vary by {key} (one value per micro-watershed for the whole "
                                                              f"period, repeated in every {key} row), so a {key}-wise step on it is flat",
                                        "suggestions": codecheck._finer_alternatives(c, key) or [f"a column that varies by {key}"]})
    return out


def declaration_text(d: dict, detail: bool = True) -> str:
    L = ["## Plan and declared data (checked against the schema)"]
    for i, st in enumerate(d.get("steps") or [], 1):
        L.append(f"{i}. {st.get('quantity')}: {st.get('operation')} of {', '.join(map(str, st.get('columns') or []))}"
                 + (f" by {st['by']}" if st.get("by") else ""))
    for t in d["tables"]:
        L.append(f"- cd.table({t.get('place')!r}, grain={t.get('grain', 'entity')!r}" + (", conditions=True" if t.get("conditions") else "") + ")")
    if d["columns"]:
        L.append("Columns:\n" + (datadoc.columns_detail(d["columns"]) if detail else ", ".join(d["columns"])))
    for p in d["problems"]:
        L.append(f"- {p['name']}: {p.get('message') or 'not on the declared tables'}. Valid alternatives: " + "; ".join(p["suggestions"][:4]))
    if d["filters"]:
        L.append("Filters: " + "; ".join(map(str, d["filters"])))
    if d["not_in_data"]:
        L.append("Not in the data (say so in the output): " + "; ".join(map(str, d["not_in_data"])))
    return "\n".join(L)


KG_USE = ("Use the grounded clarification above to decide what to compute, where (which contexts) and what result "
          "to expect. Cite the KG ids (edges like e006, indicators like dg_share) in comments where the code relies on them. "
          "Where the clarification says something is not in the data, say so in the output instead of substituting.")
CODE_ASK = "Return the script in a single ```python code block, followed by at most five lines on how to read its output."


def code_prompt(question: str, clar_versions: list[str] | None, decl: dict | None, places_txt: str, limit: int, notes: list,
                avoid: str | None = None) -> str:
    clar = clar_versions or []
    return assemble([
        {"name": "data", "text": data_text(), "alts": [data_text(compact=True)], "shrink": 2},
        {"name": "clarification", "text": (clar[0] + "\n\n" + KG_USE) if clar else "",
         "alts": [c + "\n\n" + KG_USE for c in clar[1:]] + ([""] if clar else []), "shrink": 1},
        {"name": "declaration", "text": declaration_text(decl) if decl else "",
         "alts": [declaration_text(decl, detail=False)] if decl else [], "shrink": 0},
        {"name": "places", "text": places_txt},
        {"name": "avoid", "text": f"Earlier attempts at this script failed with these problems; avoid them:\n{avoid}" if avoid else ""},
        {"name": "question", "text": f"Question: {question}\n\n{CODE_ASK}"},
    ], limit, notes)


def repair_prompt(question: str, code: str, issues: list, history: list[str], decl: dict | None, places_txt: str) -> str:
    parts = ["The script below was checked against the data schema and the installed Polars, then run. Fix every problem "
             "listed, using the valid alternatives given; keep the same analysis. Return the full corrected script in one "
             "```python block. " + ENV_LINE,
             "Data API (import coredata as cd):\n" + datadoc.api_brief(), places_txt]
    if decl and decl.get("columns"):
        parts.append("Declared columns:\n" + datadoc.columns_detail(decl["columns"]))
    if history:
        parts.append("Problems fixed in earlier rounds (do not bring them back):\n" + "\n".join(history[-8:]))
    parts += ["Problems:\n" + codecheck.repair_text(issues), f"Question: {question}", f"Script:\n```python\n{code}\n```"]
    return "\n\n".join(p for p in parts if p)


def issue_key(i) -> tuple:
    return (i.kind, i.name, (i.message or "").splitlines()[0][:120] if i.message else "")


def check_and_repair(call, rec: dict, field: str, question: str, run_dir: pathlib.Path, timeout: int, *,
                     rounds: int, decl: dict | None, places_txt: str, places: list[str], env: dict,
                     regenerate) -> dict | None:
    """Static check and dry run; up to `rounds` repairs. A problem that comes back after a repair makes the
    next round regenerate the script from the code prompt, with all problems so far listed to avoid."""
    src = rec.get(field) or ""
    log = rec.setdefault("checks", {}).setdefault(field, [])
    key = field.replace("code_", "")
    result, seen, history = None, set(), []
    rewrote, after = False, 0
    best = None                                           # the last version that ran: kept if a later repair breaks it
    for rnd in range(rounds + 3):                         # rounds repairs, one rewrite if still failing, one repair of the rewrite
        src, fixed = codecheck.autofix(src)               # mistakes with one correct form are fixed, not repaired
        if fixed:
            rec[field] = src
        chk = codecheck.check(src, run_dir=run_dir / "code", name=f"{rec['id']}.{key}.py", timeout=timeout,
                              places=places or None, env_extra=env)
        result = chk["run"]
        found = chk["issues"]
        ran = bool(result) and result.get("exit") == 0
        if ran:
            best = (src, result, rnd)
        # a script that ran is repaired only for using places other than the question's; other static findings
        # on a successful run (code not reached, or a false alarm) are logged as warnings
        issues = [i for i in found if i.kind in ("place", "empty", "constant")] if ran else found
        if decl and decl.get("tables"):
            for i in issues:                              # a column on another grain: move the declared tables there
                m = re.search(r"is on grain \[([^\]]+)\]", i.message or "") if i.kind == "grain" else None
                if m:
                    g = m.group(1).split(",")[0].strip(" '\"")
                    for t in decl["tables"]:
                        if t.get("grain", "entity") == "entity" and g in ("year", "season"):
                            t["grain"] = g
                            decl.setdefault("adjusted", []).append(f"{t.get('place')}: grain entity -> {g} after check")
        keys = {issue_key(i) for i in issues}
        repeated = bool(keys & seen)
        log.append({"round": rnd, "autofixed": fixed, "issues": [i.to_dict() for i in issues], "categories": codecheck.categories(issues),
                    "warnings": [i.to_dict() for i in found if i not in issues],
                    "exit": result.get("exit") if result else None, "repeated": repeated})
        if not issues or rounds == 0 or (rewrote and after >= 1):
            break
        try:
            if not rewrote and (repeated or rnd >= rounds):   # a problem came back, or the repairs ran out: rewrite
                rewrote = True
                history_txt = "\n".join(history + [codecheck.repair_text(issues)])
                log[-1]["next"] = "regenerate"
                src = extract_code(regenerate(f"regenerate_{key}_{rnd + 1}", history_txt))
            else:
                after += rewrote                          # the rewrite gets one repair of its own
                log[-1]["next"] = "repair"
                src = extract_code(call(f"repair_{key}_{rnd + 1}", CODE_SYSTEM,
                                        repair_prompt(question, src, issues, history, decl, places_txt), max_tokens=CODE_MAX_TOKENS))
        except Pending as p:
            rec.setdefault("pending", []).append(str(p))
            break
        except StageTimeout as e:
            log[-1]["next"] = f"stopped: {e}"
            break
        seen |= keys
        history += [f"- round {rnd}: " + (i.message or "").splitlines()[0][:200] for i in issues]
        rec[field] = src
    if best and not (result and result.get("exit") == 0):    # a repair of a script that ran broke it: keep the one that ran
        src, result, r0 = best
        rec[field] = src
        (run_dir / "code" / f"{rec['id']}.{key}.py").write_text(src, encoding="utf-8")
        log.append({"round": "kept", "note": f"later rounds did not run; kept the version of round {r0}, which ran",
                    "issues": [], "categories": codecheck.categories([]), "warnings": [], "exit": 0, "repeated": False})
    return result


def output_check(rec: dict, key: str, qid: str) -> dict:
    """Did a script that ran answer anything? Output size and numbers, the columns and places it used, and,
    when the question has a reference script, how its columns and places compare with the reference's."""
    run = (rec.get("outputs") or {}).get(key) or {}
    out = run.get("stdout") or ""
    code = rec.get("code_" + key.replace("llm_", "")) or ""
    info = codecheck.script_info(code)
    res = {"exit": run.get("exit"), "lines": len([l for l in out.splitlines() if l.strip()]),
           "numbers": len(re.findall(r"-?\d+\.\d+|\b\d{2,}\b", out)), "columns": sorted(info["columns"]), "places": info["places"]}
    res["thin"] = run.get("exit") == 0 and (res["lines"] < 5 or res["numbers"] < 3)
    decl = (rec.get("declarations") or {}).get(key.replace("llm_", "")) or {}
    planned = {str(c) for st in decl.get("steps") or [] for c in st.get("columns") or []}
    if planned:
        res["plan_columns_used"] = round(len(planned & set(info["columns"])) / len(planned), 2)
    ref = coredata_ref(qid)
    if ref:
        rinfo = codecheck.script_info(ref.read_text(encoding="utf-8"))
        a, b = set(info["columns"]), set(rinfo["columns"])
        res["reference"] = {"file": ref.name, "columns": sorted(b), "column_overlap": round(len(a & b) / len(a | b), 2) if a | b else None,
                            "missing_vs_reference": sorted(b - a), "places": rinfo["places"],
                            "same_places": sorted({codecheck.coredata._norm(p) for p in info["places"]})
                                           == sorted({codecheck.coredata._norm(p) for p in rinfo["places"]})}
    return res


def coredata_ref(qid: str) -> pathlib.Path | None:
    d = EX / qid
    for n in ("kg_guided.py", "reference.py"):
        if (d / n).exists():
            return d / n
    return None


ANSWER_SYSTEM = (
    "You answer a domain expert's question about Indian micro-watersheds. You are given the printed "
    "output of an analysis script that ran on CoRE Stack data for cached places. When the question names a place "
    "outside the cache, the data is from a stand-in district, as the places line says; otherwise it is the place's own data. Write a direct answer to the original "
    "question from that output. Say clearly when the numbers are from a stand-in and how well it matches. Do not invent "
    "figures that are not in the output. If the script failed, say so and what can still be inferred. If the question "
    "asks for something the output does not contain, say that it is not in the data rather than estimating it."
)

KG_ANSWER_SYSTEM = (
    "You answer a domain expert's question about Indian micro-watersheds from a grounded note drawn from a knowledge "
    "graph (KG) of causes, effects and the contexts they hold in. Answer only from the note: explain the mechanisms, "
    "say in which contexts each holds, and cite the KG ids (edges like e006, conditions, concepts) you rely on. Give no "
    "numbers that are not in the note. Say what the note does not cover."
)

DIRECT_SYSTEM = (
    "You answer a domain expert's question about Indian micro-watersheds from your own knowledge. Explain the mechanisms "
    "and the settings in which they hold. Say where you are unsure."
)


def missing_text(decision: dict | None) -> str:
    m = (decision or {}).get("missing") or []
    return ("The question also asks for things neither the KG nor the data holds; say so in the answer: " + "; ".join(map(str, m))) if m else ""


def columns_used_text(code: str | None) -> str:
    """Units and meaning of the columns a script used, from the schema: so the answer reports a printed value
    in its own unit (the script's aliases do not carry units)."""
    cols = codecheck.script_info(code or "")["columns"]
    cols = [c for c in cols if any(s["name"] == c for g in codecheck.coredata.GRAINS for s in codecheck.coredata.schema(g, conditions=True))]
    return ("Columns the script used (unit and meaning from the data schema; a value printed under another name "
            "keeps the unit of the column it was computed from):\n" + datadoc.columns_detail(cols[:30])) if cols else ""


def answer_prompt(question: str, script_kind: str, run: dict, clarification: str | None, decision: dict | None = None,
                  code: str | None = None) -> str:
    cap = 12000
    out = (run.get("stdout") or "")[:cap]
    err = (run.get("stderr") or "")[-2000:]
    parts = [
        f"Original question:\n{question}",
        f"Script that was run: {script_kind} (exit {run.get('exit')}, {run.get('seconds')} s).",
        "Places and their data: " + ("; ".join(p.get("note") or f"{p['named']}: cached data for this place itself, no stand-in"
                                               for p in (decision or {}).get("places") or []) or "not recorded"),
        "Stdout:\n" + (out or "(empty)"),
    ]
    if err.strip():
        parts.append("Stderr:\n" + err)
    if clarification:
        parts.append("KG clarification (for interpretation; do not contradict the stdout numbers):\n" + clarification[:6000])
        parts.append("Use the KG note to reason from the numbers to the answer: for each main finding, name the cause-effect "
                     "link it supports or contradicts and cite its id (e.g. e006, o031), say in which context the link holds "
                     "and whether this place is in that context, and say which links the output cannot test.")
    if columns_used_text(code):
        parts.append(columns_used_text(code))
    if missing_text(decision):
        parts.append(missing_text(decision))
    parts.append("Write the answer in at most 400 words. Give every number with the unit of the column it comes from, "
                 "as listed above; do not convert units or supply one that is not listed.")
    return "\n\n".join(parts)


def kg_answer_prompt(question: str, clarification: str | None, decision: dict | None) -> str:
    parts = [f"Question:\n{question}"]
    if clarification:
        parts.append("Grounded note from the KG:\n" + clarification)
    if (decision or {}).get("examples"):
        parts.append("Places named only as examples: " + ", ".join(decision["examples"]) + ". Say which of the note's contexts "
                     "such places usually fall in only if the note supports it; data for them can be run as a follow-up.")
    if missing_text(decision):
        parts.append(missing_text(decision))
    parts.append("Write the answer in at most 400 words.")
    return "\n\n".join(parts)


def run_script(code: str, path: pathlib.Path, timeout: int = 180) -> dict:
    return codecheck.run(code, path, timeout)


def write_output_file(run_dir: pathlib.Path, qid: str, key: str, result: dict, note: str = "") -> pathlib.Path:
    d = run_dir / "outputs"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{qid}.{key}.txt"
    p.write_text(
        f"# {qid} {key}\n# {note}\n# exit {result.get('exit')}, {result.get('seconds')} s\n\n"
        f"{result.get('stdout') or ''}\n\n--- stderr ---\n{result.get('stderr') or ''}\n",
        encoding="utf-8",
    )
    return p


def load_output_file(run_dir: pathlib.Path, qid: str, key: str) -> dict | None:
    p = run_dir / "outputs" / f"{qid}.{key}.txt"
    if not p.exists():
        return None
    text = p.read_text(encoding="utf-8", errors="replace")
    stdout, _, stderr = text.partition("\n--- stderr ---\n")
    return {"exit": 0, "seconds": None, "stdout": stdout, "stderr": stderr, "from_file": str(p)}


def attach_file_outputs(run_dir: pathlib.Path, rec: dict) -> dict:
    outs = rec.setdefault("outputs", {})
    for key in ("reference", "llm_baseline", "llm_kg"):
        if outs.get(key) and (outs[key].get("stdout") or outs[key].get("stderr")):
            continue
        f = load_output_file(run_dir, rec["id"], key)
        if f:
            outs[key] = f
    return rec


def rec_for_browser(rec: dict, *, slim_prompts: bool = False) -> dict:
    """Drop bulky subgraphs so the browser JSON stays parseable."""
    out = dict(rec)
    calls = []
    for c in rec.get("kg_calls") or []:
        cc = {k: v for k, v in c.items() if k != "subgraph"}
        sg = c.get("subgraph") or {}
        cc["subgraph_counts"] = {k: len(sg.get(k) or []) for k in
                                 ("concepts", "edges", "indicators", "rules", "contexts", "gaps")}
        calls.append(cc)
    out["kg_calls"] = calls
    if slim_prompts:
        out["stages"] = [{k: v for k, v in s.items() if k not in ("system", "prompt")}
                         for s in rec.get("stages") or []]
    return out


def ollama_args() -> argparse.Namespace:
    a = argparse.Namespace()
    a.backend = "ollama"
    a.model = os.environ.get("OLLAMA_MODEL", "qwen2.5:14b")
    a.ollama_url = os.environ.get("OLLAMA_URL", "http://100.102.70.41:11434")
    a.num_ctx = int(os.environ.get("OLLAMA_NUM_CTX", "16384"))
    a.context_tokens = a.num_ctx
    a.temperature = 0.0
    a.max_tokens = 4096
    a.plan_mode = os.environ.get("PLAN_MODE", "auto")
    a.max_queries = 5
    a.follow_up = True
    a.api_key_env = None
    a.base_url = None
    a.run_timeout = int(os.environ.get("RUN_TIMEOUT", "180"))
    a.repair_rounds = int(os.environ.get("REPAIR_ROUNDS", "2"))
    a.llm_timeout = int(os.environ.get("LLM_TIMEOUT", "300"))
    a.route_timeout = int(os.environ.get("ROUTE_TIMEOUT", "120"))
    a.declare_timeout = int(os.environ.get("DECLARE_TIMEOUT", "180"))
    a.judge = os.environ.get("JUDGE", "1") != "0"
    a.keep_alive = os.environ.get("OLLAMA_KEEP_ALIVE_REQUEST", "30m")
    return a


def persist_question(run_dir: pathlib.Path, rec: dict, meta: dict | None = None) -> pathlib.Path:
    run_dir.mkdir(parents=True, exist_ok=True)
    qid = rec["id"]
    (run_dir / f"{qid}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    write_markdown(rec, run_dir / f"{qid}.md")
    for k in ("code_baseline", "code_kg"):
        if rec.get(k):
            (run_dir / "code").mkdir(exist_ok=True)
            (run_dir / "code" / f"{qid}.{k.replace('code_', '')}.py").write_text(rec[k], encoding="utf-8")
    outs = rec.get("outputs") or {}
    note = outs.get("data") or ""
    for key in ("reference", "llm_baseline", "llm_kg"):
        if outs.get(key):
            write_output_file(run_dir, qid, key, outs[key], note)
    log_path = run_dir / "log.json"
    log = {"run": run_dir.name, "questions": []}
    if log_path.exists():
        try:
            log = json.loads(log_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    if meta:
        log.update(meta)
    qs = [q for q in log.get("questions") or [] if q.get("id") != qid]
    qs.append(rec_for_browser(rec, slim_prompts=True))
    log["questions"] = qs
    log_path.write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
    write_runs_index(run_dir.parent)
    return log_path


def write_runs_index(root: pathlib.Path) -> pathlib.Path | None:
    """runs/index.json: the run folders beside this one, so a static copy of the repository (no API server) can find
    the newest run and offer the others. One entry per folder with a log.json: name, model, note, started, updated
    (the log's modification time) and the number of questions."""
    runs = []
    for d in sorted(p for p in root.iterdir() if p.is_dir() and (p / "log.json").exists()):
        try:
            lg = json.loads((d / "log.json").read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        runs.append({"name": d.name, "model": lg.get("model"), "note": lg.get("note"), "started": lg.get("started"),
                     "updated": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime((d / "log.json").stat().st_mtime)),
                     "questions": len(lg.get("questions") or [])})
    try:
        out = root / "index.json"
        out.write_text(json.dumps({"_meta": {"note": "Written by kg_assist.py after each question; read by the browser "
                                                     "when no API server is running."}, "runs": runs}, indent=1), encoding="utf-8")
        return out
    except OSError:
        return None


def load_run_log(run_dir: pathlib.Path) -> dict:
    p = run_dir / "log.json"
    if not p.exists():
        return {"run": run_dir.name, "questions": []}
    log = json.loads(p.read_text(encoding="utf-8"))
    for q in log.get("questions") or []:
        attach_file_outputs(run_dir, q)
    return log


def list_run_dirs() -> list[pathlib.Path]:
    found: dict[str, pathlib.Path] = {}
    for root in (HERE / "runs", REPO / "runs"):
        if not root.exists():
            continue
        for p in root.iterdir():
            if p.is_dir() and ((p / "log.json").exists() or (p / "code").exists() or (p / "outputs").exists() or any(p.glob("*.json"))):
                prev = found.get(p.name)
                if prev is None or p.stat().st_mtime >= prev.stat().st_mtime:
                    found[p.name] = p
    return sorted(found.values(), key=lambda p: p.stat().st_mtime, reverse=True)


def resolve_run_dir(name: str) -> pathlib.Path | None:
    if not name or any(c in name for c in "/\\") or name in (".", ".."):
        return None
    cands = [HERE / "runs" / name, REPO / "runs" / name]
    existing = [p for p in cands if p.is_dir()]
    return max(existing, key=lambda p: p.stat().st_mtime) if existing else None


def _slim_checks(checks: dict | None) -> dict:
    out = {}
    for field, rounds in (checks or {}).items():
        rows = []
        for r in rounds or []:
            issues = r.get("issues") or []
            rows.append({
                "round": r.get("round"), "exit": r.get("exit"), "n_issues": len(issues), "note": r.get("note"),
                "categories": r.get("categories") or {},
                "issues": [{"kind": i.get("kind"), "category": i.get("category"), "name": i.get("name"),
                            "message": (i.get("message") or "")[:300], "line": i.get("line")} for i in issues],
            })
        out[field] = rows
    return out


def progress_of(rec: dict) -> dict:
    """Small record for the browser: stages, timings, retries. No prompts or code."""
    outs = rec.get("outputs") or {}
    def run_bit(key: str) -> dict | None:
        r = outs.get(key)
        if not r:
            return None
        return {"exit": r.get("exit"), "seconds": r.get("seconds")}
    calls = []
    for c in rec.get("kg_calls") or []:
        calls.append({
            "type": c.get("type"), "params": c.get("params"), "why": c.get("why"),
            "params_filled_by": c.get("params_filled_by"),
            "warnings": c.get("warnings") or [],
            "elements": (c.get("elements") or [])[:40],
            "note": (c.get("note") or "")[:1500],
        })
    ans = rec.get("answers") or {}
    return {
        "id": rec.get("id"), "question": rec.get("question"), "status": rec.get("status"),
        "phase": rec.get("phase"), "model": rec.get("model"), "plan_mode": rec.get("plan_mode"),
        "asked_at": rec.get("asked_at"), "error": rec.get("error"),
        "has_baseline": bool(rec.get("code_baseline")), "has_kg": bool(rec.get("code_kg")),
        "n_kg_calls": len(rec.get("kg_calls") or []),
        "kg_calls": calls,
        "clarification": (rec.get("clarification") or "")[:2000],
        "answers": {k: (v or "")[:2000] for k, v in ans.items() if v},
        "answer": (rec.get("answer") or "")[:2000],
        "stages": [{"stage": s.get("stage"), "seconds": s.get("seconds"), "at_s": s.get("at_s"), "ollama": s.get("ollama"),
                    "prompt_tokens_est": s.get("prompt_tokens_est"),
                    "response_tokens_est": s.get("response_tokens_est")} for s in rec.get("stages") or []],
        "checks": _slim_checks(rec.get("checks")),
        "route": rec.get("route"), "follow_up": rec.get("follow_up"), "answer_from": rec.get("answer_from"),
        "output_checks": rec.get("output_checks"), "timeouts": rec.get("timeouts"), "comparison": rec.get("comparison"),
        "outputs": {"llm_baseline": run_bit("llm_baseline"), "llm_kg": run_bit("llm_kg"),
                    "data": (outs.get("data") or "")[:400]},
    }


def scan_run_progress(run_dir: pathlib.Path) -> dict:
    """Combine log.json, per-question JSON, and code/output files so a refresh shows in-flight work."""
    log = load_run_log(run_dir) if (run_dir / "log.json").exists() else {"run": run_dir.name, "questions": []}
    by: dict[str, dict] = {}
    for q in log.get("questions") or []:
        by[q["id"]] = progress_of(q)
    for p in run_dir.glob("*.json"):
        if p.name == "log.json":
            continue
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if rec.get("id"):
            by[rec["id"]] = progress_of(rec)
    code_dir, out_dir = run_dir / "code", run_dir / "outputs"
    ids = set(by)
    if code_dir.exists():
        for p in code_dir.glob("*.py"):
            stem = p.name.replace(".baseline.py", "").replace(".kg.py", "")
            ids.add(stem)
    if out_dir.exists():
        for p in out_dir.glob("*.txt"):
            ids.add(p.name.split(".")[0])
    for qid in ids:
        row = by.setdefault(qid, {"id": qid, "status": "running", "phase": "starting", "stages": [], "checks": {},
                                  "has_baseline": False, "has_kg": False, "outputs": {}})
        if (code_dir / f"{qid}.baseline.py").exists():
            row["has_baseline"] = True
            if row.get("phase") in (None, "starting", "queued"):
                row["phase"] = "code_baseline_done"
        if (code_dir / f"{qid}.kg.py").exists():
            row["has_kg"] = True
            if (row.get("phase") or "").startswith("code_baseline") or row.get("phase") in ("plan", "kglens", "clarification"):
                row["phase"] = "code_kg_done"
        if (out_dir / f"{qid}.llm_baseline.txt").exists():
            row.setdefault("outputs", {})["llm_baseline"] = row.get("outputs", {}).get("llm_baseline") or {"exit": None}
        if (out_dir / f"{qid}.llm_kg.txt").exists():
            row.setdefault("outputs", {})["llm_kg"] = row.get("outputs", {}).get("llm_kg") or {"exit": None}
            if row.get("status") != "done":
                row["phase"] = row.get("phase") or "answer_llm_kg"
    questions = list(by.values())
    questions.sort(key=lambda q: q.get("id") or "")
    return {"run": run_dir.name, "model": log.get("model"), "note": log.get("note"),
            "started": log.get("started"), "questions": questions}


def ask_question(question: str, run_dir: pathlib.Path, *, qid: str | None = None, kg: KG | None = None,
                 args: argparse.Namespace | None = None, on_progress=None) -> dict:
    args = args or ollama_args()
    run_dir.mkdir(parents=True, exist_ok=True)
    kg = kg or KG(verbose=False)
    qid = qid or f"live_{uuid.uuid4().hex[:8]}"
    llm = LLM(args, run_dir)
    asked_at = time.strftime("%Y-%m-%d %H:%M:%S")
    meta = {"run": run_dir.name, "model": llm.name, "plan_mode": args.plan_mode, "started": asked_at}

    def progress(rec: dict) -> None:
        rec["asked_at"] = asked_at
        rec["model"] = llm.name
        persist_question(run_dir, rec, meta)
        if on_progress:
            on_progress(rec)

    stub = {"id": qid, "question": question, "model": llm.name, "stages": [], "kg_calls": [],
            "status": "started", "phase": "starting", "asked_at": asked_at}
    if getattr(args, "backend", None) == "ollama":       # load the model while the question is being prepared
        threading.Thread(target=warm_up, args=(args,), daemon=True).start()
    progress(stub)
    rec = run_question(kg, llm, {"id": qid, "query": question}, args, run_dir, on_progress=progress)
    rec["asked_at"] = asked_at
    rec["model"] = llm.name
    persist_question(run_dir, rec, meta)
    return rec


def script_path_for(run_dir: pathlib.Path, qid: str, key: str) -> pathlib.Path | None:
    if key == "reference":
        p = EX / qid / "kg_guided.py"
        p = p if p.exists() else EX / qid / "reference.py"
        return p if p.exists() else None
    name = "baseline" if key == "llm_baseline" else "kg"
    p = run_dir / "code" / f"{qid}.{name}.py"
    return p if p.exists() else None


def rerun_script(run_dir: pathlib.Path, rec: dict, key: str, timeout: int = 180) -> dict:
    path = script_path_for(run_dir, rec["id"], key)
    if path is None:
        src = rec.get("code_kg" if key == "llm_kg" else "code_baseline") if key != "reference" else None
        if not src:
            return {"exit": "missing", "seconds": 0, "stdout": "", "stderr": f"no script for {key}"}
        path = run_dir / "code" / f"{rec['id']}.{key}.py"
        path.parent.mkdir(exist_ok=True)
        path.write_text(src, encoding="utf-8")
    result = run_script(path.read_text(encoding="utf-8"), path, timeout)
    rec.setdefault("outputs", {})
    rec["outputs"][key] = result
    rec["outputs"].setdefault("data", "core-seft tables for the cached tehsils; other places are stand-ins.")
    write_output_file(run_dir, rec["id"], key, result, rec["outputs"].get("data", ""))
    persist_question(run_dir, rec)
    return result


# ---------------------------------------------------------------------------- parsing
def parse_json(text: str) -> dict | None:
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.S)
    for cand in (t, *re.findall(r"\{.*\}", t, flags=re.S)):
        try:
            v = json.loads(cand)
            return v if isinstance(v, dict) else {"queries": v} if isinstance(v, list) else None
        except json.JSONDecodeError:
            continue
    return None


def extract_code(text: str) -> str:
    m = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, flags=re.S)
    return max(m, key=len).strip() + "\n" if m else text


KEYWORD_TYPES = [
    (r"\b(why|explain|what happened|cause|reason|drivers?)\b", ["enumerate_causes", "describe_contexts"]),
    (r"\b(relationship|relation|affect|influence|impact of|link|associated|show better|show worse)\b", ["explain_link", "find_confounders"]),
    (r"\b(prioriti[sz]e|which .* (need|should)|most stressed|stress|vulnerab|health|briefing|situation)\b", ["list_conditions", "describe_condition"]),
    (r"\b(similar|comparable|like the)\b", ["enumerate_causes", "describe_contexts"]),
    (r"\b(what happens|consequence|effects? of|outcomes?)\b", ["enumerate_outcomes"]),
    (r"\b(measure|indicator|track|monitor)\b", ["how_to_measure"]),
]


def keyword_plan(question: str) -> list[dict]:
    q = question.lower()
    types: list[str] = []
    for pat, ts in KEYWORD_TYPES:
        if re.search(pat, q):
            types += [t for t in ts if t not in types]
    return [{"type": t, "why": "keyword match"} for t in (types or ["find_concepts", "enumerate_causes"])][:4]


# ---------------------------------------------------------------------------- one question
def run_question(kg: KG, llm: LLM, q: dict, args: argparse.Namespace, run_dir: pathlib.Path,
                 on_progress=None) -> dict:
    """route -> (KG note) -> (declare -> code -> check and repair -> run) -> answers.

    kg_only      KG plan and note; answers without the KG (direct) and from the note. No code.
    data_only    one script, without the KG.
    kg_and_data  scripts without and with the KG note.
    out_of_scope / needs_place   a message; nothing else runs."""
    qid, question = q["id"], q["query"]
    rec: dict[str, Any] = {"id": qid, "question": question, "model": llm.name, "stages": [], "kg_calls": [],
                           "status": "running", "phase": "starting", "outputs": {}, "answers": {}, "timeouts": []}
    if q.get("expected"):
        rec["expected"] = q["expected"]
    ctx = args.context_tokens
    t_start = time.time()                                 # stage start times are logged from here (at_s)
    timeout = getattr(args, "run_timeout", 180)
    limit = int(ctx * 0.82) - 2500             # room for the reply; the server's own count is the hard limit
    notes: list[str] = []
    rec["budget"] = {"context_tokens": ctx, "prompt_limit": limit, "notes": notes}

    def progress(phase: str) -> None:
        rec["phase"] = phase
        rec["status"] = "running"
        if on_progress:
            on_progress(rec)

    def call(stage: str, system: str, user: str, json_mode: bool = False, schema: dict | None = None,
             timeout: int | None = None, max_tokens: int | None = None) -> str:
        t0 = time.time()
        entry = {"stage": stage, "system": system, "prompt": user, "prompt_tokens_est": (len(system) + len(user)) // TOK,
                 "at_s": round(t0 - t_start, 1)}
        rec["stages"].append(entry)
        try:
            out = llm(f"{qid}.{stage}", system, user, json_mode, schema, timeout=timeout, max_tokens=max_tokens)
        except StageTimeout as e:
            entry.update(error=str(e), seconds=round(time.time() - t0, 1))
            rec["timeouts"].append({"stage": stage, "error": str(e)})
            raise
        entry.update(response=out, seconds=round(time.time() - t0, 1), response_tokens_est=len(out) // TOK)
        if getattr(llm, "last_timing", None):
            entry["ollama"] = llm.last_timing
            llm.last_timing = None
        return out

    def finish(status: str = "done") -> dict:
        ref = coredata_ref(qid)
        if ref and getattr(args, "reference", True) and (rec.get("outputs", {}).get("llm_baseline") or rec.get("answers")) \
                and "reference" not in rec["outputs"]:
            progress("run_reference")                     # the example's reference script, for the browser's comparison
            r = codecheck.run(ref.read_text(encoding="utf-8"), run_dir / "code" / f"{qid}.reference.py", timeout)
            rec["outputs"]["reference"] = r
            write_output_file(run_dir, qid, "reference", r, f"{ref.parent.name}/{ref.name}")
        if rec.get("answers") and not rec.get("pending"):
            progress("compare")                          # the two answers side by side: measured, and judged blind
            judge_call = None
            if getattr(args, "judge", True):
                def judge_call(key, system, user, **kw):
                    return call("judge", system, user, schema=kw.get("schema"), max_tokens=kw.get("max_tokens"),
                                timeout=getattr(args, "llm_timeout", 300))
            rec["comparison"] = compare_answers.compare_record(rec, judge_call)
        rec["status"] = "pending" if rec.get("pending") else status
        rec["phase"] = rec["status"]
        return rec

    # 1. route: what the question needs, and its places
    progress("route")
    raw_route = None
    try:
        raw = call("route", router.ROUTE_SYSTEM, router.route_prompt(kg, question), json_mode=True, schema=router.route_schema(),
                   timeout=args.route_timeout, max_tokens=500)
        raw_route = parse_json(raw)
        rec["stages"][-1]["parsed"] = raw_route
    except Pending as p:
        rec.setdefault("pending", []).append(str(p))
        return finish()
    except StageTimeout:
        pass
    decision = router.decide(raw_route, question)
    rec["route"] = {k: v for k, v in decision.items() if k != "env"}
    kind = decision["kind"]
    if kind in ("out_of_scope", "needs_place"):
        rec["answer"] = decision["message"]
        rec["answer_from"] = "route"
        return finish(kind)
    places = [p["named"] for p in decision["places"] if p.get("resolved")]
    env = {"COREDATA_PLACES": json.dumps(decision["env"], default=list)} if decision["env"] else {}
    codecheck.coredata._RESOLVED.clear()                 # stand-ins are per question
    for name, res in decision["env"].items():
        codecheck.coredata.register_place(name, {**res, "used": [tuple(u) for u in res["used"]]})
    places_txt = router.places_text(decision) if places else ""
    rec["outputs"]["data"] = "; ".join(p.get("note") or f"{p['named']}: cached data" for p in decision["places"]) or "no data used"

    def generate(kind_: str, clar_versions: list[str] | None) -> None:
        """declare -> code -> check and repair; the last dry run is the script's output."""
        field, key = f"code_{kind_}", f"llm_{kind_}"
        progress(f"declare_{kind_}")
        decl = None
        try:
            raw = call(f"declare_{kind_}", DECLARE_SYSTEM, declare_prompt(question, clar_versions, places_txt, limit, notes),
                       json_mode=True, schema=declare_schema(places=places), timeout=args.declare_timeout, max_tokens=700)
            decl = check_declaration(parse_json(raw), places)
            rec.setdefault("declarations", {})[kind_] = decl
            rec["stages"][-1]["parsed"] = decl
        except Pending as p:
            rec.setdefault("pending", []).append(str(p))
        except StageTimeout:
            rec.setdefault("declarations", {})[kind_] = {"skipped": "timeout"}
        progress(f"code_{kind_}")

        def regenerate(stage: str, avoid: str) -> str:
            return call(stage, CODE_SYSTEM, code_prompt(question, clar_versions, decl, places_txt, limit, notes, avoid=avoid),
                        max_tokens=CODE_MAX_TOKENS)
        try:
            rec[field] = extract_code(call(field, CODE_SYSTEM, code_prompt(question, clar_versions, decl, places_txt, limit, notes),
                                           max_tokens=CODE_MAX_TOKENS))
        except Pending as p:
            rec.setdefault("pending", []).append(str(p))
            return
        except StageTimeout:
            return
        progress(f"check_{kind_}")
        result = check_and_repair(call, rec, field, question, run_dir, timeout, rounds=getattr(args, "repair_rounds", 2),
                                  decl=decl, places_txt=places_txt, places=places, env=env, regenerate=regenerate)
        if result:
            rec["outputs"][key] = result
            write_output_file(run_dir, qid, key, result, rec["outputs"]["data"])
            rec.setdefault("output_checks", {})[key] = output_check(rec, key, qid)
        progress(f"run_{key}")

    # 2. baseline code (no KG): for data questions
    if kind in ("data_only", "kg_and_data"):
        generate("baseline", None)
    if kind == "data_only":
        answer_scripts(rec, call, progress, question, None, decision)
        return finish()

    # 3. KG: plan, queries, note
    clar_versions = kg_note(kg, rec, call, progress, question, args)
    if clar_versions is None:
        return finish()
    clar = clar_versions[0]

    if kind == "kg_only":
        for key, system, prompt in (("llm_baseline", DIRECT_SYSTEM, f"Question:\n{question}\n\n{missing_text(decision)}\nAnswer in at most 400 words."),
                                    ("llm_kg", KG_ANSWER_SYSTEM, kg_answer_prompt(question, clar, decision))):
            try:
                rec["answers"][key] = call(f"answer_{key}", system, prompt.strip())
                progress("answer_" + key)
            except Pending as p:
                rec.setdefault("pending", []).append(str(p))
            except StageTimeout:
                pass
        rec["answer"] = rec["answers"].get("llm_kg") or rec["answers"].get("llm_baseline")
        rec["answer_from"] = "llm_kg" if rec["answers"].get("llm_kg") else ("llm_baseline" if rec["answers"].get("llm_baseline") else None)
        if decision.get("examples"):
            rec["follow_up"] = f"Run this on data for a place like {', '.join(decision['examples'])}?"
        elif decision.get("follow_up"):                  # a data question with no place: answered from the KG for now
            rec["follow_up"] = decision["follow_up"]
        return finish()

    # 4. KG-guided code
    generate("kg", clar_versions)
    answer_scripts(rec, call, progress, question, clar, decision)
    return finish()


def kg_note(kg: KG, rec: dict, call, progress, question: str, args) -> list[str] | None:
    """Plan KGLens queries, run them, and compose the note in three sizes (full, half, quarter of the budget)."""
    mode = args.plan_mode
    full_len = (len(PLAN_SYSTEM) + len(plan_prompt(kg, question, "full"))) // TOK
    types_len = (len(PLAN_SYSTEM) + len(plan_prompt(kg, question, "types"))) // TOK
    if mode == "auto":
        budget = 0.6 * args.context_tokens
        mode = "full" if full_len <= budget else "types" if types_len <= budget else "match"
    rec["plan_mode"] = mode
    rec["plan_prompt_tokens_est"] = {"full": full_len, "types": types_len}
    progress("plan")
    queries: list[dict] = []
    if mode in ("full", "types"):
        try:
            raw = call("plan", PLAN_SYSTEM, plan_prompt(kg, question, mode), json_mode=True, max_tokens=800)
            parsed = parse_json(raw)
            rec["stages"][-1]["parsed"] = parsed
            queries = list((parsed or {}).get("queries") or [])
        except Pending as p:
            rec.setdefault("pending", []).append(str(p))
            return None
        except StageTimeout:
            queries = []
        if not queries:
            rec["plan_fallback"] = "LLM plan could not be parsed, was empty or timed out; keyword plan used"
            mode = "match"
    if mode == "match":
        queries = keyword_plan(question)
        rec["stages"].append({"stage": "plan", "system": "", "prompt": "(no LLM: keyword plan)", "response": json.dumps({"queries": queries}),
                              "parsed": {"queries": queries}})
    answers = []
    for i, qq in enumerate(queries[: args.max_queries]):
        qtype = str(qq.get("type", "")).strip()
        params = qq.get("params")
        filled = False
        if not params:
            params = heuristic_params(kg, qtype, question)
            filled = True
        a = ask(kg, {"type": qtype, "params": params})
        answers.append(a)
        rec["kg_calls"].append({"n": i + 1, "type": a.type, "params": params, "params_filled_by": "string matching" if filled else "LLM",
                                "why": qq.get("why"), "resolved": a.resolved, "warnings": a.warnings, "note": a.note,
                                "elements": a.element_ids(), "subgraph": {"concepts": a.concepts, "edges": a.edges, "indicators": a.indicators,
                                                                          "rules": a.rules, "contexts": a.contexts, "gaps": a.gaps}})
        progress("kglens")
    if args.follow_up and any(a.type == "list_conditions" for a in answers) and not any(a.type == "describe_condition" for a in answers):
        for r in [r for a in answers if a.type == "list_conditions" for r in a.rules][:2]:
            a = ask(kg, {"type": "describe_condition", "params": {"condition": r["id"]}})
            answers.append(a)
            rec["kg_calls"].append({"n": len(rec["kg_calls"]) + 1, "type": a.type, "params": {"condition": r["id"]},
                                    "params_filled_by": "script follow-up", "why": "describe a listed condition", "resolved": a.resolved,
                                    "warnings": a.warnings, "note": a.note, "elements": a.element_ids(),
                                    "subgraph": {"concepts": a.concepts, "edges": a.edges, "indicators": a.indicators, "rules": a.rules,
                                                 "contexts": a.contexts, "gaps": a.gaps}})
    max_chars = int(args.context_tokens * TOK_BUDGET * 0.3)
    versions = [compose_clarification(kg, question, answers, max_chars=int(max_chars * f)) for f in (1.0, 0.5, 0.25)]
    rec["clarification"] = versions[0]
    rec["clarification_tokens_est"] = len(versions[0]) // TOK
    progress("clarification")
    return versions


def answer_scripts(rec: dict, call, progress, question: str, clar: str | None, decision: dict) -> None:
    """Answer the original question from each script's output."""
    if rec.get("pending"):
        return
    for key in ("llm_baseline", "llm_kg"):
        run = rec.get("outputs", {}).get(key)
        if not run:
            continue
        try:
            rec["answers"][key] = call(f"answer_{key}", ANSWER_SYSTEM,
                                       answer_prompt(question, key, run, clar if key == "llm_kg" else None, decision,
                                                     code=rec.get("code_" + key.replace("llm_", ""))))
            progress("answer_" + key)
        except Pending as p:
            rec.setdefault("pending", []).append(str(p))
        except StageTimeout:
            pass
    rec["answer"] = rec["answers"].get("llm_kg") or rec["answers"].get("llm_baseline")
    rec["answer_from"] = "llm_kg" if rec["answers"].get("llm_kg") else ("llm_baseline" if rec["answers"].get("llm_baseline") else None)


def write_markdown(rec: dict, path: pathlib.Path) -> None:
    r = rec.get("route") or {}
    L = [f"# {rec['id']}: {rec['question']}", "", f"Model: {rec['model']} · route: {r.get('kind')} ({r.get('scope')}) · "
         f"plan mode: {rec.get('plan_mode')} · status: {rec['status']}", ""]
    if r:
        L += ["Places: " + ("; ".join(p.get("note") or p["named"] for p in r.get("places") or []) or "none")
              + (f" · examples: {', '.join(r['examples'])}" if r.get("examples") else "")
              + (f" · missing: {'; '.join(map(str, r['missing']))}" if r.get("missing") else ""), ""]
    for s in rec.get("stages") or []:
        L += [f"## Stage: {s['stage']}", "", "### System prompt", "", "```text", s.get("system", ""), "```", "", "### Prompt", "", "````text", s.get("prompt", ""), "````", ""]
        if "response" in s:
            L += ["### Response", "", "````text", s["response"], "````", ""]
    for c in rec.get("kg_calls", []):
        L += [f"## KGLens call {c['n']}: {c['type']}", "", f"Parameters ({c['params_filled_by']}): `{json.dumps(c['params'], ensure_ascii=False)}`", "", c["note"], ""]
    if rec.get("clarification"):
        L += ["## Clarification sent with the KG-guided prompt", "", rec["clarification"], ""]
    answers = rec.get("answers") or {}
    if answers.get("llm_baseline"):
        L += ["## Answer from LLM, no KG", "", answers["llm_baseline"], ""]
    if answers.get("llm_kg"):
        L += ["## Answer from LLM, with KG", "", answers["llm_kg"], ""]
    elif rec.get("answer"):
        L += ["## Answer to the original question", "", f"From `{rec.get('answer_from')}` stdout.", "", rec["answer"], ""]
    path.write_text("\n".join(L), encoding="utf-8")


def parse_cli(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=["ollama", "anthropic", "openai", "files"], default="files")
    ap.add_argument("--model", default=os.environ.get("OLLAMA_MODEL"))
    ap.add_argument("--api-key-env", default=None, help="name of the environment variable holding the API key")
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--ollama-url", default=os.environ.get("OLLAMA_URL", "http://localhost:11434"))
    ap.add_argument("--num-ctx", type=int, default=16384, help="Ollama context window to request")
    ap.add_argument("--context-tokens", type=int, default=None, help="the model's context window (default: --num-ctx for Ollama, else 100000)")
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--plan-mode", choices=["auto", "full", "types", "match"], default="auto")
    ap.add_argument("--max-queries", type=int, default=5)
    ap.add_argument("--no-follow-up", dest="follow_up", action="store_false")
    ap.add_argument("--questions", default=None, help="JSON list of {id, query}; default: the examples' queries")
    ap.add_argument("--ids", default=None, help="comma-separated question ids to run")
    ap.add_argument("--out", default=None, help="run directory (default runs/<backend>-<model>)")
    ap.add_argument("--note", default="", help="a line describing the run, shown in the log and the browser")
    ap.add_argument("--run-timeout", type=int, default=180, help="seconds allowed for each generated script")
    ap.add_argument("--repair-rounds", type=int, default=2, help="repair rounds after the code check (0 = check only)")
    ap.add_argument("--llm-timeout", type=int, default=300, help="seconds allowed for one model call")
    ap.add_argument("--no-reference", dest="reference", action="store_false", help="do not run the example's reference script")
    ap.add_argument("--route-timeout", type=int, default=120, help="seconds allowed for the routing call (then a fallback route)")
    ap.add_argument("--declare-timeout", type=int, default=180, help="seconds allowed for the declaration (then it is skipped)")
    ap.add_argument("--examples", choices=["priority", "all"], default=os.environ.get("EXAMPLES", "priority"),
                    help="which examples: the priority list (example.json priority: true) or all of them "
                         "(default: EXAMPLES in the environment or .env, else priority)")
    ap.add_argument("--no-judge", dest="judge", action="store_false",
                    help="compare the two answers by measurement only, without the blind LLM judge")
    ap.add_argument("--set", dest="qset", choices=["all", "examples", "tests"], default="all",
                    help="questions: the examples, the routing test questions, or both")
    args = ap.parse_args(argv)
    if args.context_tokens is None:
        args.context_tokens = args.num_ctx if args.backend == "ollama" else 100000
    return args


def load_questions(args: argparse.Namespace) -> list[dict]:
    if args.questions:
        qs = json.loads(pathlib.Path(args.questions).read_text())
    else:
        qs = []
        if getattr(args, "qset", "all") in ("all", "examples"):
            for p in sorted(EX.glob("*/example.json")):
                e = json.loads(p.read_text(encoding="utf-8"))
                if getattr(args, "examples", "priority") == "priority" and not e.get("priority", True):
                    continue
                qs.append({"id": e["id"], "query": e["query"], "expected": {"route": e.get("route", "kg_and_data")}})
        if getattr(args, "qset", "all") in ("all", "tests") and (EX / "test_questions.json").exists():
            qs += json.loads((EX / "test_questions.json").read_text(encoding="utf-8"))["questions"]
    if args.ids:
        want = {x.strip().lower() for x in args.ids.split(",")}
        qs = [q for q in qs if q["id"].lower() in want]
    return qs


def run_batch(args: argparse.Namespace, kg: KG | None = None) -> pathlib.Path:
    qs = load_questions(args)
    run_dir = pathlib.Path(args.out or HERE / "runs" / f"{args.backend}-{(args.model or 'manual').replace(':', '_').replace('/', '_')}")
    run_dir.mkdir(parents=True, exist_ok=True)
    kg = kg or KG(verbose=False)
    llm = LLM(args, run_dir)
    meta = {"run": run_dir.name, "model": llm.name, "plan_mode": args.plan_mode, "context_tokens": args.context_tokens,
            "started": time.strftime("%Y-%m-%d %H:%M:%S"), "note": args.note, "kg_query_types": [c["type"] for c in CATALOG]}
    def progress(rec: dict) -> None:
        persist_question(run_dir, rec, meta)

    for q in qs:
        print(f"[{q['id']}] {q['query'][:90]}", flush=True)
        rec = run_question(kg, llm, q, args, run_dir, on_progress=progress)
        persist_question(run_dir, rec, meta)
        exp = (q.get("expected") or {}).get("route")
        got = (rec.get("route") or {}).get("kind")
        print(f"   route {got}" + (f" (expected {exp})" if exp and exp != got else "") + f"; status {rec['status']}; plan {rec.get('plan_mode')}; {len(rec['kg_calls'])} KGLens calls; "
              f"clarification ~{rec.get('clarification_tokens_est', 0)} tokens" + (f"; waiting for {len(rec['pending'])} responses" if rec.get("pending") else ""), flush=True)
    log = load_run_log(run_dir)
    pend = sum(len(r.get("pending", [])) for r in log.get("questions") or [])
    print(f"log: {run_dir / 'log.json'}" + (f"  ({pend} responses pending in {run_dir / 'llm'})" if pend else ""))
    return run_dir


def main(argv: list[str] | None = None) -> None:
    run_batch(parse_cli(argv))


if __name__ == "__main__":
    main()
