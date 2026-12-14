"""The ledger: record/events.jsonl, one JSON object per line, appended by the runner only."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Ledger:
    def __init__(self, path: Path, run: str):
        self.path = Path(path)
        self.run = run
        self._lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._events = self.read()
        self.seq = self._events[-1]["seq"] if self._events else 0

    def read(self) -> list:
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))
        return out

    @property
    def events(self) -> list:
        return self._events

    def write(self, step: str, kind: str, actor: str = "facilitator", cause=None, **fields) -> int:
        with self._lock:
            self.seq += 1
            ev = {"seq": self.seq, "t": now_iso(), "run": self.run, "step": step, "kind": kind,
                  "actor": actor, "cause": cause}
            ev.update(fields)
            with open(self.path, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(ev, ensure_ascii=False) + "\n")
                f.flush()
            self._events.append(ev)
            return self.seq

    def next_seq(self) -> int:
        return self.seq + 1

    def find(self, kind=None, step=None, actor=None, **match) -> list:
        out = []
        for e in self._events:
            if kind and e["kind"] != kind:
                continue
            if step and e["step"] != step:
                continue
            if actor and e["actor"] != actor:
                continue
            if any(e.get(k) != v for k, v in match.items()):
                continue
            out.append(e)
        return out

    def step_done(self, step: str) -> bool:
        return bool(self.find("step.end", step=step))
