"""Local runtime configuration and bounded, non-generating readiness probes."""

import asyncio
import json
import os
from pathlib import Path
import shutil

import httpx

if __package__:
    from .agent_process import (
        AgentDisconnected, AgentOutputLimit, AgentTimeout, run_agent_process,
    )
else:
    from agent_process import (
        AgentDisconnected, AgentOutputLimit, AgentTimeout, run_agent_process,
    )


def load_settings():
    override = os.environ.get("MINI_LLM_OPENCLAW_BIN")
    executable = override or "openclaw"
    openclaw = shutil.which(executable) or (
        override or str(Path.home() / ".npm-global" / "bin" / "openclaw")
    )
    return (
        os.environ.get("MINI_LLM_BASE_URL", "http://127.0.0.1:8080").rstrip("/"),
        os.environ.get("MINI_LLM_MODEL", "lfm-thinking"),
        openclaw,
        os.environ.get("MINI_LLM_OPENCLAW_AGENT", "main"),
    )


async def llama_ready(base_url, model, *, transport=None):
    """Require a ready llama.cpp server AND the configured model in its catalog."""
    async def probe():
        async with httpx.AsyncClient(
            timeout=2.0, transport=transport, trust_env=False
        ) as client:
            response = await client.get(base_url + "/health")
            response.raise_for_status()
            health = response.json()
            if not isinstance(health, dict) or health.get("status") != "ok":
                return False
            response = await client.get(base_url + "/v1/models")
            response.raise_for_status()
            catalog = response.json()
            if not isinstance(catalog, dict) or not isinstance(catalog.get("data"), list):
                return False
            for entry in catalog["data"]:
                if isinstance(entry, dict) and entry.get("id") == model:
                    # Router mode may list models that are not loaded.
                    status = entry.get("status")
                    if isinstance(status, dict) and status.get("value") != "loaded":
                        continue
                    return True
            return False

    try:
        return await asyncio.wait_for(probe(), timeout=4.0)
    except (httpx.HTTPError, ValueError, asyncio.TimeoutError):
        return False


async def openclaw_ready(executable):
    """Check the real Gateway RPC, not a listening TCP socket."""
    async def connected():
        return False

    try:
        code, stdout, _ = await run_agent_process(
            (executable, "health", "--json", "--timeout", "4000"),
            connected, timeout=6, max_output=512 * 1024,
        )
        if code:
            return False
        data = json.loads(stdout)
        return isinstance(data, dict) and data.get("ok") is True
    except (OSError, ValueError, AgentTimeout, AgentDisconnected, AgentOutputLimit):
        return False
