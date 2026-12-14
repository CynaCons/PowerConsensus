"""One-author baselines, the bench (score, compare, decide) and pcons stop, on the fake spawner."""
import json
from pathlib import Path

import pytest

from powerconsensus import bench
from powerconsensus.cli import main
from powerconsensus.config import ConfigError, load_program
from powerconsensus.runner import start_run, open_run
from powerconsensus.spawner import FakeSpawner

ROOT = Path(__file__).resolve().parent.parent
CASE = ROOT / "examples" / "case-mini"
FAKE = CASE / "fake"
KEY = CASE / "key" / "key.md"
P = CASE / "programs"


def run(tmp_path, variant, name):
    runs = tmp_path / "runs"
    code = main(["run", "--case", str(CASE), "--program", str(P / f"{variant}.toml"), "--runs", str(runs),
                 "--fake", str(FAKE), "--name", name])
    return code, runs


def events(runs, name):
    f = runs / f"{name}-facilitator" / "record" / "events.jsonl"
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("variant,turns,final", [("B0", 1, "V0"), ("B1", 4, "V0r")])
def test_one_author_baselines_finish(tmp_path, variant, turns, final):
    code, runs = run(tmp_path, variant, variant)
    assert code == 0
    ev = events(runs, variant)
    assert ev[-1]["kind"] == "run.end" and ev[-1]["state"] == "done" and ev[-1]["turns"] == turns
    assert [e["version"] for e in ev if e["kind"] == "doc.version"][-1] == final
    assert (runs / variant / "shared" / "final.md").exists()


def test_one_author_program_refuses_group_steps(tmp_path):
    p = tmp_path / "bad.toml"
    p.write_text((P / "B0.toml").read_text(encoding="utf-8").replace('"rank",', '"rank","ballot",'), encoding="utf-8")
    with pytest.raises(ConfigError, match="ballot"):
        load_program(p)


def test_score_compare_decide(tmp_path):
    log = tmp_path / "log.md"
    for v in ("B0", "B1", "L4"):
        code, runs = run(tmp_path, v, f"{v}-1")
        assert code == 0
        assert main(["score", "--run", f"{v}-1", "--runs", str(runs), "--key", str(KEY), "--log", str(log)]) == 0
    s = json.loads(next((runs / "L4-1-facilitator" / "bench").glob("score-V2-*.json")).read_text(encoding="utf-8"))
    assert (s["correct"], s["key_rows"], s["wrong"], s["coverage"]) == (15, 15, 0, 1.0)
    steps = {v["version"]: v for v in s["by_version"]}
    assert steps["V0r"]["fixed"] == ["S-O02-C"] and steps["V2"]["fixed"] == ["L-O02"]
    b0 = bench.score_run(runs, "B0-1", KEY)
    assert b0["correct"] == 12 and {w["row"] for w in b0["wrong_rows"]} == {"S-O01-A", "S-O02-C", "L-O02"}
    rows = bench.read_log(log)
    assert [r["variant"] for r in rows] == ["B0", "B1", "L4"] and all(r["clean"] for r in rows)
    out = bench.compare(log, "B1", "L4")
    assert "Correct better for L4" in out and "Fewer than 3 runs" in out
    bench.decide(log, "keep", "the vote layer", "two more rows correct")
    code, runs = run(tmp_path, "B0", "B0-2")
    bench.append_log(log, bench.score_run(runs, "B0-2", KEY))
    text = log.read_text(encoding="utf-8")
    assert text.index("B0-2") < text.index("**KEEP**")  # rows stay in the table, decisions below
    # the Recorder shows the score
    html = (runs / "L4-1-facilitator" / "record" / "record.html").read_text(encoding="utf-8")
    assert "Against the answer key" in html and '"key_sha"' in html


def test_canary_marks_contamination(tmp_path):
    code, runs = run(tmp_path, "B0", "B0")
    reply = next((runs / "B0-facilitator" / "record" / "replies").iterdir())
    reply.write_text(reply.read_text(encoding="utf-8") + "\nPCONS-CANARY-7f3a\n", encoding="utf-8")
    assert main(["score", "--run", "B0", "--runs", str(runs), "--key", str(KEY)]) == 5
    assert bench.score_run(runs, "B0", KEY)["contaminated"]


def test_key_inside_the_run_is_refused(tmp_path):
    code, runs = run(tmp_path, "B0", "B0")
    inside = runs / "B0" / "inputs" / "key.md"
    inside.write_text(KEY.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(ConfigError, match="outside the run"):
        bench.score_run(runs, "B0", inside)


class StopDuringRank(FakeSpawner):
    """The owner runs pcons stop while the rank turns are out."""
    def __init__(self, fake_dir, runs, name):
        super().__init__(fake_dir)
        self.runs, self.name = runs, name

    def start(self, actor, prompt, timeout, label="turn", attempt=1):
        if label == "rank":
            main(["stop", "--run", self.name, "--runs", str(self.runs), "--reason", "taking a break"])
        return super().start(actor, prompt, timeout, label, attempt)


def test_stop_then_resume(tmp_path):
    runs = tmp_path / "runs"
    prog = load_program(P / "L4.toml")
    r = start_run(CASE, prog, runs, lambda p, c, paths: StopDuringRank(FAKE, runs, "s"), name="s", out=lambda *a: None)
    assert r.run() == 4
    ev = events(runs, "s")
    assert ev[-1]["kind"] == "run.end" and ev[-1]["state"] == "stopped"
    stopped = [e for e in ev if e["kind"] == "turn.end" and e["step"] == "rank"]
    assert stopped and all(not e["ok"] and e["error"].startswith("stopped: taking a break") for e in stopped)
    assert not [e for e in ev if e["kind"] == "fault"]  # a stop is not a fault
    status = (runs / "s" / "status.md").read_text(encoding="utf-8")
    assert "State: stopped" in status
    html = (runs / "s-facilitator" / "record" / "record.html").read_text(encoding="utf-8")
    assert '"state":"stopped"' in html
    # resume withdraws the stop and finishes the run
    assert main(["resume", "--run", "s", "--runs", str(runs), "--fake", str(FAKE)]) == 0
    assert events(runs, "s")[-1]["state"] == "done"
    assert not (runs / "s-facilitator" / "STOP").exists()


def test_stop_on_a_finished_run_does_nothing(tmp_path):
    code, runs = run(tmp_path, "B0", "B0")
    assert main(["stop", "--run", "B0", "--runs", str(runs)]) == 0
    assert not (runs / "B0-facilitator" / "STOP").exists()
