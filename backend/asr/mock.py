import asyncio
from typing import AsyncIterator
from .base import Transcriber

class MockTranscriber(Transcriber):
    async def stream(self, chunks: AsyncIterator[bytes]):
        i = 0
        async for _ in chunks:
            i += 1
            yield {"text": f"(音声受信 {i} チャンク)", "final": False}
            if i % 6 == 0:
                yield {"text": f"（確定）サンプル文 {i}", "final": True}
            await asyncio.sleep(0.05)
