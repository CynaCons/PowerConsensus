"""Spawners: how a turn reaches an agent. The fake one reads canned replies; the PowerSpawn one
drives one stdio MCP client to `python -m powerspawn.mcp_server` for the whole run."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from .ledger import now_iso


@dataclass
class TurnResult:
    ok: bool
    text: str = ""
    error: str = None
    cost_usd: float = None
    usage: dict = field(default_factory=dict)
    model_reported: str = None
    agent_id: str = None
    session_id: str = None
    resumed: bool = False
    started: str = None
    ended: str = None


@dataclass
class Handle:
    actor: object  # ActorSpec
    prompt: str
    timeout: int
    label: str
    attempt: int
    agent_id: str = None
    name: str = None
    resumed: bool = False
    started: str = None
    result: TurnResult = None  # set when the turn is already decided (fake, or start failed)
    board_used: bool = False


class StopRequested(Exception):
    """The owner asked the run to stop (pcons stop) while turns were running."""


class Spawner:
    """start() begins a turn; wait() returns {actor name: TurnResult} for the given handles."""

    on_fault = None  # callable(reason, detail, actor)
    stop_check = None  # callable() -> reason or None; checked while waiting
    POLL_S = 10  # how often a wait looks for a stop request

    def stop_reason(self):
        return self.stop_check() if self.stop_check else None

    def fault(self, reason: str, detail: str, actor: str = "") -> None:
        if self.on_fault:
            self.on_fault(reason, detail, actor)

    def start(self, actor, prompt: str, timeout: int, label: str = "turn", attempt: int = 1) -> Handle:
        raise NotImplementedError

    def wait(self, handles: list) -> dict:
        raise NotImplementedError

    def close(self) -> None:
        pass


class FakeSpawner(Spawner):
    """Reply text from <dir>/<actor>/<label>.md (or <label>-<n>.md for attempt n >= 2). Files from
    <dir>/<actor>/<label>[-n].files/ are copied into the actor's work folder, as the files "written"."""

    def __init__(self, fake_dir):
        self.dir = Path(fake_dir)
        self._spawned: set = set()

    def start(self, actor, prompt, timeout, label="turn", attempt=1) -> Handle:
        h = Handle(actor, prompt, timeout, label, attempt, started=now_iso())
        stem = label if attempt <= 1 else f"{label}-{attempt}"
        reply = self.dir / actor.name / f"{stem}.md"
        files = self.dir / actor.name / f"{stem}.files"
        resumed = actor.role == "author" and actor.name in self._spawned
        self._spawned.add(actor.name)
        if not reply.exists():
            h.result = TurnResult(False, "", f"no fake reply file {reply.as_posix()}", resumed=resumed,
                                  started=h.started, ended=now_iso(), agent_id=f"fake-{actor.name}")
            return h
        if files.is_dir() and actor.work_dir is not None:
            shutil.copytree(files, actor.work_dir, dirs_exist_ok=True)
        h.result = TurnResult(True, reply.read_text(encoding="utf-8"), None, None, {}, actor.model,
                              f"fake-{actor.name}", f"fake-session-{actor.name}", resumed, h.started, now_iso())
        return h

    def wait(self, handles) -> dict:
        why = self.stop_reason()
        if why:
            raise StopRequested(why)
        return {h.actor.name: h.result for h in handles}


def _text_of(res) -> str:
    return "\n".join(getattr(c, "text", "") for c in res.content)


