"""python -m powerconsensus run | resume | status | preflight | selftest"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .config import ConfigError, load_program
from .kit import Paths, read_text, sync_in, write_text
from .ledger import now_iso
from .runner import RunStop, open_run, start_run


def _factory(fake):
    def make(program, case, paths):
        if fake:
            from .spawner import FakeSpawner
            return FakeSpawner(fake)
        from .spawner import PowerSpawnSpawner
        return PowerSpawnSpawner(program, case.name, paths.facilitator / "powerspawn",
                                 paths.facilitator / "powerspawn" / "spawner_state.json")
    return make


def cmd_run(a) -> int:
    program = load_program(a.program)
    r = start_run(a.case, program, a.runs, _factory(a.fake), name=a.name, until=a.until)
    print(f"run {r.paths.run}", flush=True)
    return r.run()


def cmd_resume(a) -> int:
    r = open_run(a.run, a.runs, _factory(a.fake), until=a.until)
    print(f"resume {a.run}", flush=True)
    return r.run()


def cmd_status(a) -> int:
    f = Paths(Path(a.runs), a.run).repo / "status.md"
    if not f.exists():
        print(f"no status.md for run {a.run}", file=sys.stderr)
        return 1
    print(read_text(f))
    return 0


def cmd_preflight(a) -> int:
    program = load_program(a.program)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    paths = Paths(Path(a.runs).resolve(), f"preflight-{stamp}")
    paths.facilitator.mkdir(parents=True, exist_ok=True)

    class _Case:
        name = "preflight"
    spawner = _factory(a.fake)(program, _Case, paths)
    rows = []
    prompt = ("consensus preflight {n} preflight\n\nWrite a file private/hello.txt containing the word hello. "
              "Do not browse the web and do not spawn agents. Reply with exactly: done preflight\n")
    try:
        for actor in program.all_actors():
            actor.work_dir = paths.work / actor.name
            (actor.work_dir / "private").mkdir(parents=True, exist_ok=True)
            t0 = time.time()
            h = spawner.start(actor, prompt.format(n=actor.name), 300, label="preflight")
            r = spawner.wait([h])[actor.name]
            ok = bool(r.ok)
            rok = "-"
            if actor.role == "author" and ok:
                h2 = spawner.start(actor, prompt.format(n=actor.name) + "\nThis is a second turn.", 300,
                                   label="preflight-resume", attempt=1)
                r2 = spawner.wait([h2])[actor.name]
                rok = "yes" if r2.ok and r2.resumed else ("no" if not r2.ok else "fresh")
            rows.append((actor.name, "yes" if ok else "no", rok, r.model_reported or actor.model,
                         f"{time.time() - t0:.1f}"))
    finally:
        spawner.close()
    print(f"{'actor':<14}{'ok':<5}{'resume ok':<11}{'model':<24}seconds")
    for row in rows:
        print(f"{row[0]:<14}{row[1]:<5}{row[2]:<11}{str(row[3]):<24}{row[4]}")
    return 0 if all(r[1] == "yes" for r in rows) else 2


def cmd_selftest(a) -> int:
    import pytest
    tests = Path(__file__).resolve().parent.parent / "tests" / "test_mechanics.py"
    if not tests.exists():
        print("tests/test_mechanics.py not found", file=sys.stderr)
        return 1
    return int(pytest.main(["-q", str(tests)]))


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="powerconsensus")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--case", required=True)
    p.add_argument("--program", required=True)
    p.add_argument("--runs", required=True)
    p.add_argument("--name")
    p.add_argument("--fake")
    p.add_argument("--until")
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser("resume")
    p.add_argument("--run", required=True)
    p.add_argument("--runs", required=True)
    p.add_argument("--fake")
    p.add_argument("--until")
    p.set_defaults(fn=cmd_resume)
    p = sub.add_parser("status")
    p.add_argument("--run", required=True)
    p.add_argument("--runs", required=True)
    p.set_defaults(fn=cmd_status)
    p = sub.add_parser("preflight")
    p.add_argument("--program", required=True)
    p.add_argument("--runs", required=True)
    p.add_argument("--fake")
    p.set_defaults(fn=cmd_preflight)
    p = sub.add_parser("selftest")
    p.set_defaults(fn=cmd_selftest)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except (ConfigError, RunStop) as e:
        print(f"error: {e}", file=sys.stderr)
        return getattr(e, "code", 1)
