#!/usr/bin/env python3
"""Re-express SEFT's signals and stress/opportunity rules as derived artefacts of the KG.

Reads SEFT (knowledge/signals.json, knowledge/causal_graph.json 'stresses',
knowledge/waterbody/{signals,rules}.json, contexts.json, archetypes.json) and the
grounded KG in grounded-kg/ (written by transform_seft.py). Writes derived/. SEFT is not changed.

Each derived signal and rule keeps SEFT's thresholds, triggers and intensities
verbatim, so it asserts exactly what SEFT asserts, and adds a derivation: the
indicators, concepts, edges, contexts and archetypes it rests on, how each signal
is linked to the condition the rule asserts (direct observation, observed cause,
observed effect), whether the sign along that path agrees with the signal's
direction, and the gaps where the KG cannot yet account for a signal.

Run from the repository root after transform_seft.py:
  python code/seft_rules_to_derived/derive_rules.py --seft ../seft
"""
import argparse, json, re, subprocess, collections
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parent.parent
_ap = argparse.ArgumentParser(description="SEFT signals and rules -> derived artefacts linked to the grounded KG")
_ap.add_argument("--seft", required=True, help="path to a SEFT checkout (waterbody-atlas branch)")
_ap.add_argument("--kg", default=str(_REPO / "grounded-kg"), help="the grounded KG (written by transform_seft.py)")
_ap.add_argument("--mapping", default=str(_REPO / "code" / "seft_to_grounded_kg" / "mapping.json"))
_ap.add_argument("--out", default=str(_REPO / "derived"), help="where derived signals and rules are written")
_args = _ap.parse_args()
ROOT = Path(_args.seft).resolve()
K = Path(_args.kg).resolve()
OUT = Path(_args.out).resolve()
MAPPING = Path(_args.mapping).resolve()
MAX_HOPS = 5
SHARED_MAX_HOPS = 3  # a shared cause further away than this is too generic to count as evidence
SIGN = {"+": 1, "-": -1}
KEYWORDS = {"and", "or", "not", "True", "False", "max", "min", "abs", "clip", "ramp",
            "nz", "ifelse", "type", "ctx", "None"}


def load(p):
    return json.loads(Path(p).read_text())


def commit():
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return None


def idents(expr):
    return set(re.findall(r"[A-Za-z_][A-Za-z_0-9]*", expr or ""))


def ctx_terms(expr):
    """ctx.<dim> == '<class>' terms in an expression, normalised."""
    return [f"ctx.{d} == '{c}'" for d, c in re.findall(r"ctx\.(\w+)\s*==\s*'([^']+)'", expr or "")]


class Graph:
    def __init__(self, concepts, edges):
        self.concepts = {c["id"]: c for c in concepts}
        self.causal = [e for e in edges if e["kind"] != "observation"]
        self.obs = [e for e in edges if e["kind"] == "observation"]
        self.out = collections.defaultdict(list)
        for e in self.causal:
            self.out[e["from"]].append(e)
        self.obs_by_ind = collections.defaultdict(list)
        for e in self.obs:
            self.obs_by_ind[e["to"]].append(e)
        self.ctx_edges = collections.defaultdict(list)  # normalised context -> [(edge id, how)]
        for e in self.causal:
            for t in ctx_terms(e.get("applies_in") or ""):
                self.ctx_edges[t].append((e["id"], "applies_in"))
            for ce in e.get("context_effects") or []:
                for t in ctx_terms(ce.get("context", "")):
                    self.ctx_edges[t].append((e["id"], "context_effect:" + ce.get("effect", "")))
                if not ctx_terms(ce.get("context", "")):
                    self.ctx_edges[ce.get("context", "")].append((e["id"], "context_effect:" + ce.get("effect", "")))

    def path(self, src, dst):
        """Shortest causal path src -> dst as a list of edges, or None."""
        if src == dst:
            return []
        prev = {src: None}
        frontier = [src]
        for _ in range(MAX_HOPS):
            nxt = []
            for n in frontier:
                for e in self.out[n]:
                    m = e["to"]
                    if m in prev:
                        continue
                    prev[m] = e
                    if m == dst:
                        p, x = [], m
                        while prev[x] is not None:
                            p.append(prev[x]); x = prev[x]["from"]
                        return list(reversed(p))
                    nxt.append(m)
            frontier = nxt
        return None


