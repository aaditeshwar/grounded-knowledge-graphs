"""Run the reference code and the LLM-written code for each question on REAL CoRE Stack data, and
record their outputs in a run's log.json (key "outputs") and in <run>/outputs/.

The real data covers seven tehsils (see build_real_root.py). Where a question names a place outside
them, the run uses a STAND-IN: the nearest available data, relabelled to the place the question names,
so every script for that question runs unmodified on identical inputs. The stand-in is stated at
the top of every output and in the log. A stand-in makes the code run on real numbers; it does not
make the answer about the place the question names.

    python run_outputs.py --root /tmp/core-real --run ../llm/runs/demo
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import time

import polars as pl

HERE = pathlib.Path(__file__).resolve().parent
EX = HERE.parent

# question id -> (relabelling of static columns, plain description)
STAND_INS: dict[str, tuple[list[tuple[dict, dict]], str]] = {
    "o5_krishna_wells_2022": ([], "Real data for the Krishna basin: Baramati, Bhor and Daund tehsils (Pune; Bhima sub-basin). No stand-in."),
    "e3_godavari_forest_recharge": ([({"district": "Godda"}, {"basin_name": "Godavari"})],
                                    "STAND-IN: Godda district (Jharkhand, Ganga basin) is labelled as the Godavari basin; no Godavari data is cached."),
    "p5_godavari_water_stress": ([({"district": "Godda"}, {"basin_name": "Godavari"})],
                                 "STAND-IN: Godda district (Jharkhand, Ganga basin) is labelled as the Godavari basin; no Godavari data is cached."),
    "o3_krishna_godavari_health": ([({"district": "Godda"}, {"basin_name": "Godavari"})],
                                   "Krishna = real Pune tehsils. STAND-IN: Godda district (Jharkhand, Ganga basin) is labelled as the Godavari basin."),
    "o4_nashik_recharge_priority": ([({"district": "Pune"}, {"district": "Nashik"})],
                                    "STAND-IN: Pune district (Baramati, Bhor, Daund) is labelled as Nashik district (both Maharashtra, hard-rock Deccan basalt)."),
    "o2_barmer_briefing": ([({"district": "Godda"}, {"district": "Barmer", "state": "Rajasthan"})],
                           "STAND-IN: Godda district (Jharkhand) is labelled as Barmer, Rajasthan. Godda is humid; Barmer is arid: read the output as a test of the code only."),
    "e5_luni_similar_recovery": ([({"district": "Godda"}, {"basin_name": "Luni", "state": "Rajasthan"})],
                                 "STAND-IN: Godda district (Jharkhand) is labelled as the Luni basin in Rajasthan; candidates are the real Pune (Krishna) micro-watersheds."),
    "e2_drought_prone_water_balance": ([], "Real data for all seven cached tehsils (Pune, Maharashtra; Godda, Jharkhand). No stand-in."),
    "o1_landuse_water": ([], "Real data for all seven cached tehsils; scripts that keep only peninsular states use the three Pune tehsils. No stand-in."),
}


def make_root(base: pathlib.Path, qid: str, dest: pathlib.Path) -> str:
    rules, text = STAND_INS.get(qid, ([], "Real data, no stand-in."))
    if dest.exists():
        for d in dest.rglob("*"):
            if d.is_dir():
                d.chmod(0o755)
        shutil.rmtree(dest)
    for f in (pathlib.Path.home() / ".cache" / "core_lens").glob("*.bbox_index.parquet"):
        f.unlink()
    shutil.copytree(base, dest)
    if rules:
        p = dest / "mws" / "static" / "part-0.parquet"
        s = pl.read_parquet(p)
        for match, new in rules:
            cond = pl.all_horizontal([pl.col(k) == v for k, v in match.items()])
            s = s.with_columns([pl.when(cond).then(pl.lit(v)).otherwise(pl.col(k)).alias(k) for k, v in new.items()])
        s.write_parquet(p)
    for f in dest.glob("mws/static/*.bbox_index.parquet"):
        f.unlink()
    # CoRE Lens writes its bbox index inside a writable static directory and then reads it back as
    # data (CORE_LENS_ISSUES.md, I14). A read-only static directory sends the index to ~/.cache instead.
    (dest / "mws" / "static").chmod(0o555)
    return text


def run(script: pathlib.Path, root: pathlib.Path, cwd: pathlib.Path, timeout: int) -> dict:
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, str(script), "--data", str(root)], cwd=cwd, capture_output=True, text=True, timeout=timeout)
        code, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        code, out, err = "timeout", (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), f"killed after {timeout} s"
    err = "\n".join(l for l in (err or "").splitlines() if "GPU" not in l and not l.startswith("====="))
    cap = 30000
    return {"exit": code, "seconds": round(time.time() - t0, 1),
            "stdout": out if len(out) <= cap else out[:cap] + f"\n[... {len(out) - cap} more characters ...]",
            "stderr": err[-6000:]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/tmp/core-real")
    ap.add_argument("--run", default=str(EX / "llm" / "runs" / "demo"))
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--ids", default=None)
    a = ap.parse_args()
    run_dir = pathlib.Path(a.run)
    log = json.loads((run_dir / "log.json").read_text())
    (run_dir / "outputs").mkdir(exist_ok=True)
    work = pathlib.Path("/tmp/kg-real-runs")
    for q in log["questions"]:
        if a.ids and q["id"] not in a.ids.split(","):
            continue
        root = work / q["id"]
        note = make_root(pathlib.Path(a.root), q["id"], root)
        scripts = {"reference": EX / q["id"] / "kg_guided.py",
                   "llm_baseline": run_dir / "code" / f"{q['id']}.baseline.py",
                   "llm_kg": run_dir / "code" / f"{q['id']}.kg.py"}
        q["outputs"] = {"data": note, "root": "examples/realdata/core-real (+ stand-in relabelling)"}
        for k, sc in scripts.items():
            if not sc.exists():
                continue
            cwd = work / f"{q['id']}.{k}.cwd"
            cwd.mkdir(parents=True, exist_ok=True)
            r = run(sc, root, cwd, a.timeout)
            q["outputs"][k] = r
            (run_dir / "outputs" / f"{q['id']}.{k}.txt").write_text(
                f"# {sc.name} on real CoRE Stack data\n# {note}\n# exit {r['exit']}, {r['seconds']} s\n\n{r['stdout']}\n\n--- stderr ---\n{r['stderr']}\n", encoding="utf-8")
            print(f"{q['id']:32s} {k:13s} exit {r['exit']!s:8s} {r['seconds']:6.1f}s  {len(r['stdout']):6d} chars out")
    (run_dir / "log.json").write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
