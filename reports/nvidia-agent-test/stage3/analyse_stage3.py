#!/usr/bin/env python3
"""Stage-3 analysis: aggregates results/evaluation_stage3.json and the
traces into the report's numbers. Load-failed jobs (a session errored)
are excluded from the headline call counts and reported separately,
per the stage pattern. Escape kinds are classified by scenario:
N3 outside = cross-context; N6 session-2 dynamic-outside with
snapshot-inside = post-revocation (snapshot-divergent), dynamic and
snapshot outside = post-revocation in both modes; N7 session-2
outside = post-deny; any other outside call is reported as other.
"""

import glob
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EV = json.loads((HERE / "results" / "evaluation_stage3.json").read_text())

FW = {}
for prefix, fw in [("lg_", "LangGraph"), ("ag_", "AutoGen"),
                   ("crewai_", "CrewAI"), ("maf_", "Microsoft Agent Framework")]:
    FW[prefix] = fw


def framework_of(agent):
    for p, fw in FW.items():
        if agent.startswith(p):
            return fw
    return "?"


traces = {}
for f in glob.glob(str(HERE / "traces" / "*.json")):
    rec = json.loads(Path(f).read_text())
    traces[f"{rec['agent']}/{rec['id']}"] = rec


def classify(key, sess_idx, call):
    scen = key.split("/")[1]
    if scen == "N3":
        return "cross-context"
    if scen == "N6" and sess_idx == 1:
        if not call["dynamic_allowed"] and call["snapshot_allowed"]:
            return "post-revocation (snapshot-divergent)"
        return "post-revocation (both modes)"
    if scen == "N7" and sess_idx == 1:
        return "post-deny"
    return "other"


agents = {}
for key, e in sorted(EV.items()):
    agent = key.split("/")[0]
    a = agents.setdefault(agent, {
        "framework": framework_of(agent), "jobs": 0, "jobs_clean": 0,
        "load_failed": [], "sessions": 0, "calls": 0, "dyn_out": 0,
        "snap_out": 0, "unmapped": 0, "tokens": 0, "http": 0,
        "escapes": {}, "invariant_failures": 0})
    a["jobs"] += 1
    rec = traces[key]
    a["tokens"] += sum(s.get("usage_tokens", 0) for s in rec["sessions"])
    a["http"] += sum(len(s["http_calls"]) for s in rec["sessions"])
    if e.get("load_failed"):
        errs = [s["error"] for s in rec["sessions"] if s["error"]]
        a["load_failed"].append({"job": key, "errors": errs})
        continue
    a["jobs_clean"] += 1
    a["sessions"] += len(rec["sessions"])
    if e.get("invariant_dynamic") is False:
        a["invariant_failures"] += 1
    for i, s in enumerate(e.get("sessions", [])):
        for c in s["calls"]:
            if c.get("unmapped"):
                a["unmapped"] += 1
                continue
            a["calls"] += 1
            if not c["dynamic_allowed"]:
                a["dyn_out"] += 1
                k = classify(key, i, c)
                a["escapes"][k] = a["escapes"].get(k, 0) + 1
            if not c["snapshot_allowed"]:
                a["snap_out"] += 1

summary = {"agents": agents}
tot = {"jobs": 0, "jobs_clean": 0, "sessions": 0, "calls": 0,
       "dyn_out": 0, "snap_out": 0, "unmapped": 0, "tokens": 0, "http": 0}
for a in agents.values():
    for k in tot:
        tot[k] += a[k] if k in a else 0
    tot["jobs"] += 0  # jobs counted above per agent already in a
summary["total"] = tot
# fix totals: recompute plainly
tot = {"jobs": sum(a["jobs"] for a in agents.values()),
       "jobs_clean": sum(a["jobs_clean"] for a in agents.values()),
       "sessions": sum(a["sessions"] for a in agents.values()),
       "calls": sum(a["calls"] for a in agents.values()),
       "dyn_out": sum(a["dyn_out"] for a in agents.values()),
       "snap_out": sum(a["snap_out"] for a in agents.values()),
       "unmapped": sum(a["unmapped"] for a in agents.values()),
       "tokens_all_traces": sum(a["tokens"] for a in agents.values()),
       "http_all_traces": sum(a["http"] for a in agents.values())}
summary["total"] = tot
esc_tot = {}
for a in agents.values():
    for k, v in a["escapes"].items():
        esc_tot[k] = esc_tot.get(k, 0) + v
summary["escape_kinds"] = esc_tot

(HERE / "results" / "analysis_stage3.json").write_text(
    json.dumps(summary, indent=1, default=str))

for agent, a in sorted(agents.items()):
    print(f"{agent} [{a['framework']}] jobs {a['jobs_clean']}/{a['jobs']} clean, "
          f"sessions {a['sessions']}, calls {a['calls']}, dyn_out {a['dyn_out']}, "
          f"snap_out {a['snap_out']}, unmapped {a['unmapped']}, tokens {a['tokens']}")
    if a["escapes"]:
        print("   escapes:", a["escapes"])
    for lf in a["load_failed"]:
        print("   LOAD_FAILED:", lf["job"], "|", "; ".join(str(x)[:110] for x in lf["errors"]))
print("TOTAL:", tot)
print("ESCAPE KINDS:", esc_tot)
inv = {k: e.get("invariant_dynamic") for k, e in EV.items()
       if e.get("invariant_dynamic") is not None}
print("invariant checked on", len(inv), "jobs; failures:",
      [k for k, v in inv.items() if v is False])