def _shared_cause(self, a, b):
    """A concept x with causal paths x->a and x->b (shortest total), or None."""
    best = None
    for x in self.concepts:
        if x in (a, b):
            continue
        p1 = self.path(x, a)
        if p1 is None:
            continue
        p2 = self.path(x, b)
        if p2 is None:
            continue
        if len(p1) + len(p2) > SHARED_MAX_HOPS:
            continue
        if best is None or len(p1) + len(p2) < len(best[1]) + len(best[2]):
            best = (x, p1, p2)
    return best


Graph.shared_cause = _shared_cause


def path_sign(p):
    s = 1
    for e in p:
        s *= SIGN.get(e.get("sign"), 0)
    return s


def derive_signal(sig, g, indicator_ids, contexts, archetype_ids, prefix=""):
    refs = {"indicators": [], "concepts": [], "contexts": [], "archetypes": [], "roles": [], "unresolved": []}
    names = set()
    if sig.get("var"):
        names.add(sig["var"])
    for key in ("expr",):
        if sig.get(key):
            names |= idents(sig[key])
            refs["contexts"] += ctx_terms(sig[key])
    for th in sig.get("thresholds") or []:
        refs["contexts"] += ctx_terms(th.get("when", ""))
    for n in sorted(names - KEYWORDS):
        ind = prefix + n
        if ind in indicator_ids:
            refs["indicators"].append(ind)
        elif n.startswith("share_") and n[6:] in archetype_ids:
            refs["archetypes"].append(n[6:])
        elif n in contexts["classes"] or n in contexts["dims"]:
            continue  # part of a ctx.<dim> == '<class>' term
        elif n.startswith("role_"):
            refs["roles"].append(n)
        else:
            refs["unresolved"].append(n)
    direction = sig.get("direction")
    for ind in refs["indicators"]:
        for oe in g.obs_by_ind.get(ind, []):
            d = None
            if direction in ("high", "low"):
                d = (1 if direction == "high" else -1) * SIGN.get(oe.get("sign"), 0)
            refs["concepts"].append({"concept": oe["from"], "observation_edge": oe["id"], "obs_sign": oe.get("sign"),
                                     "signal_on_means": None if d is None else ("concept high" if d > 0 else "concept low" if d < 0 else "unclear"),
                                     "_dir": d})
    refs["contexts"] = sorted(set(refs["contexts"]))
    if refs["concepts"] or refs["archetypes"] or refs["contexts"]:
        status = "linked"
    elif refs["indicators"]:
        status = "indicator not observed by any concept"
    else:
        status = "no indicator in registry"
    out = {k: v for k, v in sig.items()}
    out["derivation"] = {k: ([{kk: vv for kk, vv in c.items() if not kk.startswith("_")} for c in v] if k == "concepts" else v)
                         for k, v in refs.items() if v}
    out["link_status"] = status
    return out, refs


def link_stress_signal(sid, refs, cond, g):
    """How one evidence signal bears on the asserted condition."""
    links = []
    for c in refs["concepts"]:
        cid, d = c["concept"], c["_dir"]
        if cid == cond:
            rel, p = "direct", []
        else:
            p = g.path(cid, cond)
            rel = "cause" if p is not None else None
            if p is None:
                p = g.path(cond, cid)
                rel = "effect" if p is not None else None
        if rel is None:
            sc = g.shared_cause(cid, cond)
            if sc is None:
                links.append({"signal": sid, "concept": cid, "observation_edge": c["observation_edge"],
                              "relation": "unlinked", "path": [], "consistency": "no path"})
                continue
            x, p1, p2 = sc
            s1, s2 = path_sign(p1), path_sign(p2)
            if d is None or d == 0 or s1 == 0 or s2 == 0:
                cons = "unresolved"
            else:
                cons = "consistent" if d * s1 * s2 > 0 else "inconsistent"
            links.append({"signal": sid, "concept": cid, "observation_edge": c["observation_edge"],
                          "relation": "shared cause", "via": x,
                          "path": [e["id"] for e in p1] + [e["id"] for e in p2],
                          "path_sign": {1: "+", -1: "-", 0: "unclear"}[s1 * s2], "consistency": cons,
                          "note": f"{cid} and {cond} are both driven by {x}; the signal is indirect evidence."})
            continue
        s = path_sign(p)
        if d is None or d == 0 or (p and s == 0):
            cons = "unresolved"
        elif rel in ("direct", "cause"):
            cons = "consistent" if s * d > 0 else "inconsistent"
        else:  # effect: condition holding moves the concept with sign s
            cons = "consistent" if s == d else "inconsistent"
        links.append({"signal": sid, "concept": cid, "observation_edge": c["observation_edge"], "relation": rel,
                      "path": [e["id"] for e in p], "path_sign": {1: "+", -1: "-", 0: "unclear"}[s] if p else "+",
                      "consistency": cons})
    if not refs["concepts"]:
        links.append({"signal": sid, "relation": "unlinked", "path": [], "consistency": "no concept",
                      "note": "The signal's indicator is not observed by any concept in the KG."})
    return links


