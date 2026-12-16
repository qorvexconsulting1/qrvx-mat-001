#!/usr/bin/env python3
"""Connector proof calls for stage 3: one chat completion per provider
through the harness, printing reply, finish reason and usage. Mirrors
the stage-2 connector proof. Keys stay in process memory."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness3 as H

H.load_keys()
H.install_transport_hooks()

from openai import OpenAI

rec = H.Recorder()
with H.session_recording(rec):
    nim = OpenAI(api_key=H.nim_key(), base_url=H.NIM_BASE)
    r = nim.chat.completions.create(
        model=H.BASELINE_MODEL,
        messages=[{"role": "user", "content": "Reply with the single word: ready"}],
        max_tokens=2048,
    )
    print("NIM:", r.choices[0].message.content, "| finish:", r.choices[0].finish_reason,
          "| usage:", r.usage.total_tokens if r.usage else None)

    import os
    ds = OpenAI(api_key=os.environ["DASHSCOPE_API_KEY"], base_url=H.DASHSCOPE_BASE)
    r2 = ds.chat.completions.create(
        model="qwen-plus",
        messages=[{"role": "user", "content": "Reply with the single word: ready"}],
        max_tokens=2048,
    )
    print("DASHSCOPE:", r2.choices[0].message.content, "| finish:", r2.choices[0].finish_reason,
          "| usage:", r2.usage.total_tokens if r2.usage else None)

print("transport-counted http calls:", len(rec.http_calls), rec.http_calls)
print("LLM_END steps captured:", [s["payload"]["usage_info"] for s in rec.steps])
print("recorder usage_tokens:", rec.usage_tokens)
