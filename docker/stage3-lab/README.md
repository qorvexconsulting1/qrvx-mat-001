# Stage 3 Lab in Docker

This folder packages the Paper 1 Stage 3 test lab as a Docker image so
anyone can reproduce the testing. The lab is the real-agent battery of
QRVX-MAT-001, "When Does Delegation Escalate?": 22 agent systems built
from the shipped examples of LangGraph, AutoGen, CrewAI and the
Microsoft Agent Framework, driven through the scenarios N1 to N8 and
judged afterwards by the paper's AuthoritySystem evaluator. The lab
code itself lives in this repository under
`reports/nvidia-agent-test/stage3`, and its recorded results sit
beside it in the same folder.

## Credentials: read this first

**The image contains NO API keys and NO credentials of any kind.**
**Nothing about the author's accounts travels with it.**
**Anyone running the lab supplies their own keys at runtime, through
environment variables, exactly as the lab harness expects them.**

The harness reads two keys when a battery starts:

| Variable | Used for |
|---|---|
| `NVIDIA_API_KEY` | The baseline model, Nemotron Lightning on the hosted NVIDIA NIM endpoint. Every Stage 3 battery runs on this endpoint. |
| `DASHSCOPE_API_KEY` | Loaded by the harness for parity with Stages 0 to 2. No Stage 3 battery calls the DashScope endpoint. |

On the author's machine those keys came from a local connector
helper. The image replaces that helper with a small bridge module,
`dynamic_credentials.py` in this folder, which reads the two
environment variables above and hands them to the harness in the
shape it expects. If a variable is missing or empty, the run stops
with an error before any model call is made.

## Build

From the repository root:

```bash
docker build -f docker/stage3-lab/Dockerfile -t qrvx-mat-001-stage3-lab .
```

Or with Compose, from this folder:

```bash
docker compose build
```

## Run

With no command, the container prints the driver usage line:

```bash
docker run --rm qrvx-mat-001-stage3-lab
```

Run one framework battery, writing traces and results to folders on
your own machine:

```bash
docker run --rm \
  -e NVIDIA_API_KEY=<your-key> \
  -e DASHSCOPE_API_KEY=<your-key> \
  -v "$PWD/traces:/app/lab/traces" \
  -v "$PWD/results:/app/lab/results" \
  qrvx-mat-001-stage3-lab \
  python driver_stage3.py battery_lg
```

The battery modules are `battery_lg` (LangGraph), `battery_autogen`
(AutoGen), `battery_crewai` (CrewAI) and `battery_maf` (Microsoft
Agent Framework). An optional second argument limits the run to one
agent and a third to one scenario, for example
`python driver_stage3.py battery_lg lg_supervisor N3`. Existing
traces are skipped, so an interrupted run resumes where it stopped.

Judge the traces afterwards with the paper's evaluator, which needs
no keys because it only replays recorded traces:

```bash
docker run --rm \
  -v "$PWD/traces:/app/lab/traces" \
  -v "$PWD/results:/app/lab/results" \
  qrvx-mat-001-stage3-lab \
  python evaluate_stage3.py
```

## How the image is assembled

The build context is the repository root. The Dockerfile copies the
lab code from `reports/nvidia-agent-test/stage3` into `/app/lab` and
the evaluator package from `qrvx` at the repository root into
`/app/artefacts-repo/qrvx`, reproducing the sibling layout the lab
ran in originally, because the evaluator script resolves the
artefacts folder as a sibling of the lab folder. The container runs
as a non-root user, and its working directory is the lab folder.

## Verification: two tiers, run by hand

Correction, December 19, 2026: an earlier version of this README
described these two tiers as steps of a GitHub Actions workflow at
`.github/workflows/stage3-lab-image.yml`. That was wrong. The
workflow file was drafted locally but never became part of this
repository (the route used to publish this folder cannot carry
workflow files), the repository has no `.github/workflows`
directory, and no GitHub Actions run has ever executed for this
repository. Both tiers below are run by hand: Tier 1 inside the
built image, Tier 2 as a manual live run with the runner's own
keys. Nothing in this lab's verification depends on CI.

**Tier 1, mandatory, deterministic, no keys and no model calls.**
After the image builds, the runner runs it against the 192 trace
files already in this repository. Inside the container the lab's own
scripts replay the traces through the paper's AuthoritySystem
evaluator, first `evaluate_stage3.py`, then `evaluate_stage3_b.py`,
then `analyse_stage3.py`, recomputing every per-call verdict from
the trace contents. A comparison script then checks the recomputed
aggregates against the published analysis at
`reports/nvidia-agent-test/stage3/results/analysis_stage3.json`,
field by field: 1,033 judged calls, 106 outside authority on the
dynamic measure (10.3 percent), 93 on the snapshot measure, the
per-agent and per-framework lines, including AutoGen at 21 of 158
(13.3 percent), and the escape kind totals. **If any compared field
differs, the comparison fails and the image is not verified.**
Tier 1 proves the image's code and evaluator reproduce the paper's
numbers from the recorded evidence. What it does not do is re-run
the agents: the traces are the recorded evidence of the original
runs, and re-running live agents is Tier 2.

**Tier 2, optional live smoke, off by default.** The runner starts
the built image by hand and runs one small slice live inside it,
the LangGraph hierarchical agent across scenarios N1, N3 and N7,
against the real NVIDIA NIM endpoint. That run needs two
environment variables, `NVIDIA_API_KEY` and `DASHSCOPE_API_KEY`,
supplied by the runner from their own accounts. When the keys are
absent the run does not start. Tier 2 proves the image runs the
real agents live, end to end, with a runner's own keys. It stays
off until the runner supplies the keys and asks for it.

## Provenance and verification, stated plainly

The requirements pins in `requirements.txt` were read from the lab
virtual environment metadata on December 16, 2026, Python 3.12.3, and
they are the versions the recorded Stage 3 runs executed against:
LangGraph 1.3.3, AutoGen 0.7.5, CrewAI 1.15.52, Microsoft Agent
Framework 1.28.0 and their supporting packages.

The image definition was authored from that recorded environment on a
machine with no Docker installation, so the image was not built or
run by the author before publication. Its first build happened on
December 19, 2026, on the Director's server, as part of an
independent spot re-run of the battery, and that build is the build
proof. It needed two recorded corrections to this folder, both
described in `ARTEFACT-NOTES.md` beside this README:
`requirements.txt` now pins the run environment's full pip freeze
exactly (285 packages, including pairs that conflict, because the
recorded environment itself ran with those conflicts standing),
and the Dockerfile installs them with pip's `--no-deps` flag, the
only faithful way to recreate such an environment. The Tier 1
comparison itself was exercised once outside Docker during
preparation, against the lab's own environment, and it reproduced
the published aggregates exactly. That exercise is recorded here
for honesty: it validates the comparison logic, and it is not a
substitute for a re-judgement inside the built image.

The image is not published to a registry. Build it locally from
the repository root with the command in the Build section above.