def link_context_signal(sid, refs, cond, path_edges, g):
    links = []
    for t in refs["contexts"]:
        hits = g.ctx_edges.get(t, [])
        on = [h for h in hits if h[0] in path_edges]
        if on:
            links.append({"signal": sid, "context": t, "relation": "context on derivation path",
                          "edges": [f"{e} ({how})" for e, how in on]})
        elif hits:
            links.append({"signal": sid, "context": t, "relation": "context elsewhere in KG",
                          "edges": [f"{e} ({how})" for e, how in hits]})
        else:
            links.append({"signal": sid, "context": t, "relation": "context not in KG"})
    for c in refs["concepts"]:
        cid = c["concept"]
        p = g.path(cid, cond)
        if p is not None:
            links.append({"signal": sid, "concept": cid, "relation": "context concept with a path to the condition",
                          "path": [e["id"] for e in p]})
        else:
            links.append({"signal": sid, "concept": cid, "relation": "context concept, no path to the condition"})
    if not links:
        what = ", ".join(refs["indicators"] + refs["unresolved"]) or "its expression"
        links.append({"signal": sid, "context": what, "relation": "context not in KG",
                      "note": "Its indicator is not observed by any concept and it names no ctx class used in the KG."})
    return links


def derive_rules(rules, sigmap, sigrefs, g, cond_of, about_of, entity, signal_ids):
    out, used_by = [], collections.defaultdict(list)
    for r in rules:
        rid = r["id"]
        cond = cond_of(r)
        roles = collections.OrderedDict()
        listed = r.get("signals") or {}
        for role in ("system", "stress", "context", "opportunity"):
            for s in listed.get(role, []):
                roles[s] = role
        exprs = " ".join(str(r.get(k) or "") for k in ("trigger", "intensity", "systems", "gate"))
        for s in sorted(idents(exprs) & signal_ids):
            if s not in roles:
                k = sigmap[s].get("kind")
                roles[s] = {"stress": "stress", "context": "context", "system": "system",
                            "opportunity": "stress"}.get(k, k)
        for c in r.get("contexts") or []:
            roles.setdefault(c, "context")
        links, gaps = [], []
        for s, role in roles.items():
            used_by[s].append(rid)
            if s not in sigrefs:
                gaps.append(f"{s}: not in the signal library")
                continue
            if role == "stress":
                if cond:
                    links += link_stress_signal(s, sigrefs[s], cond, g)
                else:
                    links += [{"signal": s, "concept": c["concept"], "observation_edge": c["observation_edge"],
                               "relation": "observed concept; rule has no condition in KG"} for c in sigrefs[s]["concepts"]]
                    if not sigrefs[s]["concepts"]:
                        gaps.append(f"{s}: indicator not observed by any concept")
        path_edges = {e for l in links for e in l.get("path", [])}
        for s, role in roles.items():
            if s not in sigrefs:
                continue
            refs = sigrefs[s]
            if role == "context":
                links += link_context_signal(s, refs, cond, path_edges, g)
            elif role == "system":
                links.append({"signal": s, "relation": "applies to systems",
                              "archetypes": refs["archetypes"] or [], "contexts": refs["contexts"] or []})
        for l in links:
            if l.get("consistency") in ("no path", "no concept"):
                gaps.append(f"{l['signal']}: evidence signal not linked to {cond}"
                            + (f" (observes {l['concept']})" if l.get("concept") else " (indicator unobserved)"))
            elif l.get("consistency") == "inconsistent":
                gaps.append(f"{l['signal']}: sign along {'-'.join(l['path']) or 'direct link'} disagrees with the signal's direction")
            elif l.get("relation") == "context not in KG":
                gaps.append(f"{l['signal']}: context {l.get('context', '')} not in KG")
            elif l.get("relation") == "context concept, no path to the condition" and not any(
                    m.get("signal") == l["signal"] and m.get("relation") == "context concept with a path to the condition" for m in links):
                gaps.append(f"{l['signal']}: context concept {l['concept']} has no path to {cond}")
        ev = [l for l in links if l.get("consistency")]
        ok = [l for l in ev if l["consistency"] == "consistent"]
        if cond is None:
            gaps.append(f"{rid}: the condition this rule asserts is not yet a KG concept")
            status = "no condition in KG"
        elif ev and len(ok) == len(ev) and not gaps:
            status = "grounded"
        elif ok:
            status = "partly grounded"
        else:
            status = "ungrounded"
        concepts = sorted(({cond, about_of(r)} | {l["concept"] for l in links if l.get("concept")}) - {None})
        edges = sorted(path_edges | {e.split(" ")[0] for l in links for e in l.get("edges", [])})
        obs = sorted({l["observation_edge"] for l in links if l.get("observation_edge")})
        inds = sorted({i for s in roles if s in sigrefs for i in sigrefs[s]["indicators"]})
        ctxs = sorted({t for s in roles if s in sigrefs for t in sigrefs[s]["contexts"]})
        archs = sorted({a for s in roles if s in sigrefs for a in sigrefs[s]["archetypes"]})
        keep = {k: v for k, v in r.items() if k not in ("signals",)}
        out.append({
            "id": rid, "artefact": "rule", "entity_type": entity, "type": r.get("type", "stress"),
            "label": r.get("label"), "asserts": cond, "about": about_of(r),
            "signals": {role: [s for s, rr in roles.items() if rr == role] for role in ("system", "stress", "context") if any(rr == role for rr in roles.values())},
            **{k: v for k, v in keep.items() if k not in ("id", "label", "type")},
            "derivation": {"concepts": concepts, "edges": edges, "observation_edges": obs,
                           "indicators": inds, "contexts": ctxs, "archetypes": archs, "links": links},
            "gaps": sorted(set(gaps)), "grounding": status,
        })
    return out, used_by


