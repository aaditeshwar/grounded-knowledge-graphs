"""Run reference kg_guided.py scripts and attach stdout to an LLM run log.json."""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent


def run(script: pathlib.Path, cwd: pathlib.Path, timeout: int) -> dict:
    t0 = time.time()
    try:
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        p = subprocess.run([sys.executable, str(script)], cwd=cwd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=env)
        code, out, err = p.returncode, p.stdout or "", p.stderr or ""
    except subprocess.TimeoutExpired as e:
        code, out, err = "timeout", (e.stdout or "") if isinstance(e.stdout, str) else "", f"killed after {timeout} s"
    cap = 30000
    return {"exit": code, "seconds": round(time.time() - t0, 1),
            "stdout": out if len(out) <= cap else out[:cap] + f"\n[... {len(out) - cap} more characters ...]",
            "stderr": (err or "")[-6000:]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=str(HERE / "llm" / "runs" / "demo"))
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--ids", default=None)
    ap.add_argument("--also-llm", action="store_true", help="also run generated baseline/kg scripts if present")
    a = ap.parse_args()
    run_dir = pathlib.Path(a.run)
    log = json.loads((run_dir / "log.json").read_text(encoding="utf-8"))
    (run_dir / "outputs").mkdir(exist_ok=True)
    note = "core-seft tables (coredata.table) for the cached tehsils (Godda, Pune); other places are stand-ins."
    for q in log["questions"]:
        if a.ids and q["id"] not in a.ids.split(","):
            continue
        ref = HERE / q["id"] / "kg_guided.py"
        scripts = {"reference": ref if ref.exists() else HERE / q["id"] / "reference.py"}
        if a.also_llm:
            scripts["llm_baseline"] = run_dir / "code" / f"{q['id']}.baseline.py"
            scripts["llm_kg"] = run_dir / "code" / f"{q['id']}.kg.py"
        q.setdefault("outputs", {})
        q["outputs"]["data"] = note
        q["outputs"]["root"] = "CORE_SEFT_DATA / example tehsils"
        for k, sc in scripts.items():
            if not sc.exists():
                continue
            r = run(sc, sc.parent, a.timeout)
            q["outputs"][k] = r
            (run_dir / "outputs" / f"{q['id']}.{k}.txt").write_text(
                f"# {sc.name}\n# {note}\n# exit {r['exit']}, {r['seconds']} s\n\n{r['stdout']}\n\n--- stderr ---\n{r['stderr']}\n",
                encoding="utf-8")
            print(f"{q['id']:32s} {k:13s} exit {str(r['exit']):8s} {r['seconds']:6.1f}s")
    (run_dir / "log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