class PowerSpawnSpawner(Spawner):
    """One stdio MCP client for the whole run, in a background thread with its own event loop."""

    def __init__(self, program, case_name: str, state_dir: Path, state_file: Path):
        self.program = program
        self.case = case_name
        self.state_dir = Path(state_dir)
        self.state_file = Path(state_file)
        self.state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
        self._loop = None
        self._thread = None
        self._session = None
        self._ready = threading.Event()
        self._stop = None
        self._start_error = None
        self._schemas = None

    # -- connection -------------------------------------------------------------------------
    def _ensure(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._thread_main, daemon=True)
        self._thread.start()
        if not self._ready.wait(120) or self._start_error:
            raise RuntimeError(f"PowerSpawn server did not start: {self._start_error or 'timeout'}")

    def _thread_main(self) -> None:
        asyncio.run(self._serve())

    async def _serve(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._stop = asyncio.Event()
        try:
            from mcp import ClientSession, StdioServerParameters  # only here: tests never need mcp
            from mcp.client.stdio import stdio_client
            env = dict(os.environ, PYTHONIOENCODING="utf-8", POWERSPAWN_STATE_DIR=str(self.state_dir),
                       POWERSPAWN_NO_AGENTS_CONTEXT="1", PYTHONUNBUFFERED="1")
            self.state_dir.mkdir(parents=True, exist_ok=True)
            params = StdioServerParameters(command=sys.executable, args=["-m", "powerspawn.mcp_server"],
                                           env=env, cwd=self.program.powerspawn_cwd)
            with open(os.devnull, "w") as devnull:
                async with stdio_client(params, errlog=devnull) as (r, w):
                    async with ClientSession(r, w) as s:
                        await s.initialize()
                        self._session = s
                        self._ready.set()
                        await self._stop.wait()
        except Exception as e:  # noqa: BLE001
            self._start_error = f"{type(e).__name__}: {e}"
            self._ready.set()

    def _call(self, tool: str, args: dict) -> dict:
        self._ensure()
        fut = asyncio.run_coroutine_threadsafe(self._session.call_tool(tool, args), self._loop)
        res = fut.result()
        body = _text_of(res)
        try:
            data = json.loads(body)
        except ValueError:
            data = {"success": False, "error": body[:500]}
        if not isinstance(data, dict):
            data = {"success": False, "error": str(data)[:500]}
        if res.isError and "error" not in data:
            data["error"] = body[:500]
        return data

    def _takes(self, tool: str, arg: str) -> bool:
        """Whether a PowerSpawn tool's schema lists an argument (tools are listed once and cached)."""
        if self._schemas is None:
            self._ensure()
            fut = asyncio.run_coroutine_threadsafe(self._session.list_tools(), self._loop)
            self._schemas = {x.name: set((x.inputSchema or {}).get("properties", {})) for x in fut.result().tools}
        return arg in self._schemas.get(tool, {arg})

    def close(self) -> None:
        if self._loop is not None and self._stop is not None:
            self._loop.call_soon_threadsafe(self._stop.set)
            if self._thread:
                self._thread.join(timeout=15)

    # -- state ------------------------------------------------------------------------------
    def _save(self) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(self.state, indent=1), encoding="utf-8", newline="\n")

    def _name(self, actor, n: int) -> str:
        base = f"{self.case}-{actor.name}".lower()
        return base if n <= 1 else f"{base}-r{n}"

    # -- turns ------------------------------------------------------------------------------
    def _spawn(self, h: Handle) -> None:
        a = h.actor
        st = self.state.setdefault(a.name, {"spawns": 0, "has_session": False})
        st["spawns"] += 1
        h.name = self._name(a, st["spawns"])
        args = dict(a.args)
        args.update({"prompt": h.prompt, "timeout": h.timeout, "name": h.name})
        if a.model:  # no model in the program: the provider's default
            args["model"] = a.model
        if a.work_dir is not None and self._takes(a.tool, "working_dir"):
            args["working_dir"] = str(a.work_dir)  # API agents (Mistral, ...) have no folder
        board = self.program.board
        if board:
            if board.get("name"):
                args["board"] = board["name"]
            if board.get("port"):
                args["board_port"] = board["port"]
        h.board_used = "board" in args
        resp = self._call(a.tool, args)
        err = resp.get("error") or ""
        if not resp.get("agent_id") and h.board_used and "board" in str(err).lower():
            self.fault("board_failed", f"{a.name}: {err}; retried without the board", a.name)
            args.pop("board", None)
            args.pop("board_port", None)
            h.board_used = False
            resp = self._call(a.tool, args)
            err = resp.get("error") or ""
        h.resumed = False
        h.started = now_iso()
        if resp.get("agent_id"):
            h.agent_id = resp["agent_id"]
            st["name"] = h.name
            self._save()
        else:
            h.result = TurnResult(False, "", f"spawn failed: {err or resp}", started=h.started, ended=now_iso())
            self._save()

    def start(self, actor, prompt, timeout, label="turn", attempt=1) -> Handle:
        h = Handle(actor, prompt, timeout, label, attempt, started=now_iso())
        st = self.state.setdefault(actor.name, {"spawns": 0, "has_session": False})
        if actor.role == "author" and st.get("has_session") and st.get("name"):
            resp = self._call("resume", {"agent_id": st["name"], "prompt": prompt, "timeout": timeout})
            if resp.get("agent_id"):
                h.agent_id = resp["agent_id"]
                h.name = st["name"]
                h.resumed = True
                return h
            self.fault("resume_failed", f"{actor.name}: {resp.get('error') or resp}", actor.name)
        self._spawn(h)
        return h

    def _result(self, h: Handle) -> TurnResult:
        r = self._call("result", {"agent_id": h.agent_id})
        ok = bool(r.get("success"))
        return TurnResult(ok=ok, text=str(r.get("result") or ""), error=None if ok else str(r.get("error") or "failed"),
                          cost_usd=r.get("cost_usd"), usage=r.get("usage") or {}, model_reported=r.get("model"),
                          agent_id=r.get("agent_id") or h.agent_id, session_id=r.get("session_id"),
                          resumed=h.resumed, started=r.get("started_at") or h.started,
                          ended=r.get("completed_at") or now_iso())

    def _wait_all(self, handles: list) -> None:
        pending = [h for h in handles if h.result is None]
        if not pending:
            return
        limit = max(h.timeout or 3600 for h in pending)
        deadline = time.time() + 2 * limit + 600
        while pending and time.time() < deadline:
            why = self.stop_reason()
            if why:
                self.terminate(pending, why)
                raise StopRequested(why)
            # short waits, so a stop request is seen within POLL_S seconds
            self._call("wait_for_agents", {"timeout": self.POLL_S if self.stop_check else limit + 120})
            still = []
            for h in pending:
                r = self._call("result", {"agent_id": h.agent_id})
                if r.get("status") == "running":
                    still.append(h)
                    continue
                h.result = self._result(h)
            pending = still
        for h in pending:
            h.result = TurnResult(False, "", "gave up waiting for the agent", resumed=h.resumed,
                                  started=h.started, ended=now_iso(), agent_id=h.agent_id)

    def terminate(self, handles: list, reason: str) -> None:
        """Stop running agents through PowerSpawn's terminate_agent (PowerSpawn 1.17+)."""
        if not self._takes("terminate_agent", "agent_id") or "terminate_agent" not in (self._schemas or {}):
            self.fault("stop_unsupported", "this PowerSpawn has no terminate_agent; the agents keep running "
                       "until their timeout (PowerSpawn 1.17 or later stops them)")
            return
        for h in handles:
            if h.agent_id:
                self._call("terminate_agent", {"agent_id": h.agent_id, "reason": f"pcons stop: {reason}"})

    def wait(self, handles) -> dict:
        self._wait_all(handles)
        redo = []
        for h in handles:
            st = self.state.setdefault(h.actor.name, {"spawns": 0, "has_session": False})
            if h.result.ok or h.result.session_id:
                st["has_session"] = True
            if h.resumed and not h.result.ok:
                self.fault("resume_failed", f"{h.actor.name}: {h.result.error}", h.actor.name)
                st["has_session"] = False
                redo.append(h)
        self._save()
        for h in redo:  # fresh session in the same work folder: every prompt is self-contained
            h.result = None
            self._spawn(h)
        if redo:
            self._wait_all(redo)
            for h in redo:
                if h.result.ok or h.result.session_id:
                    self.state[h.actor.name]["has_session"] = True
            self._save()
        return {h.actor.name: h.result for h in handles}
