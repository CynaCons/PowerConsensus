# PowerConsensus for agents

PowerConsensus has several agents from different vendors agree on one document
through a layered procedure, measures what each layer adds on a test bench, and
records every run. It drives its authors and judges through
[PowerSpawn](https://github.com/CynaCons/PowerSpawn).

This file has two parts: **using PowerConsensus** (you were asked to run a
consensus or read a run's record) and **working on this repository** (you were
asked to change PowerConsensus itself).

> **Status: v0.2.** The runner, the Recorder, one-author baselines, `pcons stop` and
> the bench (`score`, `compare`, `decide`) work. Check [PLAN.md](PLAN.md) before you
> rely on anything not listed here.

## Part 1: using PowerConsensus

### Install

```text
pip install "powerconsensus[powerspawn] @ git+https://github.com/CynaCons/PowerConsensus"
```

Python 3.11+. The `powerspawn` extra installs PowerSpawn and the MCP client;
without it only `--fake` runs work. `pcons stop` needs PowerSpawn 1.17 or later
(`terminate_agent`). The command is `pcons` (or `python -m powerconsensus`).

### Words

| Word | Means |
|---|---|
| author | an agent that writes and votes; one resumed PowerSpawn session per author per run. One (baselines) or several |
| judge | checks claims against their sources; never an author in the same run |
| checker | the outside check, from a vendor no author uses |
| facilitator | the code that runs the steps. Not an agent |
| case | a folder with `case.toml` (columns, row id pattern, sources, validators, poll) and `inputs/` (brief, rubric, template, sources) |
| program | a TOML file: authors, judges, checkers (each a PowerSpawn tool, vendor and model), budget, timeouts, and the ordered `steps` |
| run | `<runs>/<name>/`: a git repository with one tag per step, `shared/V0.md` … `final.md`, `status.md`, `handover.md` |
| ledger | `<runs>/<name>-facilitator/record/events.jsonl`: one line per action, the source of the Recorder |
| variant | a named program: `B0` (one author writes once), `B1` (one author, a source check by a judge from another vendor, one revision), `L4` (the full procedure) |
| answer key | the correct value of each row the case cares about, kept outside `inputs/` so no agent sees it |
| bench log | `log.md`: one row per scored output, and keep/drop decisions below the table |

### Steps a program can list

`setup`, `draft`, `rank` (relabel, blind Borda, base V0), `check` (code opens every
locator, judges read the cited lines), `return` (unsupported rows back to the base
author once, V0r), `proposals`, `ballot` (one vote; adopted edits applied word for word
and checked by code, V1), `outside`, `repair` (V2), `hook:<name>` (runs
`<case>/hooks/<name>.py`), `poll`, `handover`. See `examples/case-mini/programs/`.
A one-author program (B0, B1) may use `setup`, `draft`, `rank`, `check`, `return`,
hooks and `handover`; the group steps need two authors and are refused.

### Running

```text
pcons preflight --program <program.toml> --runs <dir>          # can every actor answer and resume?
pcons run --case <case> --program <program.toml> --runs <dir> [--name N] [--until STEP]
pcons status --run <name> --runs <dir>                         # prints status.md
pcons resume --run <name> --runs <dir> [--until STEP]          # after a crash, a stop or --until
pcons stop --run <name> --runs <dir> [--reason "…"]            # end running turns now; resume continues
pcons selftest                                                 # mechanics tests (from a clone)
```

- Try it without any agent: add `--fake examples/case-mini/fake` (canned replies).
- Run `preflight` first. Authors, judges and checkers must come from different vendors.
- The run stops (exit code non-zero, reason in `status.md`) when the budget in USD,
  turns or hours is spent, or too few authors remain (two for a group, one for a baseline).
- Only `questions = "never"` is supported: authors write `ASSUMED:` lines instead of
  asking you, and the assumptions are listed in `handover.md`. Rulings come later.
- `pcons stop` ends the running turns within about 10 seconds through PowerSpawn's
  `terminate_agent`, records state `stopped` (not a fault) and keeps everything done so
  far. `pcons resume` withdraws the stop and runs the interrupted turns again.

### Scoring and comparing (the bench)

```text
pcons score --run <name> --runs <dir> --key <key.md> [--version V] [--log <bench>/log.md]
pcons compare --log <bench>/log.md B1 L4      # L4 against B1: mean (min to max), on a shared key
pcons decide --log <bench>/log.md keep "the vote layer" --because "…"
```

- Scoring is code, not an agent: coverage, correct, wrong (errors carried), unknown,
  missing, claim support (locators resolve), and per version the rows each step fixed
  and broke. Cost, turns and time come from the ledger. The Recorder's Scorecard shows it.
- **Never read, copy or quote an answer key** while you are an author or judge. A key
  can carry `canary: <token>`; a run whose prompts or replies contain it is marked
  contaminated (exit code 5) and must be thrown away. A key inside the run is refused.
- Score at least 3 runs per variant. `compare` calls a difference inside the spread of
  the runs no difference; ties go to the cheaper variant. Example key:
  `examples/case-mini/key/key.md`.

### Reading a run

Open `<runs>/<name>-facilitator/record/record.html` (self-contained, works offline).
Timeline: one lane per actor, a bar per turn. Record: every prompt and reply verbatim.
Document: each version and the rows that changed. Scorecard: the score against the answer key
(after `pcons score`), turns, cost and time. Rust means a fault or something waiting on you.
`handover.md` in the run folder is the summary for the owner.

## Part 2: working on this repository

**UI work: read the [Power tools app template](https://github.com/CynaCons/PowerScroll/blob/main/docs/APP.md) first.** It is the one
shared spec for every Power tools app (shipping form, update flow, header and
logo, Settings, toolbars, panels, theme, agent bridge, MCP parity) and lists
where this app still differs. Update its lines for this app when you change them.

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
