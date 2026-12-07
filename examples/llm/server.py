"""Serve the KG browser and the kg_assist HTTP API.

CLI and this app call the same functions in kg_assist (ask_question, rerun_script, load_run_log).
"""
from __future__ import annotations

import os
import pathlib
import sys
import time
import traceback
import uuid

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

HERE = pathlib.Path(__file__).resolve().parent
EX = HERE.parent
REPO = EX.parent
try:
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env")
except ImportError:
    pass
_src = os.environ.get("CORE_SEFT_SRC")
if _src:
    sys.path.insert(0, _src)
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(EX))

from kg_assist import (  # noqa: E402
    attach_file_outputs,
    ask_question,
    list_run_dirs,
    load_run_log,
    ollama_args,
    persist_question,
    rec_for_browser,
    rerun_script,
)
from kglens import KG  # noqa: E402

app = FastAPI(title="KG assist")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def no_cache_browser(request: Request, call_next):
    resp = await call_next(request)
    path = request.url.path
    if path.endswith(".html") or path.rstrip("/").endswith("/browser"):
        resp.headers["Cache-Control"] = "no-store, max-age=0"
    return resp

_KG: KG | None = None
_LIVE = HERE / "runs" / "live"


def _kg() -> KG:
    global _KG
    if _KG is None:
        _KG = KG(verbose=False)
    return _KG


def _run_dir(name: str) -> pathlib.Path:
    if not name or any(c in name for c in "/\\") or name in (".", ".."):
        raise HTTPException(400, "invalid run name")
    p = (HERE / "runs" / name).resolve()
    if p.parent != (HERE / "runs").resolve():
        raise HTTPException(400, "invalid run name")
    return p


class AskIn(BaseModel):
    question: str
    id: str | None = None


class RerunIn(BaseModel):
    run: str
    id: str
    script: str  # reference | llm_baseline | llm_kg


@app.post("/api/ask")
def ask(body: AskIn, background_tasks: BackgroundTasks):
    args = ollama_args()
    qid = body.id or f"live_{uuid.uuid4().hex[:8]}"
    question = (body.question or "").strip()
    if not question:
        raise HTTPException(400, "question is empty")
    stub = {
        "id": qid, "question": question, "model": args.model, "stages": [], "kg_calls": [],
        "status": "started", "phase": "queued", "asked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    persist_question(_LIVE, stub, {"run": "live", "model": args.model, "plan_mode": args.plan_mode,
                                   "started": stub["asked_at"]})

    def work():
        try:
            ask_question(question, _LIVE, qid=qid, kg=_kg(), args=args)
        except Exception as e:
            err = {**stub, "status": "error", "phase": "error", "error": str(e),
                   "trace": traceback.format_exc()}
            persist_question(_LIVE, err, {"run": "live", "model": args.model, "plan_mode": args.plan_mode})

    background_tasks.add_task(work)
    return rec_for_browser(stub, slim_prompts=True)


@app.get("/api/chats")
def chats():
    log = load_run_log(_LIVE)
    items = []
    for q in reversed(log.get("questions") or []):
        items.append({
            "id": q.get("id"),
            "question": q.get("question"),
            "asked_at": q.get("asked_at"),
            "status": q.get("status"),
            "model": q.get("model"),
            "answer": (q.get("answer") or "")[:400],
        })
    return {"run": "live", "questions": items}


@app.get("/api/chats/{qid}")
def chat(qid: str):
    p = _LIVE / f"{qid}.json"
    if p.exists():
        rec = attach_file_outputs(_LIVE, json_load(p))
        return rec_for_browser(rec, slim_prompts=True)
    log = load_run_log(_LIVE)
    rec = next((q for q in log.get("questions") or [] if q.get("id") == qid), None)
    if not rec:
        raise HTTPException(404, qid)
    return rec_for_browser(rec, slim_prompts=True)


def json_load(p: pathlib.Path) -> dict:
    import json
    return json.loads(p.read_text(encoding="utf-8"))


@app.get("/api/runs")
def runs():
    out = []
    for p in list_run_dirs():
        log = load_run_log(p)
        out.append({"name": p.name, "n": len(log.get("questions") or []), "model": log.get("model"),
                    "note": log.get("note")})
    return {"runs": out}


@app.get("/api/runs/{name}")
def run_log(name: str):
    return load_run_log(_run_dir(name))


@app.get("/api/output/{run}/{qid}/{script}")
def output(run: str, qid: str, script: str):
    recs = load_run_log(_run_dir(run)).get("questions") or []
    rec = next((q for q in recs if q.get("id") == qid), None)
    if rec:
        rec = attach_file_outputs(_run_dir(run), rec)
        r = (rec.get("outputs") or {}).get(script)
        if r:
            return r
    raise HTTPException(404, "no output")


@app.post("/api/run-output")
def run_output(body: RerunIn):
    if body.script not in ("reference", "llm_baseline", "llm_kg"):
        raise HTTPException(400, "script must be reference, llm_baseline or llm_kg")
    d = _run_dir(body.run)
    log = load_run_log(d)
    rec = next((q for q in log.get("questions") or [] if q.get("id") == body.id), None)
    if rec is None:
        jp = d / f"{body.id}.json"
        if jp.exists():
            rec = json_load(jp)
        else:
            raise HTTPException(404, body.id)
    result = rerun_script(d, rec, body.script, timeout=ollama_args().run_timeout)
    return result


@app.get("/api/health")
def health():
    return {"ok": True, "ollama": os.environ.get("OLLAMA_URL", "http://100.102.70.41:11434"),
            "model": os.environ.get("OLLAMA_MODEL", "qwen2.5:14b")}


app.mount("/", StaticFiles(directory=str(REPO), html=True), name="static")
