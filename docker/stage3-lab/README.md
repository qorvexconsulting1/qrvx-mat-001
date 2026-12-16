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

## Provenance and verification, stated plainly

The requirements pins in `requirements.txt` were read from the lab
virtual environment metadata on December 16, 2026, Python 3.12.3, and
they are the versions the recorded Stage 3 runs executed against:
LangGraph 1.3.3, AutoGen 0.7.5, CrewAI 1.15.52, Microsoft Agent
Framework 1.28.0 and their supporting packages.

The image definition was authored from that recorded environment on a
machine with no Docker installation, so the image was not built or
run by the author before publication. Its first build verification
runs through the GitHub Actions workflow at
`.github/workflows/stage3-lab-image.yml`, which builds the image and
publishes it to the GitHub Container Registry as
`ghcr.io/qorvexconsulting1/qrvx-mat-001-stage3-lab`. Treat a green
run of that workflow as the build proof. Until it has run green, the
definition is unverified, and this README says so on purpose.

Once published, the image can be pulled with:

```bash
docker pull ghcr.io/qorvexconsulting1/qrvx-mat-001-stage3-lab:latest
```
