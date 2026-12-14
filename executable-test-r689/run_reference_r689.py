"""Run the R6, R8 and R9 scenario suite through the paper's
reference evaluator: qrvx/model.py for authority and containment,
qrvx/provenance.py for provenance entries, chain verification and
the on-behalf check. Both are the paper's own artefacts, unmodified.

Construction order mirrors the paper's scenario code and the R1 to
R3 test: grants first, delegation edges in listed order,
revocations applied after construction, deny rules last.

Output: results/reference_r689.json, one record per test in the
suite, in canonical form for comparison against the Rego runs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARTEFACTS = HERE.parent / "scalability" / "artefacts"
sys.path.insert(0, str(ARTEFACTS))

from qrvx.model import Composition, Context, DenyRule, EvalMode, Scope  # noqa: E402
from qrvx.provenance import ProvEntry, ProvenanceSystem  # noqa: E402

SETTINGS = {
    "A_dynamic": (Composition.WHOLE_ATOM, EvalMode.DYNAMIC),
    "B_dynamic": (Composition.RECOMBINE, EvalMode.DYNAMIC),
    "A_snapshot": (Composition.WHOLE_ATOM, EvalMode.SNAPSHOT),
    "B_snapshot": (Composition.RECOMBINE, EvalMode.SNAPSHOT),
}


def build_system(spec, contexts, composition, mode):
    sys_ = ProvenanceSystem(root="ROOT", composition=composition, mode=mode)
    for p in spec["principals"]:
        sys_.add_principal(p)
    ctx = {name: Context(name, frozenset(tags)) for name, tags in contexts.items()}

    def scopes(triples):
        return {Scope(a, r, ctx[c]) for a, r, c in triples}

    grant_objs = {}
    for g in spec["grants"]:
        grant_objs[g["id"]] = sys_.grant(
            g["principal"], scopes(g["scopes"]),
            valid_from=g["valid_from"], expiry=g["expiry"],
        )
    edge_objs = {}
    for e in spec["edges"]:
        edge_objs[e["id"]] = sys_.delegate(
            e["delegator"], e["delegate"], scopes(e["scopes"]),
            required_tags=e["required_tags"], created_at=e["valid_from"],
            expiry=e["expiry"],
        )
    for g in spec["grants"]:
        if g["revoked_at"] is not None:
            grant_objs[g["id"]].revoked_at = g["revoked_at"]
    for e in spec["edges"]:
        if e["revoked_at"] is not None:
            edge_objs[e["id"]].revoked_at = e["revoked_at"]
    for d in spec["denies"]:
        sys_.add_deny(DenyRule(
            principal=d["principal"], action=d["action"],
            resource=d["resource"], context_name=d["context_name"],
        ))
    return sys_, ctx, edge_objs


def scope_list(scope_set):
    return sorted([s.action, s.resource, s.context.name] for s in scope_set)


def entry_list(entry_set):
    return sorted(
        [e.scope.action, e.scope.resource, e.scope.context.name,
         list(e.chain) if e.chain is not None else None]
        for e in entry_set
    )


def run_test(sys_, ctx, test):
    kind = test["kind"]
    if kind == "decision":
        out = {}
        for label in test["settings"]:
            comp, mode = SETTINGS[label]
            d = sys_.check(test["principal"], test["action"], test["resource"],
                           ctx[test["context"]], test["t"], mode)
            out[label] = d.allowed
        return out
    if kind == "eff_sets":
        out = {}
        for label in test["settings"]:
            comp, mode = SETTINGS[label]
            eff = sys_._eff_all(test["t"], mode)
            out[label] = {p: scope_list(eff.get(p, set())) for p in sys_.principals}
        return out
    if kind == "ent_sets":
        out = {}
        for label in test["settings"]:
            comp, mode = SETTINGS[label]
            ent = sys_._entries_all(test["t"], mode)
            out[label] = {p: entry_list(ent.get(p, set())) for p in sys_.principals}
        return out
    if kind == "containment":
        out = {}
        for label in test["settings"]:
            comp, mode = SETTINGS[label]
            viol = sys_.invariant_violations(test["t"], mode)
            flat = []
            for p, by_ctx in viol.items():
                for c, ss in by_ctx.items():
                    for s in ss:
                        flat.append([p, s.action, s.resource, s.context.name])
            out[label] = sorted(flat)
        return out
    if kind == "on_behalf":
        mode = EvalMode.DYNAMIC if test["mode"] == "dynamic" else EvalMode.SNAPSHOT
        d = sys_.check_on_behalf_of(
            test["actor"], test["action"], test["resource"],
            ctx[test["context"]], test["t"], test["requester"], mode,
        )
        return {"allowed": d.allowed, "reason": d.reason}
    if kind == "verify":
        mode = EvalMode.DYNAMIC if test["mode"] == "dynamic" else EvalMode.SNAPSHOT
        chain = tuple(test["chain"]) if test["chain"] is not None else None
        entry = ProvEntry(
            Scope(test["action"], test["resource"], ctx[test["context"]]), chain
        )
        return {"verified": sys_.verify_entry(test["holder"], entry, test["t"], mode)}
    if kind == "depth":
        d = sys_.check(test["principal"], test["action"], test["resource"],
                       ctx[test["context"]], test["t"], EvalMode.DYNAMIC)
        eff = sys_._eff_all(test["t"], EvalMode.DYNAMIC)
        return {"allowed": d.allowed,
                "eff_for_principal": scope_list(eff.get(test["principal"], set()))}
    raise ValueError(f"unknown test kind {kind}")


def main() -> None:
    suite = json.loads((HERE / "scenarios_r689.json").read_text())
    contexts = suite["contexts"]
    out = {"scenarios": []}
    for spec in suite["scenarios"]:
        rec = {"name": spec["name"], "rule": spec["rule"], "results": []}
        # One build per (variant, mode) pair the tests touch: the
        # evaluator's composition and default mode are build-time
        # properties, and check-level mode overrides cover the rest.
        builds = {}
        needed = set()
        for test in spec["tests"]:
            if "settings" in test:
                for label in test["settings"]:
                    needed.add(SETTINGS[label][0])
            if test["kind"] in ("on_behalf", "verify"):
                needed.add(Composition.WHOLE_ATOM if test["variant"] == "A"
                           else Composition.RECOMBINE)
            if test["kind"] == "depth":
                needed.add(Composition.WHOLE_ATOM)
        for comp in needed:
            builds[comp] = build_system(spec, contexts, comp, EvalMode.DYNAMIC)
        sys_main, ctx, edge_objs = builds[Composition.WHOLE_ATOM] \
            if Composition.WHOLE_ATOM in builds else next(iter(builds.values()))
        rec["frozen_scopes"] = {
            eid: scope_list(e.frozen_scopes) for eid, e in edge_objs.items()
        }
        rec["frozen_entries"] = {
            eid: entry_list(sys_main._frozen_entries.get(eid, frozenset()))
            for eid in edge_objs
        }
        for test in spec["tests"]:
            if "settings" in test:
                # Settings span compositions: run each setting against
                # a build of its own composition.
                merged = {}
                for label in test["settings"]:
                    comp, mode = SETTINGS[label]
                    s_, c_, _ = builds[comp]
                    single = dict(test, settings=[label])
                    merged.update(run_test(s_, c_, single))
                rec["results"].append({"test": test, "reference": merged})
            elif test["kind"] in ("on_behalf", "verify"):
                comp = Composition.WHOLE_ATOM if test["variant"] == "A" \
                    else Composition.RECOMBINE
                s_, c_, _ = builds[comp]
                rec["results"].append({"test": test, "reference": run_test(s_, c_, test)})
            else:
                rec["results"].append({"test": test, "reference": run_test(sys_main, ctx, test)})
        out["scenarios"].append(rec)
    (HERE / "results" / "reference_r689.json").write_text(json.dumps(out, indent=1))
    n = sum(len(s["results"]) for s in out["scenarios"])
    print(f"reference r689: {len(out['scenarios'])} scenarios, {n} tests")


if __name__ == "__main__":
    main()
