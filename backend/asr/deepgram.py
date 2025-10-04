import asyncio, os, json, websockets
from typing import AsyncIterator
from .base import Transcriber

DEEPGRAM_WS = "wss://api.deepgram.com/v1/listen?model=nova-2&language=ja&punctuate=true&smart_format=true"

class DeepgramTranscriber(Transcriber):
    def __init__(self):
        key = os.getenv("ASR_DEEPGRAM_KEY")
        if not key:
            raise RuntimeError("ASR_DEEPGRAM_KEY is required")
        self.key = key

    async def stream(self, chunks: AsyncIterator[bytes]):
        headers = [("Authorization", f"Token {self.key}")]
        async with websockets.connect(DEEPGRAM_WS, extra_headers=headers, max_size=None) as ws:
            async def sender():
                async for c in chunks:
                    await ws.send(c)
                await ws.send(json.dumps({"type":"CloseStream"}))
            async def receiver():
                async for msg in ws:
                    try:
                        data = json.loads(msg)
                    except Exception:
                        continue
                    if data.get("channel") and data["channel"].get("alternatives"):
                        alt = data["channel"]["alternatives"][0]
                        text = alt.get("transcript","")
                        if not text: continue
                        is_final = data.get("is_final", False)
                        yield {"text": text, "final": is_final}
            st = asyncio.create_task(sender())
            try:
                async for ev in receiver():
                    yield ev
            finally:
                await st
