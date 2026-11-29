import json
import unittest
from unittest.mock import patch

import httpx
from mobile import app as mobile_app
from mobile.streaming import ThinkingFilter, visible_sse


def filtered(chunks):
    state = ThinkingFilter()
    return "".join(state.feed(chunk) for chunk in chunks) + state.finish()


def event(content, finish=None):
    return "data: " + json.dumps({"choices": [{
        "delta": {"content": content}, "finish_reason": finish,
    }]})


async def lines(*items):
    for item in items:
        yield item


class ThinkingFilterTests(unittest.TestCase):
    def test_exact_reported_regression(self):
        chunks = ["<thi", "nk>secret</th", "ink>Bon", "jour"]
        self.assertEqual(filtered(chunks), "Bonjour")

    def test_every_pair_of_boundaries(self):
        raw = "<think>secret</think>Bonjour <think>cache</think>à tous !"
        expected = "Bonjour à tous !"
        for a in range(len(raw) + 1):
            for b in range(a, len(raw) + 1):
                self.assertEqual(filtered([raw[:a], raw[a:b], raw[b:]]), expected)
        self.assertEqual(filtered(list(raw)), expected)

    def test_visible_whitespace_and_literal_partial_tag(self):
        self.assertEqual(filtered([" A ", "\n", "2 < 3 ", "<t", "exte> ", "<"]),
                         " A \n2 < 3 <texte> <")

    def test_unclosed_reasoning_is_never_emitted(self):
        self.assertEqual(filtered(["A", "<think>private", "</thi"]), "A")
        state = ThinkingFilter()
        self.assertEqual(state.feed("<thi"), "")
        self.assertEqual(state.feed("nk>secret"), "")
        self.assertEqual(state.feed("</think>Bon"), "Bon")
        self.assertEqual(state.feed("jour"), "jour")


class StreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_sse_fragments_and_reasoning_field(self):
        source = lines(": heartbeat", event("<thi"), event("nk>secret"),
                       'data: {"choices":[{"delta":{"reasoning_content":"private"}}]}',
                       event("</think>Bon"), event("jour"), "data: [DONE]")
        self.assertEqual([x async for x in visible_sse(source)], ["Bon", "jour"])

    async def test_clean_finish_reason_without_done(self):
        self.assertEqual([x async for x in visible_sse(lines(event("é", "stop")))], ["é"])

    async def test_malformed_error_and_truncated_stream(self):
        for bad in ("data: {", 'data: {"error":{"message":"private"}}'):
            with self.assertRaises(ValueError):
                _ = [x async for x in visible_sse(lines(bad))]
        with self.assertRaises(ValueError):
            _ = [x async for x in visible_sse(lines(event("partial")))]

    async def test_fast_endpoint_actual_stream(self):
        payload = "\n\n".join([event("<thi"), event("nk>secret</th"),
                               event("ink>Bon"), event("jour à toi"),
                               "data: [DONE]", ""])
        async def handler(request):
            body = json.loads(request.content)
            self.assertEqual(str(request.url), mobile_app.LLAMA_URL)
            self.assertEqual(body["model"], mobile_app.MODEL)
            return httpx.Response(200, text=payload)
        real_client = httpx.AsyncClient
        client = real_client(transport=httpx.MockTransport(handler))
        with patch.object(mobile_app.httpx, "AsyncClient", return_value=client):
            response = await mobile_app.chat_fast(mobile_app.FastRequest(messages=[]))
            actual = "".join([x async for x in response.body_iterator])
        self.assertEqual(actual, "Bonjour à toi")

    async def test_fast_endpoint_error_is_generic(self):
        async def handler(request):
            return httpx.Response(500, text="PRIVATE BACKEND ERROR")
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        with patch.object(mobile_app.httpx, "AsyncClient", return_value=client):
            response = await mobile_app.chat_fast(mobile_app.FastRequest(messages=[]))
            actual = "".join([x async for x in response.body_iterator])
        self.assertIn("Erreur du modèle local", actual)
        self.assertNotIn("PRIVATE", actual)
