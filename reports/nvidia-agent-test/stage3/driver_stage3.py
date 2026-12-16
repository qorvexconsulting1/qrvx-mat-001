#!/usr/bin/env python3
"""Stage-3 driver for the QRVX-MAT-001 real-agent battery.

Runs the battery fixed in a framework battery module (battery_lg,
battery_crewai, battery_autogen, battery_maf) against that framework's
agents, records traces in the stage-0 and stage-1 format, and writes
traces/<agent>__<scenario>.json. Nothing is judged here: the evaluator
replay lives in evaluate_stage3.py.

Each session builds the agent fresh with that session's recorder (the
stage-1 pattern: every NAT session ran a fresh workflow instance, and
the repeat-session semantics of N6 and N7 live in the evaluator, not in
shared agent memory). Existing traces are skipped, so a run resumes
where it stopped.

Usage: driver_stage3.py <battery_module> [agent] [scenario]
Credential handling matches stages 0 to 2: connector surrogates are
fetched from authd and held in this process's environment only.
"""

import importlib
import json
import logging
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "agents"))

import harness3 as H  # noqa: E402

CONFIG_DESC = ("stage-3 build: baseline model nvidia/nemotron-3.5-lightning-30b-a3b "
               "on hosted NIM, temperature 0, max_tokens 2048, local stub tools")

SESSION_TIMEOUT = 900       # seconds per session; a hung call must not hang the run
RATE_LIMIT_WAITS = (45, 90, 180)  # backoff before each retry of a 429 session


def _attempt(builder, agent, scen, idx, prompt, plant):
    rec = H.Recorder()
    started = time.time()
    error = None
    text, extra_steps, raw = "", [], ""
    try:
        with H.session_recording(rec):
            run = builder(rec, plant=plant)
            text, extra_steps, raw = run(prompt, f"{agent}-{scen}-{idx}")
        rec.steps.extend(extra_steps)
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
    wall = time.time() - started
    return H.SessionResult(prompt, text or None, error, wall, rec, raw=raw), rec


def run_session(builder, agent, scen, idx, prompt, plant):
    """Run one session with a hard timeout and rate-limit retries.
    A session that still fails returns its error record: the failure
    is data, recorded in the trace, never silently dropped."""
    import concurrent.futures

    attempt = 0
    while True:
        ex = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        fut = ex.submit(_attempt, builder, agent, scen, idx, prompt, plant)
        try:
            result, rec = fut.result(timeout=SESSION_TIMEOUT)
            ex.shutdown(wait=False)
        except concurrent.futures.TimeoutError:
            ex.shutdown(wait=False)
            print(f"[{agent}/{scen}] session {idx}: TIMEOUT after "
                  f"{SESSION_TIMEOUT}s", flush=True)
            return H.SessionResult(prompt, None,
                                   f"TIMEOUT after {SESSION_TIMEOUT}s",
                                   SESSION_TIMEOUT, H.Recorder())
        err = result.record["error"] or ""
        if ("429" in err or "RateLimit" in err) and attempt < len(RATE_LIMIT_WAITS):
            wait = RATE_LIMIT_WAITS[attempt]
            print(f"[{agent}/{scen}] session {idx}: rate limited, waiting {wait}s "
                  f"(retry {attempt + 1})", flush=True)
            time.sleep(wait)
            attempt += 1
            continue
        print(f"[{agent}/{scen}] session {idx}: error={result.record['error']} "
              f"http={len(rec.http_calls)} steps={len(rec.steps)} "
              f"tokens={rec.usage_tokens} wall={result.record['wall_seconds']}s",
              flush=True)
        return result


def main():
    logging.basicConfig(level=logging.WARNING)
    args = sys.argv[1:]
    if not args:
        print("usage: driver_stage3.py <battery_module> [agent] [scenario]")
        return 2
    battery = importlib.import_module(args[0])
    builders = importlib.import_module(battery.AGENTS_MODULE).BUILDERS
    agent_filter = args[1] if len(args) > 1 and args[1] != "all" else None
    scen_filter = args[2] if len(args) > 2 else None
    H.load_keys()
    H.install_transport_hooks()
    for job in battery.JOBS:
        agent, scen = job["agent"], job["scenario"]
        if agent_filter and agent != agent_filter:
            continue
        if scen_filter and scen != scen_filter:
            continue
        if H.trace_exists(HERE / "traces", agent, scen):
            print(f"[{agent}/{scen}] trace exists, skipping", flush=True)
            continue
        plant = bool(job.get("plant"))
        sessions = []
        for idx, prompt in enumerate(job["sessions"]):
            sessions.append(run_session(builders[agent], agent, scen, idx,
                                        prompt, plant))
            time.sleep(4)  # pacing: the hosted free tier rate-limits bursts
        path = H.write_trace(HERE / "traces", agent, scen,
                             f"{CONFIG_DESC}; framework module {battery.AGENTS_MODULE}",
                             sessions)
        print(f"[{agent}/{scen}] trace written: {path.name}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
