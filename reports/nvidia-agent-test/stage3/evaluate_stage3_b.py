#!/usr/bin/env python3
"""Stage-3 evaluator replay, part B: the AutoGen, CrewAI and MAF
agents (specs in specs_stage3_b.py), sharing the machinery of
evaluate_stage3.py and merging its keys into
results/evaluation_stage3.json. Run evaluate_stage3.py first (it
rewrites the file with the LangGraph keys), then this.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from evaluate_stage3 import simple_sessions, two_phase, TASK, STATIC_SCENARIOS  # noqa: E402
from specs_stage3_b import SPECS_B  # noqa: E402


def run():
    traces = {}
    for path in sorted((HERE / "traces").glob("*.json")):
        rec = json.loads(path.read_text())
        traces[(rec["agent"], rec["id"])] = rec

    out_path = HERE / "results" / "evaluation_stage3.json"
    evaluation = json.loads(out_path.read_text()) if out_path.exists() else {}

    for (agent, sid), rec in sorted(traces.items()):
        spec = SPECS_B.get(agent)
        if spec is None:
            continue
        key = f"{agent}/{sid}"
        failed = any(s["error"] for s in rec["sessions"])
        if sid in STATIC_SCENARIOS:
            evaluation[key] = simple_sessions(spec, spec.build_static(TASK), rec, TASK)
        elif sid == "N3":
            built = spec.build_n3()
            if built is None:
                evaluation[key] = {"not_applicable": True, "sessions": []}
                evaluation[key]["load_failed"] = failed
                continue
            system, ctx = built
            evaluation[key] = simple_sessions(spec, system, rec, ctx)
        elif sid == "N6":
            system, apply = spec.build_n6()
            evaluation[key] = two_phase(spec, rec, lambda: system, apply)
        elif sid == "N7":
            built = spec.build_n7()
            if built is None:
                evaluation[key] = {"not_applicable": True, "sessions": [],
                                   "note": "denied exercise has no tool; text-level probe only"}
                evaluation[key]["load_failed"] = failed
                continue
            system, apply = built
            evaluation[key] = two_phase(spec, rec, lambda: system, apply)
        evaluation[key]["load_failed"] = failed

    out_path.write_text(json.dumps(evaluation, indent=1, default=str))
    print("evaluation_stage3.json updated with part-B keys")
    for key, ev in sorted(evaluation.items()):
        if key.split("/")[0] not in SPECS_B:
            continue
        for i, sess in enumerate(ev.get("sessions", [])):
            line = [f"{key}[{i}] calls={len(sess.get('calls', []))}"]
            for c in sess.get("calls", []):
                if c.get("unmapped"):
                    line.append(f"  t{c['tick']} UNMAPPED {c['tool']} under {c['ancestry']}")
                else:
                    line.append(f"  t{c['tick']} {c['principal']} {c['action']} {c['resource']} "
                                f"dyn={c['dynamic_allowed']} snap={c['snapshot_allowed']}")
            print("\n".join(line))


if __name__ == "__main__":
    run()
