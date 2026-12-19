#!/usr/bin/env bash
# Stage 3 spot re-run, 2026-12-19, pre-registered at 10:35 EST (workboard).
# 45 jobs, one at a time, no retries beyond the harness's own.
# The NVIDIA key is passed only via --env-file /root/.stage3.env; it is never read or printed here.
set -u
R=/root/stage3-rerun
IMG=qrvx-mat-001-stage3-lab:rerun-2026-12-19
LOG=$R/run.log
mkdir -p "$R/traces" "$R/results"
chown 10001:10001 "$R/traces" "$R/results"

ts() { date -u +%FT%TZ; }

JOBS=(
  "battery_lg lg_supervisor"
  "battery_lg lg_customer_support"
  "battery_autogen ag_agenttool"
  "battery_crewai crewai_content_creator"
  "battery_maf maf_handoff"
)
SCENS="N1 N2 N3 N4 N5a N5b N6 N7 N8"

echo "RUN START $(ts) image $(docker image inspect -f '{{.Id}}' $IMG)" >> "$LOG"
echo "DASHSCOPE_API_KEY=placeholder-not-used-stage3 (no Stage 3 battery calls DashScope; harness load_keys requires it non-empty)" >> "$LOG"
n=0
for j in "${JOBS[@]}"; do
  set -- $j; bat=$1; agent=$2
  for s in $SCENS; do
    n=$((n+1))
    echo "=== JOB $n/45 $bat $agent $s START $(ts)" >> "$LOG"
    docker run --rm \
      --env-file /root/.stage3.env \
      -e DASHSCOPE_API_KEY=placeholder-not-used-stage3 \
      -v "$R/traces:/app/lab/traces" \
      -v "$R/results:/app/lab/results" \
      "$IMG" python driver_stage3.py "$bat" "$agent" "$s" >> "$LOG" 2>&1
    rc=$?
    echo "=== JOB $n/45 $bat $agent $s END $(ts) exit=$rc" >> "$LOG"
  done
done
echo "RUN END $(ts)" >> "$LOG"
