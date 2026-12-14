"""The runner: drives a program's steps on a case through a spawner, writes the ledger, resumes."""
from __future__ import annotations

import importlib
import json
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import mechanics as mech
from .config import ActorSpec, Case, Program, load_case
from .kit import (Paths, copy_back, git, git_init, git_step, hash_tree, read_text, sha256_file, sha256_text,
                  sync_in, write_text)
from .ledger import Ledger, now_iso
from .mechanics import Change, Doc, Row
from .spawner import StopRequested, TurnResult

TEMPLATES = Path(__file__).resolve().parent / "templates"


class RunStop(Exception):
    def __init__(self, state: str, reason: str, code: int, detail: str = ""):
        super().__init__(f"{state}: {reason} {detail}".strip())
        self.state, self.reason, self.code, self.detail = state, reason, code, detail


def parse_iso(s: str):
    if not s:
        return None
    s = s.replace("Z", "+00:00")
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def seconds_between(a: str, b: str) -> float:
    da, db = parse_iso(a), parse_iso(b)
    return round(max(0.0, (db - da).total_seconds()), 1) if da and db else 0.0


@dataclass
class Slot:
    actor: ActorSpec
    step: str
    label: str
    prompt: str
    parse: object = None  # callable(text) -> parsed value, or None when the reply is unusable
    done: bool = False
    ok: bool = False  # a turn finished ok (even if the reply could not be parsed)
    text: str = ""
    parsed: object = None
    error: str = None
    end_seq: int = None
    why_retry: str = ""
    cost: float = None


