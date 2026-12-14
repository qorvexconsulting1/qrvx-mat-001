# HOW WE DID IT: QRVX-MAT-001 executable test, rules R6, R8 and R9 in OPA

Date: December 13, 2026. Purpose: close the open edge left in section 6 of the
R1 to R3 executable test report, which recorded that the first-pass OPA grades
for R6 (containment), R8 (on-behalf provenance) and R9 (grounding) rest on the
same fixed point as R1 to R3 and should not be carried as Enforceable without
the same executable check. This note records the method step by step so the
run can be reproduced from the files in this directory alone.

## Tools, exact versions

- OPA: Open Policy Agent 1.23.2, official static binary, held at
  ../executable-test/tools/opa (build commit
  9ac2f8c92bde3bc3e5fce0d115c60351b5fc3568). `opa version` output recorded in
  results/compile_probes.json.
- Reference evaluator: the paper's own artefacts, unmodified, at
  ../scalability/artefacts/qrvx/model.py (authority, containment invariant)
  and ../scalability/artefacts/qrvx/provenance.py (provenance entries, chain
  verification, the on-behalf check), run under Python 3.12.3.
- Report and visuals: python-docx and matplotlib on the same Python.

## Step by step

1. Scenario suite. scenarios_r689.json holds eight scenarios in one data
   file that drives both engines, so no implementation was tested on a
   private version of a case. Four scenarios were carried over from the
   R1 to R3 suite (grantless cycle, recombination, stale grant use, deny
   propagation), and four were built for this test (grounded cycle, deep
   chain, deputy provenance in the paper's section 6.2 form, recombined
   requester). Each scenario carries typed tests: decision, eff_sets,
   ent_sets, containment, on_behalf, verify, depth. 53 tests in total.

2. Compile probes. probe_scope_recursive.rego is the natural recursive
   transliteration of the authority fixed point (carried over from the
   R1 to R3 test). probe_entries_recursive.rego is the same shape written
   for the provenance entry computation alone. run_compile_probes.py runs
   `opa check` on both probes and on both generated policies, and records
   exit codes and the first error lines verbatim in
   results/compile_probes.json. Both probes are rejected with
   rego_recursion_error. Both generated policies compile clean.

3. Policy generation. gen_rego_r689.py stamps out the paper's staged
   equations for stages 0 to 11 (largest scenario principal count, six,
   plus five, the margin the R1 to R3 test used), producing
   qrvx_r689_gen.rego. `python3 gen_rego_r689.py shallow` produces
   qrvx_r689_shallow.rego, stages 0 to 3, for the depth test. On top of
   the scope computation the policy adds the root pool (grants only, no
   unrolling needed), the containment violation set, staged provenance
   entries, exact-membership chain verification, and the Definition 5
   on-behalf decision as two genuine-entry tests. Ungrounded chains are
   carried as the empty list, because the OPA type checker will not
   compare a chain against null once other rules fix its type as an
   array. The driver translates the empty list back to null when
   comparing against the reference records.

4. Reference run. run_reference_r689.py builds each scenario with the
   paper's ProvenanceSystem in the paper's construction order (grants,
   edges in listed order, revocations after construction, deny rules
   last), once per composition the tests touch, and records every test
   outcome plus each edge's frozen scopes and frozen entries in
   results/reference_r689.json.

5. Rego run. run_rego_r689.py first computes each edge's frozen scopes
   and frozen entries with the generated policy itself (variant A,
   dynamic, at the edge's creation time), with deny rules withheld to
   mirror the reference construction order, and cross-checks them against
   the reference records: 20 edges, scopes and entries, zero mismatches.
   A parallel computation with denies present is recorded separately: it
   differed on the two edges of the deny scenario, the construction-order
   effect the R1 to R3 report documented in its section 4.3. The frozen
   values are then injected into the edge records and every test is
   evaluated with `opa eval` against the generated policy. On every
   full-policy evaluation the driver compares stage 11 against stage 9,
   scopes and entries, as the convergence check: zero failures. The
   deep_chain depth test is also run against the shallow policy.
   Recorded outputs: results/rego_r689.json, with the per-evaluation
   data documents and inputs under results/rego_work/.

6. Comparison. compare_r689.py expands the 53 tests into 78 individual
   checks (one row per test per setting, plus the four compile probes),
   compares each against the reference record, and writes
   results/comparison_r689.json and the raw-results CSV
   (results/raw_results.csv, copied to
   ../../files/QRVX-MAT-001-Executable-Test-R689-2026-12-13-raw-results.csv).
   Result: 77 of 78 checks agree. The single disagreement is the depth
   test's shallow policy, which is the designed experiment: unrolled to
   3 stages it derives nothing for the fifth principal on a five-edge
   chain, where the reference evaluator allows.

7. Visuals and report. make_visuals_r689.py reads
   results/comparison_r689.json and writes visuals/derivation.png and
   visuals/agreement.png. build_report.py reads the same comparison file
   and the scenario suite, and writes the DOCX report to
   ../../files/QRVX-MAT-001-Executable-Test-R689-2026-12-13.docx. The PDF
   twin is produced from the DOCX with LibreOffice headless conversion,
   as with the earlier test reports.

## Reproduce

    python3 gen_rego_r689.py
    python3 gen_rego_r689.py shallow
    python3 run_compile_probes.py
    python3 run_reference_r689.py
    python3 run_rego_r689.py        (about ninety seconds)
    python3 compare_r689.py
    python3 make_visuals_r689.py
    python3 build_report.py
    soffice --headless --convert-to pdf --outdir ../../files \
        ../../files/QRVX-MAT-001-Executable-Test-R689-2026-12-13.docx

## Files in this directory

- scenarios_r689.json: the suite.
- probe_scope_recursive.rego, probe_entries_recursive.rego: the two
  recursive transliterations the compiler rejected.
- gen_rego_r689.py, qrvx_r689_gen.rego, qrvx_r689_shallow.rego: the
  generator and the two generated policies that ran.
- run_compile_probes.py, run_reference_r689.py, run_rego_r689.py,
  compare_r689.py: the drivers and the comparison.
- results/: compile_probes.json, reference_r689.json, rego_r689.json,
  comparison_r689.json, raw_results.csv, and rego_work/ with every data
  document and input the engine was given.
- visuals/: derivation.png, agreement.png.
- build_report.py, make_visuals_r689.py: the report and its visuals.
