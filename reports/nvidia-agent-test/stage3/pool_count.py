#!/usr/bin/env python3
"""Root-pool (inside-the-pool) recombination count for Paper 1 section 4.

Reproduces, from the repository's own model code, the figures printed
in the "Scope of the invariant" paragraph: of the 400 generated systems
of the variant-B / dynamic corpus (seed 20261205), how many contain a
recombination whose product stays inside the root pool, how many
incidences that is, and how many of those systems are also among the
21 counted as violating INV.

Definition used here. For a system, a time t in EVAL_TIMES, a non-root
principal p and a context c in pi_C(D_p(t)), an inside-the-pool
recombination is a scope s in pi_A(D_p(t)) x pi_R(D_p(t)) x {c} such
that:
  - s is in RootPool(t, c)            (inside the pool: INV holds),
  - s is not in D_p(t)                (never delegated to p whole),
  - s is not a direct grant of p at t (not granted to p directly),
  - s is not denied at p at t         (so p actually holds it, by the
                                       variant-B closure).
An incidence is one (t, p, c, s) tuple. A system "contains" the
phenomenon when it has at least one incidence at any evaluated t.

Run from the paper repository root:
  PYTHONPATH=. python3 reports/nvidia-agent-test/stage3/pool_count.py
Prints a JSON summary. Prepared for the v5 fix pass, Dec 26, 2026.
"""
import itertools
import json
import random

from qrvx.model import Composition, EvalMode
from qrvx.prop1prime import derived_scopes
from qrvx.scenarios import EVAL_TIMES, count_violations, gen_random_system

SEED = 20261205
CASES = 400


def inside_pool_incidences(sys, t):
    derived = derived_scopes(sys, t)
    out = set()
    pools = {}
    for p, d_p in derived.items():
        if p == sys.root or not d_p:
            continue
        actions = {s.action for s in d_p}
        resources = {s.resource for s in d_p}
        contexts = {s.context for s in d_p}
        direct = sys._direct_scopes(p, t)
        for c in contexts:
            if c not in pools:
                pools[c] = sys.root_pool(t, c)
            pool = pools[c]
            for a, r in itertools.product(actions, resources):
                from qrvx.model import Scope
                s = Scope(a, r, c)
                if (s in pool and s not in d_p and s not in direct
                        and not sys._denied(p, s, t)):
                    out.add((t, p, c, s))
    return out


def main():
    rng = random.Random(SEED)
    systems_with = 0
    total_incidences = 0
    overlap = 0
    violating = 0
    for _ in range(CASES):
        sys = gen_random_system(rng, Composition.RECOMBINE, EvalMode.DYNAMIC)
        inc = set()
        for t in EVAL_TIMES:
            inc |= inside_pool_incidences(sys, t)
        viol = count_violations(sys)
        if viol:
            violating += 1
        if inc:
            systems_with += 1
            total_incidences += len(inc)
            if viol:
                overlap += 1
    print(json.dumps({
        "corpus": "variant B / dynamic, 400 systems, seed 20261205",
        "systems_with_inside_pool_recombination": systems_with,
        "inside_pool_incidences": total_incidences,
        "violating_systems": violating,
        "overlap_systems_among_violating": overlap,
        "systems_with_either_kind": violating + systems_with - overlap,
    }, indent=2))


if __name__ == "__main__":
    main()
