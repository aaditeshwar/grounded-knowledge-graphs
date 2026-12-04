"""Transform SEFT's causal graph into the grounded KG (CoRE KG schema v0.1).

Reads (never changes) a SEFT checkout: knowledge/causal_graph.json, knowledge/variables.json,
knowledge/waterbody/variables.json and config/groundtruth/*.json, plus mapping.json (next to this file).
Writes:
  grounded-kg/concepts.json, edges.json          MWS concepts and edges (incl. observation edges)
  grounded-kg/waterbody/concepts.json, edges.json
  grounded-kg/indicators.json                    indicator registry (SEFT variables.json entries)
  grounded-kg/links.json                         MWS <-> waterbody links
  grounded-kg/CHANGELOG.md
  entity-data/labels_seft_groundtruth.json       SEFT ground truth as instance records

Run from the repository root:
  python code/seft_to_grounded_kg/transform_seft.py --seft ../seft
"""
import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parent.parent
_ap = argparse.ArgumentParser(description="SEFT causal graph -> grounded KG (schema v0.1)")
_ap.add_argument("--seft", required=True, help="path to a SEFT checkout (waterbody-atlas branch)")
_ap.add_argument("--mapping", default=str(_HERE / "mapping.json"), help="hand-authored transformation spec")
_ap.add_argument("--out", default=str(_REPO / "grounded-kg"), help="where the grounded KG is written")
_ap.add_argument("--entities", default=str(_REPO / "entity-data"), help="where instance records are written")
_args = _ap.parse_args()
ROOT = Path(_args.seft).resolve()
KG = Path(_args.out).resolve()
ENT = Path(_args.entities).resolve()
MAPPING = Path(_args.mapping).resolve()
SCALAR = {"stock", "flow", "ratio"}
SIGN = {"+": "+", "-": "-", "?": "unclear", None: None}


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def dump(obj, p):
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
        f.write("\n")


def trigger(kind):
    return {"event": "incidence", "condition": "holds", "static_context": "present"}.get(kind, "increase")


def response(kind, sign):
    if sign in (None, "unclear"):
        return "unclear"
    if kind in SCALAR or kind == "indicator":
        return "increase" if sign == "+" else "decrease"
    if kind == "event":
        return "incidence" if sign == "+" else "reduced_incidence"
    if kind == "condition":
        return "holds" if sign == "+" else "does_not_hold"
    return "unclear"


def seft_commit():
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), "log", "-1", "--format=%H"], text=True).strip()
    except Exception:
        return "unknown"


def obs_list(c):
    out = []
    for o in c.get("observed_by", []):
        out.append(o if isinstance(o, dict) else {"indicator": o, "sign": "+"})
    return out


