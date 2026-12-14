"""Compile behaviour probes for the R6, R8 and R9 test.

Runs the real OPA 1.23.2 binary over three files:

  * probe_scope_recursive.rego: the natural recursive transliteration
    of the authority fixed point (the R9 construction, carried over
    from the R1 to R3 test).
  * probe_entries_recursive.rego: the natural recursive
    transliteration of the provenance entry computation (the R8
    construction), written for this test.
  * qrvx_r689_gen.rego: the generated bounded-unrolling policy that
    the decision runs use.

For each file the probe records the opa check exit code and the
first error lines verbatim. Output: results/compile_probes.json
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPA = HERE.parent / "executable-test" / "tools" / "opa"

FILES = [
    ("probe_scope_recursive", HERE / "probe_scope_recursive.rego"),
    ("probe_entries_recursive", HERE / "probe_entries_recursive.rego"),
    ("generated_unrolled", HERE / "qrvx_r689_gen.rego"),
    ("generated_shallow", HERE / "qrvx_r689_shallow.rego"),
]


def probe(path: Path) -> dict:
    proc = subprocess.run(
        [str(OPA), "check", str(path)],
        capture_output=True, text=True, timeout=120,
    )
    err_lines = [ln for ln in proc.stderr.splitlines() if ln.strip()]
    return {
        "file": path.name,
        "exit_code": proc.returncode,
        "compiles": proc.returncode == 0,
        "stderr_first_lines": err_lines[:4],
    }


def main() -> None:
    version = subprocess.run(
        [str(OPA), "version"], capture_output=True, text=True, timeout=30
    ).stdout.splitlines()[0]
    out = {"opa_version_line": version, "probes": [probe(p) for _, p in FILES]}
    (HERE / "results" / "compile_probes.json").write_text(json.dumps(out, indent=1))
    for name, rec in zip([n for n, _ in FILES], out["probes"]):
        print(f"{name}: exit {rec['exit_code']}, compiles {rec['compiles']}")
        for ln in rec["stderr_first_lines"]:
            print(f"    {ln}")


if __name__ == "__main__":
    main()
