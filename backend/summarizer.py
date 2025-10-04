import time
from collections import deque

class RollingSummarizer:
    def __init__(self, window_sec: int = 15, para_sec: int = 90):
        self.window_sec = window_sec
        self.para_sec = para_sec
        self.buffer = deque()  # (ts, text)
        self.last_para = 0.0

    def add(self, text: str):
        now = time.time()
        self.buffer.append((now, text))
        # trim
        while self.buffer and now - self.buffer[0][0] > self.para_sec:
            self.buffer.popleft()

    def mini(self) -> str:
        now = time.time()
        mini_lines = [t for ts, t in self.buffer if now - ts <= self.window_sec]
        if not mini_lines: return ""
        joined = " ".join(mini_lines)
        return self._heuristic(joined, max_len=120)

    def para(self) -> str:
        now = time.time()
        if now - self.last_para < self.window_sec:
            return ""
        self.last_para = now
        joined = " ".join([t for _, t in self.buffer])
        return self._heuristic(joined, max_len=300)

    def _heuristic(self, text: str, max_len: int = 200) -> str:
        text = " ".join(text.split())
        return text if len(text) <= max_len else text[:max_len] + "…"
