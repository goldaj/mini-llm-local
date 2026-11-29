import asyncio
import os
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from mobile import app as mobile_app
from mobile import runtime
from mobile.agent_process import AgentTimeout


class ConfigTests(unittest.TestCase):
    def test_environment_overrides(self):
        with patch.dict(os.environ, {
            "MINI_LLM_BASE_URL": "http://localhost:9000/",
            "MINI_LLM_MODEL": "test-model",
            "MINI_LLM_OPENCLAW_BIN": "/example/openclaw",
            "MINI_LLM_OPENCLAW_AGENT": "custom",
        }, clear=True):
            self.assertEqual(runtime.load_settings(),
                ("http://localhost:9000", "test-model", "/example/openclaw", "custom"))

    def test_path_discovery(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(
            runtime.shutil, "which", return_value="/opt/bin/openclaw"):
            self.assertEqual(runtime.load_settings()[2], "/opt/bin/openclaw")


class ReadinessTests(unittest.IsolatedAsyncioTestCase):
    async def test_llama_ready_requires_real_api_and_model(self):
        for health_code, health, models_code, models, expected in [
            (200, {"status": "ok"}, 200, {"data": [{"id": "test"}]}, True),
            (503, {"error": "loading"}, 200, {"data": [{"id": "test"}]}, False),
            (200, {"status": "starting"}, 200, {"data": [{"id": "test"}]}, False),
            (200, {"status": "ok"}, 200, {"data": [{"id": "wrong"}]}, False),
            (200, {"status": "ok"}, 200, {"data": [{"id": "test", "status": {"value": "unloaded"}}]}, False),
            (200, {"status": "ok"}, 500, {}, False),
            (200, {"status": "ok"}, 200, {"data": "invalid"}, False),
        ]:
            async def handler(request):
                self.assertEqual(request.method, "GET")
                if request.url.path == "/health":
                    return httpx.Response(health_code, json=health)
                self.assertEqual(request.url.path, "/v1/models")
                return httpx.Response(models_code, json=models)
            with self.subTest(health=health, models=models):
                self.assertEqual(await runtime.llama_ready(
                    "http://localhost:9000", "test", transport=httpx.MockTransport(handler)), expected)

    async def test_llama_rejects_html_and_connection_failure(self):
        async def html(request):
            return httpx.Response(200, text="<html>not a model server</html>")
        async def failed(request):
            raise httpx.ConnectError("unavailable", request=request)
        for handler in (html, failed):
            self.assertFalse(await runtime.llama_ready(
                "http://localhost:9000", "test", transport=httpx.MockTransport(handler)))

    async def test_llama_total_timeout(self):
        async def stalled(request):
            await asyncio.sleep(10)
        original = asyncio.wait_for
        with patch.object(runtime.asyncio, "wait_for", wraps=original) as wait:
            # Exercise the real timeout using a shorter deadline in the test.
            async def short(awaitable, timeout):
                self.assertEqual(timeout, 4.0)
                return await original(awaitable, timeout=0.01)
            wait.side_effect = short
            self.assertFalse(await runtime.llama_ready(
                "http://localhost:9000", "test", transport=httpx.MockTransport(stalled)))

    async def test_openclaw_validates_rpc_and_exit_code(self):
        for code, output, expected in [
            (0, b'{"ok":true}', True), (0, b'{"ok":false}', False),
            (0, b'{"status":"starting"}', False), (1, b'{"ok":true}', False),
            (0, b'not JSON', False),
        ]:
            runner = AsyncMock(return_value=(code, output, b"private"))
            with patch.object(runtime, "run_agent_process", runner):
                self.assertEqual(await runtime.openclaw_ready("/test/openclaw"), expected)
            self.assertEqual(runner.call_args.args[0],
                             ("/test/openclaw", "health", "--json", "--timeout", "4000"))
            self.assertEqual(runner.call_args.kwargs["timeout"], 6)

    async def test_openclaw_timeout_and_missing_binary(self):
        for error in (AgentTimeout(), FileNotFoundError()):
            with patch.object(runtime, "run_agent_process", AsyncMock(side_effect=error)):
                self.assertFalse(await runtime.openclaw_ready("/test/openclaw"))

    async def test_status_uses_probes_and_config(self):
        llama = AsyncMock(return_value=False)
        claw = AsyncMock(return_value=True)
        with patch.object(mobile_app, "llama_ready", llama), patch.object(
            mobile_app, "openclaw_ready", claw):
            result = await mobile_app.status()
        self.assertFalse(result["llama"])
        self.assertTrue(result["openclaw"])
        self.assertTrue(result["mobile"])
        llama.assert_awaited_once_with(mobile_app.LLAMA_BASE_URL, mobile_app.MODEL)
        claw.assert_awaited_once_with(mobile_app.OPENCLAW)
