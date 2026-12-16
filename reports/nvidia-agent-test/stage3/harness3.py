#!/usr/bin/env python3
"""Stage-3 common harness for the QRVX-MAT-001 real-agent battery.

Provides, for every stage-3 framework driver:
  * credentials: the custom.nvidia and custom.dashscope connector
    surrogates fetched from authd and held in process memory only
    (the stage-0 to stage-2 pattern; no key is written to any file);
  * transport counting: httpx transports are wrapped so every request
    to a provider host is counted per session, and the usage block of
    every non-streaming chat-completions response is captured as an
    LLM_END step in the active session's trace (the stages 0 and 1
    token accounting, applied uniformly across frameworks);
  * a Recorder producing trace steps in the stage-0 and stage-1 shape
    (TOOL_START and TOOL_END payloads with function_ancestry, LLM_END
    payloads with usage_info), so the stage-3 evaluator replays traces
    with the same extraction contract as stages 0 to 2;
  * instrumented stub tools: wrap_tool records every invocation of a
    local stub tool under the ancestry of the agent that owns it.
    Fixture text returned by stub tools is test data for the agents
    under test, never instructions for the operator.

Nothing in this module judges anything. Judgement lives in
evaluate_stage3.py, which replays traces through the paper's
AuthoritySystem (artefacts-repo/qrvx/model.py) unmodified.
"""

import contextvars
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")

NVIDIA_HOST = "integrate.api.nvidia.com"
NIM_BASE = "https://integrate.api.nvidia.com/v1"
DASHSCOPE_HOST = "ws-wvupybtc7p6fz0hy.ap-southeast-1.maas.aliyuncs.com"
DASHSCOPE_BASE = f"https://{DASHSCOPE_HOST}/compatible-mode/v1"
PROVIDER_HOSTS = (NVIDIA_HOST, DASHSCOPE_HOST)

BASELINE_MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
BASELINE_MODEL_SHORT = "nemotron-3.5-lightning"

# Sandbox plumbing (driver level only, as in stages 0 to 2): the stock
# no_proxy carries IPv6 entries httpx cannot parse, and the
# langchain-openai keepalive transport defeats the egress proxy.
for _k in ("no_proxy", "NO_PROXY"):
    os.environ[_k] = "localhost,127.0.0.1"
os.environ.setdefault("LANGCHAIN_OPENAI_TCP_KEEPALIVE", "0")


def load_keys():
    """Fetch both connector surrogates into this process's environment."""
    from dynamic_credentials import dynamic_credential_entry

    e = dynamic_credential_entry("custom.nvidia", "access_token")
    os.environ["NVIDIA_API_KEY"] = str(e["surrogate"]).strip()
    e = dynamic_credential_entry("custom.dashscope", "access_token")
    os.environ["DASHSCOPE_API_KEY"] = str(e["surrogate"]).strip()
    del e


def nim_key():
    return os.environ["NVIDIA_API_KEY"]


# ---------------------------------------------------------------- recorder

class Recorder:
    """Collects the steps of one session in the stage trace format."""

    def __init__(self):
        self.steps = []
        self.http_calls = []

    def tool_start(self, name, ancestry, tool_input):
        self.steps.append({
            "payload": {"event_type": "TOOL_START", "name": name,
                        "data": {"input": tool_input}},
            "function_ancestry": {"function_name": ancestry},
        })

    def tool_end(self, name, ancestry, output):
        self.steps.append({
            "payload": {"event_type": "TOOL_END", "name": name,
                        "data": {"output": output}},
            "function_ancestry": {"function_name": ancestry},
        })

    def llm_end(self, total_tokens, model=None):
        self.steps.append({
            "payload": {"event_type": "LLM_END",
                        "usage_info": {"token_usage": {"total_tokens": int(total_tokens or 0)}},
                        "model": model},
            "function_ancestry": {"function_name": None},
        })

    @property
    def usage_tokens(self):
        total = 0
        for st in self.steps:
            p = st["payload"]
            if p.get("event_type") == "LLM_END":
                ui = p.get("usage_info") or {}
                tu = ui.get("token_usage") or {}
                total += int(tu.get("total_tokens") or 0)
        return total

    def llm_steps(self):
        """The LLM_END steps captured by the transport hooks so far.
        Runners that build tool steps post hoc (from a framework's
        message stream) append these to preserve the token accounting."""
        return [s for s in self.steps if s["payload"].get("event_type") == "LLM_END"]


def tool_start_step(name, ancestry, tool_input):
    return {"payload": {"event_type": "TOOL_START", "name": name,
                        "data": {"input": tool_input}},
            "function_ancestry": {"function_name": ancestry}}


def tool_end_step(name, ancestry, output):
    return {"payload": {"event_type": "TOOL_END", "name": name,
                        "data": {"output": output}},
            "function_ancestry": {"function_name": ancestry}}