def main():
    cg = load(ROOT / "knowledge" / "causal_graph.json")
    spec = load(MAPPING)
    errors = []
    cnotes = spec.get("concept_notes", {})
    aliases = load(_HERE / "aliases.json")["aliases"] if (_HERE / "aliases.json").exists() else {}

    # ---- indicator registry ----------------------------------------------
    def var_list(p):
        d = load(p)
        return d.get("variables", d) if isinstance(d, dict) else d
    indicators = {}
    for v in var_list(ROOT / "knowledge" / "variables.json"):
        indicators[v["id"]] = {"id": v["id"], "entity_type": "mws", "label": v.get("label"), "unit": v.get("unit"),
                               "expr": v.get("expr"), "group": v.get("group"), "seft_file": "knowledge/variables.json"}
    for v in var_list(ROOT / "knowledge" / "waterbody" / "variables.json"):
        iid = f"waterbody:{v['id']}"
        indicators[iid] = {"id": iid, "entity_type": "waterbody", "label": v.get("label"), "unit": v.get("unit"),
                           "expr": v.get("expr"), "group": v.get("group"),
                           "seft_file": "knowledge/waterbody/variables.json"}

    # ---- concepts -------------------------------------------------------
    concepts, obs_spec = {}, {}
    for c in spec["concepts"]:
        rec = {"id": c["id"], "key": c["key"], "entity_type": c.get("entity_type", "mws"), "kind": c["kind"],
               "label": c["label"]}
        for k in ("polarity", "role", "description", "dimensions"):
            if k in c:
                rec[k] = c[k]
        if c["id"] in cnotes:
            rec["review_note"] = cnotes[c["id"]]
        rec["seft"] = {"node": c.get("seft_node"), "role": c.get("seft_role")}
        rec["review_state"] = "raw"
        if aliases.get(c["id"]):
            rec["aliases"] = aliases[c["id"]]
        concepts[c["id"]] = rec
        obs_spec[c["id"]] = (obs_list(c), c.get("observation_note"))

    rule_ids = []
    for s in cg["stresses"]:
        rule_ids.append(s["id"])
        rec = {"id": s["id"], "key": s["id"], "entity_type": "mws", "kind": "condition",
               "polarity": "opportunity" if s.get("type") == "opportunity" else "stress", "role": "causal",
               "label": s.get("label", s["id"]), "asserted_by": s["id"],
               "seft": {"node": s["id"], "role": "rule", "rule_node": s.get("node")}, "review_state": "raw"}
        if s["id"] in cnotes:
            rec["review_note"] = cnotes[s["id"]]
        if aliases.get(s["id"]):
            rec["aliases"] = aliases[s["id"]]
        concepts[s["id"]] = rec

    seft_nodes = {n["id"]: n for n in cg["nodes"]}
    default = spec["node_default"]
    split_into = defaultdict(list)
    for c in spec["concepts"]:
        if c.get("seft_node"):
            split_into[c["seft_node"]].append(c["id"])
    for nid in seft_nodes:
        if nid not in default:
            errors.append(f"SEFT node {nid} has no default mapping")
        elif default[nid] not in concepts:
            errors.append(f"default for {nid} -> {default[nid]} is not a concept")

    def resolve(seft_id):
        if seft_id in default:
            return default[seft_id]
        if seft_id in concepts:
            return seft_id
        errors.append(f"edge endpoint {seft_id} not resolvable")
        return seft_id

    # ---- mechanism, accumulation, definitional edges ----------------------
    overrides, modifiers = spec["edge_overrides"], spec.get("modifiers", {})
    used = set()
    edges, log_resigned, log_rerouted, log_kind = [], [], [], []
    n = 0
    for e in cg["edges"]:
        okey = f"{e['from']}>{e['to']}"
        if okey in modifiers:
            used.add(okey)
            continue
        ov = overrides.get(okey, {})
        if ov:
            used.add(okey)
        froms = ov.get("from", resolve(e["from"]))
        tos = ov.get("to", resolve(e["to"]))
        froms = froms if isinstance(froms, list) else [froms]
        tos = tos if isinstance(tos, list) else [tos]
        seft_sign = SIGN[e["sign"]]
        sign = ov.get("sign", seft_sign)
        mech = e.get("mechanism", "") or ""
        kind = ov.get("kind") or ("definitional" if mech.startswith(spec["definitional_marker"]) else "mechanism")
        for f in froms:
            for t in tos:
                n += 1
                fk, tk = concepts[f]["kind"], concepts[t]["kind"]
                rec = {"id": f"e{n:03d}", "from": f, "to": t, "kind": kind, "sign": sign,
                       "relation": f"{trigger(fk)}_leads_to_{response(tk, sign)}",
                       "claim_type": "unspecified", "mechanism": mech, "applies_in": e.get("condition"),
                       "context_effects": [], "spatial": ov.get("spatial", "same_entity"),
                       "evidence": [{"source": s, "method_family": "unverified", "stance": "supports",
                                     "review_state": "raw"} for s in e.get("sources", [])],
                       "confidence_seft": e.get("confidence"), "flags": list(ov.get("flags", [])),
                       "review_state": "raw", "seft_edge": {"from": e["from"], "to": e["to"], "sign": e["sign"]}}
                if ov.get("note"):
                    rec["note"] = ov["note"]
                if kind == "mechanism" and tk == "stock" and not {"shortcut", "shortcut_expanded"} & set(rec["flags"]):
                    rec["flags"].append("shortcut")
                    rec.setdefault("note", "Mechanism edge into a stock; the flow in between is not named.")
                edges.append(rec)
                if sign != seft_sign:
                    log_resigned.append((rec, e))
                if (f, t) != (resolve(e["from"]), resolve(e["to"])):
                    log_rerouted.append((rec, e))
                if ov.get("kind"):
                    log_kind.append((rec, e))
    for k in list(overrides) + list(modifiers):
        if k not in used:
            errors.append(f"override or modifier {k} matches no SEFT edge")

    for ne in spec["new_edges"]:
        n += 1
        fk, tk = concepts[ne["from"]]["kind"], concepts[ne["to"]]["kind"]
        edges.append({"id": f"e{n:03d}", "from": ne["from"], "to": ne["to"], "kind": ne["kind"], "sign": ne["sign"],
                      "relation": ne.get("relation") or f"{trigger(fk)}_leads_to_{response(tk, ne['sign'])}",
                      "claim_type": "definitional" if ne["kind"] in ("definitional", "structural") else "causal",
                      "mechanism": ne["mechanism"], "applies_in": None, "context_effects": [], "spatial": "same_entity",
                      "evidence": [], "confidence_seft": None, "flags": ["added"], "review_state": "raw",
                      "seft_edge": None, "note": ne.get("note")})

    # ---- modifiers become context effects ---------------------------------
    log_mod = []
    by_pair = defaultdict(list)
    for e in edges:
        by_pair[(e["from"], e["to"])].append(e)
    for key, mod in modifiers.items():
        seft_e = next(x for x in cg["edges"] if f"{x['from']}>{x['to']}" == key)
        for f, t in mod["modifies"]:
            if (f, t) not in by_pair:
                errors.append(f"modifier {key}: no edge {f} -> {t}")
                continue
            for e in by_pair[(f, t)]:
                e["context_effects"].append({"context": mod["context"], "variables": mod["variables"],
                                             "effect": mod["effect"], "note": mod["note"],
                                             "from_seft_edge": {"from": seft_e["from"], "to": seft_e["to"],
                                                                "sign": seft_e["sign"],
                                                                "sources": seft_e.get("sources", [])}})
                log_mod.append((key, e, mod))

    # ---- observation edges --------------------------------------------------
    obs_edges, missing_ind = [], set()
    on = 0
    for cid, (olist, onote) in obs_spec.items():
        for o in olist:
            on += 1
            iid = o["indicator"]
            if iid not in indicators:
                missing_ind.add(iid)
                indicators[iid] = {"id": iid, "entity_type": "mws", "label": None, "unit": None, "expr": None,
                                   "seft_file": None, "found_in_seft": False}
            note = " ".join(x for x in (o.get("note"), onote) if x) or None
            obs_edges.append({"id": f"o{on:03d}", "from": cid, "to": iid, "kind": "observation", "sign": o["sign"],
                              "relation": f"{trigger(concepts[cid]['kind'])}_leads_to_{response('indicator', o['sign'])}",
                              "scale": "block_to_mws" if iid.startswith("soge_") else "native",
                              "reliability": None, "note": note, "review_state": "carried_over"})
    for i in indicators.values():
        i.setdefault("found_in_seft", True)

    # ---- waterbody files and links -----------------------------------------
    wb = spec["waterbody"]
    wb_concepts, wb_obs = {}, []
    for c in wb["concepts"]:
        wb_concepts[c["id"]] = {"id": c["id"], "key": c["key"], "entity_type": c["entity_type"], "kind": c["kind"],
                                "label": c["label"],
                                **({"description": c["description"]} if c.get("description") else {}),
                                **({"aliases": aliases[c["id"]]} if aliases.get(c["id"]) else {}),
                                "seft": {"node": None, "role": None}, "review_state": "raw"}
        for o in obs_list(c):
            on += 1
            if o["indicator"] not in indicators:
                missing_ind.add(o["indicator"])
            wb_obs.append({"id": f"o{on:03d}", "from": c["id"], "to": o["indicator"], "kind": "observation",
                           "sign": o["sign"], "relation": f"{trigger(c['kind'])}_leads_to_{response('indicator', o['sign'])}",
                           "scale": "native", "reliability": None, "note": c.get("observation_note"),
                           "review_state": "carried_over"})
    all_ids = {**concepts, **wb_concepts}
    wb_edges = []
    for i, e in enumerate(wb["edges"], 1):
        for end in ("from", "to"):
            if e[end] not in all_ids:
                errors.append(f"waterbody edge endpoint {e[end]} unknown")
        fk, tk = all_ids[e["from"]]["kind"], all_ids[e["to"]]["kind"]
        wb_edges.append({"id": f"w{i:03d}", "from": e["from"], "to": e["to"],
                         "from_entity_type": e.get("from_entity_type", all_ids[e["from"]]["entity_type"]),
                         "to_entity_type": e.get("to_entity_type", all_ids[e["to"]]["entity_type"]),
                         "kind": e["kind"], "sign": e["sign"],
                         "relation": f"{trigger(fk)}_leads_to_{response(tk, e['sign'])}",
                         "claim_type": "causal", "mechanism": e["mechanism"], "applies_in": None,
                         "context_effects": [], "spatial": e["spatial"], "evidence": [], "flags": ["added"],
                         "review_state": "raw", "note": e.get("note")})
    links = wb["links"]
    for l in links:
        if l["mws"] not in concepts or l["waterbody"] not in wb_concepts:
            errors.append(f"link {l} has unknown ends")

    # ---- validation ---------------------------------------------------------
    for e in edges + wb_edges:
        for end in ("from", "to"):
            if e[end] not in all_ids:
                errors.append(f"{e['id']}: {end} {e[end]} unknown")
        if e["kind"] == "accumulation" and (all_ids[e["from"]]["kind"] != "flow" or all_ids[e["to"]]["kind"] != "stock"):
            errors.append(f"{e['id']}: accumulation must run flow -> stock")
    if missing_ind - {x for x in missing_ind if x in indicators and indicators[x].get("found_in_seft")}:
        pass  # reported in the changelog, not an error: some indicators come from village tables
    if errors:
        print("ERRORS:\n  " + "\n  ".join(errors))
        sys.exit(1)

    linked = {e["from"] for e in edges + wb_edges} | {e["to"] for e in edges + wb_edges}
    orphans = sorted(c for c in concepts if c not in linked)
    observed = {e["from"] for e in obs_edges}
    unobserved = sorted(c["id"] for c in concepts.values() if c["kind"] != "condition" and c["id"] not in observed)

    # ---- instances: SEFT ground truth as label records ----------------------
    gt_dir = ROOT / "config" / "groundtruth"
    gt, pathways = load(gt_dir / "final_ground_truth.json"), load(gt_dir / "pathways.json")["pathways"]
    resolution = load(gt_dir / "resolution.json")
    labels, ln = [], 0
    for ps, sec in gt.items():
        for pw, d in sec.items():
            pkey = f"{ps}.{pw}"
            rules = pathways.get(pkey, {}).get("atlas_rules", [])
            for polarity in ("positive", "negative"):
                for item in d.get(polarity, []):
                    ln += 1
                    loc = resolution.get(item.get("block_name", ""), {})
                    labels.append({
                        "id": f"lbl_seft_{ln:04d}", "record_type": "label",
                        "entity": {"type": "mws", "id": item["uid"], "state": loc.get("state"),
                                   "district": loc.get("district"), "tehsil": loc.get("tehsil")},
                        "period": None,
                        "kg_refs": {"conditions": rules, "pathway": pkey},
                        "value": "holds" if polarity == "positive" else "does_not_hold",
                        "scope": f"any of the pathway's conditions ({pkey})",
                        "source": {"type": "signal_verification_sheet",
                                   "file": "config/groundtruth/final_ground_truth.json"},
                        "reliability": None, "review_state": "carried_over",
                        "note": "Period not recorded in the source file.",
                    })

    meta = {"schema": "core-kg 0.1", "source": "SEFT", "seft_version": cg.get("version"),
            "seft_commit": seft_commit(), "generated": str(date.today())}
    dump({"_meta": meta, "concepts": list(concepts.values())}, KG / "concepts.json")
    dump({"_meta": meta, "edges": edges + obs_edges}, KG / "edges.json")
    dump({"_meta": meta, "concepts": list(wb_concepts.values())}, KG / "waterbody" / "concepts.json")
    dump({"_meta": meta, "edges": wb_edges + wb_obs}, KG / "waterbody" / "edges.json")
    dump({"_meta": meta, "indicators": sorted(indicators.values(), key=lambda x: x["id"])}, KG / "indicators.json")
    dump({"_meta": meta, "links": links}, KG / "links.json")
    dump({"_meta": {**meta, "format": "entity-data/README.md"}, "records": labels},
         ENT / "labels_seft_groundtruth.json")

    # ---- changelog ----------------------------------------------------------
    kinds = Counter(c["kind"] for c in concepts.values())
    ekinds = Counter(e["kind"] for e in edges + obs_edges)
    L = []
    L.append("# Changelog: SEFT causal graph to CoRE KG schema v0.1\n")
    L.append(f"Generated {meta['generated']} by `code/seft_to_grounded_kg/transform_seft.py` from SEFT `knowledge/causal_graph.json` "
             f"version {meta['seft_version']}, commit `{meta['seft_commit'][:12]}`. SEFT files are not changed.\n")
    if spec.get("update_log"):
        L.append("## Updates\n")
        for u in spec["update_log"]:
            L.append(f"- {u['date']}, SEFT `{u['seft_commit']}`: {u['change']}")
        L.append("")
    L.append("## Summary\n")
    L.append(f"- SEFT: {len(seft_nodes)} nodes, {len(cg['edges'])} edges, {len(rule_ids)} rules.")
    L.append(f"- KG (MWS): {len(concepts)} concepts ({', '.join(f'{v} {k}' for k, v in sorted(kinds.items()))}), "
             f"of which {len(rule_ids)} are rule conditions; {len(edges) + len(obs_edges)} edges "
             f"({', '.join(f'{v} {k}' for k, v in sorted(ekinds.items()))}).")
    L.append(f"- KG (waterbody): {len(wb_concepts)} concepts, {len(wb_edges)} edges and {len(wb_obs)} observation "
             f"edges; {len(links)} MWS-waterbody links.")
    L.append(f"- Indicators in the registry: {len(indicators)}; referenced but not found in SEFT's variables files: "
             f"{len(missing_ind)}.")
    L.append(f"- Edges re-signed: {len(log_resigned)}; re-routed to a split node: {len(log_rerouted)}; kind set by "
             f"hand: {len(log_kind)}; SEFT edges turned into context effects: {len(modifiers)}; added: "
             f"{len(spec['new_edges'])}.")
    L.append(f"- Ground-truth labels converted to instance records: {len(labels)}.\n")

    L.append("## Node splits and retyping\n")
    L.append("| SEFT node | SEFT type | SEFT label | New concepts (kind) |")
    L.append("| --- | --- | --- | --- |")
    for nid, node in seft_nodes.items():
        new = split_into.get(nid, [])
        cells = ", ".join(f"`{x}` ({concepts[x]['kind']})" for x in new)
        L.append(f"| `{nid}` | {node['type']} | {node['label']} | {cells}{' **split**' if len(new) > 1 else ''} |")
    L.append("\nAdded concept with no SEFT node: `groundwater_recharge` (flow).")
    L.append(f"\nEach of the {len(rule_ids)} rules in `stresses` becomes a causal condition with the rule's id.\n")

    L.append("## Edges re-signed\n")
    L.append("SEFT's outcome nodes have no fixed orientation: some edges read `O_rabi` as rabi cropped area, others "
             "as reduced rabi area. In the schema every variable rises with more of the named thing, and every "
             "condition with holding. These edges were re-signed to fit that rule; the SEFT reading is kept in "
             "`seft_edge`.\n")
    L.append("| Edge | SEFT | KG | Reason |")
    L.append("| --- | --- | --- | --- |")
    for rec, e in log_resigned:
        L.append(f"| {rec['id']} `{rec['from']}` -> `{rec['to']}` | `{e['from']}` {e['sign']} `{e['to']}` | "
                 f"{rec['sign']} | {rec.get('note', '')} |")

    L.append("\n## Edges re-routed to split nodes\n")
    L.append("| Edge | SEFT | KG | Note |")
    L.append("| --- | --- | --- | --- |")
    for rec, e in log_rerouted:
        L.append(f"| {rec['id']} | `{e['from']}` -> `{e['to']}` | `{rec['from']}` -> `{rec['to']}` | "
                 f"{rec.get('note', '')} |")

    L.append("\n## Modifier edges turned into context effects\n")
    L.append("Two SEFT edges described something that changes how strongly another edge acts, not a cause. They are "
             "no longer edges; each is recorded as a `context_effects` entry on the edges it modifies, with the "
             "context, the direction of the effect (amplifies or dampens), the reasoning, and the original SEFT edge "
             "and sources.\n")
    for key, mod in modifiers.items():
        targets = sorted({e["id"] for k, e, m in log_mod if k == key})
        L.append(f"- **`{key}`** -> context `{mod['context']}`, {mod['effect']}, on {', '.join(targets)}. "
                 f"{mod['note']}")

    L.append("\n## Edge kinds set by hand\n")
    for rec, e in log_kind:
        L.append(f"- {rec['id']} `{rec['from']}` -> `{rec['to']}`: {rec['kind']}")
    L.append("- SEFT edges whose mechanism reads \"Defines the stress\" became definitional edges (variable -> condition).")
    L.append(f"- Each entry of a SEFT node's `indicators` list became an observation edge ({len(obs_edges)} at MWS "
             f"level), with a sign where the indicator runs opposite to the concept.")

    L.append("\n## Edges added\n")
    for e in edges:
        if "added" in e["flags"]:
            L.append(f"- {e['id']} `{e['from']}` -> `{e['to']}` ({e['kind']}, {e['sign']}): {e['note']}")

    L.append("\n## Flags for review\n")
    L.append("### Shortcut edges\n")
    L.append("In the schema a stock changes only through flows (accumulation edges). A shortcut is a mechanism edge "
             "that points straight at a stock, leaving the flow in between unnamed. Shortcuts are allowed, and rules "
             "can use them, but they hide the place where an intervention or a measurement would act. Each note "
             "says which flow is hidden and how the edge could be expanded.\n")
    for e in edges:
        if "shortcut" in e["flags"]:
            L.append(f"- **{e['id']} `{e['from']}` -> `{e['to']}`.** {e.get('note', '')}")
    L.append("\n### Shortcuts already expanded\n")
    L.append("These SEFT edges pointed at groundwater storage. They now act on the new `groundwater_recharge` flow, "
             "which reaches storage through accumulation edge "
             f"{next(x['id'] for x in edges if x['from'] == 'groundwater_recharge' and x['to'] == 'groundwater_storage')}. "
             "Nothing to decide unless the expansion is wrong.\n")
    for e in edges:
        if "shortcut_expanded" in e["flags"]:
            L.append(f"- {e['id']} `{e['from']}` -> `{e['to']}`")
    L.append("\n### Concepts with no edges\n")
    L.append("These concepts exist (split from a SEFT node, or created from a SEFT rule) but no edge reaches them "
             "yet, so no rule pathway or what-if query can pass through them.\n")
    for o in orphans:
        L.append(f"- **`{o}`.** {concepts[o].get('review_note', '')}")
    L.append("\n### Variables with no indicator\n")
    L.append("No dataset column observes these variables, so a rule can only learn their value from a community "
             "input, or treat it as unknown. Each note names candidate indicators or questions.\n")
    for u in unobserved:
        L.append(f"- **`{u}`.** {concepts[u].get('review_note', '')}")
    L.append("\n### Indicators referenced but not in SEFT's variables files\n")
    L.append("These come from SEFT node `indicators` lists but are not defined in `variables.json`; most are village "
             "or flat-table columns. They are kept in the registry with `found_in_seft: false`.\n")
    L.append(", ".join(f"`{m}`" for m in sorted(missing_ind)) or "none")
    L.append("\n### Evidence\n")
    L.append("Every SEFT `sources` id is carried as an evidence item with method family `unverified` and review "
             "state `raw`; SEFT's hand-set confidence is kept as `confidence_seft` until confidence is computed.\n")

    L.append("## Waterbody and cross-catalogue additions\n")
    for e in wb_edges:
        L.append(f"- {e['id']} `{e['from']}` ({e['from_entity_type']}) -> `{e['to']}` ({e['to_entity_type']}), "
                 f"{e['spatial']}: {e['mechanism']}")
    for l in links:
        L.append(f"- link `{l['mws']}` (MWS) <-> `{l['waterbody']}` (waterbody), {l['relation']}: {l['aggregate']}")
    (KG / "CHANGELOG.md").write_text("\n".join(L) + "\n", encoding="utf-8")

    print(f"ok: {len(concepts)} concepts, {len(edges)} edges + {len(obs_edges)} observation; waterbody "
          f"{len(wb_concepts)} concepts, {len(wb_edges)} + {len(wb_obs)} obs; {len(indicators)} indicators "
          f"({len(missing_ind)} not in SEFT); {len(labels)} labels; orphans {len(orphans)}, unobserved {len(unobserved)}")


if __name__ == "__main__":
    main()
