import abc
from typing import AsyncIterator

class Transcriber(abc.ABC):
    @abc.abstractmethod
    async def stream(self, chunks: AsyncIterator[bytes]):
        """Yield dict: {"text": str, "final": bool}"""
        raise NotImplementedError