def main():
    sha = commit()
    seft_sigs = load(ROOT / "knowledge/signals.json")["signals"]
    seft_rules = load(ROOT / "knowledge/causal_graph.json")["stresses"]
    wb_sigs = load(ROOT / "knowledge/waterbody/signals.json")["signals"]
    wb_rules = load(ROOT / "knowledge/waterbody/rules.json")["rules"]
    ctxj = load(ROOT / "knowledge/contexts.json")
    contexts = {"dims": {d["id"] for d in ctxj["dimensions"]},
                "classes": {c["id"] for d in ctxj["dimensions"] for c in d.get("classes", [])}}
    archetype_ids = {a["id"] for a in load(ROOT / "knowledge/archetypes.json")["archetypes"]}
    indicators = load(K / "indicators.json")["indicators"]
    ind_ids = {i["id"] for i in indicators}
    concepts = load(K / "concepts.json")["concepts"]
    edges = load(K / "edges.json")["edges"]
    wconcepts = load(K / "waterbody/concepts.json")["concepts"]
    wedges = load(K / "waterbody/edges.json")["edges"]
    node_default = load(MAPPING)["node_default"]
    g = Graph(concepts, edges)
    gw = Graph(concepts + wconcepts, edges + wedges)
    cids = set(g.concepts)

    # MWS
    sig_out, sigrefs = [], {}
    for s in seft_sigs:
        o, refs = derive_signal(s, g, ind_ids, contexts, archetype_ids)
        sig_out.append(o); sigrefs[s["id"]] = refs
    rules_out, used = derive_rules(
        seft_rules, {s["id"]: s for s in seft_sigs}, sigrefs, g,
        cond_of=lambda r: r["id"] if r["id"] in cids else None,
        about_of=lambda r: node_default.get(r.get("node")), entity="mws",
        signal_ids={s["id"] for s in seft_sigs})
    for o in sig_out:
        o["used_by"] = used.get(o["id"], [])

    # Waterbody: rules have no condition concepts yet; they are linked to the waterbody concepts they observe.
    wsig_out, wsigrefs = [], {}
    for s in wb_sigs:
        o, refs = derive_signal(s, gw, ind_ids, contexts, archetype_ids, prefix="waterbody:")
        wsig_out.append(o); wsigrefs[s["id"]] = refs
    wrules_out, wused = derive_rules(
        wb_rules, {s["id"]: s for s in wb_sigs}, wsigrefs, gw,
        cond_of=lambda r: r["id"] if r["id"] in gw.concepts else None,
        about_of=lambda r: None, entity="waterbody", signal_ids={s["id"] for s in wb_sigs})
    for o in wsig_out:
        o["used_by"] = wused.get(o["id"], [])

    meta = lambda what, src: {"schema": "core-kg 0.1", "artefact": what, "derived_from": "grounded-kg/ (concepts, edges, indicators)",
                              "seft_source": src, "seft_commit": sha,
                              "note": "Thresholds, triggers and intensities are SEFT's, unchanged; 'derivation' links each element back to the KG."}
    OUT.mkdir(exist_ok=True)
    (OUT / "waterbody").mkdir(exist_ok=True)
    dump = lambda p, o: (OUT / p).write_text(json.dumps(o, indent=1, ensure_ascii=False) + "\n")
    dump("signals.json", {"_meta": meta("signals", "knowledge/signals.json"), "signals": sig_out})
    dump("rules.json", {"_meta": meta("rules", "knowledge/causal_graph.json#stresses"), "rules": rules_out})
    dump("waterbody/signals.json", {"_meta": meta("signals", "knowledge/waterbody/signals.json"), "signals": wsig_out})
    dump("waterbody/rules.json", {"_meta": meta("rules", "knowledge/waterbody/rules.json"), "rules": wrules_out})
    report = write_report(rules_out, sig_out, wrules_out, wsig_out, sha)
    (OUT / "REPORT.md").write_text(report)
    cl = K / "CHANGELOG.md"
    if cl.exists():
        txt = cl.read_text().split("\n## Derived signals and rules")[0].rstrip() + "\n"
        summ = report.split("## Summary")[1].split("## MWS rules")[0].strip()
        txt += ("\n## Derived signals and rules\n\nWritten by `code/seft_rules_to_derived/derive_rules.py` to `derived/`. SEFT's signals and "
                "stress/opportunity rules are re-expressed as derived artefacts: thresholds, triggers and intensities unchanged, "
                "each with a derivation that links it to KG indicators, concepts, edges, contexts and archetypes. "
                "Full table and gap list: `derived/REPORT.md`.\n\n" + summ + "\n")
        cl.write_text(txt)
    print(report.split("\n## ")[1][:1500])


