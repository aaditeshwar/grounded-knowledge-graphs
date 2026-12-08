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
from fastapi.responses import FileResponse, RedirectResponse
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
    resolve_run_dir,
    rerun_script,
    scan_run_progress,
)
from kglens import KG  # noqa: E402

app = FastAPI(title="KG assist")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def no_cache_browser(request: Request, call_next):
    path = request.url.path
    if path == "/browser":
        return RedirectResponse("/browser/", status_code=307)
    resp = await call_next(request)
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


def _prime() -> None:
    """At start-up, in the background: load the KG, the data's place list and the routing text (cached in the process),
    and ask Ollama to load the model, so the first question does not wait for them."""
    try:
        import route as _route
        _route.route_prompt(_kg(), "warm-up")
    except Exception:
        pass
    try:
        from kg_assist import warm_up
        warm_up(ollama_args())
    except Exception:
        pass


import threading as _threading  # noqa: E402
_threading.Thread(target=_prime, daemon=True).start()


def _run_dir(name: str) -> pathlib.Path:
    p = resolve_run_dir(name)
    if p is None:
        raise HTTPException(404, f"run {name!r} not found")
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
            rec = dict(stub)
            jp = _LIVE / f"{qid}.json"
            if jp.exists():
                try:
                    rec = json_load(jp)
                except Exception:
                    pass
            rec["status"] = "error"
            rec["error"] = str(e)
            rec["trace"] = traceback.format_exc()
            rec["phase"] = rec.get("phase") or "error"
            persist_question(_LIVE, rec, {"run": "live", "model": args.model, "plan_mode": args.plan_mode})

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
            "phase": q.get("phase"),
            "route": (q.get("route") or {}).get("kind"),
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
        prog = scan_run_progress(p)
        out.append({"name": p.name, "n": len(prog.get("questions") or []), "model": prog.get("model"),
                    "note": prog.get("note"), "path": str(p)})
    return {"runs": out}


@app.get("/api/progress")
def progress(run: str | None = None):
    """Slim timings / retries / phase. Default is the newest batch run, not live chat."""
    dirs = list_run_dirs()
    if run:
        d = _run_dir(run)
    else:
        batch = [p for p in dirs if p.name != "live"]
        d = (batch or dirs or [None])[0]
        if d is None:
            return {"run": None, "questions": []}
    return scan_run_progress(d)


def _examples_meta() -> dict:
    ref = EX / "METHODOLOGY.md"
    llm = HERE / "METHODOLOGY.md"
    cols = EX / "columns.json"
    return {
        "about": "Reference is kg_guided.py on core-seft tables. LLM, no KG and LLM, with KG are generated scripts.",
        "columns_status": json_load(cols).get("status", "") if cols.exists() else "",
        "methodology_reference": ref.read_text(encoding="utf-8") if ref.exists() else "",
        "methodology_llm": llm.read_text(encoding="utf-8") if llm.exists() else "",
    }


@app.get("/api/examples")
def examples_light():
    items = []
    for p in sorted(EX.glob("*/example.json")):
        e = json_load(p)
        items.append({k: e.get(k) for k in ("id", "title", "query", "queries", "tier", "why_kg", "research_area", "folder",
                                            "route", "priority", "tests")})
        items[-1]["folder"] = items[-1].get("folder") or p.parent.name
    return {"examples": items, "meta": _examples_meta()}


@app.get("/api/examples/{eid}")
def example_one(eid: str):
    p = EX / eid / "example.json"
    if not p.exists():
        raise HTTPException(404, eid)
    e = json_load(p)
    code = p.parent / "kg_guided.py"
    code = code if code.exists() else p.parent / "reference.py"
    e["reference_file"] = code.name
    if code.exists():
        e["code_kg"] = code.read_text(encoding="utf-8")
        e["folder"] = e.get("folder") or f"examples/{eid}"
    if not e.get("kg_refs"):
        refs = {}
        for s in e.get("steps") or []:
            for r in s.get("kg") or []:
                refs[r] = "from_step"
        e["kg_refs"] = refs
    return e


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


@app.get("/api/question/{run}/{qid}")
def question_full(run: str, qid: str):
    """Full question record plus scripts from disk, for the Code / Contrast panes."""
    d = _run_dir(run)
    rec = {}
    jp = d / f"{qid}.json"
    if jp.exists():
        rec = json_load(jp)
    else:
        log = load_run_log(d)
        rec = next((q for q in log.get("questions") or [] if q.get("id") == qid), {}) or {}
    if not rec:
        rec = {"id": qid}
    rec = rec_for_browser(attach_file_outputs(d, rec), slim_prompts=True)
    def as_code(v):
        if isinstance(v, list):
            return "\n".join(str(x) for x in v)
        return v or ""
    rec["code_baseline"] = as_code(rec.get("code_baseline"))
    rec["code_kg"] = as_code(rec.get("code_kg"))
    code_dir = d / "code"
    if not rec.get("code_baseline"):
        p = code_dir / f"{qid}.baseline.py"
        if p.exists():
            rec["code_baseline"] = p.read_text(encoding="utf-8")
    if not rec.get("code_kg"):
        p = code_dir / f"{qid}.kg.py"
        if p.exists():
            rec["code_kg"] = p.read_text(encoding="utf-8")
    rec["has_baseline"] = bool(rec.get("code_baseline"))
    rec["has_kg"] = bool(rec.get("code_kg"))
    return rec


def _cytoscape_file():
    p = REPO / "browser" / "lib" / "cytoscape.min.js"
    if not p.exists():
        raise HTTPException(404, "cytoscape.min.js is missing from browser/lib/")
    return FileResponse(p, media_type="application/javascript", headers={"Cache-Control": "public, max-age=86400"})


@app.get("/browser/lib/cytoscape.min.js")
def cytoscape_js_browser():
    return _cytoscape_file()


@app.get("/lib/cytoscape.min.js")
def cytoscape_js_root():
    return _cytoscape_file()


@app.get("/api/health")
def health():
    return {"ok": True, "ollama": os.environ.get("OLLAMA_URL", "http://100.102.70.41:11434"),
            "model": os.environ.get("OLLAMA_MODEL", "qwen2.5:14b")}


app.mount("/", StaticFiles(directory=str(REPO), html=True), name="static")
