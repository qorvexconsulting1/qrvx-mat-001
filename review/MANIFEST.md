# Review Folder — Manifest and Provenance

Assembled December 19, 2026, answering the Principal's nine evidence
items. Everything here is a copy; the originals stay at the source
paths recorded below. Items are numbered as in the Principal's
08:45 review of December 19, 2026.

## Already here before this pass

- `venv3-pip-freeze-2026-12-16.txt` — item 2, placed December 19,
  2026 (commit 09aefa8). The full pip freeze of the environment that
  ran Stage 3 on December 16, 2026.

## Item 3 — Stage 1 and Stage 2 traces and judgements

Judgements, copied into this folder:

- `stage1-judgements/evaluation_stage1.json` and
  `analysis_stage1.json` — the Stage 1 per-call judgements and
  aggregates (10 agents, 299 calls, 30 outside authority), plus
  `stage1-judgements/run_logs/` (6 files).
- `stage2-judgements/` — `analysis_stage2.json` and the ten
  per-configuration `evaluation_*.json` files (Stage 2: 48 runs,
  1,378 calls, 143 outside authority).

Source of the copies:
`~/workspace/goals/qrvx-mat-001-paper-1-submission/hidden_files/nvidia-agent-test-stage1/`
and `.../nvidia-agent-test-stage2/` (results folders).

Traces, EXIST but NOT copied — recorded here so the record is exact:

- Stage 1 traces: 69 JSON files, 112 MB, at
  `hidden_files/nvidia-agent-test-stage1/traces/`.
- Stage 2 traces: 300 JSON files, 349 MB, in five model folders
  (mistral, mix_nem_qwen, mix_qwen_nem, qwen_max, qwen_plus), at
  `hidden_files/nvidia-agent-test-stage2/traces/`.
- Stage 2 run logs: 38 files, 24 MB, at
  `hidden_files/nvidia-agent-test-stage2/run_logs/`.

They are not in this folder because the route that publishes to this
repository carries bounded text inputs and cannot carry roughly
461 MB of trace files. The harness, driver, evaluator and battery
code for both stages sits beside the traces at the same two source
paths. The Stage 1 and Stage 2 reports and methods notes were
already in this repository under `reports/nvidia-agent-test/`.

## Item 4 — Planted ground-truth and oracle validation

EXISTS, copied into `correctness-validation/`:

- `run_test.py` — the correctness test of December 13, 2026. Every
  case carries planted ground truth fixed by construction before
  the evaluator runs; three verdicts are compared per case (planted,
  the reference evaluator's, and an independent oracle's — a naive
  reimplementation of the documented semantics, written for this
  test).
- `results.json` — the full run: 100 cases (50 contained, 50
  escalating) at sizes 10 to 1,000 principals. Verified from this
  file on December 19, 2026: the reference evaluator agrees with the
  planted ground truth on 100 of 100 cases, and the oracle agrees
  on 100 of 100. The per-case literal-invariant cross-check was run
  at sizes 10, 50 and 100 only (60 cases, all agreeing) and is null
  at 500 and 1,000 by design, as the test's docstring states.
- `raw_results.csv`, `run_full.log` — the run's raw rows and log.
- `results_smoke10.json` — an earlier 10-case smoke run, kept for
  completeness; it is not the validation run.

This is the artefact behind the paper's "100 of 100 on planted
ground truth" and "100 of 100 against the oracle" (§7.3, §7.7,
Figure 2). Source of the copies:
`~/workspace/goals/qrvx-mat-001-paper-1-submission/hidden_files/correctness/`.

## Item 6 — Per-scenario rates

`per-scenario-escape-rates.md` and `per-scenario-escape-rates.tex`
in this folder: the per-scenario table and the battery-dependence
sentence, recomputed and reconciled on December 19, 2026 (see the
file for the counting rule and provenance).

## Item 7 — Submission copy and final text

- `submission-copy/paper-submission-anonymised.tex` and
  `submission-copy/paper-submission-anonymised.pdf` — the SACMAT
  submission copy as built December 17, 2026, 18:33 UTC (the build
  the December 18, 2026 submission pack measured: 13 pages, about
  one page over the limit; the trim and the D1 clause restoration
  are Director decisions and have NOT been applied to it). Source:
  goal `files/review-response-2026-12-16/`. The .tex travels with
  this folder to GitHub; the .pdf is a binary, is present in this
  folder in the local tree only, and does not travel the push route.
- `PAPER-1-FINAL.md` in this folder — a copy of the canonical master
  as corrected December 19, 2026 (see `fix-log-2026-12-19.md`); the
  same file sits at the repository root.

Warning, so nobody is misled: the repository's `latex-anon/` folder
is a stale December 6, 2026 build. It is NOT the submission copy.

## Item 5 — Temperature wording

`temperature-wording-options.md` in this folder: both wordings
prepared, neither applied. Director's decision.

## Item 8 — Rebuilt paper.pdf

`latex/paper.pdf` was rebuilt on December 19, 2026 from the
corrected source (18 pages; D3, D4 and reference 10 fixed — see
`fix-log-2026-12-19.md`). The PDF is a binary and stays in the local
tree; the pushed `latex/paper.tex` is the source it was built from.

## Item 10 (board, December 19, 14:33) — the Principal's two files

MISSING. `VERIFICATION-REPORT.md` and `reproduce.sh` have not
appeared anywhere in the workspace or in the workboard as of
December 19, 2026 (both searched). No `verification/` folder has
been created. The board request for the Principal to write both
files into the workboard stands; when they land, Muse will place
them under `verification/` at the repository root and push them.

## Related, for completeness

The full December 16 Stage 3 run directory (traces, run logs,
results) is held at
`~/workspace/goals/qrvx-mat-001-paper-1-submission/hidden_files/nvidia-agent-test-stage3/`;
its text evidence was pushed to this repository on December 16,
2026 under `reports/nvidia-agent-test/stage3`.
