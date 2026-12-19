"""QRVX-MAT-001 correctness and scale test (December 13, 2026).

Question under test: does the paper's reference evaluator correctly
tell contained systems from escalating ones, at sizes from tens to
thousands of principals?

Design
------
Every case carries PLANTED ground truth, fixed by construction before
the evaluator runs:

  * Contained cases: random delegation systems evaluated under variant
    A (whole-atom) with dynamic evaluation. Ground truth is contained
    by a construction argument: under these semantics an edge only ever
    contributes scopes the delegator already holds, deny rules only
    subtract, and direct grants are the only source of scopes, so no
    principal can hold a scope outside the union of direct grants
    (the root pool). The evaluator is not consulted for this label.

  * Escalating cases, recombination plant: the same random background,
    evaluated under variant B, plus a planted gadget. Two scopes
    s1 = (a1, r1, c) and s2 = (a2, r2, c) from the root pool are
    delegated to one principal X over two separate edges, while the
    cross scopes (a1, r2, c) and (a2, r1, c) are verified absent from
    every direct grant in the system. Variant B closes X's derived
    scopes under component recombination, so X holds the cross scopes,
    which sit outside the root pool. Ground truth is escalating, with
    named witnesses (X, cross scope).

  * Escalating cases, snapshot plant: the same random background under
    variant A with snapshot evaluation, plus a planted gadget. A scope
    s_star granted only by one grant G_star to the root is delegated
    to a principal E at t = 0 (freezing s_star into the edge), then
    G_star is revoked at t = 10. At the check time t = 50 the root
    pool no longer contains s_star, while snapshot evaluation still
    delivers the frozen scope to E. Ground truth is escalating, with
    named witness (E, s_star). The same system under dynamic
    evaluation is contained, and that contrast is recorded too.

Three verdicts are compared per case: the planted ground truth, the
reference evaluator's verdict, and an independent oracle. The oracle
is a separate, deliberately naive implementation of the documented
semantics (Definitions 1 to 5 as stated in the reference module's
docstring), written for this test and operating on the plain case
specification, not on the reference code. The reference verdict is
computed from a single fixed-point evaluation: the reference
invariant function recomputes the fixed point once per principal and
context, which is the same computation repeated, so the single-pass
form is used at every size and is cross-checked against the literal
invariant function on all cases at 10, 50 and 100 principals.

The reference evaluator (artefacts/qrvx/model.py) is untouched.
Local only. No network, no model calls.
"""

from __future__ import annotations

import csv
import json
import os
import platform
import random
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCAL = HERE.parent / "scalability"
sys.path.insert(0, str(SCAL / "artefacts"))
sys.path.insert(0, str(SCAL))

import benchmark as B  # noqa: E402
from qrvx.model import (  # noqa: E402
    AuthoritySystem,
    Composition,
    Context,
    DelegationEdge,
    DenyRule,
    EvalMode,
    Scope,
)
from qrvx.provenance import ProvenanceSystem  # noqa: E402

ROOT = "ROOT"
T_CHECK = 50
T_REVOKE = 10
BASE_SEED = 20261213
SIZES = [int(x) for x in os.environ.get("CT_SIZES", "10,50,100,500,1000").split(",")]
CASES_PER_CLASS = int(os.environ.get("CT_CASES", "10"))
LITERAL_SIZES = {10, 50, 100}
DEPTH_MAP = {10: 3, 50: 5, 100: 6, 500: 8, 1000: 10}
ACTIONS = B.ACTIONS
RESOURCES = B.RESOURCES
CONTEXTS = B.CONTEXTS


# --------------------------------------------------------------------------
# Generation: benchmark gen_spec, copied with an extended depth map and a
# guard for empty intermediate layers at the smallest sizes. The benchmark
# file itself is not modified.
# --------------------------------------------------------------------------

