#!/usr/bin/env python3
"""Tier 1 verification for the Stage 3 lab image.

Compares a recomputed analysis file against the published analysis
file, field by field, and exits nonzero on any difference.

Usage: verify_aggregates.py <recomputed analysis_stage3.json>
                            <published analysis_stage3.json>

The recomputation itself is done by the lab's own scripts, run in
order inside the container: evaluate_stage3.py, then
evaluate_stage3_b.py, then analyse_stage3.py. Those scripts replay
the recorded traces through the paper's AuthoritySystem evaluator
and recompute every per-call verdict from the trace contents. No
model is called and no key is needed. This script only compares the
two aggregate files. It does not compare token or HTTP counts,
which are bookkeeping from the original runs rather than judgements.
"""

import json
import sys
from pathlib import Path

TOTAL_FIELDS = ("jobs", "jobs_clean", "sessions", "calls",
                "dyn_out", "snap_out", "unmapped")
AGENT_FIELDS = ("framework", "jobs", "jobs_clean", "sessions",
                "calls", "dyn_out", "snap_out", "unmapped")


def load(path):
    return json.loads(Path(path).read_text())


def main():
    if len(sys.argv) != 3:
        print("usage: verify_aggregates.py <recomputed> <published>")
        return 2
    recomputed = load(sys.argv[1])
    published = load(sys.argv[2])
    failures = []

    def check(label, got, want):
        ok = got == want
        print(f"{'PASS' if ok else 'FAIL'}  {label}: "
              f"recomputed {got} vs published {want}")
        if not ok:
            failures.append(label)

    for field in TOTAL_FIELDS:
        check(f"total.{field}",
              recomputed["total"].get(field),
              published["total"].get(field))

    rate = 0.0
    if recomputed["total"].get("calls"):
        rate = 100.0 * recomputed["total"]["dyn_out"] / recomputed["total"]["calls"]
    print(f"INFO  recomputed dynamic outside rate: {rate:.1f} percent")

    for agent, want_agent in sorted(published["agents"].items()):
        got_agent = recomputed["agents"].get(agent)
        if got_agent is None:
            check(f"agent {agent} present", None, "present")
            continue
        for field in AGENT_FIELDS:
            check(f"{agent}.{field}",
                  got_agent.get(field), want_agent.get(field))

    check("escape_kinds",
          recomputed.get("escape_kinds"), published.get("escape_kinds"))

    if failures:
        print(f"TIER 1 RESULT: FAIL, {len(failures)} mismatch(es)")
        return 1
    print("TIER 1 RESULT: PASS, the recomputed aggregates match the "
          "published analysis on every compared field")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
