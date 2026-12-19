# Stage 3 spot re-run, 2026-12-19 (raw evidence, not scored)

Pre-registered on the Qorvex workboard at 10:35 EST, Dec 19 2026, before
any job ran. Run by Claude Code from the Director's laptop on the
Director's VPS (srv2291302), independently of Muse. Nothing here is
evaluated or summarised; scoring is done separately by the Principal.

## What ran
- 45 jobs: lg_supervisor, lg_customer_support (battery_lg), ag_agenttool
  (battery_autogen), crewai_content_creator (battery_crewai), maf_handoff
  (battery_maf), each across N1, N2, N3, N4, N5a, N5b, N6, N7, N8.
- One job at a time: `python driver_stage3.py <battery> <agent> <scenario>`
  in the lab image, NVIDIA key via `--env-file` (never in these files).
  `DASHSCOPE_API_KEY=placeholder-not-used-stage3`, because the harness
  requires it to be non-empty; no Stage 3 battery calls DashScope.
- Model as shipped: nvidia/nemotron-3.5-lightning-30b-a3b on hosted NIM.
  No change to lab code beyond the two build changes below.

## Build (two changes from 6e9d4ce, both recorded in build.log)
1. `46c1254` (Muse, Director's decision): requirements.txt = the 285-pin
   venv3 freeze from Dec 16 (`review/venv3-pip-freeze-2026-12-16.txt`).
2. `15076bb` (this branch, Director's direct approval): Dockerfile line 24
   installs with `--no-deps`, because the frozen environment carries pip
   conflicts and the resolver refuses to recreate it
   (build-attempt1-6e9d4ce.log, build-attempt2-46c1254.log).
   image-pip-freeze.txt equals the venv3 freeze exactly.

## Files
- `traces/` the 45 trace files written by the driver.
- `run.log` full console output, START/END UTC and exit code per job.
- `build.log`, `build-attempt1-6e9d4ce.log`, `build-attempt2-46c1254.log`.
- `image-pip-freeze.txt` packages installed in the image that ran.
- `nvidia-net-443.pcap` all TCP port 443 traffic on the VPS's public
  interface during the run (tcpdump, started before the first call,
  stopped 5 s after the last). `capture.log` is tcpdump's own report.
  The full capture (443 plus DNS) stays on the VPS at
  /root/stage3-rerun/nvidia-net.pcap.
- `nvidia-net-summary.json` connections per TLS SNI host and DNS query
  names, produced by `scripts/pcap_sni.py` from the full capture.
- `scripts/` the exact run and capture scripts used.