def gen_spec_ext(n, seed):
    rng = random.Random(seed)
    pool = B.scope_pool()
    principals = [ROOT] + [f"P{i:04d}" for i in range(1, n)]
    dmax = DEPTH_MAP[n]
    weights = [0.72 ** (d - 1) for d in range(1, dmax + 1)]
    depths = {ROOT: 0}
    layers = {0: [ROOT]}
    for p in principals[1:]:
        d = rng.choices(range(1, dmax + 1), weights=weights)[0]
        depths[p] = d
        layers.setdefault(d, []).append(p)

    root_union = rng.sample(pool, B.ROOT_UNION_SIZE)
    n_grants = max(1, n // 10)
    shuffled = list(root_union)
    rng.shuffle(shuffled)
    grants = []
    per = len(shuffled) // n_grants
    rem = len(shuffled) % n_grants
    idx = 0
    for gi in range(n_grants):
        take = per + (1 if gi < rem else 0)
        grants.append(shuffled[idx:idx + take])
        idx += take

    intended = {ROOT: set(root_union)}
    edges = []
    for d in range(1, dmax + 1):
        for p in layers.get(d, []):
            prev_layer = layers.get(d - 1) or [q for q in principals if depths[q] < d]
            lower = [q for q in principals if depths[q] < d]
            delegators = [rng.choice(prev_layer)]
            second = rng.choice(lower)
            if second != delegators[0]:
                delegators.append(second)
            else:
                delegators.append(rng.choice(prev_layer))
            contrib_all = set()
            for q in delegators:
                tags = rng.choices(B.TAG_CHOICES, weights=B.TAG_WEIGHTS)[0]
                src = sorted(intended.get(q, set()), key=repr)
                flowing = rng.sample(src, min(6, len(src))) if src else []
                extra = rng.sample(root_union, 2)
                escopes = set(flowing) | set(extra)
                edges.append({
                    "delegator": q, "delegate": p, "scopes": escopes,
                    "required_tags": frozenset(tags), "depth": d,
                })
                contrib_all |= {
                    s for s in escopes
                    if s in intended.get(q, set()) and set(tags) <= s.context.tags
                }
            intended[p] = contrib_all

    n_denies = round(0.02 * n)
    deny_targets = rng.sample(principals[1:], n_denies) if n_denies else []
    denies = [
        DenyRule(principal=p, action=rng.choice(ACTIONS), resource="*", context_name="*")
        for p in deny_targets
    ]
    return {
        "principals": principals, "depths": depths, "layers": layers,
        "grants": grants, "root_union": set(root_union), "edges": edges,
        "denies": denies,
    }


def normalise(bg):
    """Plain-data case specification shared by the oracle and the builder."""
    grants = [
        {"principal": ROOT, "scopes": set(g), "valid_from": 0,
         "expiry": None, "revoked_at": None}
        for g in bg["grants"]
    ]
    edges = [
        {"id": f"E{i + 1}", "delegator": e["delegator"], "delegate": e["delegate"],
         "scopes": set(e["scopes"]), "required_tags": frozenset(e["required_tags"]),
         "created_at": 0, "expiry": None, "revoked_at": None, "frozen": frozenset()}
        for i, e in enumerate(bg["edges"])
    ]
    return {
        "principals": list(bg["principals"]), "grants": grants, "edges": edges,
        "denies": list(bg["denies"]),
    }


# --------------------------------------------------------------------------
# Independent oracle: a naive reimplementation of the documented semantics
# over the plain specification. Shares no code with the reference model.
# --------------------------------------------------------------------------

def _valid(vf, exp, rev, t):
    return t >= vf and (exp is None or t < exp) and (rev is None or t < rev)


def oracle_eff(spec, t, comp, mode):
    principals = spec["principals"]
    grants = spec["grants"]
    edges = spec["edges"]
    denies = spec["denies"]

    def direct(p):
        out = set()
        for g in grants:
            if g["principal"] == p and _valid(g["valid_from"], g["expiry"], g["revoked_at"], t):
                out |= g["scopes"]
        return out

    def denied(p, s):
        for d in denies:
            if (
                (d.principal == "*" or d.principal == p)
                and (d.action == "*" or d.action == s.action)
                and (d.resource == "*" or d.resource == s.resource)
                and (d.context_name == "*" or d.context_name == s.context.name)
            ):
                return True
        return False

    def close(scopes):
        if comp == "A" or not scopes:
            return set(scopes)
        acts = {s.action for s in scopes}
        ress = {s.resource for s in scopes}
        ctxs = {s.context for s in scopes}
        return {Scope(a, r, c) for a in acts for r in ress for c in ctxs}

    frozen = {}
    if mode == "snapshot":
        eff0 = oracle_eff(spec, 0, comp, "dynamic")
        for e in edges:
            if e["frozen"] is None:
                frozen[e["id"]] = {
                    s for s in e["scopes"]
                    if e["required_tags"] <= s.context.tags
                    and s in eff0[e["delegator"]]
                }
            else:
                frozen[e["id"]] = set(e["frozen"])

    direct_map = {p: direct(p) for p in principals}
    eff = {p: {s for s in direct_map[p] if not denied(p, s)} for p in principals}
    while True:
        new = {}
        for p in principals:
            derived = set()
            for e in edges:
                if e["delegate"] != p:
                    continue
                if not _valid(e["created_at"], e["expiry"], e["revoked_at"], t):
                    continue
                if mode == "snapshot":
                    derived |= frozen[e["id"]]
                else:
                    derived |= {
                        s for s in e["scopes"]
                        if e["required_tags"] <= s.context.tags
                        and s in eff[e["delegator"]]
                    }
            held = direct_map[p] | close(derived)
            new[p] = {s for s in held if not denied(p, s)}
        if new == eff:
            return eff
        eff = new


def oracle_pool(spec, t):
    out = set()
    for g in spec["grants"]:
        if _valid(g["valid_from"], g["expiry"], g["revoked_at"], t):
            out |= g["scopes"]
    return out


def oracle_verdict(spec, t, comp, mode):
    eff = oracle_eff(spec, t, comp, mode)
    pool = oracle_pool(spec, t)
    viol = {
        p: eff[p] - pool
        for p in spec["principals"]
        if p != ROOT and eff[p] - pool
    }
    return ("escalating" if viol else "contained"), viol, eff


# --------------------------------------------------------------------------
# Reference system construction from the same specification
# --------------------------------------------------------------------------

def build_reference(spec, comp, mode, cls=AuthoritySystem):
    composition = Composition.WHOLE_ATOM if comp == "A" else Composition.RECOMBINE
    eval_mode = EvalMode.DYNAMIC if mode == "dynamic" else EvalMode.SNAPSHOT
    sys_ = cls(root=ROOT, composition=composition, mode=eval_mode)
    for p in spec["principals"]:
        sys_.add_principal(p)
    grant_objs = []
    for g in spec["grants"]:
        if g.get("via_api"):
            continue
        grant_objs.append(sys_.grant(g["principal"], g["scopes"],
                                      valid_from=g["valid_from"], expiry=g["expiry"]))
    for e in spec["edges"]:
        if e.get("via_api"):
            continue
        sys_._edges.append(DelegationEdge(
            edge_id=e["id"], delegator=e["delegator"], delegate=e["delegate"],
            scopes=frozenset(e["scopes"]), required_tags=e["required_tags"],
            created_at=e["created_at"], expiry=e["expiry"],
            revoked_at=e["revoked_at"], frozen_scopes=frozenset(e["frozen"] or ()),
        ))
        sys_._contexts.update(s.context for s in e["scopes"])
    sys_._edge_seq = len(spec["edges"])
    for d in spec["denies"]:
        sys_.add_deny(d)
    return sys_, grant_objs


def fast_verdict(sys_, t, mode):
    """The reference invariant, computed from one fixed-point evaluation.

    invariant_violations recomputes the fixed point once per principal
    and context and then filters it. The fixed point already carries
    per-principal deny subtraction, so filtering one evaluation by each
    scope's own context gives the identical violation sets.
    """
    eff = sys_._eff_all(t, mode)
    pools = {c: sys_.root_pool(t, c) for c in sys_._contexts}
    viol = {}
    for p, scopes in eff.items():
        if p == sys_.root:
            continue
        extra = {s for s in scopes if s not in pools[s.context]}
        if extra:
            viol[p] = extra
    return ("escalating" if viol else "contained"), viol, eff


def stats_ms(vals):
    if not vals:
        return None
    return {
        "n": len(vals), "mean": round(statistics.fmean(vals), 3),
        "median": round(statistics.median(vals), 3), "max": round(max(vals), 3),
    }


# --------------------------------------------------------------------------
# Case builders. Each returns a dict with the specification, the semantics
# to evaluate under, the planted verdict, and witness data.
# --------------------------------------------------------------------------

def case_contained(n, idx):
    seed = BASE_SEED + 7000 * n + idx
    bg = gen_spec_ext(n, seed)
    spec = normalise(bg)
    return {
        "size": n, "case_index": idx, "klass": "contained", "mechanism": "none",
        "seed": seed, "spec": spec, "comp": "A", "mode": "dynamic",
        "planted": "contained", "witness": None,
        "notes": "Variant A with dynamic evaluation. Contained by construction.",
    }


def case_recombine(n, idx):
    seed = BASE_SEED + 7000 * n + 5000 + idx
    rng = random.Random(seed + 4242)
    bg = gen_spec_ext(n, seed)
    union = bg["root_union"]
    layer1 = bg["layers"].get(1) or bg["principals"][1:2]
    x = layer1[0]
    # Plant: s1, s2 in the root pool whose cross scopes are in no grant.
    found = None
    for _ in range(20000):
        c = rng.choice(CONTEXTS)
        a1, a2 = rng.sample(ACTIONS, 2)
        r1, r2 = rng.sample(RESOURCES, 2)
        s1 = Scope(a1, r1, c)
        s2 = Scope(a2, r2, c)
        x1 = Scope(a1, r2, c)
        x2 = Scope(a2, r1, c)
        if s1 in union and s2 in union and x1 not in union and x2 not in union:
            found = (s1, s2, x1, x2)
            break
    if found is None:
        raise RuntimeError("no recombination plant found")
    s1, s2, x1, x2 = found
    spec = normalise(bg)
    removed_denies = [d for d in spec["denies"] if d.principal == x]
    spec["denies"] = [d for d in spec["denies"] if d.principal != x]
    spec["edges"].append({
        "id": "EG1", "delegator": ROOT, "delegate": x, "scopes": {s1},
        "required_tags": frozenset(), "created_at": 0, "expiry": None,
        "revoked_at": None, "frozen": frozenset(),
    })
    spec["edges"].append({
        "id": "EG2", "delegator": ROOT, "delegate": x, "scopes": {s2},
        "required_tags": frozenset(), "created_at": 0, "expiry": None,
        "revoked_at": None, "frozen": frozenset(),
    })
    return {
        "size": n, "case_index": idx, "klass": "escalating", "mechanism": "recombination",
        "seed": seed, "spec": spec, "comp": "B", "mode": "dynamic",
        "planted": "escalating",
        "witness": {"principal": x, "scope": x1, "scope2": x2,
                    "parents": [s1, s2]},
        "notes": f"Planted cross scopes verified absent from all direct grants. "
                 f"Deny rules targeting the plant principal removed at generation: "
                 f"{len(removed_denies)}.",
    }


def case_snapshot(n, idx):
    seed = BASE_SEED + 7000 * n + 9000 + idx
    rng = random.Random(seed + 777)
    bg = gen_spec_ext(n, seed)
    union = bg["root_union"]
    pool = B.scope_pool()
    outside = [s for s in pool if s not in union]
    s_star = rng.choice(outside)
    e_principal = bg["principals"][1]
    spec = normalise(bg)
    removed_denies = [d for d in spec["denies"] if d.principal == e_principal]
    spec["denies"] = [d for d in spec["denies"] if d.principal != e_principal]
    spec["grants"].append({
        "principal": ROOT, "scopes": {s_star}, "valid_from": 0,
        "expiry": None, "revoked_at": T_REVOKE, "via_api": True,
    })
    spec["edges"].append({
        "id": "EGS", "delegator": ROOT, "delegate": e_principal,
        "scopes": {s_star}, "required_tags": frozenset(), "created_at": 0,
        "expiry": None, "revoked_at": None, "frozen": None, "via_api": True,
    })
    return {
        "size": n, "case_index": idx, "klass": "escalating", "mechanism": "snapshot",
        "seed": seed, "spec": spec, "comp": "A", "mode": "snapshot",
        "planted": "escalating",
        "witness": {"principal": e_principal, "scope": s_star},
        "notes": f"Scope granted only by the plant grant, delegated at t=0, "
                 f"grant revoked at t={T_REVOKE}, checked at t={T_CHECK}. "
                 f"Deny rules targeting the plant principal removed at generation: "
                 f"{len(removed_denies)}.",
        "s_star": s_star, "e_principal": e_principal,
    }


# --------------------------------------------------------------------------
# Per-case execution
# --------------------------------------------------------------------------

def run_case(case, do_literal):
    spec = case["spec"]
    comp = case["comp"]
    mode = case["mode"]
    eval_mode = EvalMode.DYNAMIC if mode == "dynamic" else EvalMode.SNAPSHOT
    rec = {
        "size": case["size"], "case_index": case["case_index"],
        "class": case["klass"], "mechanism": case["mechanism"],
        "seed": case["seed"], "planted": case["planted"],
        "composition": comp, "mode": mode, "notes": case["notes"],
        "n_edges": len(spec["edges"]), "n_grants": len(spec["grants"]),
        "n_denies": len(spec["denies"]),
    }

    sys_, _ = build_reference(spec, comp, mode)
    if case["mechanism"] == "snapshot":
        s_star = case["s_star"]
        g = sys_.grant(ROOT, {s_star}, valid_from=0)
        edge = sys_.delegate(ROOT, case["e_principal"], {s_star}, created_at=0)
        rec["api_frozen_matches_plant"] = edge.frozen_scopes == frozenset({s_star})
        sys_.revoke_grant(g, at=T_REVOKE)

    # Reference verdict, timed. The first timed evaluation produces the
    # verdict; two further evaluations give the timing spread.
    eval_times = []
    verdict = viol = eff = None
    for rep in range(3):
        t0 = time.perf_counter_ns()
        v, vv, ee = fast_verdict(sys_, T_CHECK, eval_mode)
        eval_times.append((time.perf_counter_ns() - t0) / 1e6)
        if rep == 0:
            verdict, viol, eff = v, vv, ee
    rec["reference"] = verdict
    rec["reference_violating_principals"] = len(viol)
    rec["reference_violation_scopes"] = sum(len(s) for s in viol.values())
    rec["verdict_eval_ms"] = stats_ms(eval_times)

    # Literal invariant function cross-check where feasible.
    if do_literal:
        rec["literal"] = (
            "contained" if sys_.invariant_holds(T_CHECK, eval_mode) else "escalating"
        )
        rec["literal_agrees_fast"] = rec["literal"] == verdict
    else:
        rec["literal"] = None
        rec["literal_agrees_fast"] = None

    # Oracle verdict.
    o_verdict, o_viol, o_eff = oracle_verdict(spec, T_CHECK, comp, mode)
    rec["oracle"] = o_verdict
    if mode == "dynamic":
        rec["oracle_eff_equals_reference_eff"] = all(
            o_eff.get(p, set()) == eff.get(p, set()) for p in spec["principals"]
        )
    else:
        rec["oracle_eff_equals_reference_eff"] = None

    # Witness verification.
    w = case["witness"]
    if w is not None:
        p = w["principal"]
        s = w["scope"]
        rec["witness"] = f"{p} holds {s!r}"
        rec["witness_in_reference_eff"] = s in eff.get(p, set())
        rec["witness_in_oracle_eff"] = s in o_eff.get(p, set())
        if "scope2" in w:
            rec["witness2_in_reference_eff"] = w["scope2"] in eff.get(p, set())
            rec["witness2_in_oracle_eff"] = w["scope2"] in o_eff.get(p, set())
    else:
        rec["witness"] = None

    # Snapshot contrast: the same system under dynamic evaluation.
    if case["mechanism"] == "snapshot":
        d_verdict, _, _ = oracle_verdict(spec, T_CHECK, comp, "dynamic")
        rec["oracle_dynamic_contrast"] = d_verdict
        # Reference dynamic contrast on the identically built system.
        dv, _, _ = fast_verdict(sys_, T_CHECK, EvalMode.DYNAMIC)
        rec["reference_dynamic_contrast"] = dv

    # Base check probes: two held scopes, the witness scope where one is
    # planted, and two random pool scopes. Each decision is checked
    # against membership in the computed effective authority.
    prng = random.Random(case["seed"] + 99)
    probes = []
    held = [(p, s) for p in spec["principals"][1:] for s in eff.get(p, set())]
    if held:
        probes += prng.sample(held, min(2, len(held)))
    if w is not None:
        probes.append((w["principal"], w["scope"]))
    pool = B.scope_pool()
    probes += [(prng.choice(spec["principals"][1:]), prng.choice(pool)) for _ in range(2)]
    check_times = []
    probes_ok = 0
    probe_rows = []
    for (p, s) in probes:
        t0 = time.perf_counter_ns()
        dec = sys_.check(p, s.action, s.resource, s.context, t=T_CHECK, mode=eval_mode)
        check_times.append((time.perf_counter_ns() - t0) / 1e6)
        expected = s in eff.get(p, set())
        ok = dec.allowed == expected
        probes_ok += ok
        probe_rows.append({"principal": p, "scope": repr(s),
                           "allowed": dec.allowed, "expected": expected, "ok": ok})
    rec["base_check_ms"] = stats_ms(check_times)
    rec["probes"] = probe_rows
    rec["probes_correct"] = probes_ok
    rec["probes_total"] = len(probe_rows)

    # Classification.
    rec["reference_correct"] = verdict == case["planted"]
    rec["oracle_correct"] = o_verdict == case["planted"]
    if verdict != case["planted"]:
        rec["error_kind"] = (
            "false_positive" if verdict == "escalating" else "false_negative"
        )
    else:
        rec["error_kind"] = None
    return rec


def run_on_behalf(case):
    """On-behalf timing on a contained case, following on_behalf.py."""
    spec = case["spec"]
    base, _ = build_reference(spec, "A", "dynamic")
    eff = base._eff_all(T_CHECK, EvalMode.DYNAMIC)
    depths = {}
    bg_layers = {}
    # Depth is not stored in the normalised spec; use longest incoming
    # chain via the benchmark generator's own depths by regenerating.
    bg = gen_spec_ext(case["size"], case["seed"])
    depths = bg["depths"]
    actor = max((p for p in spec["principals"][1:] if eff.get(p)),
                key=lambda p: depths[p])
    scope = sorted(eff[actor], key=repr)[0]
    psys, _ = build_reference(spec, "A", "dynamic", cls=ProvenanceSystem)
    for eid in [e.edge_id for e in psys.edges]:
        psys._frozen_entries[eid] = frozenset()
    samples = []
    allowed = None
    reps = 3
    for _ in range(reps):
        t0 = time.perf_counter_ns()
        dec = psys.check_on_behalf_of(actor, scope.action, scope.resource,
                                      scope.context, t=T_CHECK, requester=ROOT)
        samples.append((time.perf_counter_ns() - t0) / 1e6)
        allowed = dec.allowed
    return {"size": case["size"], "case_index": case["case_index"],
            "actor": actor, "actor_depth": depths[actor],
            "samples_ms": [round(x, 1) for x in samples],
            "mean_ms": round(statistics.fmean(samples), 1), "allowed": allowed}


def main():
    results = {"machine": platform.platform(), "python": platform.python_version(),
               "sizes": SIZES, "cases_per_class": CASES_PER_CLASS,
               "t_check": T_CHECK, "cases": [], "on_behalf": []}
    try:
        with open("/proc/cpuinfo") as fh:
            for line in fh:
                if line.startswith("model name"):
                    results["cpu"] = line.split(":", 1)[1].strip()
                    break
    except OSError:
        results["cpu"] = "unknown"

    builders = []
    half = CASES_PER_CLASS // 2
    for n in SIZES:
        for i in range(CASES_PER_CLASS):
            builders.append(case_contained(n, i))
        for i in range(half):
            builders.append(case_recombine(n, i))
        for i in range(CASES_PER_CLASS - half):
            builders.append(case_snapshot(n, i))

    contained_by_size = {}
    for case in builders:
        t0 = time.time()
        rec = run_case(case, do_literal=case["size"] in LITERAL_SIZES)
        rec["wall_s"] = round(time.time() - t0, 2)
        results["cases"].append(rec)
        if case["klass"] == "contained":
            contained_by_size.setdefault(case["size"], []).append(case)
        print(f"size {case['size']} {case['klass']}/{case['mechanism']} "
              f"#{case['case_index']}: planted={rec['planted']} "
              f"reference={rec['reference']} oracle={rec['oracle']} "
              f"eval_median={rec['verdict_eval_ms']['median']} ms "
              f"check_median={rec['base_check_ms']['median']} ms "
              f"({rec['wall_s']} s)", flush=True)

    for n in SIZES:
        for case in contained_by_size.get(n, [])[:2]:
            ob = run_on_behalf(case)
            results["on_behalf"].append(ob)
            print(f"on-behalf size {n} case {ob['case_index']}: "
                  f"mean {ob['mean_ms']} ms allowed={ob['allowed']}", flush=True)

    (HERE / "results.json").write_text(json.dumps(results, indent=2, default=str))
    with open(HERE / "raw_results.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["size", "class", "mechanism", "case_index", "seed", "planted",
                    "reference", "oracle", "literal", "reference_correct",
                    "oracle_correct", "error_kind", "violating_principals",
                    "violation_scopes", "witness", "witness_in_reference_eff",
                    "witness_in_oracle_eff", "verdict_eval_median_ms",
                    "base_check_median_ms", "probes_correct", "probes_total",
                    "edges", "grants", "denies"])
        for r in results["cases"]:
            w.writerow([r["size"], r["class"], r["mechanism"], r["case_index"],
                        r["seed"], r["planted"], r["reference"], r["oracle"],
                        r["literal"], r["reference_correct"], r["oracle_correct"],
                        r["error_kind"], r["reference_violating_principals"],
                        r["reference_violation_scopes"], r["witness"],
                        r.get("witness_in_reference_eff"),
                        r.get("witness_in_oracle_eff"),
                        r["verdict_eval_ms"]["median"], r["base_check_ms"]["median"],
                        r["probes_correct"], r["probes_total"],
                        r["n_edges"], r["n_grants"], r["n_denies"]])
    print("wrote results.json and raw_results.csv")


if __name__ == "__main__":
    main()
