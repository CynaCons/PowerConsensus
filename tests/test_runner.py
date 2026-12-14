import json
import shutil
from pathlib import Path

import pytest

from powerconsensus import mechanics as m
from powerconsensus.cli import main

ROOT = Path(__file__).resolve().parent.parent
CASE = ROOT / "examples" / "case-mini"
PROGRAM = CASE / "programs" / "L4.toml"
FAKE = CASE / "fake"


def run_cli(*args):
    return main([str(a) for a in args])


def events(runs: Path, run: str) -> list:
    f = runs / f"{run}-facilitator" / "record" / "events.jsonl"
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines()]


def only_run(runs: Path) -> str:
    return next(p.name for p in runs.iterdir() if p.is_dir() and p.name not in ("work",)
                and not p.name.endswith("-facilitator"))


def full_run(tmp_path, fake=FAKE, program=PROGRAM, extra=()):
    code = run_cli("run", "--case", CASE, "--program", program, "--runs", tmp_path / "runs", "--fake", fake, *extra)
    return code, tmp_path / "runs"


def git(repo, *a):
    import subprocess
    return subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, encoding="utf-8").stdout


def test_end_to_end(tmp_path, capsys):
    code, runs = full_run(tmp_path)
    assert code == 0
    run = only_run(runs)
    repo = runs / run
    out = capsys.readouterr().out
    assert "final document V2" in out and "Handover:" in out

    # final document: the return edit, the adopted proposal and the adopted repair, nothing else
    final = (repo / "shared" / "final.md").read_text(encoding="utf-8")
    base = (CASE / "inputs" / "template.md").read_text(encoding="utf-8")
    d = m.parse_doc(final, r"^[GLS]-[A-Z0-9]+(-[A-Z0-9]+)?$")
    assert d.get("S-O02-C").cells == ["S-O02-C", "5", "10 minutes by bicycle", "cand:13"]
    assert d.get("S-O01-A").cells[1] == "5"
    assert d.get("L-O02").cells[1:] == ["no", "Already rented", "live:4"]
    assert d.get("S-O03-A").cells[1] == "4"  # the rejected proposal is not in
    assert d.frame == m.parse_doc(base, r"^[GLS]-[A-Z0-9]+(-[A-Z0-9]+)?$").frame
    assert (repo / "shared" / "derived" / "ranking.md").exists()

    # git: one tag per step, final tag, autocrlf off
    tags = set(git(repo, "tag").split())
    assert {"setup", "draft", "rank", "check", "return", "proposals", "ballot", "outside", "repair", "hook-score",
            "poll", "final"} <= tags
    assert git(repo, "config", "core.autocrlf").strip() == "false"

    # ledger
    ev = events(runs, run)
    kinds = [e["kind"] for e in ev]
    assert kinds[0] == "run.start" and kinds[-1] == "run.end"
    assert [e["seq"] for e in ev] == list(range(1, len(ev) + 1))
    steps = [e["step"] for e in ev if e["kind"] == "step.start"]
    assert steps == ["setup", "draft", "rank", "check", "return", "proposals", "ballot", "outside", "repair",
                     "hook:score", "poll", "handover"]
    first = {}
    for i, k in enumerate(kinds):
        first.setdefault(k, i)
    order = ["run.start", "step.start", "turn.start", "turn.end", "rank", "tally", "doc.version", "check", "apply",
             "row.change", "proposal", "vote", "hook", "poll", "run.end"]
    assert [first[k] for k in order] == sorted(first[k] for k in order)
    assert "refuse" in kinds and "note" in kinds
    # every turn.start has a turn.end whose cause is it; prompt files exist and match the hash
    starts = {e["seq"]: e for e in ev if e["kind"] == "turn.start"}
    ends = [e for e in ev if e["kind"] == "turn.end"]
    assert len(starts) == len(ends) and all(e["cause"] in starts for e in ends)
    import hashlib
    for s in starts.values():
        data = (runs / f"{run}-facilitator" / s["prompt_file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == s["prompt_sha256"]
        assert data.decode("utf-8").splitlines()[0].startswith(f"consensus L4 {s['actor']} ")
    # the draft needed a fix turn, the rank needed a retry, the judge ran in two chunks
    labels = [(e["actor"], e["label"], e["attempt"]) for e in starts.values()]
    assert ("claude", "fix", 1) in labels and ("grok", "rank", 2) in labels
    assert ("judge-01", "check", 1) in labels and ("judge-02", "check", 1) in labels
    chk = next(e for e in ev if e["kind"] == "check")
    assert chk["failing"] == ["S-O02-C"] and chk["unknown_ids"] == 1
    # votes: P01 adopted, P02 not; a proposal was refused; labels.json stays in the facilitator folder
    tally = [e for e in ev if e["kind"] == "tally" and e["what"] == "ballot"][0]["result"]
    assert tally["P01"]["adopted"] and not tally["P02"]["adopted"]
    assert any(e["kind"] == "refuse" and e["row"] == "S-O09-A" for e in ev)
    assert (runs / f"{run}-facilitator" / "record" / "labels.json").exists()
    assert not list(repo.rglob("labels.json"))
    # private folders and work folders
    assert (repo / "private" / "claude" / "draft.md").exists()
    assert (runs / "work" / run / "claude" / "inputs" / "brief.md").exists()
    assert (repo / "handover.md").exists() and (runs / f"{run}-facilitator" / "scorecard.json").exists()
    assert "ASSUMED" not in (repo / "handover.md").read_text(encoding="utf-8").split("## Assumptions")[0]


def test_until_then_resume_repeats_no_turn(tmp_path):
    runs = tmp_path / "runs"
    assert run_cli("run", "--case", CASE, "--program", PROGRAM, "--runs", runs, "--fake", FAKE,
                   "--until", "ballot") == 0
    run = only_run(runs)
    mid = events(runs, run)
    assert mid[-1]["kind"] == "step.end" and mid[-1]["step"] == "ballot"
    assert not [e for e in mid if e["kind"] == "run.end"]
    assert run_cli("status", "--run", run, "--runs", runs) == 0
    assert run_cli("resume", "--run", run, "--runs", runs, "--fake", FAKE) == 0
    ev = events(runs, run)
    keys = [(e["step"], e["actor"], e["label"], e["attempt"]) for e in ev if e["kind"] == "turn.start"]
    assert len(keys) == len(set(keys))
    assert ev[:len(mid)] == mid  # nothing before the pause was rewritten
    # same turns as an uninterrupted run
    code, runs2 = full_run(tmp_path / "again")
    ev2 = events(runs2, only_run(runs2))
    assert sorted(keys) == sorted((e["step"], e["actor"], e["label"], e["attempt"]) for e in ev2
                                  if e["kind"] == "turn.start")
    final1 = (runs / run / "shared" / "final.md").read_text(encoding="utf-8")
    final2 = (runs2 / only_run(runs2) / "shared" / "final.md").read_text(encoding="utf-8")
    assert final1 == final2
    # a finished run resumes to nothing
    assert run_cli("resume", "--run", run, "--runs", runs, "--fake", FAKE) == 0


def test_resume_refuses_changed_input(tmp_path):
    runs = tmp_path / "runs"
    run_cli("run", "--case", CASE, "--program", PROGRAM, "--runs", runs, "--fake", FAKE, "--until", "draft")
    run = only_run(runs)
    with open(runs / run / "inputs" / "brief.md", "a", encoding="utf-8") as f:
        f.write("changed\n")
    assert run_cli("resume", "--run", run, "--runs", runs, "--fake", FAKE) == 1


def fake_copy(tmp_path) -> Path:
    d = tmp_path / "fake"
    shutil.copytree(FAKE, d)
    return d


def test_failed_author_is_dropped_and_run_finishes(tmp_path):
    fake = fake_copy(tmp_path)
    (fake / "grok" / "draft.md").unlink()  # no reply for either attempt: a failed turn
    # with two drafts the blind letters change: write the rankings for them
    labels, _ = m.relabel({"claude": m.Doc(), "codex": m.Doc()}, 20261213)
    inv = {a: l for l, a in labels.items()}
    (fake / "claude" / "rank.md").write_text(f"RANKING: {inv['codex']} > {inv['claude']}\nREASONS: x\n", encoding="utf-8")
    (fake / "codex" / "rank.md").write_text(f"RANKING: {inv['codex']} > {inv['claude']}\nREASONS: x\n", encoding="utf-8")
    code, runs = full_run(tmp_path, fake=fake)
    assert code == 0
    run = only_run(runs)
    ev = events(runs, run)
    out = [e for e in ev if e["kind"] == "fault" and e["reason"] == "author_out"]
    assert [e["actor"] for e in out] == ["grok"]
    assert ev[-1]["kind"] == "run.end" and ev[-1]["state"] == "done"
    assert not [e for e in ev if e["kind"] == "turn.start" and e["actor"] == "grok" and e["step"] != "draft"]
    assert (runs / run / "shared" / "final.md").exists()


def test_two_authors_lost_stops_with_exit_2(tmp_path):
    fake = fake_copy(tmp_path)
    (fake / "grok" / "draft.md").unlink()
    (fake / "codex" / "draft.md").unlink()
    code, runs = full_run(tmp_path, fake=fake)
    assert code == 2
    ev = events(runs, only_run(runs))
    assert ev[-1]["kind"] == "run.end" and ev[-1]["state"] == "fault"


def test_budget_stop_exit_3(tmp_path):
    prog = tmp_path / "program.toml"
    prog.write_text(PROGRAM.read_text(encoding="utf-8").replace("turns = 60", "turns = 5"), encoding="utf-8")
    code, runs = full_run(tmp_path, program=prog)
    assert code == 3
    ev = events(runs, only_run(runs))
    assert any(e["kind"] == "fault" and e["reason"] == "budget" for e in ev)
    assert ev[-1]["state"] == "fault"


def test_return_kept(tmp_path):
    fake = fake_copy(tmp_path)
    (fake / "codex" / "return.md").write_text(
        "### EDIT\nrow: S-O02-C\nnew: |  S-O02-C |  4 | 10 minutes by bicycle |  cand:13 |\n"
        "why: the rubric band for 4 was applied on purpose\n", encoding="utf-8")
    code, runs = full_run(tmp_path, fake=fake)
    assert code == 0
    run = only_run(runs)
    ev = events(runs, run)
    ap = next(e for e in ev if e["kind"] == "apply" and e["version"] == "V0r")
    assert ap["kept"] == [{"row": "S-O02-C", "why": "the rubric band for 4 was applied on purpose"}]
    assert ap["applied"] == [] and not [e for e in ev if e["kind"] == "row.change" and e["version"] == "V0r"]
    ho = (runs / run / "handover.md").read_text(encoding="utf-8")
    assert "S-O02-C: flagged by the judge, kept by the author" in ho
    assert "| S-O02-C | 4 |" in (runs / run / "shared" / "final.md").read_text(encoding="utf-8")


def test_check_chunk_fallback_to_next_judge(tmp_path):
    fake = fake_copy(tmp_path)
    (fake / "judge-02" / "check.md").unlink()  # chunk 2 fails for the first judge, twice
    (fake / "judge2-02").mkdir()
    (fake / "judge2-02" / "check.md").write_text(
        "S-O02-C | inconsistent | the rubric gives 5 for under 15 minutes\n", encoding="utf-8")
    prog = tmp_path / "program.toml"
    prog.write_text(PROGRAM.read_text(encoding="utf-8") + "\n[[judges]]\nname = \"judge2\"\ntool = \"spawn_mistral\"\n"
                    "vendor = \"mistral\"\nmodel = \"m\"\n", encoding="utf-8")
    code, runs = full_run(tmp_path, fake=fake, program=prog)
    assert code == 0
    ev = events(runs, only_run(runs))
    chk = next(e for e in ev if e["kind"] == "check")
    assert chk["failing"] == ["S-O02-C"] and chk["tool"] == "judge, judge2"
    assert (runs / only_run(runs) / "shared" / "check-material-02.md").exists()
    assert any(e["kind"] == "fault" and e["reason"] == "judge_failed" for e in ev)


def test_check_chunk_no_judge_left_goes_on(tmp_path):
    fake = fake_copy(tmp_path)
    (fake / "judge-02" / "check.md").unlink()
    code, runs = full_run(tmp_path, fake=fake)
    assert code == 0
    ev = events(runs, only_run(runs))
    f = next(e for e in ev if e["kind"] == "fault" and e["reason"] == "rows_not_checked")
    assert "S-O02-C" in f["detail"] and "S-O01-C" in f["detail"]
    chk = next(e for e in ev if e["kind"] == "check")
    assert chk["failing"] == [] and "S-O02-C" in chk["not_checked"]
    assert [e for e in ev if e["kind"] == "step.end" and e["step"] == "return"][0]["skipped"] is True
    assert "not checked" in (runs / only_run(runs) / "handover.md").read_text(encoding="utf-8")


def test_unchunked_check_uses_one_judge_turn(tmp_path):
    fake = fake_copy(tmp_path)
    shutil.rmtree(fake / "judge-01")
    shutil.rmtree(fake / "judge-02")
    (fake / "judge").mkdir()
    (fake / "judge" / "check.md").write_text("S-O02-C | inconsistent | wrong band\n", encoding="utf-8")
    prog = tmp_path / "program.toml"
    prog.write_text(PROGRAM.read_text(encoding="utf-8").replace("check_chunk = 8", "check_chunk = 0"), encoding="utf-8")
    code, runs = full_run(tmp_path, fake=fake, program=prog)
    assert code == 0
    ev = events(runs, only_run(runs))
    assert [e["actor"] for e in ev if e["kind"] == "turn.start" and e["step"] == "check"] == ["judge"]


def test_preflight_fake(tmp_path, capsys):
    fake = tmp_path / "pf"
    for a in ("claude", "codex", "grok", "judge", "checker"):
        (fake / a).mkdir(parents=True)
        (fake / a / "preflight.md").write_text("done preflight\n", encoding="utf-8")
    for a in ("claude", "codex", "grok"):
        (fake / a / "preflight-resume.md").write_text("done preflight\n", encoding="utf-8")
    assert run_cli("preflight", "--program", PROGRAM, "--runs", tmp_path / "runs", "--fake", fake) == 0
    out = capsys.readouterr().out
    assert "claude" in out and "checker" in out
