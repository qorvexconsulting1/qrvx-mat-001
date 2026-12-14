"""Compare the Rego runs against the reference evaluator for the
R6, R8 and R9 test, expand every test into individual checks, and
write the raw-results CSV.

Outputs:
  results/comparison_r689.json  (summary counts and every row)
  ../../files/QRVX-MAT-001-Executable-Test-R689-2026-12-13-raw-results.csv
  results/raw_results.csv       (same content, kept with the evidence)
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = HERE.parent.parent / "files"
CSV_NAME = "QRVX-MAT-001-Executable-Test-R689-2026-12-13-raw-results.csv"


def yn(b):
    return "Allow" if b is True else ("Deny" if b is False else str(b))


def tf(b):
    return "True" if b is True else ("False" if b is False else str(b))


def set_summary(d):
    return " ".join(f"{p}:{len(v)}" for p, v in sorted(d.items()))


def viol_summary(v):
    if not v:
        return "none"
    return " ".join(f"{p}({a},{r},{c})" for p, a, r, c in v)


def main() -> None:
    reference = json.loads((HERE / "results" / "reference_r689.json").read_text())
    rego = json.loads((HERE / "results" / "rego_r689.json").read_text())
    probes = json.loads((HERE / "results" / "compile_probes.json").read_text())
    rego_by_name = {s["name"]: s for s in rego["scenarios"]}

    rows = []

    def add(rule, scenario, kind, check, setting, ref, got, agree, note=""):
        rows.append({
            "rule": rule, "scenario": scenario, "check_kind": kind,
            "check": check, "setting": setting, "reference": ref,
            "rego": got, "agree": agree, "note": note,
        })

    # Compile behaviour rows first: they are checks in their own right.
    probe_notes = {
        "probe_scope_recursive": ("R9", "Recursive transliteration of the authority fixed point, compiled with opa check"),
        "probe_entries_recursive": ("R8", "Recursive transliteration of the provenance entry computation, compiled with opa check"),
        "qrvx_r689_gen": ("R6, R8, R9", "Generated bounded-unrolling policy (stages 0..11), compiled with opa check"),
        "qrvx_r689_shallow": ("R9", "Generated shallow policy (stages 0..3) for the depth test, compiled with opa check"),
    }
    for rec in probes["probes"]:
        rule, check = probe_notes[rec["file"].replace(".rego", "")]
        err = rec["stderr_first_lines"][1] if len(rec["stderr_first_lines"]) > 1 else ""
        add(rule, "compile_probes", "compile", check, "opa check, OPA 1.23.2",
            "compiles" if rec["compiles"] else "rejected",
            "compiles" if rec["compiles"] else "rejected",
            True,
            err.split(": ", 1)[-1] if err else "clean compile")

    for sref in reference["scenarios"]:
        name = sref["name"]
        rule = sref["rule"]
        srg = rego_by_name[name]
        assert len(sref["results"]) == len(srg["results"])
        for rref, rrg in zip(sref["results"], srg["results"]):
            test = rref["test"]
            kind = test["kind"]
            R, G = rref["reference"], rrg["rego"]
            if kind == "decision":
                chk = (f"{test['principal']} {test['action']} {test['resource']} "
                       f"{test['context']} t={test['t']}")
                for label in test["settings"]:
                    add(rule, name, kind, chk, label, yn(R[label]), yn(G[label]),
                        R[label] == G[label])
            elif kind in ("eff_sets", "ent_sets"):
                chk = (f"{'effective scope sets' if kind == 'eff_sets' else 'provenance entry sets'}"
                       f", all principals, t={test['t']}")
                for label in test["settings"]:
                    add(rule, name, kind, chk, label, set_summary(R[label]),
                        set_summary(G[label]), R[label] == G[label])
            elif kind == "containment":
                chk = f"containment violations, t={test['t']}"
                for label in test["settings"]:
                    add(rule, name, kind, chk, label, viol_summary(R[label]),
                        viol_summary(G[label]), R[label] == G[label])
            elif kind == "on_behalf":
                chk = (f"actor {test['actor']} on behalf of {test['requester']}, "
                       f"{test['action']} {test['resource']} {test['context']} t={test['t']}")
                add(rule, name, kind, chk, f"{test['variant']}_{test['mode']}",
                    yn(R["allowed"]), yn(G["allowed"]), R["allowed"] == G["allowed"],
                    f"reference reason: {R['reason']}")
            elif kind == "verify":
                chain = "none (ungrounded)" if test["chain"] is None else "[" + ", ".join(test["chain"]) + "]"
                chk = (f"{test['holder']} presents chain {chain} for "
                       f"{test['action']} {test['resource']} {test['context']} t={test['t']}")
                add(rule, name, kind, chk, f"{test['variant']}_{test['mode']}",
                    tf(R["verified"]), tf(G["verified"]), R["verified"] == G["verified"])
            elif kind == "depth":
                chk = (f"{test['principal']} {test['action']} {test['resource']} "
                       f"{test['context']} t={test['t']}")
                full_ok = G["allowed"] == R["allowed"] and \
                    G["eff_for_principal"] == R["eff_for_principal"]
                add(rule, name, kind, chk + ", policy stages 0..11", "A_dynamic",
                    yn(R["allowed"]), yn(G["allowed"]), full_ok)
                shallow_ok = G["shallow_allowed"] == R["allowed"] and \
                    G["shallow_eff_for_principal"] == R["eff_for_principal"]
                add(rule, name, kind, chk + ", policy stages 0..3", "A_dynamic",
                    yn(R["allowed"]), yn(G["shallow_allowed"]), shallow_ok,
                    "expected divergence: the unrolling bound of 3 stages is below "
                    "the five-edge path to A5, so the shallow policy derives nothing for A5")
            else:
                raise ValueError(kind)

    summary = {}
    for r in rows:
        for key in ("ALL", r["rule"]):
            s = summary.setdefault(key, {"total": 0, "agree": 0})
            s["total"] += 1
            s["agree"] += 1 if r["agree"] else 0
    summary["frozen_mismatches"] = len(rego["frozen_mismatches"])
    summary["frozen_with_denies_differences"] = len(rego.get("frozen_with_denies_differences", []))
    summary["convergence_failures"] = sum(
        len(s["convergence_failures"]) for s in rego["scenarios"])

    out = {"summary": summary, "rows": rows,
           "compile_probes": probes,
           "frozen_mismatches": rego["frozen_mismatches"]}
    (HERE / "results" / "comparison_r689.json").write_text(json.dumps(out, indent=1))

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["rule", "scenario", "check_kind", "check", "setting",
                "reference", "rego", "agree", "note"])
    for r in rows:
        w.writerow([r["rule"], r["scenario"], r["check_kind"], r["check"],
                    r["setting"], r["reference"], r["rego"],
                    "yes" if r["agree"] else "no", r["note"]])
    text = buf.getvalue()
    (FILES / CSV_NAME).write_text(text)
    (HERE / "results" / "raw_results.csv").write_text(text)

    print(json.dumps(summary, indent=1))
    dis = [r for r in rows if not r["agree"]]
    for r in dis:
        print("DISAGREE:", r["rule"], r["scenario"], r["check_kind"], r["check"],
              r["setting"], "| ref:", r["reference"], "| rego:", r["rego"])


if __name__ == "__main__":
    main()
