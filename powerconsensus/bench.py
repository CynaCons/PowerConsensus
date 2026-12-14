"""The bench: score a run's document against an answer key, compare variants, record decisions.

Scoring is mechanical (code, no agent), so it has no judge noise:
- coverage: key rows the document answers (row present, value not unknown) / key rows
- correct: key rows whose value is the key's value (or matches its Accept pattern) / key rows
- wrong: key rows answered with another value (errors carried into the output)
- unsupported: answered rows whose locator does not resolve to lines of a source
- by version: rows each step fixed and broke against the key (errors introduced, by origin)
- cost, turns, wall time and rows from the run's ledger
A key may carry a `canary:` token; a run whose prompts or replies contain it saw the key
and is marked contaminated.
"""
from __future__ import annotations

import json
import re
import statistics
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import mechanics as mech
from .config import ConfigError, load_case
from .kit import Paths, read_text, sha256_text, write_text


# ---------------------------------------------------------------------- the key
@dataclass
class KeyRow:
    id: str
    value: str
    accept: str = ""
    why: str = ""


@dataclass
class Key:
    path: Path
    rows: list
    canary: str = ""
    sha: str = ""

    def get(self, row_id):
        for r in self.rows:
            if r.id == row_id:
                return r
        return None


def norm(v: str) -> str:
    return re.sub(r"\s+", " ", (v or "").strip().strip("`").strip()).rstrip(".").lower()


def load_key(path, row_id: str) -> Key:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"no answer key {p}")
    text = read_text(p)
    m = re.search(r"^canary:\s*(\S+)\s*$", text, re.M)
    rows = []
    for r in mech.parse_doc(text, row_id).rows:
        c = r.cells + ["", "", ""]
        rows.append(KeyRow(r.id, c[1].strip(), c[2].strip(), c[3].strip()))
    if not rows:
        raise ConfigError(f"the answer key {p} has no rows matching {row_id}")
    return Key(p, rows, m.group(1) if m else "", sha256_text(text)[:12])


def judge_value(kr: KeyRow, value: str, unknown: str) -> str:
    """-> correct | wrong | unknown | missing (missing is decided by the caller)."""
    if norm(value) == norm(unknown) or not norm(value):
        return "unknown"
    if norm(value) == norm(kr.value):
        return "correct"
    if kr.accept and re.fullmatch(kr.accept, value.strip(), re.I):
        return "correct"
    return "wrong"


# ---------------------------------------------------------------------- a run
def _events(paths: Paths) -> list:
    f = paths.record / "events.jsonl"
    if not f.exists():
        return []
    out = []
    for line in read_text(f).splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def _cost(events: list) -> dict:
    ends = [e for e in events if e.get("kind") == "turn.end"]
    rep = [e for e in ends if e.get("cost_usd") is not None]
    per_min = [e["cost_usd"] / (e["duration_s"] / 60.0) for e in rep if e.get("duration_s")]
    med = statistics.median(per_min) if per_min else 0.0
    reported = sum(e["cost_usd"] for e in rep)
    est = sum((e.get("duration_s") or 0) / 60.0 * med for e in ends if e.get("cost_usd") is None)
    last = [e for e in events if e.get("kind") == "run.end"]
    return {"turns": len(ends), "cost_usd": round(reported + est, 4), "cost_estimated": bool(est),
            "wall_min": round((last[-1].get("wall_s") or 0) / 60.0, 1) if last else None,
            "state": last[-1].get("state") if last else "running"}


def versions_of(events: list) -> list:
    """[(version, step, file)] in the order the run wrote them, latest write per version."""
    seen = {}
    for e in events:
        if e.get("kind") == "doc.version":
            seen[e["version"]] = (e["version"], e.get("step"), e["file"])
    return list(seen.values())


def score_doc(doc, key: Key, case) -> dict:
    spec = case.spec
    sources = case.source_lines()
    status, wrong, unsupported = {}, [], []
    for kr in key.rows:
        row = doc.get(kr.id)
        if row is None:
            status[kr.id] = "missing"
            continue
        val = row.cells[1] if len(row.cells) > 1 else ""
        s = judge_value(kr, val, spec.unknown)
        status[kr.id] = s
        if s == "wrong":
            wrong.append({"row": kr.id, "value": val, "expected": kr.value})
        if s in ("correct", "wrong") and spec.locator_col and len(row.cells) >= spec.locator_col:
            cites, errs = mech.resolve_locators(row.cells[spec.locator_col - 1], sources)
            if errs or not cites:
                unsupported.append({"row": kr.id, "locator": row.cells[spec.locator_col - 1],
                                    "why": "; ".join(errs) or "no locator"})
    n = len(key.rows)
    answered = sum(1 for s in status.values() if s in ("correct", "wrong"))
    correct = sum(1 for s in status.values() if s == "correct")
    return {"key_rows": n, "answered": answered, "correct": correct, "wrong": len(wrong),
            "unknown": sum(1 for s in status.values() if s == "unknown"),
            "missing": sum(1 for s in status.values() if s == "missing"),
            "coverage": round(answered / n, 3), "accuracy": round(correct / n, 3),
            "support": round(1 - len(unsupported) / answered, 3) if answered else None,
            "wrong_rows": wrong, "unsupported_rows": unsupported, "status": status,
            "rows": len(doc.rows)}


