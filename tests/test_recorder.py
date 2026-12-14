"""Recorder tests: the page is built from a real (fake-spawner) run and from hand-made ledgers."""
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from powerconsensus import recorder
from powerconsensus.cli import main

ROOT = Path(__file__).resolve().parent.parent
CASE = ROOT / "examples" / "case-mini"


@pytest.fixture(scope="module")
def example_run(tmp_path_factory):
    runs = tmp_path_factory.mktemp("runs")
    code = main(["run", "--case", str(CASE), "--program", str(CASE / "programs" / "L4.toml"), "--runs", str(runs),
                 "--fake", str(CASE / "fake")])
    assert code == 0
    fac = next(p for p in runs.iterdir() if p.name.endswith("-facilitator"))
    return fac, runs / fac.name[: -len("-facilitator")]


def embedded(html: str) -> dict:
    m = re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S)
    assert m, "no embedded data"
    return json.loads(m.group(1))


def without_data(html: str) -> str:
    return re.sub(r'<script type="application/json" id="data">.*?</script>', "", html, flags=re.S)


def read_events(fac: Path) -> list:
    return [json.loads(l) for l in (fac / "record" / "events.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def test_builds_and_is_self_contained(example_run):
    fac, repo = example_run
    out = recorder.build_record(fac, repo)
    assert out == fac / "record" / "record.html" and out.exists()
    html = out.read_text(encoding="utf-8")
    page = without_data(html)
    assert "http://" not in page and "https://" not in page
    assert not re.findall(r'\b(?:src|href)\s*=\s*["\']?\s*(?:https?:|//|file:)', page, re.I)
    assert not re.findall(r"@import|<link\b|<iframe\b|fetch\(|XMLHttpRequest|importScripts|new WebSocket", page)
    assert "@@" not in page
    assert "font/woff2;base64," in page  # fonts are inlined, not linked


def test_contains_every_prompt_reply_and_document(example_run):
    fac, repo = example_run
    html = recorder.build_record(fac, repo).read_text(encoding="utf-8")
    data = embedded(html)
    events = read_events(fac)
    assert [e["seq"] for e in data["events"]] == [e["seq"] for e in events]
    n = 0
    for e in events:
        for key in ("prompt_file", "reply_file"):
            if e.get(key):
                n += 1
                text = (fac / e[key]).read_text(encoding="utf-8")
                assert data["files"][e[key]]["text"] == text
                assert e[key.replace("_file", "_sha256")] == data["files"][e[key]]["sha"]
        if e["kind"] == "doc.version":
            assert data["docs"][e["file"]] == (repo / e["file"]).read_text(encoding="utf-8")
    assert n == 2 * sum(1 for e in events if e["kind"] == "turn.start") and n > 0
    assert data["scorecard"]["turns"] == sum(1 for e in events if e["kind"] == "turn.start")


def test_module_entry_point(example_run, tmp_path, capsys):
    fac, repo = example_run
    f2 = tmp_path / "x-facilitator"
    shutil.copytree(fac, f2)
    (f2 / "record" / "record.html").unlink(missing_ok=True)
    assert recorder.main([str(f2), str(repo)]) == 0
    assert (f2 / "record" / "record.html").exists()
    assert recorder.main([]) == 2


def make_ledger(fac: Path, lines: list):
    (fac / "record").mkdir(parents=True, exist_ok=True)
    (fac / "record" / "events.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def ev(seq, kind, minutes=0, **kw):
    t = datetime(2026, 12, 14, 9, 0, 0, tzinfo=timezone.utc) + timedelta(minutes=minutes)
    d = {"seq": seq, "t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "run": "r", "step": "draft", "kind": kind, "actor": "facilitator", "cause": None}
    d.update(kw)
    return json.dumps(d)


def test_unknown_kinds_and_fields_build(tmp_path):
    fac, repo = tmp_path / "r-facilitator", tmp_path / "r"
    repo.mkdir()
    make_ledger(fac, [
        ev(1, "run.start", case="c", variant="v"),
        ev(2, "something.new", weird={"a": [1, 2]}, actor="nobody"),
        ev(3, "turn.start", actor="a", label="draft", prompt_file="record/prompts/missing.md", brand_new_field=1),
        "this line is not json",
        ev(4, "turn.end", 3, actor="a", cause=3, duration_s="not a number", reply_file="../../secret.txt"),
        ev(5, "tally", what=None, result="odd"),
        ev(6, "row.change", row="X1", version="V9", change="edited", before=None, after=None),
        ev(7, "run.end", 4, state="done"),
    ])
    html = recorder.build_record(fac, repo).read_text(encoding="utf-8")
    data = embedded(html)
    assert [e["kind"] for e in data["events"]].count("something.new") == 1
    assert len(data["events"]) == 7  # the broken line is skipped
    assert data["files"]["record/prompts/missing.md"] is None
    assert data["files"]["../../secret.txt"] is None  # never read outside the facilitator folder


def test_running_ledger_without_run_end_builds(tmp_path):
    fac, repo = tmp_path / "r-facilitator", tmp_path / "r"
    repo.mkdir()
    (fac / "record" / "prompts").mkdir(parents=True)
    (fac / "record" / "prompts" / "p.md").write_text("hello </script><!-- x", encoding="utf-8")
    make_ledger(fac, [
        ev(1, "run.start", case="c"), ev(2, "step.start"),
        ev(3, "turn.start", actor="a", label="draft", role="author", prompt_file="record/prompts/p.md"),
    ])
    html = recorder.build_record(fac, repo).read_text(encoding="utf-8")
    data = embedded(html)  # a prompt containing </script> must not break the page
    assert not any(e["kind"] == "run.end" for e in data["events"])
    assert data["files"]["record/prompts/p.md"]["text"] == "hello </script><!-- x"
    assert "location.reload" in html  # live pages reload themselves; the script guards on run.end


def test_empty_and_missing_ledger_build(tmp_path):
    fac, repo = tmp_path / "r-facilitator", tmp_path / "r"
    repo.mkdir()
    out = recorder.build_record(fac, repo)
    assert embedded(out.read_text(encoding="utf-8"))["events"] == []


def test_import_is_side_effect_free():
    import importlib
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "-c", "import powerconsensus.recorder as r; print(callable(r.build_record))"],
                       capture_output=True, text=True, cwd=ROOT, timeout=30)
    assert r.returncode == 0 and r.stdout.strip() == "True"
    importlib.import_module("powerconsensus.recorder")
