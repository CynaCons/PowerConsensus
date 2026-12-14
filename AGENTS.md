# PowerConsensus for agents

PowerConsensus has several agents from different vendors agree on one document
through a layered procedure, measures what each layer adds on a test bench, and
records every run. It drives its authors and judges through
[PowerSpawn](https://github.com/CynaCons/PowerSpawn).

This file has two parts: **using PowerConsensus** (you were asked to run a
consensus or read a run's record) and **working on this repository** (you were
asked to change PowerConsensus itself).

> **Status: v0.1.** The runner and the Recorder work. The bench (`score`,
> `compare`, baselines B0 and B1) is planned for 0.2. Check [PLAN.md](PLAN.md)
> before you rely on anything not listed here.

## Part 1: using PowerConsensus

### Install

```text
pip install "powerconsensus[powerspawn] @ git+https://github.com/CynaCons/PowerConsensus"
```

Python 3.11+. The `powerspawn` extra installs PowerSpawn and the MCP client;
without it only `--fake` runs work. The command is `pcons` (or `python -m powerconsensus`).

### Words

| Word | Means |
|---|---|
| author | an agent that writes and votes; one resumed PowerSpawn session per author per run. At least two |
| judge | checks claims against their sources; never an author in the same run |
| checker | the outside check, from a vendor no author uses |
| facilitator | the code that runs the steps. Not an agent |
| case | a folder with `case.toml` (columns, row id pattern, sources, validators, poll) and `inputs/` (brief, rubric, template, sources) |
| program | a TOML file: authors, judges, checkers (each a PowerSpawn tool, vendor and model), budget, timeouts, and the ordered `steps` |
| run | `<runs>/<name>/`: a git repository with one tag per step, `shared/V0.md` … `final.md`, `status.md`, `handover.md` |
| ledger | `<runs>/<name>-facilitator/record/events.jsonl`: one line per action, the source of the Recorder |

### Steps a program can list

`setup`, `draft`, `rank` (relabel, blind Borda, base V0), `check` (code opens every
locator, judges read the cited lines), `return` (unsupported rows back to the base
author once, V0r), `proposals`, `ballot` (one vote; adopted edits applied word for word
and checked by code, V1), `outside`, `repair` (V2), `hook:<name>` (runs
`<case>/hooks/<name>.py`), `poll`, `handover`. See `examples/case-mini/program.toml`.

### Running

```text
pcons preflight --program <program.toml> --runs <dir>          # can every actor answer and resume?
pcons run --case <case> --program <program.toml> --runs <dir> [--name N] [--until STEP]
pcons status --run <name> --runs <dir>                         # prints status.md
pcons resume --run <name> --runs <dir> [--until STEP]          # after a crash or --until, from the ledger
pcons selftest                                                 # mechanics tests (from a clone)
```

- Try it without any agent: add `--fake examples/case-mini/fake` (canned replies).
- Run `preflight` first. Authors, judges and checkers must come from different vendors.
- The run stops (exit code non-zero, reason in `status.md`) when the budget in USD,
  turns or hours is spent, or fewer than two authors remain.
- Only `questions = "never"` is supported: authors write `ASSUMED:` lines instead of
  asking you, and the assumptions are listed in `handover.md`. Rulings come later.
- There is no `stop` yet: PowerSpawn has no `terminate_agent`. Kill the process and
  `resume` later.

### Reading a run

Open `<runs>/<name>-facilitator/record/record.html` (self-contained, works offline).
Timeline: one lane per actor, a bar per turn. Record: every prompt and reply verbatim.
Document: each version and the rows that changed. Scorecard: turns, cost, time and
what the case's hooks measured. Rust means a fault or something waiting on you.
`handover.md` in the run folder is the summary for the owner.

## Part 2: working on this repository

- Design: [docs/DESIGN.md](docs/DESIGN.md). Plan: [PLAN.md](PLAN.md), written through
  the PowerPlan MCP when it is available. Change the design document when you change
  a decision it records.
- Layout: `powerconsensus/` (Python 3.11+ package, CLI `pcons`): `runner.py` (steps),
  `mechanics.py` (relabel, Borda, apply, document checks, locators), `ledger.py`,
  `recorder.py`, `spawner.py` (PowerSpawn over stdio MCP, and the fake), `kit.py`,
  `config.py`. Prompt templates and the Recorder template (`record.html`, with fonts
  copied from `site/family/fonts`) are package data in `powerconsensus/templates/`.
  `examples/case-mini` is the synthetic example and the fixture of the end-to-end test.
- **Mechanics are code with tests.** Relabel, Borda, `apply_cells`, `check_doc`,
  locators and row diff must never be done by an agent.
- Tests run against the **fake spawner** (canned replies), so CI needs no CLI logins.
  Never hide or skip a failing test.
- The bench (frozen case sources, answer keys, real runs) never goes into this
  repository. Ship only the small synthetic example case.
- Host is Windows as well as Linux: `pathlib`, UTF-8, and `core.autocrlf=false` in
  every repository the tool creates.
- **Site:** `site/` is static HTML on the shared Power tools system in `site/family/`,
  which is an identical copy in all seven Power tools repositories: change it in one,
  copy it to the others. Screenshots on the site come from the running Recorder,
  framed like the app's diagrams, checked in light and dark. Tool hue: olive `#62700f` (dark `#b8c95a`).
  Rust `#B4552D` marks faults and things that need the owner, nothing else.
  `site/` deploys to GitHub Pages on push to `main` (`.github/workflows/pages.yml`).
- CI (`.github/workflows/ci.yml`) runs `pytest` and the fake example run on Linux and
  Windows. Releases: bump `version` in `pyproject.toml` and `powerconsensus/__init__.py`,
  merge, and the release workflow tags `v<version>` and makes the GitHub Release.
- Never put real project names, domain terms or real run data in this repository.
- Commit messages: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`.
