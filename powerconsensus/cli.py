"""python -m powerconsensus run | resume | stop | status | preflight | selftest | score | compare | decide"""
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
    stop = Paths(Path(a.runs).resolve(), a.run).facilitator / "STOP"
    if stop.exists():
        stop.unlink()  # resuming withdraws an earlier pcons stop
    r = open_run(a.run, a.runs, _factory(a.fake), until=a.until)
    print(f"resume {a.run}", flush=True)
    return r.run()


def cmd_stop(a) -> int:
    paths = Paths(Path(a.runs).resolve(), a.run)
    if not paths.repo.exists():
        print(f"no run {a.run} in {a.runs}", file=sys.stderr)
        return 1
    events = paths.record / "events.jsonl"
    ends = [l for l in read_text(events).splitlines() if '"run.end"' in l] if events.exists() else []
    if ends and '"state":"done"' in ends[-1].replace(" ", ""):
        print(f"run {a.run} has already finished")
        return 0
    write_text(paths.facilitator / "STOP", (a.reason or "stopped by the owner") + "\n")
    print(f"stop requested for {a.run}: the run ends its running turns within seconds and records "
          f"state stopped. Continue later with: pcons resume --run {a.run} --runs {a.runs}")
    return 0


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
            # a turn that "succeeds" without the requested answer (a CLI that is not signed in
            # replies with an error text) is not a working actor
            ok = bool(r.ok) and "done preflight" in (r.text or "").lower()
            rok = "-"
            if actor.role == "author" and ok:
                h2 = spawner.start(actor, prompt.format(n=actor.name) + "\nThis is a second turn.", 300,
                                   label="preflight-resume", attempt=1)
                r2 = spawner.wait([h2])[actor.name]
                ok2 = r2.ok and "done preflight" in (r2.text or "").lower()
                rok = "yes" if ok2 and r2.resumed else ("no" if not ok2 else "fresh")
            rows.append((actor.name, "yes" if ok else "no", rok, r.model_reported or actor.model,
                         f"{time.time() - t0:.1f}"))
    finally:
        spawner.close()
    print(f"{'actor':<14}{'ok':<5}{'resume ok':<11}{'model':<24}seconds")
    for row in rows:
        print(f"{row[0]:<14}{row[1]:<5}{row[2]:<11}{str(row[3]):<24}{row[4]}")
    return 0 if all(r[1] == "yes" for r in rows) else 2


def cmd_score(a) -> int:
    from . import bench
    s = bench.score_run(a.runs, a.run, a.key, a.version)
    print(bench.render_score(s), end="")
    if a.log:
        bench.append_log(a.log, s)
        print(f"logged in {a.log}")
    try:  # the Recorder's Scorecard shows the score
        from .recorder import build_record
        p = Paths(Path(a.runs).resolve(), a.run)
        build_record(p.facilitator, p.repo)
    except Exception:  # noqa: BLE001
        pass
    return 5 if s["contaminated"] else 0


def cmd_compare(a) -> int:
    from . import bench
    print(bench.compare(a.log, a.a, a.b), end="")
    return 0


def cmd_decide(a) -> int:
    from . import bench
    print(bench.decide(a.log, a.verdict, a.hypothesis, a.because))
    return 0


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
    p = sub.add_parser("stop", help="stop a running run: its agents are terminated, the run can be resumed")
    p.add_argument("--run", required=True)
    p.add_argument("--runs", required=True)
    p.add_argument("--reason")
    p.set_defaults(fn=cmd_stop)
    p = sub.add_parser("status")
    p.add_argument("--run", required=True)
    p.add_argument("--runs", required=True)
    p.set_defaults(fn=cmd_status)
    p = sub.add_parser("preflight")
    p.add_argument("--program", required=True)
    p.add_argument("--runs", required=True)
    p.add_argument("--fake")
    p.set_defaults(fn=cmd_preflight)
    p = sub.add_parser("score", help="score a run's document against an answer key")
    p.add_argument("--run", required=True)
    p.add_argument("--runs", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--version", help="document version to score (default: the last one)")
    p.add_argument("--log", help="bench log.md to add a row to")
    p.set_defaults(fn=cmd_score)
    p = sub.add_parser("compare", help="compare two variants in a bench log")
    p.add_argument("--log", required=True)
    p.add_argument("a")
    p.add_argument("b")
    p.set_defaults(fn=cmd_compare)
    p = sub.add_parser("decide", help="record a keep or drop decision in a bench log")
    p.add_argument("--log", required=True)
    p.add_argument("verdict", choices=["keep", "drop"])
    p.add_argument("hypothesis")
    p.add_argument("--because", required=True)
    p.set_defaults(fn=cmd_decide)
    p = sub.add_parser("selftest")
    p.set_defaults(fn=cmd_selftest)
    a = ap.parse_args(argv)
    try:
        return a.fn(a)
    except (ConfigError, RunStop) as e:
        print(f"error: {e}", file=sys.stderr)
        return getattr(e, "code", 1)