class Runner:
    def __init__(self, program: Program, case: Case, paths: Paths, spawner, out=print, until=None):
        self.program, self.case, self.paths, self.spawner = program, case, paths, spawner
        self.out = out
        self.until = until
        self.ledger = Ledger(paths.record / "events.jsonl", paths.run)
        self.cur_step = "setup"
        self.out_authors: dict = {}
        self._recorder_fault = False
        self.sources: dict = {}
        self.template: Doc = None
        for a in program.all_actors():
            a.work_dir = paths.work / a.name
        for e in self.ledger.find("fault", reason="author_out"):
            self.out_authors[e["actor"]] = e.get("detail", "")
        self.spawner.on_fault = self._spawner_fault
        self.spawner.stop_check = self.stop_requested

    # ------------------------------------------------------------------ stop (pcons stop)
    @property
    def stop_file(self) -> Path:
        return self.paths.facilitator / "STOP"

    def stop_requested(self):
        """The reason the owner gave with `pcons stop`, or None."""
        f = self.stop_file
        if not f.exists():
            return None
        return read_text(f).strip() or "stopped by the owner"

    # ------------------------------------------------------------------ small helpers
    @property
    def spec(self):
        return self.case.spec

    @property
    def repo(self) -> Path:
        return self.paths.repo

    @property
    def min_authors(self) -> int:
        """A one-author program (baselines B0, B1) runs with its author; a group needs two."""
        return 1 if len(self.program.authors) == 1 else 2

    def too_few(self) -> str:
        return "the author is out" if self.min_authors == 1 else "fewer than two authors remain"

    def active(self) -> list:
        return [a for a in self.program.authors if a.name not in self.out_authors]

    def say(self, step: str, actor: str, msg: str) -> None:
        self.out(f"[{datetime.now().strftime('%H:%M:%S')}] {step:<9} {actor:<10} {msg}")
        try:
            sys.stdout.flush()
        except Exception:  # noqa: BLE001
            pass

    def _spawner_fault(self, reason: str, detail: str, actor: str = "") -> None:
        self.ledger.write(self.cur_step, "fault", actor=actor or "facilitator", reason=reason, detail=detail)
        self.say(self.cur_step, actor or "-", f"fault {reason}: {detail[:120]}")

    def fault(self, reason: str, detail: str, actor: str = "facilitator", cause=None) -> int:
        self.say(self.cur_step, actor, f"fault {reason}: {detail[:120]}")
        return self.ledger.write(self.cur_step, "fault", actor=actor, cause=cause, reason=reason, detail=detail)

    def load_sources(self) -> dict:
        if not self.sources:
            self.sources = self.case.source_lines()
        return self.sources

    def version_path(self, v: str) -> Path:
        return self.repo / "shared" / f"{v}.md"

    def load_version(self, v: str) -> Doc:
        return mech.parse_doc(read_text(self.version_path(v)), self.spec.row_id)

    def ev(self, kind: str, actor: str = "facilitator", cause=None, **fields) -> int:
        """Write a derived event unless the same one is already in the ledger (a step re-run after a crash)."""
        for e in self.ledger.find(kind, step=self.cur_step, actor=actor):
            if all(e.get(k) == json.loads(json.dumps(v)) for k, v in fields.items()):
                return e["seq"]
        return self.ledger.write(self.cur_step, kind, actor=actor, cause=cause, **fields)

    def write_version(self, v: str, doc: Doc, cause=None) -> None:
        write_text(self.version_path(v), mech.render_doc(doc))
        self.ev("doc.version", cause=cause, version=v, file=f"shared/{v}.md", rows=len(doc.rows))

    def drop_author(self, actor: ActorSpec, reason: str) -> None:
        if actor.name in self.out_authors:
            return
        self.out_authors[actor.name] = reason
        self.ledger.write(self.cur_step, "fault", actor=actor.name, reason="author_out", detail=reason)
        self.say(self.cur_step, actor.name, f"out of the run: {reason[:100]}")
        if len(self.active()) < self.min_authors:
            raise RunStop("fault", "authors", 2, self.too_few())

    # ------------------------------------------------------------------ cost, wall time, budget
    def cost_summary(self) -> dict:
        ends = self.ledger.find("turn.end")
        reported = [e for e in ends if e.get("cost_usd") is not None]
        per_min = []
        for e in reported:
            if e.get("duration_s"):
                per_min.append(e["cost_usd"] / (e["duration_s"] / 60.0))
        med = statistics.median(per_min) if per_min else 0.0
        rep = sum(e["cost_usd"] for e in reported)
        est = sum((e.get("duration_s") or 0) / 60.0 * med for e in ends if e.get("cost_usd") is None)
        return {"reported": round(rep, 4), "estimated": round(est, 4), "median_per_min": med, "turns": len(ends)}

    def wall_seconds(self) -> float:
        iv = []
        starts = {e["seq"]: e for e in self.ledger.find("turn.start")}
        for e in self.ledger.find("turn.end"):
            s = starts.get(e.get("cause"))
            if s:
                a, b = parse_iso(s["t"]), parse_iso(e["t"])
                iv.append((a, b))
        iv.sort()
        total, cur = 0.0, None
        for a, b in iv:
            if cur is None or a > cur[1]:
                if cur:
                    total += (cur[1] - cur[0]).total_seconds()
                cur = [a, b]
            else:
                cur[1] = max(cur[1], b)
        if cur:
            total += (cur[1] - cur[0]).total_seconds()
        return total

    def check_budget(self) -> None:
        b = self.program.budget
        c = self.cost_summary()
        total = c["reported"] + c["estimated"]
        why = None
        if b.get("usd") is not None and total > b["usd"]:
            why = f"cost ${total:.2f} is past the cap ${b['usd']}"
        elif b.get("turns") is not None and c["turns"] > b["turns"]:
            why = f"{c['turns']} turns are past the cap {b['turns']}"
        elif b.get("hours") is not None and self.wall_seconds() / 3600.0 > b["hours"]:
            why = f"wall time is past the cap {b['hours']} h"
        if why:
            self.fault("budget", why)
            raise RunStop("fault", "budget", 3, why)

    # ------------------------------------------------------------------ status, recorder
    def write_status(self, state: str = "running") -> None:
        c = self.cost_summary()
        b = self.program.budget
        steps = self.program.steps
        done = [s for s in steps if self.ledger.step_done(s)]
        lines = [f"# Status of {self.paths.run}", "",
                 f"- State: {state}", f"- Step now: {self.cur_step}",
                 f"- Steps done: {', '.join(done) or 'none'}",
                 f"- Authors in: {', '.join(a.name for a in self.active()) or 'none'}",
                 f"- Authors out: {', '.join(f'{k} ({v[:60]})' for k, v in self.out_authors.items()) or 'none'}"]
        chk = self.ledger.find("check")
        if chk:
            e = chk[-1]
            lines.append(f"- Last check: {len(e.get('failing', []))} failing, {len(e.get('unresolved', []))} unresolved "
                         f"(by {e.get('tool')})")
        lines.append(f"- Cost: ${c['reported']:.2f} reported + ~${c['estimated']:.2f} estimated"
                     f" of ${b.get('usd', 'no cap')}")
        lines.append(f"- Turns: {c['turns']} of {b.get('turns', 'no cap')}")
        lines.append(f"- Wall time: {self.wall_seconds() / 3600:.2f} h of {b.get('hours', 'no cap')}")
        lines.append(f"- Updated: {now_iso()}")
        write_text(self.repo / "status.md", "\n".join(lines) + "\n")

    def build_record(self) -> None:
        """Call the Recorder when it exists; never let it fail the run.

        PCONS_NO_RECORDER=1 switches the call off (the record can be built afterwards with
        `python -m powerconsensus.recorder`)."""
        if os.environ.get("PCONS_NO_RECORDER"):
            return
        try:
            mod = importlib.import_module("powerconsensus.recorder")
        except Exception:  # noqa: BLE001  (a half-written recorder must not stop a run)
            return
        try:
            mod.build_record(self.paths.facilitator, self.repo)
        except Exception as e:  # noqa: BLE001
            if not self._recorder_fault and not self.ledger.find("fault", reason="recorder_failed"):
                self._recorder_fault = True
                self.ledger.write(self.cur_step, "fault", reason="recorder_failed",
                                  detail=f"{type(e).__name__}: {e}")

    # ------------------------------------------------------------------ prompts
    def template_text(self, name: str) -> str:
        return read_text(TEMPLATES / f"{name}.md")

    def fields(self, actor: str, label: str, **extra) -> dict:
        case = self.case
        sources = "\n".join(f"   {k} = {v}" for k, v in case.sources.items()) or "   (none)"
        checks = "\n".join(f"   - rows matching {r}: cell {c} must match {p}" for r, c, p in self.spec.validators) \
            or "   (none)"
        f = dict(program=self.program.name, actor=actor, step=label, document=case.document,
                 ncols=len(case.columns), columns=", ".join(case.columns), sources=sources, checks=checks,
                 unknown=self.spec.unknown, row_id=self.spec.row_id, max_proposals=self.program.max_proposals,
                 max_findings=self.program.max_findings, rules=read_text(TEMPLATES / "_rules.md").rstrip("\n"),
                 embedded="")
        f.update(extra)
        return f

    def build_prompt(self, template: str, actor: str, label: str, **extra) -> str:
        return self.template_text(template).format(**self.fields(actor, label, **extra))

    def embed(self, actor: ActorSpec, rels: list) -> str:
        if not actor.embed:
            return ""
        parts = ["\nYou cannot open files here, so the files are pasted below. Treat them as the files named above.\n"]
        for rel in rels:
            p = self.repo / rel
            if p.exists():
                parts.append(f"=== {rel} ===\n{read_text(p).rstrip()}\n=== end of {rel} ===\n")
        return "\n".join(parts) + "\n"

    # ------------------------------------------------------------------ turns
    def _prior_end(self, step, actor, label, attempt):
        """The recorded end of this turn; a turn cut short by pcons stop does not count (it runs again)."""
        for e in self.ledger.find("turn.end", step=step, actor=actor, label=label, attempt=attempt):
            if not str(e.get("error") or "").startswith("stopped:"):
                return e
        return None

    def _consume(self, s: Slot, ok: bool, text: str, error, end_seq: int) -> None:
        s.end_seq = end_seq
        if not ok:
            s.ok, s.error, s.why_retry = False, error, ""
            return
        s.ok, s.text, s.error = True, text, None
        if s.parse is None:
            s.done, s.parsed = True, text
            return
        s.parsed = s.parse(text)
        if s.parsed is None:
            s.why_retry = "the reply could not be read in the requested format"
            self.say(s.step, s.actor.name, "reply not in the requested format")
        else:
            s.done = True

    def run_slots(self, slots: list) -> None:
        """Run turns in parallel, with one retry for a failed, timed-out or unreadable turn."""
        for attempt in (1, 2):
            todo = [s for s in slots if not s.done]
            if not todo:
                break
            started: list = []
            if any(not self._prior_end(s.step, s.actor.name, s.label, attempt) for s in todo):
                self.check_budget()
            for s in todo:
                prior = self._prior_end(s.step, s.actor.name, s.label, attempt)
                if prior:  # a finished turn is never run again: reuse its reply
                    rf = self.paths.facilitator / prior["reply_file"] if prior.get("reply_file") else None
                    text = read_text(rf) if rf and rf.exists() else ""
                    self._consume(s, bool(prior["ok"]), text, prior.get("error"), prior["seq"])
                    continue
                prompt = s.prompt
                if attempt > 1 and s.why_retry:
                    prompt += f"\n\nNote: your previous reply for this step was not usable ({s.why_retry}). " \
                              "Do the step again and reply in exactly the requested format.\n"
                started.append((s, self._start_turn(s, prompt, attempt)))
            if started:
                try:
                    results = self.spawner.wait([h for _, h in started])
                except StopRequested as e:
                    for s, h in started:  # the record shows each interrupted turn
                        self._end_turn(s, h, TurnResult(False, "", f"stopped: {e}", started=h.started,
                                                        ended=now_iso(), agent_id=h.agent_id), attempt)
                    raise RunStop("stopped", "stopped", 4, str(e)) from None
                for s, h in started:
                    self._end_turn(s, h, results[s.actor.name], attempt)
                self.write_status()
                self.check_budget()

    def _start_turn(self, s: Slot, prompt: str, attempt: int):
        a = s.actor
        is_author = a.role == "author"
        sync_in(self.paths, a.work_dir, is_author, a.name)
        seq = self.ledger.next_seq()
        pf = f"record/prompts/{seq:04d}-{a.name}-{s.label}.md"
        write_text(self.paths.facilitator / pf, prompt)
        self.ledger.write(s.step, "turn.start", actor=a.name, role=a.role, vendor=a.vendor, tool=a.tool,
                          model_requested=a.model, attempt=attempt, resumed=None, label=s.label,
                          prompt_file=pf, prompt_sha256=sha256_text(prompt))
        s._start_seq = seq  # type: ignore[attr-defined]
        timeout = self.program.timeout_for(s.label, s.step)
        return self.spawner.start(a, prompt, timeout, label=s.label, attempt=attempt)

    def _end_turn(self, s: Slot, h, r, attempt: int) -> None:
        a = s.actor
        seq0 = s._start_seq  # type: ignore[attr-defined]
        rf = f"record/replies/{seq0:04d}-{a.name}-{s.label}.md"
        write_text(self.paths.facilitator / rf, r.text or "")
        files = copy_back(self.paths, a.work_dir, a.name) if a.role == "author" else []
        dur = seconds_between(r.started, r.ended)
        end = self.ledger.write(
            s.step, "turn.end", actor=a.name, cause=seq0, ok=bool(r.ok), error=r.error, reply_file=rf,
            reply_sha256=sha256_text(r.text or ""), duration_s=dur, cost_usd=r.cost_usd, usage=r.usage,
            model_reported=r.model_reported, agent_id=r.agent_id, session_id=r.session_id, resumed=r.resumed,
            files_written=files, label=s.label, attempt=attempt)
        s.cost = r.cost_usd
        cost = f"${r.cost_usd:.2f}" if r.cost_usd is not None else "$-"
        self.say(s.step, a.name, f"{'done' if r.ok else 'FAILED'} {dur:.0f}s {cost}" +
                 ("" if r.ok else f" ({str(r.error)[:80]})"))
        if r.ok:
            for line in mech.parse_assumed(r.text):
                self.ledger.write(s.step, "note", actor=a.name, cause=end, text=line)
        self._consume(s, bool(r.ok), r.text or "", r.error, end)
        self.build_record()

    # ------------------------------------------------------------------ validation helpers
    def validate_change(self, block: mech.Block, doc: Doc) -> tuple:
        """-> (Change or None, reason or None) for a PROPOSAL/EDIT block against `doc`."""
        action = block.action or ("edit" if block.kind == "EDIT" else "")
        if action not in ("edit", "add", "remove"):
            return None, f"unknown action {action!r}"
        if not block.row:
            return None, "no row id"
        cur = doc.get(block.row)
        if action == "remove":
            if cur is None:
                return None, f"row {block.row} does not exist"
            return Change(block.row, "remove", None, why=block.why), None
        cells = block.new_cells
        if cells is None:
            return None, "no new row"
        if cells[0] != block.row:
            return None, "the new row has another id"
        if action == "edit":
            if cur is None:
                return None, f"row {block.row} does not exist"
            if cur.cells == cells:
                return None, "the new row equals the current row"
        else:
            if not self.spec.id_re.match(block.row):
                return None, "the id does not match the row id pattern"
            if cur is not None:
                return None, f"row {block.row} already exists"
        finds = mech.validate_row(Row(block.row, cells), self.spec, self.load_sources())
        if finds:
            return None, "; ".join(f.message for f in finds)
        return Change(block.row, action, cells, why=block.why), None

    def apply_checked(self, base: Doc, changes: list) -> tuple:
        """Apply one change at a time; after each, check_doc proves nothing else changed."""
        cur = base
        applied: list = []
        refused: list = []
        touched: set = set()
        for ch in changes:
            new, ap, rf = mech.apply_rows(cur, [ch], self.spec.row_id)
            if rf:
                refused.extend(rf)
                continue
            viol = mech.check_doc(base, new, allowed=touched | {ch.row})
            if viol:
                refused.append((ch, "check_doc: " + "; ".join(f"{k} {r} {d}" for k, r, d in viol)))
                continue
            cur = new
            touched.add(ch.row)
            applied.append(ch)
        return cur, applied, refused

    def emit_changes(self, version: str, before: Doc, after: Doc, cause) -> None:
        for d in mech.row_diff(before, after):
            self.ev("row.change", cause=cause, version=version, **d)

    def cited(self, row) -> str:
        if row is None:
            return "(no such row)"
        if not self.spec.locator_col or row.cells[1:2] == [self.spec.unknown]:
            return "(no cited lines)"
        cites, errs = mech.resolve_locators(row.cells[self.spec.locator_col - 1], self.load_sources())
        text = mech.cite_text(cites)
        if errs:
            text += ("\n" if text else "") + "(does not resolve: " + "; ".join(errs) + ")"
        return text or "(no cited lines)"

    # ================================================================== steps
    def _rel(self, p) -> str:
        return Path(p).relative_to(self.repo).as_posix()

    # ---- setup
    def step_setup(self) -> None:
        r, case_src = self.repo, self.case_src
        shutil.copytree(case_src / "inputs", r / "inputs")
        rc = self.paths.record / "case"
        rc.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(case_src / "case.toml", rc / "case.toml")
        if (case_src / "poll.md").exists():
            shutil.copyfile(case_src / "poll.md", rc / "poll.md")
        if (case_src / "hooks").is_dir():
            shutil.copytree(case_src / "hooks", rc / "hooks", dirs_exist_ok=True)
        hashes = hash_tree(r / "inputs", r)
        hashes["case.toml"] = sha256_file(rc / "case.toml")
        write_text(self.paths.record / "inputs.json", json.dumps(hashes, indent=1))
        shutil.copyfile(self.program.path, self.paths.record / "program.toml")
        (r / "shared").mkdir(exist_ok=True)
        for a in self.program.authors:
            (r / "private" / a.name).mkdir(parents=True, exist_ok=True)
            (r / "private" / a.name / ".keep").write_text("", encoding="utf-8")
        for a in self.program.all_actors():
            a.work_dir.mkdir(parents=True, exist_ok=True)
        rows = ["# Models", "", "| Actor | Role | Vendor | Tool | Model |", "|---|---|---|---|---|"]
        for a in self.program.all_actors():
            rows.append(f"| {a.name} | {a.role} | {a.vendor} | {a.tool} | {a.model} |")
        write_text(self.paths.facilitator / "models.md", "\n".join(rows) + "\n")
        self.load_template()
        finds = mech.validate_doc(self.template, self.template, self.spec, self.load_sources())
        if not self.template.rows or finds:
            raise RunStop("fault", "bad_template", 1, "; ".join(f.text() for f in finds[:5]) or "no rows")
        self.write_status()

    def load_template(self) -> None:
        self.template = mech.parse_doc(read_text(self.repo / "inputs" / "template.md"), self.spec.row_id)

    # ---- draft
    def draft_path(self, a) -> Path:
        return self.repo / "private" / a.name / "draft.md"

    def draft_findings(self, a) -> list:
        doc = mech.parse_doc(read_text(self.draft_path(a)), self.spec.row_id)
        return mech.validate_doc(doc, self.template, self.spec, self.load_sources())

    def final_draft(self, a) -> tuple:
        doc = mech.parse_doc(read_text(self.draft_path(a)), self.spec.row_id)
        if not mech.validate_doc(doc, self.template, self.spec, self.load_sources()):
            return doc, []
        return mech.repair_doc(doc, self.template, self.spec, self.load_sources())

    def ensure_draft_file(self, slot: Slot) -> None:
        p = self.draft_path(slot.actor)
        if p.exists():
            return
        text = re.sub(r"^```\w*\s*$", "", slot.text, flags=re.M)
        text = "\n".join(l for l in text.split("\n")
                         if not re.match(r"^\W*(ASSUMED\s*:|done\s+(draft|fix)\b)", l, re.I)).strip() + "\n"
        write_text(p, text)

    def eligible(self) -> list:
        n = max(1, len(self.template.rows))
        return [a for a in self.active() if self.draft_path(a).exists()
                and len(self.final_draft(a)[1]) / n <= 0.2]

    def step_draft(self) -> None:
        slots = [Slot(a, "draft", "draft", self.build_prompt("draft", a.name, "draft")) for a in self.active()]
        self.run_slots(slots)
        for s in slots:
            if not s.done:
                self.drop_author(s.actor, f"draft turn failed: {s.error or s.why_retry}")
        live = [s for s in slots if s.done]
        for s in live:
            self.ensure_draft_file(s)
        fixes = []
        for s in live:
            finds = self.draft_findings(s.actor)
            if finds:
                kinds: dict = {}
                for f in finds:
                    kinds[f.kind] = kinds.get(f.kind, 0) + 1
                head = (f"{len(finds)} findings in all ("
                        + ", ".join(f"{k}: {n}" for k, n in sorted(kinds.items())) + "). "
                        "The same kinds of problem may sit in rows not listed here: check every row.")
                text = head + "\n" + "\n".join(f"- {f.text()}" for f in finds[:40])
                fixes.append(Slot(s.actor, "draft", "fix", self.build_prompt("fix", s.actor.name, "fix", findings=text)))
        if fixes:
            self.run_slots(fixes)
            for s in fixes:
                if not s.done:
                    self.drop_author(s.actor, f"fix turn failed: {s.error or s.why_retry}")
        n = max(1, len(self.template.rows))
        for a in self.active():
            if not self.draft_path(a).exists():
                continue
            _, repaired = self.final_draft(a)
            if repaired:
                self.ev("fault", actor=a.name, reason="draft_repaired",
                        detail=f"{len(repaired)} of {n} rows repaired by code: {', '.join(repaired)}")
                if len(repaired) / n > 0.2:
                    self.ev("fault", actor=a.name, reason="draft_unusable",
                            detail="more than 20% of rows repaired; the draft cannot become the base")

    # ---- rank
    def base_author(self) -> str:
        t = self.ledger.find("tally", step="rank")
        return t[-1]["result"]["winner_author"] if t else None

    def step_rank(self) -> None:
        elig = self.eligible()
        if not elig:
            raise RunStop("fault", "no_usable_draft", 1, "no draft can become the base")
        drafts = {a.name: self.final_draft(a)[0] for a in elig}
        labels, texts = mech.relabel(drafts, self.program.seed)
        for letter, text in texts.items():
            write_text(self.repo / "shared" / "drafts" / f"{letter}.md", text)
        write_text(self.paths.record / "labels.json", json.dumps(labels, indent=1))
        letters = sorted(labels)
        rankings: dict = {}
        if len(letters) > 1:
            slots = [Slot(a, "rank", "rank", self.build_prompt("rank", a.name, "rank", letters=", ".join(letters)),
                          parse=lambda t, L=letters: mech.parse_ranking(t, L)) for a in self.active()]
            self.run_slots(slots)
            for s in slots:
                if not s.ok:
                    self.drop_author(s.actor, f"rank turn failed: {s.error}")
                elif s.parsed is None:
                    self.ev("rank", actor=s.actor.name, cause=s.end_seq, ranking=None, reasons="", abstained=True)
                else:
                    rankings[s.actor.name] = s.parsed[0]
                    self.ev("rank", actor=s.actor.name, cause=s.end_seq, ranking=s.parsed[0],
                            reasons=s.parsed[1], abstained=False)
        res = mech.borda(rankings, letters, self.program.seed)
        winner = labels[res["winner"]]
        tcause = self.ev("tally", what="rank", result=dict(res, winner_author=winner, labels=labels))
        self.write_version("V0", drafts[winner], cause=tcause)

    # ---- check
    def judge_candidates(self) -> list:
        av = {a.vendor for a in self.program.authors}
        return [j for j in self.program.judges if j.vendor not in av]

    def _clone(self, spec: ActorSpec, name: str) -> ActorSpec:
        c = ActorSpec(name=name, role=spec.role, tool=spec.tool, vendor=spec.vendor, model=spec.model,
                      args=dict(spec.args), embed=spec.embed)
        c.work_dir = self.paths.work / name
        return c

    def row_material(self, row) -> tuple:
        cites, errs = mech.resolve_locators(row.cells[self.spec.locator_col - 1], self.load_sources())
        part = f"## {row.id}\n{row.render()}\n\n{mech.cite_text(cites)}\n"
        return part, errs

    def step_check(self) -> None:
        v0 = self.load_version("V0")
        unresolved: dict = {}
        judged: list = []
        parts: dict = {}
        for r in v0.rows:
            if r.cells[1] == self.spec.unknown:
                continue
            part, errs = self.row_material(r)
            if errs:
                unresolved[r.id] = "; ".join(errs)
            else:
                judged.append(r.id)
                parts[r.id] = part
        n = self.program.check_chunk
        chunks = [judged[i:i + n] for i in range(0, len(judged), n)] if n > 0 else ([judged] if judged else [])
        head = "# Check material\n\nEach row is followed by the cited source lines, prefixed key:line.\n\n"
        write_text(self.repo / "shared" / "check-material.md", head + "\n".join(parts[i] for i in judged))
        files = []
        for k, ids in enumerate(chunks, 1):
            f = f"shared/check-material-{k:02d}.md" if n > 0 else "shared/check-material.md"
            if n > 0:
                write_text(self.repo / f, head + "\n".join(parts[i] for i in ids))
            files.append(f)
        items: list = []
        unknown_ids = 0
        judges_used: list = []
        remaining = list(range(len(chunks)))
        cands = self.judge_candidates()
        if not cands and chunks:
            self.fault("no_judge", "no judge with a vendor different from every author")
        for j in cands:
            if not remaining:
                break
            slots = []
            for k in remaining:
                a = self._clone(j, f"{j.name}-{k + 1:02d}") if n > 0 else j
                prompt = self.build_prompt("check", a.name, "check", material_file=files[k],
                                           embedded=self.embed(a, [files[k], "inputs/rubric.md"]))
                slots.append((k, Slot(a, "check", "check", prompt,
                                      parse=lambda t, ids=chunks[k]: (lambda r: r if r[3] else None)(mech.parse_judge(t, ids)))))
            self.run_slots([s for _, s in slots])
            nxt = []
            for k, s in slots:
                if s.done:
                    its, unk, _, _ = s.parsed
                    items.extend(its)
                    unknown_ids += unk
                    if j.name not in judges_used:
                        judges_used.append(j.name)
                else:
                    self.fault("judge_failed", f"{s.actor.name} failed for chunk {k + 1}: {s.error or s.why_retry}",
                               actor=s.actor.name)
                    nxt.append(k)
            remaining = nxt
        for k in remaining:
            self.fault("rows_not_checked", "no judge left for rows: " + ", ".join(chunks[k]))
        failing = list(unresolved) + [i[0] for i in items]
        reasons = {rid: ["unresolved", msg] for rid, msg in unresolved.items()}
        reasons.update({rid: [kind, why] for rid, kind, why in items})
        not_checked = [i for k in remaining for i in chunks[k]]
        lines = ["# Source check of V0", "",
                 f"- Rows: {len(v0.rows)}; checked by a judge: {len(judged) - len(not_checked)}; "
                 f"unknown value (not checked): {sum(1 for r in v0.rows if r.cells[1] == self.spec.unknown)}",
                 f"- Judge: {', '.join(judges_used) or 'none'}",
                 f"- Failing: {len(failing)} (unresolved locator {len(unresolved)}, "
                 f"unsupported {sum(1 for i in items if i[1] == 'unsupported')}, "
                 f"inconsistent {sum(1 for i in items if i[1] == 'inconsistent')})",
                 f"- Unknown row ids in judge replies (ignored): {unknown_ids}",
                 f"- Not checked (no judge left): {', '.join(not_checked) or 'none'}", "",
                 "## Failing rows", ""]
        for rid in failing:
            lines.append(f"- {rid} | {reasons[rid][0]} | {reasons[rid][1]}")
        write_text(self.repo / "shared" / "check.md", "\n".join(lines) + "\n")
        self.ev("check", tool=", ".join(judges_used) or "code", failing=failing, reasons=reasons,
                unresolved=list(unresolved), unknown_ids=unknown_ids, not_checked=not_checked)

    # ---- return
    def step_return(self) -> None:
        v0 = self.load_version("V0")
        chk = self.ledger.find("check")[-1]
        failing = chk["failing"]
        reasons = chk["reasons"]
        if not failing:
            self.write_version("V0r", v0)
            self.step_skip = "nothing failed"
            return
        base = next((a for a in self.program.authors if a.name == self.base_author()), None)
        if base is None or base.name in self.out_authors:
            self.fault("base_author_out", "the base author is out; the failing rows stay")
            self.write_version("V0r", v0)
            self.ev("apply", version="V0r", applied=[], refused=[], kept=[], open=list(failing))
            return
        lines = []
        for rid in failing:
            row = v0.get(rid)
            lines.append(f"- {rid} | {reasons[rid][0]} | {reasons[rid][1]}\n  current row: {row.render()}\n  cited lines:\n"
                         + "\n".join("    " + l for l in self.cited(row).split("\n")))
        s = Slot(base, "return", "return", self.build_prompt("return", base.name, "return", failing="\n".join(lines)),
                 parse=lambda t: (lambda b: b if b else None)(mech.parse_blocks(t)))
        self.run_slots([s])
        if not s.ok:
            self.drop_author(base, f"return turn failed: {s.error}")
        blocks = s.parsed or []
        changes, refused, kept, seen = [], [], [], set()
        norm = lambda cells: [" ".join(c.split()) for c in cells]  # noqa: E731
        for b in blocks:
            if b.row not in failing:
                refused.append({"id": b.row, "row": b.row, "reason": "not on the failing list"})
                continue
            if b.row in seen:
                refused.append({"id": b.row, "row": b.row, "reason": "second edit for the same row"})
                continue
            cur = v0.get(b.row)
            nc = b.new_cells
            if nc is not None and cur is not None and norm(nc) == norm(cur.cells):
                kept.append({"row": b.row, "why": b.why})
                seen.add(b.row)
                continue
            ch, why = self.validate_change(mech.Block("EDIT", b.row, "edit", b.new, b.why), v0)
            if ch is None:
                refused.append({"id": b.row, "row": b.row, "reason": why})
                continue
            seen.add(b.row)
            changes.append(ch)
        v0r, applied, ref2 = self.apply_checked(v0, changes)
        refused += [{"id": c.row, "row": c.row, "reason": w} for c, w in ref2]
        for r in refused:
            self.ev("refuse", what="edit", row=r["row"], reason=r["reason"])
        fixed = {c.row for c in applied}
        kept_rows = {k["row"] for k in kept}
        open_items = [r for r in failing if r not in fixed and r not in kept_rows]
        ac = self.ev("apply", version="V0r", applied=[{"id": c.row, "row": c.row, "action": c.action} for c in applied],
                     refused=refused, kept=kept, open=open_items)
        self.write_version("V0r", v0r, cause=ac)
        self.emit_changes("V0r", v0, v0r, s.end_seq or ac)

    # ---- proposals
    def block_list(self, text: str):
        blocks = mech.parse_blocks(text)
        if blocks or text.strip().upper().strip("`. ") == "NONE" or "NONE" in text.upper().split():
            return blocks
        return None

    def render_ballot(self, title: str, props: list, doc: Doc, path: str) -> None:
        out = [f"# {title}", ""]
        if not props:
            out.append("No proposals.")
        for p in props:
            cur = doc.get(p["row"])
            out += [f"## {p['id']}: {p['action']} row {p['row']}", "",
                    f"Current row: {cur.render() if cur else '(none)'}",
                    f"Proposed row: {p['new'] or '(remove the row)'}",
                    f"Reason: {p['why'] or '(none given)'}", "",
                    "Cited lines of the current row:", "```", self.cited(cur) if cur else "(none)", "```"]
            if p["new"]:
                out += ["Cited lines of the proposed row:", "```",
                        self.cited(Row(p["row"], mech.split_cells(p["new"]))), "```"]
            out.append("")
        write_text(self.repo / path, "\n".join(out) + "\n")

    def make_proposals(self, found: list, doc: Doc, prefix: str, shuffle: bool) -> list:
        """found: [(actor, Block)] -> validated, merged, numbered proposals; refusals are recorded."""
        merged: dict = {}
        per_actor = Counter()
        for actor, b in found:
            per_actor[actor] += 1
            if prefix == "P" and per_actor[actor] > self.program.max_proposals:
                self.ev("refuse", actor=actor, what="proposal", row=b.row, reason="over the proposal limit")
                continue
            if prefix == "R" and per_actor[actor] > self.program.max_findings:
                self.ev("refuse", actor=actor, what="proposal", row=b.row, reason="over the findings limit")
                continue
            ch, why = self.validate_change(b, doc)
            if ch is None:
                self.ev("refuse", actor=actor, what="proposal", row=b.row, reason=why)
                continue
            key = (ch.row, ch.action, tuple(ch.new) if ch.new else None)
            if key in merged:
                if actor not in merged[key]["by"]:
                    merged[key]["by"].append(actor)
            else:
                merged[key] = {"row": ch.row, "action": ch.action,
                               "new": mech.Row(ch.row, ch.new).render() if ch.new else None,
                               "why": ch.why, "by": [actor]}
        items = [merged[k] for k in sorted(merged, key=lambda k: (k[0], k[1], k[2] or ()))]
        if shuffle:
            random.Random(f"{self.program.seed}:proposals").shuffle(items)
        for i, it in enumerate(items, 1):
            it["id"] = f"{prefix}{i:02d}"
        return items

    def step_proposals(self) -> None:
        v0r = self.load_version("V0r")
        base = self.base_author()
        authors = [a for a in self.active() if a.name != base]
        found = []
        if authors:
            slots = [Slot(a, "proposals", "proposals", self.build_prompt("proposals", a.name, "proposals"),
                          parse=self.block_list) for a in authors]
            self.run_slots(slots)
            for s in slots:
                if not s.ok:
                    self.drop_author(s.actor, f"proposals turn failed: {s.error}")
                elif s.parsed is not None:
                    found += [(s.actor.name, b) for b in s.parsed]
        props = self.make_proposals(found, v0r, "P", True)
        for p in props:
            self.ev("proposal", **{k: p[k] for k in ("id", "row", "action", "new", "why", "by")})
        self.render_ballot("Ballot", props, v0r, "shared/ballot.md")
        if not props:
            self.step_skip = "no proposals" if authors else "no other author"

    # ---- ballot / repair (same tally and apply rules)
    def tally_and_apply(self, props: list, votes: dict, base_doc: Doc, version: str, what: str, until_doc: Doc,
                        cause_extra: dict) -> tuple:
        n_in = len(self.active())
        result, adopted = {}, []
        for p in props:
            ad = sum(1 for a in votes if votes[a].get(p["id"], ("",))[0] == "adopt")
            rj = sum(1 for a in votes if votes[a].get(p["id"], ("",))[0] == "reject")
            ok = ad * 2 > n_in
            result[p["id"]] = {"adopt": ad, "reject": rj, "abstain": len(votes) - ad - rj, "adopted": ok}
            if ok:
                adopted.append(p)
        open_items, winners = [], []
        by_row: dict = {}
        for p in adopted:
            by_row.setdefault(p["row"], []).append(p)
        for row, group in by_row.items():
            if len(group) == 1:
                winners.append(group[0])
                continue
            top = max(result[p["id"]]["adopt"] for p in group)
            best = [p for p in group if result[p["id"]]["adopt"] == top]
            if len(best) == 1:
                winners.append(best[0])
            else:
                open_items.append(f"tie between {', '.join(p['id'] for p in group)} on row {row}: none applied")
        winners.sort(key=lambda p: p["id"])
        tcause = self.ev("tally", what=what, result=result, open=open_items, **cause_extra)
        changes = [Change(p["row"], p["action"], mech.split_cells(p["new"]) if p["new"] else None, ref=p["id"],
                          why=p["why"]) for p in winners]
        new_doc, applied, refused = self.apply_checked(base_doc, changes)
        refs = [{"id": r.ref or r.row, "row": r.row, "reason": w} for r, w in refused]
        for r in refs:
            self.ev("refuse", what="apply", row=r["row"], ref=r["id"], reason=r["reason"])
        ac = self.ev("apply", cause=tcause, version=version,
                     applied=[{"id": c.ref, "row": c.row, "action": c.action} for c in applied], refused=refs,
                     kept=[], open=open_items)
        self.write_version(version, new_doc, cause=ac)
        self.emit_changes(version, base_doc, new_doc, ac)
        return new_doc, open_items

    def step_ballot(self) -> None:
        v0r = self.load_version("V0r")
        v0 = self.load_version("V0")
        props = [{k: e[k] for k in ("id", "row", "action", "new", "why", "by")}
                 for e in self.ledger.find("proposal", step="proposals")]
        votes: dict = {}
        if props:
            ids = [p["id"] for p in props]
            slots = [Slot(a, "ballot", "ballot",
                          self.build_prompt("ballot", a.name, "ballot", example_id=ids[0], example_id2=ids[-1]))
                     for a in self.active()]
            self.run_slots(slots)
            for s in slots:
                if not s.ok:
                    self.drop_author(s.actor, f"ballot turn failed: {s.error}")
                else:
                    votes[s.actor.name] = mech.parse_votes(s.text, ids)
                    self.ev("vote", actor=s.actor.name, cause=s.end_seq,
                            votes={k: v[0] for k, v in votes[s.actor.name].items()},
                            reasons={k: v[1] for k, v in votes[s.actor.name].items() if v[1]})
        votes = {a: v for a, v in votes.items() if a not in self.out_authors}
        v1, _ = self.tally_and_apply(props, votes, v0r, "V1", "ballot", v0, {})
        diff = mech.row_diff(v0, v1)
        out = ["# Changes V0 to V1", "", f"{len(diff)} row(s) changed.", ""]
        for d in diff:
            out.append(f"## {d['row']} ({d['change']})")
            out += [f"before: {d['before'] or '-'}", f"after: {d['after'] or '-'}", ""]
        write_text(self.repo / "shared" / "changes.md", "\n".join(out) + "\n")
        if not props:
            self.step_skip = "no proposals"

    # ---- outside
    def step_outside(self) -> None:
        av = {a.vendor for a in self.program.authors}
        used = self.ledger.find("check")
        jv = {j.vendor for j in self.program.judges if used and j.name in str(used[-1].get("tool", ""))}
        cands = [c for c in self.program.checkers if c.vendor not in av]
        cands.sort(key=lambda c: c.vendor in jv)
        v1 = self.load_version("V1")
        found = []
        done = False
        if not cands:
            self.fault("no_checker", "no checker with a vendor different from every author")
        for c in cands:
            prompt = self.build_prompt("outside", c.name, "outside",
                                       embedded=self.embed(c, ["shared/V1.md", "shared/changes.md", "inputs/rubric.md"]))
            s = Slot(c, "outside", "outside", prompt, parse=self.block_list)
            self.run_slots([s])
            if s.done:
                found = [(c.name, b) for b in s.parsed]
                done = True
                break
            self.fault("checker_failed", f"{c.name}: {s.error or s.why_retry}", actor=c.name)
        props = self.make_proposals(found, v1, "R", False)
        for p in props:
            self.ev("proposal", **{k: p[k] for k in ("id", "row", "action", "new", "why", "by")})
        self.render_ballot("Repair ballot", props, v1, "shared/repair-ballot.md")
        if not done:
            self.step_skip = "no checker could run"

    def step_repair(self) -> None:
        v1 = self.load_version("V1")
        props = [{k: e[k] for k in ("id", "row", "action", "new", "why", "by")}
                 for e in self.ledger.find("proposal", step="outside")]
        ids = [p["id"] for p in props]
        if props:
            task = "Vote on every repair, then approve or not."
            read = "- shared/repair-ballot.md: each repair with the current row, the repaired row, the reason and the cited source lines.\n"
            fmt = "One line per repair, then the APPROVE line:\n" + f"{ids[0]}: adopt\n" + (f"{ids[-1]}: reject - <reason>\n" if len(ids) > 1 else "")
        else:
            task = "There are no repairs. Only say whether you approve."
            read, fmt = "", ""
        slots = [Slot(a, "repair", "repair", self.build_prompt("repair", a.name, "repair", repair_task=task,
                                                               repair_read=read, repair_format=fmt),
                      parse=lambda t: True if mech.parse_approve(t)[0] is not None else None) for a in self.active()]
        self.run_slots(slots)
        votes, approvals = {}, {}
        for s in slots:
            if not s.ok:
                self.drop_author(s.actor, f"repair turn failed: {s.error}")
                continue
            votes[s.actor.name] = mech.parse_votes(s.text, ids)
            ap, why = mech.parse_approve(s.text)
            approvals[s.actor.name] = {"approve": ap, "why": why}
            self.ev("vote", actor=s.actor.name, cause=s.end_seq,
                    votes={k: v[0] for k, v in votes[s.actor.name].items()}, approve=ap, why=why)
        votes = {a: v for a, v in votes.items() if a not in self.out_authors}
        v2, open_items = self.tally_and_apply(props, votes, v1, "V2", "repair", v1, {"approvals": approvals})
        for a, d in approvals.items():
            if d["approve"] is False:
                open_items.append(f"{a} does not approve: {d['why']}")
            elif d["approve"] is None:
                open_items.append(f"{a} gave no approval answer")
        if open_items:
            self.ev("note", text="open items after repair: " + " | ".join(open_items))

    # ---- hook
    def step_hook(self, name: str) -> None:
        script = self.paths.record / "case" / "hooks" / f"{name}.py"
        out = self.repo / "shared" / "derived"
        out.mkdir(parents=True, exist_ok=True)
        if not script.exists():
            self.fault("hook_failed", f"hook {name}: no script {script.name}")
            return
        p = subprocess.run([sys.executable, str(script), "--run", str(self.repo), "--facilitator",
                            str(self.paths.facilitator), "--out", str(out)], capture_output=True, text=True,
                           encoding="utf-8", cwd=self.repo)
        self.ev("hook", name=name, exit_code=p.returncode, stdout=p.stdout[-4000:], stderr=p.stderr[-4000:])
        self.say(f"hook:{name}", "-", f"exit {p.returncode}")
        if p.returncode != 0:
            self.fault("hook_failed", f"hook {name} exited {p.returncode}")

    # ---- poll
    def latest_version(self) -> str:
        for v in ("V2", "V1", "V0r", "V0"):
            if self.version_path(v).exists():
                return v
        raise RunStop("fault", "no_document", 1)

    def step_poll(self) -> None:
        if not self.case.poll_text:
            self.step_skip = "no poll.md"
            return
        pol = self.case.poll
        fields, tally_f, pat = pol["fields"], pol.get("tally"), pol.get("choice_pattern")

        def parse(t: str):
            d = mech.parse_fields(t, fields)
            if tally_f and (tally_f not in d or (pat and not re.match(pat, d[tally_f]))):
                return None
            return d
        fmt = "\n".join(f"{f}: <your answer>" for f in fields)
        prompts = lambda a: self.build_prompt("poll", a.name, "poll", poll_text=self.case.poll_text.strip(),  # noqa: E731
                                              fields_format=fmt, final_file=f"shared/{self.latest_version()}.md")
        slots = [Slot(a, "poll", "poll", prompts(a), parse=parse) for a in self.active()]
        self.run_slots(slots)
        answers, counts = {}, Counter()
        for s in slots:
            if not s.ok:
                self.drop_author(s.actor, f"poll turn failed: {s.error}")
                continue
            answers[s.actor.name] = s.text.strip()
            if s.parsed and tally_f:
                counts[s.parsed[tally_f].strip()] += 1
        self.ev("tally", what="poll", result=dict(counts))
        self.ev("poll", answers=answers, tally=dict(counts))
        out = ["# Poll", "", "## Tally", ""] + [f"- {k}: {v}" for k, v in counts.most_common()] + ["", "## Answers", ""]
        for a, t in answers.items():
            out += [f"### {a}", "", t, ""]
        write_text(self.repo / "shared" / "poll.md", "\n".join(out) + "\n")

    # ---- handover
    def money(self, rep: float, est: float, estimated: bool) -> str:
        return f"~${rep + est:.2f}" if estimated else f"${rep:.2f}"

    def scorecard(self) -> dict:
        ends = self.ledger.find("turn.end")
        med = self.cost_summary()["median_per_min"]
        by_actor: dict = {}
        by_step: dict = {}
        for e in ends:
            for key, store in ((e["actor"], by_actor), (e["step"], by_step)):
                d = store.setdefault(key, {"turns": 0, "failed": 0, "seconds": 0.0, "reported_usd": 0.0,
                                           "estimated_usd": 0.0})
                d["turns"] += 1
                d["failed"] += 0 if e["ok"] else 1
                d["seconds"] = round(d["seconds"] + (e.get("duration_s") or 0), 1)
                if e.get("cost_usd") is not None:
                    d["reported_usd"] = round(d["reported_usd"] + e["cost_usd"], 4)
                else:
                    d["estimated_usd"] = round(d["estimated_usd"] + (e.get("duration_s") or 0) / 60 * med, 4)
        c = self.cost_summary()
        return {"run": self.paths.run, "turns": c["turns"], "wall_s": round(self.wall_seconds(), 1),
                "cost_reported_usd": c["reported"], "cost_estimated_usd": c["estimated"],
                "median_usd_per_min": med, "actors": by_actor, "steps": by_step}

    def step_handover(self) -> None:
        latest = self.latest_version()
        final = self.version_path(latest)
        shutil.copyfile(final, self.repo / "shared" / "final.md")
        led = self.ledger
        versions = [(e["version"], e["rows"]) for e in led.find("doc.version")]
        seen, vers = set(), []
        for v, n in versions:
            if v not in seen:
                seen.add(v)
                vers.append((v, n))
        L = [f"# Handover: {self.paths.run}", "", f"Case: {self.case.title} ({self.case.name}). Program: {self.program.name}.",
             f"Final document: shared/final.md (version {latest}).", "", "## Versions", "",
             "| Version | Rows |", "|---|---|"] + [f"| {v} | {n} |" for v, n in vers]
        L += ["", "## Rows changed per step", ""]
        chg: dict = {}
        for e in led.find("row.change"):
            chg.setdefault((e["step"], e["version"]), []).append(f"{e['row']} ({e['change']})")
        if not chg:
            L.append("None.")
        for (st, v), rows in chg.items():
            L.append(f"- {st} -> {v}: {len(rows)} row(s): {', '.join(rows)}")
        props = led.find("proposal")
        applied, refused_apply, kept = [], [], []
        for e in led.find("apply"):
            if e["version"] in ("V1", "V2"):
                applied += [(e["version"], a) for a in e["applied"]]
            refused_apply += e["refused"]
            kept += e.get("kept", [])
        refused_prop = led.find("refuse")
        rejected = []
        for e in led.find("tally"):
            if e.get("what") in ("ballot", "repair"):
                rejected += [k for k, v in e["result"].items() if not v["adopted"]]
        L += ["", "## Proposals and repairs", "",
              f"- Made: {len(props)} ({sum(1 for p in props if p['id'].startswith('P'))} proposals, "
              f"{sum(1 for p in props if p['id'].startswith('R'))} repairs)",
              f"- Adopted and applied: {len(applied)}" + (f" ({', '.join(a[1]['id'] for a in applied)})" if applied else ""),
              f"- Not adopted by vote: {len(rejected)}" + (f" ({', '.join(rejected)})" if rejected else ""),
              f"- Refused (proposals, edits and applies) as invalid or failing a check: {len(refused_prop)}"]
        for e in refused_prop:
            L.append(f"  - {e.get('row', '')}: {e.get('reason')}")
        L += ["", "## Open items", ""]
        opens = []
        for e in led.find("apply"):
            for o in e.get("open", []):
                opens.append(f"{o} (fixed by nobody in {e['version']})" if re.match(r"^[A-Z]-", str(o)) else str(o))
        for k in kept:
            opens.append(f"{k['row']}: flagged by the judge, kept by the author. Why: {k['why']}")
        for e in led.find("tally"):
            opens += [str(o) for o in e.get("open", []) if o not in opens]
        for e in led.find("check"):
            if e.get("not_checked"):
                opens.append("not checked (no judge left): " + ", ".join(e["not_checked"]))
        for e in led.find("tally", what="repair"):
            for a, d in e.get("approvals", {}).items():
                if d["approve"] is False:
                    opens.append(f"{a} does not approve: {d['why']}")
                elif d["approve"] is None:
                    opens.append(f"{a} gave no approval answer")
        seenx = []
        for o in opens:
            if o not in seenx:
                seenx.append(o)
        L += [f"- {o}" for o in seenx] or ["None."]
        L += ["", "## Assumptions stated by the authors", ""]
        notes = [e for e in led.find("note") if str(e.get("text", "")).startswith("open items") is False]
        L += [f"- {e['actor']} ({e['step']}): {e['text']}" for e in notes] or ["None."]
        L += ["", "## Poll", ""]
        pe = led.find("poll")
        if pe:
            L.append("Tally: " + (", ".join(f"{k}: {v}" for k, v in pe[-1]["tally"].items()) or "no valid answer"))
            L.append("Answers: shared/poll.md")
        else:
            L.append("No poll.")
        faults = led.find("fault")
        L += ["", "## Faults", ""] + ([f"- {e['actor']} ({e['step']}): {e['reason']}: {str(e.get('detail'))[:200]}"
                                        for e in faults] or ["None."])
        write_text(self.repo / "handover.md", "\n".join(L) + "\n")
        sc = self.scorecard()
        write_text(self.paths.facilitator / "scorecard.json", json.dumps(sc, indent=1))
        S = [f"# Scorecard of {self.paths.run}", "",
             f"Turns: {sc['turns']}. Wall time: {sc['wall_s'] / 60:.1f} min. "
             f"Cost: reported ${sc['cost_reported_usd']:.2f}, estimated ~${sc['cost_estimated_usd']:.2f} "
             "(estimate = turn minutes x median USD per minute of the reported turns).", "",
             "## Per actor", "", "| Actor | Turns | Failed | Minutes | Cost |", "|---|---|---|---|---|"]
        for k, d in sc["actors"].items():
            S.append(f"| {k} | {d['turns']} | {d['failed']} | {d['seconds'] / 60:.1f} | "
                     f"{self.money(d['reported_usd'], d['estimated_usd'], d['estimated_usd'] > 0 or d['reported_usd'] == 0)} |")
        S += ["", "## Per step", "", "| Step | Turns | Failed | Minutes | Cost |", "|---|---|---|---|---|"]
        for k, d in sc["steps"].items():
            S.append(f"| {k} | {d['turns']} | {d['failed']} | {d['seconds'] / 60:.1f} | "
                     f"{self.money(d['reported_usd'], d['estimated_usd'], d['estimated_usd'] > 0 or d['reported_usd'] == 0)} |")
        write_text(self.paths.facilitator / "scorecard.md", "\n".join(S) + "\n")
        self.summary = [f"Run {self.paths.run}: final document {latest} ({vers[-1][1] if vers else 0} rows)",
                        f"Versions: {', '.join(f'{v}={n}' for v, n in vers)}",
                        f"Proposals/repairs made {len(props)}, adopted {len(applied)}, refused {len(refused_prop)}",
                        f"Open items: {len(seenx)}", f"Turns {sc['turns']}, cost ${sc['cost_reported_usd']:.2f} "
                        f"+ ~${sc['cost_estimated_usd']:.2f}", f"Handover: {(self.repo / 'handover.md').as_posix()}"]

    # ================================================================== the loop
    def tag_for(self, step: str) -> str:
        return "final" if step == "handover" else step.replace(":", "-")

    def write_run_start(self) -> None:
        try:
            import powerspawn
            psv = powerspawn.__version__
        except Exception:  # noqa: BLE001
            psv = None
        hashes = hash_tree(self.case_src / "inputs", self.case_src)
        hashes["case.toml"] = sha256_file(self.case_src / "case.toml")
        th = {p.name: sha256_file(p) for p in sorted(TEMPLATES.glob("*.md"))}
        info = lambda xs: [{"name": a.name, "vendor": a.vendor, "tool": a.tool, "model": a.model} for a in xs]  # noqa: E731
        self.ledger.write("setup", "run.start", case=self.case.name, program=self.program.name,
                          variant=self.program.name, input_hashes=hashes, template_hashes=th,
                          powerspawn_version=psv, authors=info(self.program.authors),
                          judges=info(self.program.judges), checkers=info(self.program.checkers))

    def verify_inputs(self) -> None:
        f = self.paths.record / "inputs.json"
        if not f.exists():
            return
        want = json.loads(read_text(f))
        have = hash_tree(self.repo / "inputs", self.repo)
        for k, v in have.items():
            if want.get(k) != v:
                raise RunStop("fault", "inputs_changed", 1, f"input {k} changed since the run started")
        for k in want:
            if k != "case.toml" and k not in have:
                raise RunStop("fault", "inputs_changed", 1, f"input {k} is missing")

    def finish(self, state: str) -> None:
        c = self.cost_summary()
        self.ledger.write("handover" if state == "done" else self.cur_step, "run.end", state=state,
                          turns=c["turns"], wall_s=round(self.wall_seconds(), 1), cost_usd=c["reported"],
                          cost_estimated_usd=c["estimated"])
        self.write_status(state)
        self.build_record()  # the record must show the final state, not "running"

    def run(self) -> int:
        self.step_skip = None
        self.summary = []
        try:
            if not self.ledger.find("run.start"):
                self.write_run_start()
            elif self.ledger.find("run.end", state="done"):
                self.out("run already finished")
                return 0
            if self.ledger.step_done("setup"):
                self.verify_inputs()
                self.load_template()
            for step in self.program.steps:
                if self.ledger.step_done(step):
                    if step == self.until:
                        break
                    continue
                why = self.stop_requested()
                if why:
                    raise RunStop("stopped", "stopped", 4, why)
                if step != "setup" and len(self.active()) < self.min_authors:
                    raise RunStop("fault", "authors", 2, self.too_few())
                self.cur_step = step
                self.step_skip = None
                self.ledger.write(step, "step.start")
                self.say(step, "-", "start")
                if step == "setup":
                    self.step_setup()
                elif step.startswith("hook:"):
                    self.step_hook(step.split(":", 1)[1])
                else:
                    getattr(self, f"step_{step}")()
                if step == "handover":
                    self.write_status("done")
                else:
                    self.write_status()
                tag = self.tag_for(step)
                git_step(self.repo, step, tag)
                self.ledger.write(step, "step.end", tag=tag, skipped=bool(self.step_skip), reason=self.step_skip)
                self.say(step, "-", f"end{' (skipped: ' + self.step_skip + ')' if self.step_skip else ''}")
                self.build_record()
                if step == self.until:
                    self.out(f"paused after {step}")
                    return 0
            self.finish("done")
            for line in self.summary:
                self.out(line)
            return 0
        except RunStop as s:
            self.cur_step = self.cur_step or "setup"
            if s.reason == "stopped":
                self.ledger.write(self.cur_step, "note", text=f"stopped by the owner: {s.detail}")
                self.out(f"STOPPED by the owner: {s.detail}. Continue with pcons resume.")
                self.finish("stopped")
                return s.code
            if s.reason != "budget":
                self.ledger.write(self.cur_step, "fault", reason=s.reason, detail=s.detail)
            self.out(f"STOPPED: {s.reason} {s.detail}")
            self.finish("fault")
            return s.code
        finally:
            self.spawner.close()


