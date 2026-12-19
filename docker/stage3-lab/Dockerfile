# Stage 3 lab image for QRVX-MAT-001 (When Does Delegation Escalate?)
#
# Build context is the repository root, because the image assembles two
# locations from this repository: the lab under
# reports/nvidia-agent-test/stage3 and the paper evaluator package
# qrvx at the repository root. Inside the image the layout reproduces
# the original lab machine, where the stage3 folder and the
# artefacts-repo folder were siblings, because evaluate_stage3.py
# resolves the evaluator as a sibling of the lab folder.
#
# The image contains no API keys and no credentials of any kind.
# Keys are supplied at runtime through environment variables. See
# README.md in this folder.

FROM python:3.12.3-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY docker/stage3-lab/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --no-deps -r /app/requirements.txt

# Lab code: the battery, harness, driver, evaluator and agent builders.
COPY reports/nvidia-agent-test/stage3/*.py /app/lab/
COPY reports/nvidia-agent-test/stage3/agents/*.py \
     reports/nvidia-agent-test/stage3/agents/*.md \
     /app/lab/agents/

# The paper evaluator package, placed as the sibling the lab expects.
COPY qrvx /app/artefacts-repo/qrvx

# The Tier 1 aggregate comparison used by the CI verification stage.
# It is inert during normal lab runs.
COPY docker/stage3-lab/verify_aggregates.py /app/lab/verify_aggregates.py

# Runtime credential bridge. The harness imports a module named
# dynamic_credentials from this exact path. The bridge reads the
# operator's own keys from NVIDIA_API_KEY and DASHSCOPE_API_KEY at
# runtime and stores nothing.
COPY docker/stage3-lab/dynamic_credentials.py \
     /opt/muse/skills/custom-connector-setup/bin/dynamic_credentials.py

RUN useradd --create-home --uid 10001 lab \
    && mkdir -p /app/lab/traces /app/lab/results \
    && chown -R lab:lab /app

USER lab
WORKDIR /app/lab

# With no arguments the driver prints its usage line and exits.
CMD ["python", "driver_stage3.py"]
