#!/usr/bin/env python3
"""KG-assisted code generation: an LLM plans KGLens queries, KGLens answers them, and an LLM
writes core-seft Session.data() analysis code twice, without and with the KG's answer as clarification.

    question ──▶ [LLM: plan]  JSON list of KGLens queries (or only their types)
             ──▶ [KGLens]     answers: notes, subgraph JSON  ──▶ clarification (Markdown)
             ──▶ [LLM: code]  core-seft code without clarification   (baseline)
             ──▶ [LLM: code]  core-seft code with clarification      (KG-guided)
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
import subprocess
import sys
import time
import uuid
import urllib.request
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
EX = HERE.parent
REPO = EX.parent
sys.path.insert(0, str(EX))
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
from coredata import FORBIDDEN, audit_script, catalog_text as names_catalog_text  # noqa: E402

TOK = 4  # characters per token, for estimates


# ---------------------------------------------------------------------------- LLM backends
class Pending(Exception):
    """A files-backend response has not been written yet."""


class LLM:
    def __init__(self, args: argparse.Namespace, run_dir: pathlib.Path):
        self.a, self.run_dir = args, run_dir
        self.name = f"{args.backend}:{args.model or 'manual'}"

    def __call__(self, key: str, system: str, user: str, json_mode: bool = False) -> str:
        b = self.a.backend
        if b == "files":
            return self._files(key, system, user)
        if b == "ollama":
            body = {"model": self.a.model, "stream": False, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                    "options": {"temperature": self.a.temperature, "num_ctx": self.a.num_ctx}}
            if json_mode:
                body["format"] = "json"
            out = _post(f"{self.a.ollama_url.rstrip('/')}/api/chat", body, {})
            return out["message"]["content"]
        if b == "anthropic":
            key_ = os.environ.get(self.a.api_key_env or "ANTHROPIC_API_KEY", "")
            body = {"model": self.a.model, "max_tokens": self.a.max_tokens, "temperature": self.a.temperature, "system": system,
                    "messages": [{"role": "user", "content": user}]}
            out = _post(self.a.base_url or "https://api.anthropic.com/v1/messages", body,
                        {"x-api-key": key_, "anthropic-version": "2023-06-01"})
            return "".join(c.get("text", "") for c in out["content"])
        if b == "openai":
            key_ = os.environ.get(self.a.api_key_env or "OPENAI_API_KEY", "")
            body = {"model": self.a.model, "temperature": self.a.temperature, "max_tokens": self.a.max_tokens,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
            if json_mode:
                body["response_format"] = {"type": "json_object"}
            out = _post(f"{(self.a.base_url or 'https://api.openai.com/v1').rstrip('/')}/chat/completions", body,
                        {"Authorization": f"Bearer {key_}"})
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


def _post(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"content-type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())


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


CODE_SYSTEM = ("You are an expert Python data analyst who writes code with coredata (core-seft) and Polars. "
               "Write one complete, runnable Python script. Do not import core_lens. "
               "Use only names in the column map. Call coredata.need(df, *names) before using them — if a name is "
               "wrong, the script must fail with the mapped name, not skip the variable. "
               "Snapshot: ctx_aquifer/ctx_canal/ctx_rainfall (hard_rock, alluvium, no_canal, canal_present, semi_arid), "
               "soge_class not class_name, n_canals not canal_n, never pl.col('rainfall'). "
               "Named year: mws_year_table() and drought.moderate / hydro.precipitation "
               "(SEFT expr names), filter pl.col('year') == YYYY. Never put hydro.* or year on mws_table(). "
               "Start with comments listing every column and class you use "
               "(# columns_snapshot: … / # columns_year: … / # classes: ctx_aquifer=hard_rock|alluvium). "
               "State stand-ins. Print the answer for a domain expert.")


def code_prompt(question: str, clarification: str | None, data_root: str = "CORE_SEFT_DATA") -> str:
    api = (HERE / "coreseft_api.md").read_text(encoding="utf-8")
    cols = (HERE / "coreseft_columns.md").read_text(encoding="utf-8")
    parts = [api, cols, f"Data directory: env {data_root} or coredata.DEFAULT_DATA. Use fetch=False."]
    if clarification:
        parts.append(clarification)
        parts.append("Use the grounded clarification above to decide what to compute, where (which contexts) and what result "
                     "to expect. Cite the KG ids (edges like e006, indicators like dg_share) in comments where the code relies on them. "
                     "Where the clarification says something cannot be measured, say so in the output instead of substituting silently.")
    parts.append(
        "Places named in the question that are not among the example tehsils (Godda: Basantrai, "
        "Mahagama, Pathargama, Sundarpahari; Pune: Baramati, Bhor, Daund) must be analysed as "
        "stand-ins via coredata.for_place (Krishna/Nashik → Pune; Godavari/Barmer/Luni → Godda). "
        "Print the stand-in note. Do not fetch other tehsils. "
        "coredata.need() on every column you use. Forbidden: "
        + ", ".join(f"{k} ({v})" for k, v in FORBIDDEN.items())
        + ". Also forbidden: hydro.* on mws_table(), silently dropping fields. "
        "Rainfall *regime* is ctx_rainfall (semi_arid|dry_subhumid|humid); millimetres on the snapshot are precip_mean."
    )
    parts.append(names_catalog_text())
    parts.append(f"Question: {question}")
    parts.append("Return the script in a single ```python code block, followed by at most five lines on how to read its output.")
    return "\n\n".join(parts)


def repair_prompt(question: str, code: str, issues: list[dict]) -> str:
    lines = [f"{i['name']}: {i['hint']}" for i in issues]
    return (
        "This script uses names or classes that do not exist on the table it builds.\n"
        "Fix only those names. Keep the same analysis. Import polars as pl. Use with_columns not with_column.\n"
        "Put hydro.* / drought.* / year only on mws_year_table(); snapshot uses precip_mean, dg_mean, dr_modsev_mean, ctx_*.\n"
        "Start with # columns_snapshot / # columns_year / # classes comments.\n\n"
        "Invalid names:\n- " + "\n- ".join(lines) + "\n\n"
        f"Question: {question}\n\nCurrent script:\n```python\n{code}\n```\n"
        "Return the full corrected script in one ```python block."
    )


def maybe_repair_code(call, rec: dict, field: str, question: str) -> str:
    src = rec.get(field) or ""
    issues = audit_script(src)
    rec.setdefault("name_audit", {})[field] = issues
    if not issues:
        return src
    try:
        fixed = extract_code(call(f"repair_{field}", CODE_SYSTEM, repair_prompt(question, src, issues)))
        rec["name_audit"][field + "_repaired"] = audit_script(fixed)
        rec[field] = fixed
        return fixed
    except Pending as p:
        rec.setdefault("pending", []).append(str(p))
        return src


ANSWER_SYSTEM = (
    "You answer a domain expert's question about Indian micro-watersheds. You are given the printed "
    "output of an analysis script that ran on CoRE Stack data for a few example tehsils (Godda in "
    "Jharkhand and/or Pune in Maharashtra). Those tehsils are stand-ins when the question names a "
    "basin or district that is not in the cache. Write a direct answer to the original question from "
    "that output. Say clearly when the numbers are from a stand-in. Do not invent figures that are "
    "not in the output. If the script failed, say so and what can still be inferred from the KG note. "
    "If stdout reports snapshot indicators (e.g. dr_modsev_mean) instead of a named year, answer with those "
    "numbers and state the year cannot be isolated in Session.data()."
)


def answer_prompt(question: str, script_kind: str, run: dict, clarification: str | None) -> str:
    cap = 12000
    out = (run.get("stdout") or "")[:cap]
    err = (run.get("stderr") or "")[-2000:]
    parts = [
        f"Original question:\n{question}",
        f"Script that was run: {script_kind} (exit {run.get('exit')}, {run.get('seconds')} s).",
        "Stdout:\n" + (out or "(empty)"),
    ]
    if err.strip():
        parts.append("Stderr:\n" + err)
    if clarification:
        parts.append("KG clarification (for interpretation only; do not contradict the stdout numbers):\n" + clarification[:4000])
    parts.append("Write the answer in at most 400 words.")
    return "\n\n".join(parts)


def run_script(code: str, path: pathlib.Path, timeout: int = 180) -> dict:
    path = pathlib.Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(code, encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8",
           "PYTHONPATH": str(EX) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, str(path)], cwd=str(EX), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=env)
        return {"exit": p.returncode, "seconds": round(time.time() - t0, 1),
                "stdout": p.stdout or "", "stderr": (p.stderr or "")[-6000:]}
    except subprocess.TimeoutExpired:
        return {"exit": "timeout", "seconds": timeout, "stdout": "", "stderr": f"killed after {timeout} s"}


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
    qs.append(rec_for_browser(rec))
    log["questions"] = qs
    log_path.write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
    return log_path


def load_run_log(run_dir: pathlib.Path) -> dict:
    p = run_dir / "log.json"
    if not p.exists():
        return {"run": run_dir.name, "questions": []}
    log = json.loads(p.read_text(encoding="utf-8"))
    for q in log.get("questions") or []:
        attach_file_outputs(run_dir, q)
    return log


def list_run_dirs() -> list[pathlib.Path]:
    root = HERE / "runs"
    if not root.exists():
        return []
    return sorted(
        [p for p in root.iterdir() if p.is_dir() and ((p / "log.json").exists() or (p / "code").exists())],
        key=lambda p: p.stat().st_mtime, reverse=True,
    )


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
    progress(stub)
    rec = run_question(kg, llm, {"id": qid, "query": question}, args, run_dir, on_progress=progress)
    rec["asked_at"] = asked_at
    rec["model"] = llm.name
    persist_question(run_dir, rec, meta)
    return rec


def script_path_for(run_dir: pathlib.Path, qid: str, key: str) -> pathlib.Path | None:
    if key == "reference":
        p = EX / qid / "kg_guided.py"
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
    rec["outputs"].setdefault("data", "core-seft Session.data() on example tehsils; fetch=False.")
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
    qid, question = q["id"], q["query"]
    rec: dict[str, Any] = {"id": qid, "question": question, "model": llm.name, "stages": [], "kg_calls": [],
                           "status": "running", "phase": "starting"}

    def progress(phase: str) -> None:
        rec["phase"] = phase
        rec["status"] = "running"
        if on_progress:
            on_progress(rec)

    def call(stage: str, system: str, user: str, json_mode: bool = False) -> str:
        t0 = time.time()
        entry = {"stage": stage, "system": system, "prompt": user, "prompt_tokens_est": (len(system) + len(user)) // TOK}
        rec["stages"].append(entry)
        out = llm(f"{qid}.{stage}", system, user, json_mode)
        entry.update(response=out, seconds=round(time.time() - t0, 1), response_tokens_est=len(out) // TOK)
        return out

    # 1. baseline code: does not depend on the KG, so it is requested first
    progress("code_baseline")
    base_prompt = code_prompt(question, None)
    try:
        rec["code_baseline"] = extract_code(call("code_baseline", CODE_SYSTEM, base_prompt))
        maybe_repair_code(call, rec, "code_baseline", question)
        progress("code_baseline_done")
    except Pending as p:
        rec.setdefault("pending", []).append(str(p))

    # 2. plan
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
            raw = call("plan", PLAN_SYSTEM, plan_prompt(kg, question, mode), json_mode=True)
        except Pending as p:
            rec.setdefault("pending", []).append(str(p))
            rec["status"] = "pending"
            return rec
        parsed = parse_json(raw)
        rec["stages"][-1]["parsed"] = parsed
        queries = list((parsed or {}).get("queries") or [])
        if not queries:
            rec["plan_fallback"] = "LLM plan could not be parsed or was empty; keyword plan used"
            mode = "match"
    if mode == "match":
        queries = keyword_plan(question)
        rec["stages"].append({"stage": "plan", "system": "", "prompt": "(no LLM: keyword plan)", "response": json.dumps({"queries": queries}),
                              "parsed": {"queries": queries}})

    # 3. execute the queries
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
    # follow-up: a condition listing without any description gets the top two described (script-added)
    if args.follow_up and any(a.type == "list_conditions" for a in answers) and not any(a.type == "describe_condition" for a in answers):
        for r in [r for a in answers if a.type == "list_conditions" for r in a.rules][:2]:
            a = ask(kg, {"type": "describe_condition", "params": {"condition": r["id"]}})
            answers.append(a)
            rec["kg_calls"].append({"n": len(rec["kg_calls"]) + 1, "type": a.type, "params": {"condition": r["id"]},
                                    "params_filled_by": "script follow-up", "why": "describe a listed condition", "resolved": a.resolved,
                                    "warnings": a.warnings, "note": a.note, "elements": a.element_ids(),
                                    "subgraph": {"concepts": a.concepts, "edges": a.edges, "indicators": a.indicators, "rules": a.rules,
                                                 "contexts": a.contexts, "gaps": a.gaps}})
    max_chars = int(args.context_tokens * TOK * 0.45)
    clar = compose_clarification(kg, question, answers, max_chars=max_chars)
    rec["clarification"] = clar
    rec["clarification_tokens_est"] = len(clar) // TOK
    progress("clarification")

    # 4. KG-guided code
    progress("code_kg")
    try:
        rec["code_kg"] = extract_code(call("code_kg", CODE_SYSTEM, code_prompt(question, clar)))
        maybe_repair_code(call, rec, "code_kg", question)
        progress("code_kg_done")
    except Pending as p:
        rec.setdefault("pending", []).append(str(p))

    # 5. Run generated code on example-tehsil stand-ins and answer the original question
    rec.setdefault("outputs", {})
    rec["outputs"]["data"] = ("SEFT example tehsils only (Godda: Basantrai, Mahagama, Pathargama, "
                              "Sundarpahari; Pune: Baramati, Bhor, Daund). Other named places are stand-ins.")
    code_dir = run_dir / "code"
    timeout = getattr(args, "run_timeout", 180)
    for key, field in (("llm_baseline", "code_baseline"), ("llm_kg", "code_kg")):
        src = rec.get(field)
        if not src:
            continue
        rec["outputs"][key] = run_script(src, code_dir / f"{qid}.{key.replace('llm_', '')}.py", timeout)
        write_output_file(run_dir, qid, key, rec["outputs"][key], rec["outputs"]["data"])
        progress("run_" + key)
    rec["answers"] = {}
    if not rec.get("pending"):
        for key in ("llm_baseline", "llm_kg"):
            run = rec.get("outputs", {}).get(key)
            if not run:
                continue
            clar_for = clar if key == "llm_kg" else None
            try:
                rec["answers"][key] = call(
                    f"answer_{key}", ANSWER_SYSTEM, answer_prompt(question, key, run, clar_for)
                )
                progress("answer_" + key)
            except Pending as p:
                rec.setdefault("pending", []).append(str(p))
        rec["answer"] = rec["answers"].get("llm_kg") or rec["answers"].get("llm_baseline")
        rec["answer_from"] = "llm_kg" if rec["answers"].get("llm_kg") else (
            "llm_baseline" if rec["answers"].get("llm_baseline") else None
        )
    rec["status"] = "pending" if rec.get("pending") else "done"
    return rec


def write_markdown(rec: dict, path: pathlib.Path) -> None:
    L = [f"# {rec['id']}: {rec['question']}", "", f"Model: {rec['model']} · plan mode: {rec.get('plan_mode')} · status: {rec['status']}", ""]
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
    args = ap.parse_args(argv)
    if args.context_tokens is None:
        args.context_tokens = args.num_ctx if args.backend == "ollama" else 100000
    return args


def load_questions(args: argparse.Namespace) -> list[dict]:
    if args.questions:
        qs = json.loads(pathlib.Path(args.questions).read_text())
    else:
        qs = [{"id": e["id"], "query": e["query"]} for e in
              (json.loads(p.read_text()) for p in sorted(EX.glob("*/example.json")))]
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
    for q in qs:
        print(f"[{q['id']}] {q['query'][:90]}")
        rec = run_question(kg, llm, q, args, run_dir)
        persist_question(run_dir, rec, meta)
        print(f"   status {rec['status']}; plan {rec.get('plan_mode')}; {len(rec['kg_calls'])} KGLens calls; "
              f"clarification ~{rec.get('clarification_tokens_est', 0)} tokens" + (f"; waiting for {len(rec['pending'])} responses" if rec.get("pending") else ""))
    log = load_run_log(run_dir)
    pend = sum(len(r.get("pending", [])) for r in log.get("questions") or [])
    print(f"log: {run_dir / 'log.json'}" + (f"  ({pend} responses pending in {run_dir / 'llm'})" if pend else ""))
    return run_dir


def main(argv: list[str] | None = None) -> None:
    run_batch(parse_cli(argv))


if __name__ == "__main__":
    main()
