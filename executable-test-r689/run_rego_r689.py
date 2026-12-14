"""Run the R6, R8 and R9 scenario suite through the generated Rego
policy under the real OPA engine.

For each scenario: build the OPA data document from
scenarios_r689.json, compute each edge's frozen scopes and frozen
provenance entries the way the reference model does (dynamic
evaluation of the delegator at the edge's creation time, performed
by this same Rego policy), cross-check them against the reference
model's own frozen records from run_reference_r689.py, inject them
into the edge records, then evaluate every test in the suite.

The deep_chain depth test is additionally run against the shallow
policy (stages 0..3), whose unrolling bound is below the chain's
longest path, to record where bounded unrolling diverges.

Output: results/rego_r689.json (results in the same canonical form
as the reference run, plus frozen cross-checks and convergence
failures).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPA = HERE.parent / "executable-test" / "tools" / "opa"
POLICY = HERE / "qrvx_r689_gen.rego"
SHALLOW = HERE / "qrvx_r689_shallow.rego"
WORK = HERE / "results" / "rego_work"
WORK.mkdir(parents=True, exist_ok=True)

SETTINGS = {
    "A_dynamic": ("A", "dynamic"),
    "B_dynamic": ("B", "dynamic"),
    "A_snapshot": ("A", "snapshot"),
    "B_snapshot": ("B", "snapshot"),
}
DUMMY_PRESENTED = {"holder": "", "a": "", "r": "", "c": "", "chain": []}


def scope_obj(triple):
    return {"action": triple[0], "resource": triple[1], "context": triple[2]}


def opa_eval(policy: Path, data_file: Path, input_obj: dict):
    inp = WORK / "input.json"
    inp.write_text(json.dumps(input_obj))
    proc = subprocess.run(
        [str(OPA), "eval", "--data", str(policy), "--data", str(data_file),
         "--input", str(inp), "--format", "json", "data.qrvx"],
        capture_output=True, text=True, timeout=300,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"opa eval failed: {proc.stderr.strip()[:800]}")
    out = json.loads(proc.stdout)
    if not out.get("result"):
        return None
    return out["result"][0]["expressions"][0]["value"]


def base_input(t, variant, mode, **kw):
    inp = {
        "principal": "", "action": "", "resource": "", "context": "",
        "t": t, "variant": variant, "mode": mode,
        "actor": "", "requester": "", "presented": DUMMY_PRESENTED,
    }
    inp.update(kw)
    return inp


def system_doc(spec, contexts, frozen_scopes=None, frozen_entries=None, with_denies=True):
    edges = []
    for e in spec["edges"]:
        rec = {
            "id": e["id"], "delegator": e["delegator"], "delegate": e["delegate"],
            "scopes": [scope_obj(s) for s in e["scopes"]],
            "required_tags": e["required_tags"],
            "valid_from": e["valid_from"], "expiry": e["expiry"],
            "revoked_at": e["revoked_at"],
            "frozen": [scope_obj(s) for s in (frozen_scopes or {}).get(e["id"], [])],
            "frozen_entries": [
                {"a": a, "r": r, "c": c, "chain": ch if ch is not None else []}
                for a, r, c, ch in (frozen_entries or {}).get(e["id"], [])
            ],
        }
        edges.append(rec)
    return {
        "system": {
            "root": "ROOT",
            "contexts": contexts,
            "principals": spec["principals"],
            "grants": [
                {
                    "id": g["id"], "principal": g["principal"],
                    "scopes": [scope_obj(s) for s in g["scopes"]],
                    "valid_from": g["valid_from"], "expiry": g["expiry"],
                    "revoked_at": g["revoked_at"],
                }
                for g in spec["grants"]
            ],
            "edges": edges,
            "denies": spec["denies"] if with_denies else [],
        }
    }


def canon_scopes(eff_obj, principals):
    out = {}
    for p in principals:
        ss = (eff_obj or {}).get(p) or []
        out[p] = sorted([s["action"], s["resource"], s["context"]] for s in ss)
    return out


def canon_entries(ent_obj, principals):
    out = {}
    for p in principals:
        es = (ent_obj or {}).get(p) or []
        out[p] = sorted(
            [e["a"], e["r"], e["c"], e["chain"] if e["chain"] else None] for e in es
        )
    return out


def canon_violations(viol):
    return sorted(
        [v["principal"], v["action"], v["resource"], v["context"]]
        for v in (viol or [])
    )


def main() -> None:
    suite = json.loads((HERE / "scenarios_r689.json").read_text())
    contexts = suite["contexts"]
    reference = json.loads((HERE / "results" / "reference_r689.json").read_text())
    ref_by_name = {s["name"]: s for s in reference["scenarios"]}

    out = {"scenarios": [], "frozen_mismatches": []}

    for spec in suite["scenarios"]:
        ref = ref_by_name[spec["name"]]
        # Step 1: frozen scopes and frozen entries per edge, computed
        # by the Rego policy itself (variant A, dynamic, at the
        # edge's creation time), cross-checked against the reference.
        # The reference model freezes at construction time, and the
        # paper's construction order adds deny rules after the edges,
        # so its frozen sets are computed with no deny rules present.
        # The primary computation therefore withholds denies, exactly
        # as in the R1 to R3 test. A second computation with denies
        # present is recorded for the trace: it differs only in the
        # deny scenario, which is the construction-order effect the
        # earlier report documented.
        base_file = WORK / f"{spec['name']}_base.json"
        base_file.write_text(json.dumps(system_doc(spec, contexts, with_denies=False)))
        full_file = WORK / f"{spec['name']}_base_full.json"
        full_file.write_text(json.dumps(system_doc(spec, contexts, with_denies=True)))
        frozen_scopes, frozen_entries = {}, {}
        for e in spec["edges"]:
            pkg_full = opa_eval(POLICY, full_file, base_input(
                e["valid_from"], "A", "dynamic", principal=e["delegator"]))
            eff_full = canon_scopes(pkg_full.get("eff"), spec["principals"])
            if sorted([list(s) for s in e["scopes"]
                       if set(e["required_tags"]) <= set(contexts[s[2]])
                       and tuple(s) in {tuple(x) for x in eff_full[e["delegator"]]}]) != \
                    ref["frozen_scopes"].get(e["id"], []):
                out.setdefault("frozen_with_denies_differences", []).append(
                    {"scenario": spec["name"], "edge": e["id"]})
            pkg = opa_eval(POLICY, base_file, base_input(
                e["valid_from"], "A", "dynamic", principal=e["delegator"]))
            eff = canon_scopes(pkg.get("eff"), spec["principals"])
            ent = canon_entries(pkg.get("ent"), spec["principals"])
            eff_triples = {tuple(x) for x in eff[e["delegator"]]}
            keep_scopes = []
            for s in e["scopes"]:
                if set(e["required_tags"]) <= set(contexts[s[2]]) and tuple(s) in eff_triples:
                    keep_scopes.append(list(s))
            frozen_scopes[e["id"]] = sorted(keep_scopes)
            keep_entries = []
            for a, r, c, ch in ent[e["delegator"]]:
                if [a, r, c] in [list(x) for x in e["scopes"]] and \
                        set(e["required_tags"]) <= set(contexts[c]):
                    keep_entries.append([a, r, c, ch])
            frozen_entries[e["id"]] = sorted(keep_entries)
            if ref["frozen_scopes"].get(e["id"], []) != frozen_scopes[e["id"]]:
                out["frozen_mismatches"].append({
                    "scenario": spec["name"], "edge": e["id"], "kind": "scopes",
                    "reference": ref["frozen_scopes"].get(e["id"], []),
                    "rego": frozen_scopes[e["id"]]})
            if ref["frozen_entries"].get(e["id"], []) != frozen_entries[e["id"]]:
                out["frozen_mismatches"].append({
                    "scenario": spec["name"], "edge": e["id"], "kind": "entries",
                    "reference": ref["frozen_entries"].get(e["id"], []),
                    "rego": frozen_entries[e["id"]]})

        # Step 2: full data with frozen injected; run every test.
        data_file = WORK / f"{spec['name']}.json"
        data_file.write_text(json.dumps(system_doc(spec, contexts, frozen_scopes, frozen_entries)))
        rec = {"name": spec["name"], "rule": spec["rule"], "results": [],
               "convergence_failures": []}

        def run(inp, policy=POLICY):
            pkg = opa_eval(policy, data_file, inp)
            if pkg.get("eff") != pkg.get("eff_prev") or pkg.get("ent") != pkg.get("ent_prev"):
                rec["convergence_failures"].append({"input": inp})
            return pkg

        for test in spec["tests"]:
            kind = test["kind"]
            if kind == "decision":
                res = {}
                for label in test["settings"]:
                    variant, mode = SETTINGS[label]
                    pkg = run(base_input(
                        test["t"], variant, mode,
                        principal=test["principal"], action=test["action"],
                        resource=test["resource"], context=test["context"],
                        actor=test["principal"], requester=test["principal"]))
                    res[label] = pkg["decision"]["allow"]
                rec["results"].append({"test": test, "rego": res})
            elif kind == "eff_sets":
                res = {}
                for label in test["settings"]:
                    variant, mode = SETTINGS[label]
                    pkg = run(base_input(test["t"], variant, mode))
                    res[label] = canon_scopes(pkg.get("eff"), spec["principals"])
                rec["results"].append({"test": test, "rego": res})
            elif kind == "ent_sets":
                res = {}
                for label in test["settings"]:
                    variant, mode = SETTINGS[label]
                    pkg = run(base_input(test["t"], variant, mode))
                    res[label] = canon_entries(pkg.get("ent"), spec["principals"])
                rec["results"].append({"test": test, "rego": res})
            elif kind == "containment":
                res = {}
                for label in test["settings"]:
                    variant, mode = SETTINGS[label]
                    pkg = run(base_input(test["t"], variant, mode))
                    res[label] = canon_violations(pkg.get("violations"))
                rec["results"].append({"test": test, "rego": res})
            elif kind == "on_behalf":
                pkg = run(base_input(
                    test["t"], test["variant"], test["mode"],
                    principal=test["actor"], action=test["action"],
                    resource=test["resource"], context=test["context"],
                    actor=test["actor"], requester=test["requester"]))
                rec["results"].append({"test": test, "rego": {"allowed": pkg["on_behalf"]["allow"]}})
            elif kind == "verify":
                pkg = run(base_input(
                    test["t"], test["variant"], test["mode"],
                    presented={"holder": test["holder"], "a": test["action"],
                               "r": test["resource"], "c": test["context"],
                               "chain": test["chain"] if test["chain"] is not None else []}))
                rec["results"].append({"test": test, "rego": {"verified": pkg["verified"]}})
            elif kind == "depth":
                inp = base_input(
                    test["t"], "A", "dynamic",
                    principal=test["principal"], action=test["action"],
                    resource=test["resource"], context=test["context"],
                    actor=test["principal"], requester=test["principal"])
                pkg = run(inp)
                shallow = opa_eval(SHALLOW, data_file, inp)
                rec["results"].append({"test": test, "rego": {
                    "allowed": pkg["decision"]["allow"],
                    "eff_for_principal": canon_scopes(pkg.get("eff"), spec["principals"])[test["principal"]],
                    "shallow_allowed": shallow["decision"]["allow"],
                    "shallow_eff_for_principal": canon_scopes(shallow.get("eff"), spec["principals"])[test["principal"]],
                }})
            else:
                raise ValueError(kind)
        out["scenarios"].append(rec)

    (HERE / "results" / "rego_r689.json").write_text(json.dumps(out, indent=1))
    n = sum(len(s["results"]) for s in out["scenarios"])
    conv = sum(len(s["convergence_failures"]) for s in out["scenarios"])
    print(f"rego r689: {len(out['scenarios'])} scenarios, {n} tests; "
          f"frozen mismatches: {len(out['frozen_mismatches'])}; convergence failures: {conv}; "
          f"frozen differences with denies present: {len(out.get('frozen_with_denies_differences', []))}")


if __name__ == "__main__":
    main()
