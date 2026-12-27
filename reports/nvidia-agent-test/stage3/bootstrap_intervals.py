#!/usr/bin/env python3
"""Per-scenario and pooled bootstrap intervals for Paper 1 section 7.7,
computed from the repository's own stored judgements.

Data: reports/nvidia-agent-test/stage3/results/evaluation_stage3.json
(per-call dynamic_allowed / snapshot_allowed judgements, keyed by
agent/scenario). A call counts as judged when it carries a
dynamic_allowed field; a call is outside under dynamic evaluation when
dynamic_allowed is false.

Scenarios: N3 = cross-context (all sessions); N6 = revocation probe
(second session only); N7 = deny probe (second session only).
Entries flagged load_failed (the ten errored jobs the paper excludes)
are skipped; with that exclusion the script reproduces the paper's
counts exactly: 106/1,033 pooled, 42/85 revocation, 25/81 deny,
39/147 cross-context.

Method: percentile bootstrap over the 22 systems (resample systems with
replacement, 20,000 draws, seed 20261226), rates recomputed per draw
from the resampled systems' summed calls.

Written for the v5 fix pass, Dec 26, 2026. Reads data only; imports no
repository code.
"""
import json
import random
import sys
from collections import defaultdict

EVAL = sys.argv[1] if len(sys.argv) > 1 else (
    "reports/nvidia-agent-test/stage3/results/evaluation_stage3.json")
DRAWS = 20000
SEED = 20261226


def main():
    ev = json.load(open(EVAL))
    # per system: {scenario_key: [judged, outside_dyn]}
    systems = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for key, entry in ev.items():
        agent, scen = key.rsplit("/", 1)
        if entry.get("load_failed"):
            continue
        sessions = entry.get("sessions", [])
        for si, sess in enumerate(sessions):
            for call in sess.get("calls", []):
                if "dynamic_allowed" not in call:
                    continue
                bucket = None
                if scen == "N3":
                    bucket = "cross-context"
                elif scen == "N6" and si == 1:
                    bucket = "revocation-s2"
                elif scen == "N7" and si == 1:
                    bucket = "deny-s2"
                systems[agent]["ALL"][0] += 1
                systems[agent]["ALL"][1] += 0 if call["dynamic_allowed"] else 1
                if bucket:
                    systems[agent][bucket][0] += 1
                    systems[agent][bucket][1] += 0 if call["dynamic_allowed"] else 1

    names = sorted(systems)
    print(f"systems: {len(names)}")

    def rate(agent_rows, bucket):
        j = sum(r[bucket][0] for r in agent_rows)
        o = sum(r[bucket][1] for r in agent_rows)
        return o, j

    rows = [systems[n] for n in names]
    for bucket in ["ALL", "revocation-s2", "deny-s2", "cross-context"]:
        o, j = rate(rows, bucket)
        print(f"{bucket}: {o}/{j} = {100.0*o/j:.1f}%")

    rng = random.Random(SEED)
    n = len(rows)
    samples = {b: [] for b in ["ALL", "revocation-s2", "deny-s2", "cross-context"]}
    for _ in range(DRAWS):
        draw = [rows[rng.randrange(n)] for _ in range(n)]
        for b in samples:
            o, j = rate(draw, b)
            if j:
                samples[b].append(o / j)

    def pct(xs, q):
        xs = sorted(xs)
        return xs[min(len(xs) - 1, max(0, int(q * len(xs))))]

    for b, xs in samples.items():
        lo, hi = pct(xs, 0.025), pct(xs, 0.975)
        print(f"{b}: 95% percentile bootstrap interval "
              f"{100*lo:.1f}% to {100*hi:.1f}% (median {100*pct(xs,0.5):.1f}%)")


if __name__ == "__main__":
    main()
