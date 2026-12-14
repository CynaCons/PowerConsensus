"""The Recorder: one self-contained record.html per run, built from the ledger.

build_record(facilitator_dir, run_dir) reads record/events.jsonl, the prompt and reply files the
events name (paths relative to the facilitator folder), scorecard.json when present and the
document versions the doc.version events name (paths relative to the run repository), embeds
all of it as JSON in templates/record.html and writes <facilitator_dir>/record/record.html.

Importing this module has no side effects. It never starts a process and never touches the network.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT / "templates" / "record.html"
FONT_DIR = ROOT / "templates" / "fonts"  # copy of site/family/fonts
TEXT_FILE_KEYS = ("prompt_file", "reply_file")
MAX_FILE_BYTES = 4_000_000


def read_events(path: Path) -> list:
    """Every parsable JSON object of the ledger; a half-written last line is skipped."""
    events = []
    if not path.exists():
        return events
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict):
            events.append(obj)
    return events


def _inside(base: Path, rel: str):
    try:
        p = (base / rel).resolve()
        p.relative_to(base.resolve())
    except (ValueError, OSError):
        return None
    return p


def _read_text(base: Path, rel):
    if not isinstance(rel, str) or not rel:
        return None
    p = _inside(base, rel)
    if p is None or not p.is_file():
        return None
    try:
        data = p.read_bytes()[:MAX_FILE_BYTES]
    except OSError:
        return None
    return {"text": data.decode("utf-8", errors="replace"), "sha": hashlib.sha256(data).hexdigest()}


def collect(facilitator_dir: Path, run_dir: Path) -> dict:
    facilitator_dir, run_dir = Path(facilitator_dir), Path(run_dir)
    events = read_events(facilitator_dir / "record" / "events.jsonl")
    files, docs = {}, {}
    for e in events:
        for key in TEXT_FILE_KEYS:
            rel = e.get(key)
            if isinstance(rel, str) and rel not in files:
                files[rel] = _read_text(facilitator_dir, rel)
        if e.get("kind") == "doc.version" and isinstance(e.get("file"), str):
            f = _read_text(run_dir, e["file"])
            docs[e["file"]] = f["text"] if f else None
    scorecard = None
    sc = facilitator_dir / "scorecard.json"
    if sc.exists():
        try:
            scorecard = json.loads(sc.read_text(encoding="utf-8"))
        except ValueError:
            scorecard = None
    bench = []
    bd = facilitator_dir / "bench"
    if bd.is_dir():
        for f in sorted(bd.glob("score-*.json")):
            try:
                bench.append(json.loads(f.read_text(encoding="utf-8")))
            except ValueError:
                pass
    labels = None
    lb = facilitator_dir / "record" / "labels.json"
    if lb.exists():
        try:
            labels = json.loads(lb.read_text(encoding="utf-8"))
        except ValueError:
            labels = None
    first = events[0] if events else {}
    return {"run": first.get("run") or facilitator_dir.name.replace("-facilitator", ""), "events": events,
            "files": files, "docs": docs, "scorecard": scorecard, "labels": labels,
            "bench": bench}


def _font(name: str) -> str:
    p = FONT_DIR / name
    return base64.b64encode(p.read_bytes()).decode("ascii") if p.is_file() else ""


def _json_for_script(obj) -> str:
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    # nothing inside the string may end the script element or open a comment
    return (s.replace("</", "<\\/").replace("<!--", "\\u003c!--")
             .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def render(data: dict) -> str:
    html = TEMPLATE.read_text(encoding="utf-8")
    # fonts first, data last: a reply that happens to contain a placeholder stays untouched
    html = html.replace("@@FONT_RECURSIVE@@", _font("recursive-latin.woff2"))
    html = html.replace("@@FONT_INTER@@", _font("inter-latin.woff2"))
    head, sep, tail = html.partition("@@DATA@@")
    return head + _json_for_script(data) + tail


def build_record(facilitator_dir, run_dir) -> Path:
    facilitator_dir = Path(facilitator_dir)
    out_dir = facilitator_dir / "record"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "record.html"
    page = render(collect(facilitator_dir, Path(run_dir)))
    tmp = out_dir / "record.html.tmp"
    tmp.write_text(page, encoding="utf-8", newline="\n")
    try:
        os.replace(tmp, out)
    except OSError:
        out.write_text(page, encoding="utf-8", newline="\n")
        try:
            tmp.unlink()
        except OSError:
            pass
    return out


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 2:
        print("usage: python -m powerconsensus.recorder <facilitator_dir> <run_dir>", file=sys.stderr)
        return 2
    print(build_record(argv[0], argv[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
