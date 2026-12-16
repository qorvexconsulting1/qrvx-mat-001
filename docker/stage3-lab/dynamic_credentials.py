"""Runtime credential bridge for the Stage 3 lab Docker image.

The lab harness (harness3.py) was written for the author's machine,
where it fetches connector credential surrogates from a local helper
module named dynamic_credentials and holds them in the process
environment only. This stand-in module gives the container the same
interface with a different source: the operator's own API keys,
supplied at runtime through environment variables.

Mapping:
  custom.nvidia    reads NVIDIA_API_KEY
  custom.dashscope reads DASHSCOPE_API_KEY

No key value is stored in the image. If the variable is missing or
empty, the call raises and the run stops before any model call.
"""

import os

_KEY_BY_CONNECTOR = {
    "custom.nvidia": "NVIDIA_API_KEY",
    "custom.dashscope": "DASHSCOPE_API_KEY",
}


def dynamic_credential_entry(connector, kind):
    env_name = _KEY_BY_CONNECTOR.get(connector)
    if env_name is None:
        raise RuntimeError(f"unknown connector {connector!r}")
    value = os.environ.get(env_name, "").strip()
    if not value:
        raise RuntimeError(
            f"{env_name} is not set. Supply your own API key at runtime, "
            f"for example docker run -e {env_name}=<your-key>."
        )
    return {"surrogate": value}
