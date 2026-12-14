"""Case folder and program file."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .mechanics import Spec

STEP_NAMES = ("setup", "draft", "rank", "check", "return", "proposals", "ballot", "outside",
              "repair", "poll", "handover")


class ConfigError(Exception):
    pass


@dataclass
class ActorSpec:
    name: str
    role: str  # author | judge | checker
    tool: str
    vendor: str
    model: str
    args: dict = field(default_factory=dict)
    embed: bool = False
    work_dir: Path = None  # set by the runner


@dataclass
class Case:
    dir: Path
    name: str
    title: str
    document: str
    columns: list
    spec: Spec
    sources: dict  # key -> path relative to the case (or run) folder
    poll: dict = None
    poll_text: str = None
    base: Path = None  # where `sources` paths are resolved (the case folder or the run repository)

    def source_lines(self) -> dict:
        base = self.base or self.dir
        out = {}
        for key, rel in self.sources.items():
            p = base / rel
            out[key] = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
        return out

    def hooks_dir(self) -> Path:
        return self.dir / "hooks"


def load_case(case_dir, base=None) -> Case:
    d = Path(case_dir)
    f = d / "case.toml"
    if not f.exists():
        raise ConfigError(f"no case.toml in {d}")
    t = tomllib.loads(f.read_text(encoding="utf-8"))
    try:
        columns = list(t["columns"])
        validators = [(v["rows"], int(v["column"]), v["pattern"]) for v in t.get("validators", [])]
        spec = Spec(row_id=t["row_id"], ncols=len(columns), unknown=t.get("unknown_value", "?"),
                    locator_col=int(t.get("locator_column", 0)), validators=validators)
        case = Case(dir=d, name=t["name"], title=t.get("title", t["name"]),
                    document=t.get("document", "document"), columns=columns, spec=spec,
                    sources=dict(t.get("sources", {})), poll=t.get("poll"), base=Path(base) if base else None)
    except KeyError as e:
        raise ConfigError(f"case.toml: missing {e}") from None
    pf = d / "poll.md"
    if pf.exists():
        case.poll_text = pf.read_text(encoding="utf-8")
        if not case.poll or "fields" not in case.poll:
            raise ConfigError("poll.md exists but case.toml has no [poll] fields")
    return case


@dataclass
class Program:
    name: str
    seed: int
    max_proposals: int
    max_findings: int
    questions: str
    powerspawn_cwd: str
    steps: list
    budget: dict
    timeouts: dict
    board: dict
    authors: list
    judges: list
    checkers: list
    path: Path = None
    check_chunk: int = 0

    def timeout_for(self, label: str, step: str) -> int:
        t = self.timeouts
        return int(t.get(label, t.get(step, t.get("default", 1200))))

    def all_actors(self) -> list:
        return self.authors + self.judges + self.checkers


# Steps that only make sense with several authors (they vote or propose to each other).
GROUP_STEPS = ("proposals", "ballot", "outside", "repair", "poll")


def _actors(items, role) -> list:
    out = []
    for a in items:
        try:
            out.append(ActorSpec(name=a["name"], role=role, tool=a.get("tool", ""), vendor=a.get("vendor", ""),
                                 model=a.get("model", ""), args=dict(a.get("args", {})),
                                 embed=bool(a.get("embed", False))))
        except KeyError as e:
            raise ConfigError(f"program: a {role} has no {e}") from None
    return out


def load_program(path) -> Program:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"no program file {p}")
    t = tomllib.loads(p.read_text(encoding="utf-8"))
    steps = list(t.get("steps", []))
    for s in steps:
        if s not in STEP_NAMES and not s.startswith("hook:"):
            raise ConfigError(f"unknown step {s!r}")
    if t.get("questions", "never") != "never":
        raise ConfigError("only questions = \"never\" is supported in this version")
    prog = Program(
        name=t["name"], seed=int(t.get("seed", 0)), max_proposals=int(t.get("max_proposals", 25)),
        max_findings=int(t.get("max_findings", 20)), questions="never",
        powerspawn_cwd=t.get("powerspawn_cwd", "."), steps=steps,
        budget=dict(t.get("budget", {})), timeouts=dict(t.get("timeouts", {})), board=dict(t.get("board", {})),
        authors=_actors(t.get("authors", []), "author"), judges=_actors(t.get("judges", []), "judge"),
        checkers=_actors(t.get("checkers", []), "checker"), path=p, check_chunk=int(t.get("check_chunk", 0)))
    names = [a.name for a in prog.all_actors()]
    if len(set(names)) != len(names):
        raise ConfigError("actor names must be unique")
    if not prog.authors:
        raise ConfigError("a program needs at least one author")
    if len(prog.authors) == 1:
        group = [s for s in steps if s in GROUP_STEPS]
        if group:
            raise ConfigError(f"steps {', '.join(group)} need at least two authors; a one-author program "
                              "(B0, B1) uses setup, draft, rank, check, return, hooks and handover")
    return prog