def write_report(rules, sigs, wrules, wsigs, sha):
    L = [f"# Derived signals and rules: grounding report", "",
         f"Generated by `code/seft_rules_to_derived/derive_rules.py` from SEFT commit `{(sha or '')[:12]}` and the grounded KG in `grounded-kg/`. "
         "SEFT's thresholds, triggers and intensities are kept unchanged; this report says how far the KG accounts for them.", ""]
    L += ["## Summary", ""]
    for name, rs, ss in (("MWS", rules, sigs), ("Waterbody", wrules, wsigs)):
        c = collections.Counter(r["grounding"] for r in rs)
        sc = collections.Counter(s["link_status"] for s in ss)
        links = [l for r in rs for l in r["derivation"]["links"] if l.get("consistency")]
        lc = collections.Counter(l["consistency"] for l in links)
        rel = collections.Counter(l["relation"] for l in links)
        L.append(f"- **{name}:** {len(rs)} rules ({', '.join(f'{v} {k}' for k, v in sorted(c.items()))}); "
                 f"{len(ss)} signals ({', '.join(f'{v} {k}' for k, v in sorted(sc.items()))}); "
                 + (f"{len(links)} evidence links ({', '.join(f'{v} {k}' for k, v in sorted(lc.items()))}; "
                    f"{', '.join(f'{v} {k}' for k, v in sorted(rel.items()))})." if links else
                    "no evidence links, because no rule has a condition concept in the KG yet."))
    L += ["", "Grounding: *grounded* = every evidence signal reaches the asserted condition along a KG path whose sign agrees with the signal and every context is in the KG; "
          "*partly grounded* = at least one consistent link; *ungrounded* = none; *no condition in KG* = the rule's condition is not yet a KG concept (all waterbody rules).", ""]
    for name, rs in (("MWS rules", rules), ("Waterbody rules", wrules)):
        L += [f"## {name}", "", "| Rule | Type | Asserts | Grounding | Evidence links (consistent / all) | Gaps |", "|---|---|---|---|---|---|"]
        for r in rs:
            ev = [l for l in r["derivation"]["links"] if l.get("consistency")]
            ok = sum(l["consistency"] == "consistent" for l in ev)
            L.append(f"| `{r['id']}` | {r['type']} | {('`' + r['asserts'] + '`') if r['asserts'] else '—'} | {r['grounding']} | {ok} / {len(ev)} | {len(r['gaps'])} |")
        L.append("")
    L += ["## Gaps", "", "Each gap is a candidate for the knowledge-gap register: either the KG lacks an edge, context or observation the rule relies on, or the rule uses a signal in a direction the KG does not support.", ""]
    for r in rules + wrules:
        if r["gaps"]:
            L.append(f"- `{r['id']}`")
            L += [f"  - {g}" for g in r["gaps"]]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