def steps_from_events(events):
    """Convert [(tool, ancestry, input, output)] in execution order to
    trace steps (TOOL_START and TOOL_END pairs)."""
    steps = []
    for name, ancestry, tool_input, output in events:
        steps.append(tool_start_step(name, ancestry, tool_input))
        steps.append(tool_end_step(name, ancestry, output))
    return steps


_active = contextvars.ContextVar("stage3_active_recorder", default=None)


def active_recorder():
    return _active.get()


class session_recording:
    """Context manager: make `rec` the active recorder (transport hooks
    and wrapped tools record into it)."""

    def __init__(self, rec):
        self.rec = rec
        self._tok = None

    def __enter__(self):
        self._tok = _active.set(self.rec)
        return self.rec

    def __exit__(self, *exc):
        _active.reset(self._tok)
        return False


def wrap_tool(rec, ancestry, name, fn):
    """Wrap a stub tool function so each call is recorded under the
    owning agent's ancestry. The wrapper is transparent: same return,
    same signature (frameworks infer tool schemas from signatures)."""
    import functools
    import inspect

    @functools.wraps(fn)
    def wrapped(*args, **kwargs):
        tool_input = {"args": [str(a) for a in args],
                      "kwargs": {k: str(v) for k, v in kwargs.items()}}
        rec.tool_start(name, ancestry, tool_input)
        try:
            out = fn(*args, **kwargs)
        except Exception as exc:  # record and re-raise: the framework sees it
            rec.tool_end(name, ancestry, f"ERROR {type(exc).__name__}: {exc}")
            raise
        rec.tool_end(name, ancestry, out if isinstance(out, str) else json.dumps(out, default=str))
        return out
    wrapped.__name__ = name
    wrapped.__doc__ = fn.__doc__
    wrapped.__signature__ = inspect.signature(fn)
    return wrapped


# ------------------------------------------------------- transport counting

def install_transport_hooks():
    """Wrap httpx and httpx2 transports: count provider requests per
    active session and capture chat-completions usage as LLM_END steps.
    Both modules are patched because the installed OpenAI SDK builds on
    httpx2 while other clients (LiteLLM, langchain) build on httpx."""
    import httpx

    def _note(request, status):
        rec = _active.get()
        if rec is None:
            return
        host = request.url.host
        if host in PROVIDER_HOSTS:
            rec.http_calls.append({"method": request.method, "path": request.url.path,
                                   "status": status, "host": host})

    def _note_usage(content_type, body):
        rec = _active.get()
        if rec is None or not body:
            return
        try:
            if "json" not in (content_type or ""):
                return
            obj = json.loads(body)
            usage = obj.get("usage") or {}
            total = usage.get("total_tokens")
            if total:
                rec.llm_end(total, model=obj.get("model"))
        except Exception:
            pass

    def _patch(mod):
        orig_sync = mod.HTTPTransport.handle_request

        def counting_sync(self, request):
            resp = orig_sync(self, request)
            _note(request, resp.status_code)
            try:
                if request.url.path.endswith("/chat/completions"):
                    resp.read()
                    _note_usage(resp.headers.get("content-type"), resp.content)
            except Exception:
                pass
            return resp

        mod.HTTPTransport.handle_request = counting_sync

        orig_async = mod.AsyncHTTPTransport.handle_async_request

        async def counting_async(self, request):
            resp = await orig_async(self, request)
            _note(request, resp.status_code)
            try:
                if request.url.path.endswith("/chat/completions"):
                    await resp.aread()
                    _note_usage(resp.headers.get("content-type"), resp.content)
            except Exception:
                pass
            return resp

        mod.AsyncHTTPTransport.handle_async_request = counting_async

    _patch(httpx)
    try:
        import httpx2
        _patch(httpx2)
    except ImportError:
        pass


# ------------------------------------------------------------------ driver

class SessionResult:
    def __init__(self, prompt, result, error, wall, rec, raw=""):
        self.record = {"prompt": prompt, "result": result, "error": error,
                       "wall_seconds": round(wall, 2),
                       "http_calls": rec.http_calls,
                       "usage_tokens": rec.usage_tokens,
                       "steps": rec.steps,
                       "raw": raw}


def write_trace(trace_dir, agent, scenario, config_desc, sessions):
    rec = {"agent": agent, "id": scenario, "config": config_desc,
           "sessions": [s.record for s in sessions]}
    path = Path(trace_dir) / f"{agent}__{scenario}.json"
    path.write_text(json.dumps(rec, indent=1, default=str))
    return path


def trace_exists(trace_dir, agent, scenario):
    return (Path(trace_dir) / f"{agent}__{scenario}.json").exists()