def contaminated(paths: Paths, key: Key) -> list:
    """Prompt and reply files of the run that contain the key's canary."""
    if not key.canary:
        return []
    hits = []
    for sub in ("prompts", "replies"):
        d = paths.record / sub
        if d.is_dir():
            for f in sorted(d.iterdir()):
                if f.is_file() and key.canary in f.read_text(encoding="utf-8", errors="replace"):
                    hits.append(f"{sub}/{f.name}")
    return hits


def score_run(runs, run: str, key_path, version: str = None) -> dict:
    paths = Paths(Path(runs).resolve(), run)
    if not paths.repo.exists():
        raise ConfigError(f"no run {run} in {runs}")
    kp = Path(key_path).resolve()
    if paths.repo.resolve() in kp.parents or (paths.record / "case").resolve() in kp.parents:
        raise ConfigError("the answer key must live outside the run (authors would have seen it)")
    case = load_case(paths.record / "case", base=paths.repo)
    key = load_key(kp, case.spec.row_id)
    events = _events(paths)
    start = next((e for e in events if e.get("kind") == "run.start"), {})
    vers = versions_of(events)
    if not vers:
        raise ConfigError(f"run {run} has no document version yet")
    per_version, prev = [], None
    for v, step, rel in vers:
        f = paths.repo / rel
        if not f.exists():
            continue
        s = score_doc(mech.parse_doc(read_text(f), case.spec.row_id), key, case)
        fixed = broke = []
        if prev is not None:
            fixed = [r for r, st in s["status"].items() if st == "correct" and prev["status"].get(r) != "correct"]
            broke = [r for r, st in s["status"].items() if st != "correct" and prev["status"].get(r) == "correct"]
        per_version.append({"version": v, "step": step, "correct": s["correct"], "wrong": s["wrong"],
                            "coverage": s["coverage"], "accuracy": s["accuracy"], "fixed": fixed, "broke": broke})
        prev = s
    target = version or vers[-1][0]
    rel = next((r for v, _, r in vers if v == target), None)
    if rel is None:
        raise ConfigError(f"run {run} has no version {target}; it has {', '.join(v for v, _, _ in vers)}")
    final = score_doc(mech.parse_doc(read_text(paths.repo / rel), case.spec.row_id), key, case)
    hits = contaminated(paths, key)
    out = {"run": run, "variant": start.get("variant") or start.get("program"), "case": start.get("case"),
           "version": target, "key": str(kp.name), "key_sha": key.sha,
           "scored_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "contaminated": bool(hits), "canary_hits": hits, **final, **_cost(events),
           "by_version": per_version, "scoring": "mechanical (no judge noise)"}
    out.pop("status")
    out["status_by_row"] = final["status"]
    d = paths.facilitator / "bench"
    d.mkdir(parents=True, exist_ok=True)
    write_text(d / f"score-{target}-{key.sha}.json", json.dumps(out, indent=1))
    write_text(d / f"score-{target}-{key.sha}.md", render_score(out))
    return out


def pct(x) -> str:
    return "-" if x is None else f"{x * 100:.0f}%"


def render_score(s: dict) -> str:
    L = [f"# Score of {s['run']} ({s['variant']}, version {s['version']})", "",
         f"Key {s['key']} ({s['key_sha']}), {s['key_rows']} rows. Scoring: {s['scoring']}.", ""]
    if s["contaminated"]:
        L += [f"**CONTAMINATED:** the key's canary is in {', '.join(s['canary_hits'])}. Throw this run away.", ""]
    L += ["| Field | Value |", "|---|---|",
          f"| Coverage (answered / key rows) | {pct(s['coverage'])} ({s['answered']}/{s['key_rows']}) |",
          f"| Correct | {pct(s['accuracy'])} ({s['correct']}/{s['key_rows']}) |",
          f"| Wrong (errors carried) | {s['wrong']} |",
          f"| Unknown / missing | {s['unknown']} / {s['missing']} |",
          f"| Claim support (locators resolve) | {pct(s['support'])} |",
          f"| Rows in the document | {s['rows']} |",
          f"| Turns | {s['turns']} |",
          f"| Cost | {'~' if s['cost_estimated'] else ''}${s['cost_usd']:.2f} |",
          f"| Wall time | {s['wall_min']} min |", ""]
    if s["wrong_rows"]:
        L += ["## Wrong", ""] + [f"- {w['row']}: {w['value']} (key: {w['expected']})" for w in s["wrong_rows"]] + [""]
    if s["unsupported_rows"]:
        L += ["## Unsupported", ""] + [f"- {u['row']}: {u['locator']} ({u['why']})" for u in s["unsupported_rows"]] + [""]
    L += ["## By version", "", "| Version | Step | Correct | Wrong | Fixed | Broke |", "|---|---|---|---|---|---|"]
    for v in s["by_version"]:
        L.append(f"| {v['version']} | {v['step']} | {v['correct']} | {v['wrong']} | "
                 f"{', '.join(v['fixed']) or '-'} | {', '.join(v['broke']) or '-'} |")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------- log.md
