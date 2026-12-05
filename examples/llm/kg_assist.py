#!/usr/bin/env python3
"""KG-assisted code generation: an LLM plans KGLens queries, KGLens answers them, and an LLM
writes CoRE Lens code twice, without and with the KG's answer as clarification.

    question ──▶ [LLM: plan]  JSON list of KGLens queries (or only their types)
             ──▶ [KGLens]     answers: notes, subgraph JSON  ──▶ clarification (Markdown)
             ──▶ [LLM: code]  CoRE Lens code without clarification   (baseline)
             ──▶ [LLM: code]  CoRE Lens code with clarification      (KG-guided)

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
import sys
import time
import urllib.request
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
EX = HERE.parent
sys.path.insert(0, str(EX))
from kglens import KG  # noqa: E402
from kgquery import (CATALOG, HANDLERS, PLAN_SCHEMA, ask, catalog_text, compose_clarification,  # noqa: E402
                     heuristic_params, infer_entity_type, vocabulary_text)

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


CODE_SYSTEM = ("You are an expert Python data analyst who writes code with the CoRE Lens library and Polars to answer questions "
               "about Indian micro-watersheds from CoRE Stack data. Write one complete, runnable Python script. Use the CoRE Lens API "
               "as documented; do not invent other libraries or data. Explain the reasoning briefly in comments, state the assumptions "
               "you make, and print the answer in a form a domain expert can check.")


def columns_text() -> str:
    """Probable CoRE Lens columns by resolution and dataset, from columns.json (unconfirmed)."""
    cols = {f: v for f, v in json.loads((EX / "columns.json").read_text())["fields"].items() if "." in f or f in ("area", "rain_factor")}
    first = [v["candidates"][0] for v in cols.values()]
    by: dict[tuple[str, str], list[str]] = {}
    for f, v in cols.items():
        ds = f.split(".")[0] if "." in f else "other"
        name = v["candidates"][0]
        if first.count(name) > 1 and len(v["candidates"]) > 1:      # e.g. several datasets have a field 'n'
            name = v["candidates"][1] + " (name uncertain)"
        by.setdefault((v.get("resolution", "?"), ds), []).append(name)
    lines = []
    for (res, ds), names in sorted(by.items()):
        if ds == "soil":
            lines.append(f"- {res} / soil: nutrient percentiles {{k,n,p}}_p{{05,10,20,...,95}}_in_kg_per_ha and oc_p{{05,...,95}}_in_percent")
            continue
        lines.append(f"- {res} / {ds}: {', '.join(dict.fromkeys(names))}")
    lines.append("- sub_annual / hydro: precipitation, et, soil_moisture (column sub_annual_date)")
    return "\n".join(lines)


def code_prompt(question: str, clarification: str | None, data_root: str = "DATA_ROOT") -> str:
    api = (HERE / "corelens_api.md").read_text()
    parts = [api, columns_text(), f"Data root: read it from the command line (argparse --data, default {data_root!r})."]
    if clarification:
        parts.append(clarification)
        parts.append("Use the grounded clarification above to decide what to compute, where (which contexts) and what result "
                     "to expect. Cite the KG ids (edges like e006, indicators like dg_share) in comments where the code relies on them. "
                     "Where the clarification says something cannot be measured, say so in the output instead of substituting silently.")
    parts.append(f"Question: {question}")
    parts.append("Return the script in a single ```python code block, followed by at most five lines on how to read its output.")
    return "\n\n".join(parts)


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
def run_question(kg: KG, llm: LLM, q: dict, args: argparse.Namespace, run_dir: pathlib.Path) -> dict:
    qid, question = q["id"], q["query"]
    rec: dict[str, Any] = {"id": qid, "question": question, "model": llm.name, "stages": [], "kg_calls": [], "status": "started"}

    def call(stage: str, system: str, user: str, json_mode: bool = False) -> str:
        t0 = time.time()
        entry = {"stage": stage, "system": system, "prompt": user, "prompt_tokens_est": (len(system) + len(user)) // TOK}
        rec["stages"].append(entry)
        out = llm(f"{qid}.{stage}", system, user, json_mode)
        entry.update(response=out, seconds=round(time.time() - t0, 1), response_tokens_est=len(out) // TOK)
        return out

    # 1. baseline code: does not depend on the KG, so it is requested first
    base_prompt = code_prompt(question, None)
    try:
        rec["code_baseline"] = extract_code(call("code_baseline", CODE_SYSTEM, base_prompt))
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

    # 4. KG-guided code
    try:
        rec["code_kg"] = extract_code(call("code_kg", CODE_SYSTEM, code_prompt(question, clar)))
    except Pending as p:
        rec.setdefault("pending", []).append(str(p))
    rec["status"] = "pending" if rec.get("pending") else "done"
    return rec


def write_markdown(rec: dict, path: pathlib.Path) -> None:
    L = [f"# {rec['id']}: {rec['question']}", "", f"Model: {rec['model']} · plan mode: {rec.get('plan_mode')} · status: {rec['status']}", ""]
    for s in rec["stages"]:
        L += [f"## Stage: {s['stage']}", "", "### System prompt", "", "```text", s.get("system", ""), "```", "", "### Prompt", "", "````text", s.get("prompt", ""), "````", ""]
        if "response" in s:
            L += ["### Response", "", "````text", s["response"], "````", ""]
    for c in rec.get("kg_calls", []):
        L += [f"## KGLens call {c['n']}: {c['type']}", "", f"Parameters ({c['params_filled_by']}): `{json.dumps(c['params'], ensure_ascii=False)}`", "", c["note"], ""]
    if rec.get("clarification"):
        L += ["## Clarification sent with the KG-guided prompt", "", rec["clarification"], ""]
    path.write_text("\n".join(L), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", choices=["ollama", "anthropic", "openai", "files"], default="files")
    ap.add_argument("--model", default=None)
    ap.add_argument("--api-key-env", default=None, help="name of the environment variable holding the API key")
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--ollama-url", default="http://localhost:11434")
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
    args = ap.parse_args()
    if args.context_tokens is None:
        args.context_tokens = args.num_ctx if args.backend == "ollama" else 100000

    if args.questions:
        qs = json.loads(pathlib.Path(args.questions).read_text())
    else:
        qs = [{"id": e["id"], "query": e["query"]} for e in
              (json.loads(p.read_text()) for p in sorted(EX.glob("*/example.json")))]
    if args.ids:
        want = {x.strip().lower() for x in args.ids.split(",")}
        qs = [q for q in qs if q["id"].lower() in want]
    run_dir = pathlib.Path(args.out or HERE / "runs" / f"{args.backend}-{(args.model or 'manual').replace(':', '_').replace('/', '_')}")
    run_dir.mkdir(parents=True, exist_ok=True)
    kg = KG(verbose=False)
    llm = LLM(args, run_dir)
    log = {"run": run_dir.name, "model": llm.name, "plan_mode": args.plan_mode, "context_tokens": args.context_tokens,
           "started": time.strftime("%Y-%m-%d %H:%M:%S"), "note": args.note, "kg_query_types": [c["type"] for c in CATALOG], "questions": []}
    for q in qs:
        print(f"[{q['id']}] {q['query'][:90]}")
        rec = run_question(kg, llm, q, args, run_dir)
        log["questions"].append(rec)
        write_markdown(rec, run_dir / f"{q['id']}.md")
        for k in ("code_baseline", "code_kg"):
            if rec.get(k):
                (run_dir / "code").mkdir(exist_ok=True)
                (run_dir / "code" / f"{q['id']}.{k.replace('code_', '')}.py").write_text(rec[k], encoding="utf-8")
        print(f"   status {rec['status']}; plan {rec.get('plan_mode')}; {len(rec['kg_calls'])} KGLens calls; "
              f"clarification ~{rec.get('clarification_tokens_est', 0)} tokens" + (f"; waiting for {len(rec['pending'])} responses" if rec.get("pending") else ""))
    old = run_dir / "log.json"                  # keep outputs recorded by realdata/run_outputs.py
    if old.exists():
        prev = {q["id"]: q for q in json.loads(old.read_text()).get("questions", [])}
        for q in log["questions"]:
            if "outputs" in prev.get(q["id"], {}) and q.get("status") == "done":
                q["outputs"] = prev[q["id"]]["outputs"]
    old.write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
    pend = sum(len(r.get("pending", [])) for r in log["questions"])
    print(f"log: {run_dir / 'log.json'}" + (f"  ({pend} responses pending in {run_dir / 'llm'})" if pend else ""))


if __name__ == "__main__":
    main()
