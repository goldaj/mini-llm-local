"""Incremental filtering of llama.cpp's OpenAI-compatible text stream."""

import json


class ThinkingFilter:
    """Emit only committed visible text, even when a tag spans token chunks."""

    def __init__(self):
        self._hidden = False
        self._pending = ""

    def feed(self, piece: str) -> str:
        self._pending += piece
        visible = []
        while self._pending:
            tag = "</think>" if self._hidden else "<think>"
            start = self._pending.find(tag)
            if start >= 0:
                if not self._hidden:
                    visible.append(self._pending[:start])
                self._pending = self._pending[start + len(tag):]
                self._hidden = not self._hidden
                continue

            # Retain only a possible prefix of the next delimiter. A prefix
            # already sent to the browser cannot be retracted.
            keep = next(
                (n for n in range(min(len(self._pending), len(tag) - 1), 0, -1)
                 if self._pending.endswith(tag[:n])),
                0,
            )
            if not self._hidden:
                visible.append(self._pending[:-keep] if keep else self._pending)
            self._pending = self._pending[-keep:] if keep else ""
            break
        return "".join(visible)

    def finish(self) -> str:
        # A partial opening tag at a clean EOF is literal text. Never emit
        # buffered reasoning or an incomplete closing tag.
        tail = "" if self._hidden else self._pending
        self._pending = ""
        return tail


async def visible_sse(lines):
    """Yield visible deltas; reject broken/error streams instead of skipping data."""
    thinking = ThinkingFilter()
    completed = False
    async for line in lines:
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            completed = True
            break
        data = json.loads(payload)
        if not isinstance(data, dict) or data.get("error"):
            raise ValueError("Invalid or failed model stream")
        choices = data.get("choices") or []
        if not choices:
            continue
        choice = choices[0]
        delta = choice.get("delta") or {}
        piece = delta.get("content")
        if piece is not None:
            if not isinstance(piece, str):
                raise ValueError("Invalid model content delta")
            chunk = thinking.feed(piece)
            if chunk:
                yield chunk
        if choice.get("finish_reason") is not None:
            completed = True

    if not completed:
        raise ValueError("Model stream ended without completion")
    tail = thinking.finish()
    if tail:
        yield tail