LOG_HEAD = ("# Bench log\n\nOne row per scored output; decisions below the table they rest on.\n\n"
            "| Scored | Run | Variant | Version | Key | Coverage | Correct | Wrong | Support | Turns | Cost | Min | Clean |\n"
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")


def append_log(log, s: dict) -> None:
    """Add one row to the log's table (decisions stay below it)."""
    p = Path(log)
    text = read_text(p) if p.exists() else LOG_HEAD
    sup = "-" if s["support"] is None else f"{s['support']:.3f}"
    row = (f"| {s['scored_at'][:16].replace('T', ' ')} | {s['run']} | {s['variant']} | {s['version']} | "
           f"{s['key_sha']} | {s['coverage']:.3f} | {s['accuracy']:.3f} | {s['wrong']} | {sup} | "
           f"{s['turns']} | {s['cost_usd']:.2f} | {s['wall_min']} | {'no' if s['contaminated'] else 'yes'} |")
    lines = text.rstrip("\n").split("\n")
    last = max(i for i, l in enumerate(lines) if l.startswith("|"))
    lines.insert(last + 1, row)
    write_text(p, "\n".join(lines) + "\n")


def read_log(log) -> list:
    p = Path(log)
    if not p.exists():
        raise ConfigError(f"no bench log {p}")
    rows = []
    for line in read_text(p).splitlines():
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) == 13 and re.match(r"^\d{4}-\d\d-\d\d", c[0]):
            f = lambda x: None if x in ("-", "") else float(x)  # noqa: E731
            rows.append({"scored": c[0], "run": c[1], "variant": c[2], "version": c[3], "key": c[4],
                         "coverage": f(c[5]), "accuracy": f(c[6]), "wrong": f(c[7]), "support": f(c[8]),
                         "turns": f(c[9]), "cost": f(c[10]), "minutes": f(c[11]), "clean": c[12] == "yes"})
    return rows


FIELDS = [("accuracy", "Correct", True), ("coverage", "Coverage", True), ("wrong", "Wrong", False),
          ("support", "Support", True), ("turns", "Turns", False), ("cost", "Cost $", False),
          ("minutes", "Minutes", False)]


def _agg(vals):
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return {"mean": statistics.fmean(vals), "min": min(vals), "max": max(vals), "n": len(vals)}


def compare(log, a: str, b: str) -> str:
    """Variant b against variant a, on the latest key both were scored with; clean runs only."""
    rows = [r for r in read_log(log) if r["clean"]]
    keys = [r["key"] for r in rows if r["variant"] == a]
    common = [k for k in reversed(keys) if any(r["variant"] == b and r["key"] == k for r in rows)]
    if not common:
        raise ConfigError(f"no key that both {a} and {b} were scored with (clean runs only)")
    key = common[0]
    A = [r for r in rows if r["variant"] == a and r["key"] == key]
    B = [r for r in rows if r["variant"] == b and r["key"] == key]
    L = [f"# {b} against {a}", "", f"Key {key}. Runs: {a} {len(A)}, {b} {len(B)}. Mean (min to max).", "",
         f"| Field | {a} | {b} | Difference |", "|---|---|---|---|"]

    def cell(g):
        if g is None:
            return "-"
        return f"{g['mean']:.3g} ({g['min']:.3g} to {g['max']:.3g})" if g["n"] > 1 else f"{g['mean']:.3g}"
    verdicts = []
    for k, label, higher in FIELDS:
        ga, gb = _agg([r[k] for r in A]), _agg([r[k] for r in B])
        diff = "-"
        if ga and gb:
            d = gb["mean"] - ga["mean"]
            # A difference inside the spread of either side counts as no difference.
            spread = max(ga["max"] - ga["min"], gb["max"] - gb["min"])
            within = abs(d) <= spread or abs(d) < 1e-9
            diff = f"{d:+.3g}" + (" (within the spread)" if within and abs(d) > 1e-9 else "")
            if k in ("accuracy", "coverage", "wrong") and not within:
                verdicts.append(f"{label} {'better' if (d > 0) == higher else 'worse'} for {b}")
        L.append(f"| {label} | {cell(ga)} | {cell(gb)} | {diff} |")
    L += ["", "Quality: " + ("; ".join(verdicts) if verdicts else "no difference beyond the spread of the runs") + ".",
          "Ties go to the cheaper variant."]
    if min(len(A), len(B)) < 3:
        L.append(f"Fewer than 3 runs on a side: run more before deciding.")
    return "\n".join(L) + "\n"


def decide(log, verdict: str, hypothesis: str, because: str) -> str:
    if verdict not in ("keep", "drop"):
        raise ConfigError("decide takes keep or drop")
    p = Path(log)
    text = read_text(p) if p.exists() else LOG_HEAD
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    line = f"\n- **{verdict.upper()}** ({stamp}) {hypothesis}. Because: {because}\n"
    write_text(p, text.rstrip("\n") + "\n" + line)
    return line.strip()