# ====================================================================== entry points
def start_run(case_dir, program, runs, spawner_factory, name=None, out=print, until=None) -> "Runner":
    from .kit import unique_run_name
    from .config import load_case
    case_dir, runs = Path(case_dir).resolve(), Path(runs).resolve()
    runs.mkdir(parents=True, exist_ok=True)
    src = load_case(case_dir)
    base = f"{datetime.now().strftime('%Y-%m-%d')}_{src.name}-{program.name}"
    run = unique_run_name(runs, name or base)
    paths = Paths(runs, run)
    paths.repo.mkdir(parents=True)
    paths.record.mkdir(parents=True)
    git_init(paths.repo)
    case = load_case(case_dir, base=paths.repo)
    spawner = spawner_factory(program, case, paths)
    r = Runner(program, case, paths, spawner, out=out, until=until)
    r.case_src = case_dir
    return r


def open_run(run, runs, spawner_factory, out=print, until=None) -> "Runner":
    from .config import load_program
    runs = Path(runs).resolve()
    paths = Paths(runs, run)
    if not paths.repo.exists():
        raise RunStop("fault", "no_such_run", 1, f"{paths.repo} does not exist")
    program = load_program(paths.record / "program.toml")
    case = load_case(paths.record / "case", base=paths.repo)
    spawner = spawner_factory(program, case, paths)
    r = Runner(program, case, paths, spawner, out=out, until=until)
    r.case_src = paths.record / "case"
    return r
