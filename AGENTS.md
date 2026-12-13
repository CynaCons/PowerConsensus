# PowerConsensus for agents

PowerConsensus has several agents from different vendors agree on one document
through a layered procedure, measures what each layer adds on a test bench, and
records every run. It drives its authors and judges through
[PowerSpawn](https://github.com/CynaCons/PowerSpawn).

This file has two parts: **using PowerConsensus** (you were asked to run a
consensus or read a run's record) and **working on this repository** (you were
asked to change PowerConsensus itself).

> **Status: in design.** Nothing in Part 1 is built yet. It describes the
> commands as designed in [docs/DESIGN.md](docs/DESIGN.md) so that agents and
> contributors aim at the same interface. Check [PLAN.md](PLAN.md) for what has
> shipped before you rely on a command.

## Part 1: using PowerConsensus

### Words

| Word | Means |
|---|---|
| author | an agent that writes and votes; one resumed PowerSpawn session per author per run |
| reviewer, judge | an agent that checks or scores; never an author in the same run |
| facilitator | the code that runs the steps. Not an agent |
| program, variant | an ordered list of steps (`programs/*.toml`); a variant is a named program: `B0-claude`, `B1-claude`, `L1`, `L2+outside-check` |
| run | one execution of a variant on a case: a git repository with one tag per step |
| case | frozen inputs (brief, rubric, template, sources) plus an answer key |
| ledger | `record/events.jsonl`: one line per action, the source of the record and the Recorder |

### Running (planned, 0.1)

```text
pcons run B1-claude --case <bench>/case-a     # one author, one reviewer, the author revises
pcons rule <run> "<answer>"                       # answer an author's question; the run resumes
pcons resume <run>                                # continue after a crash, from the ledger
pcons record <run>                                # rebuild record.html from the ledger
```

- Check which providers this machine can run with PowerSpawn's
  `verify_providers_availability` before picking authors and judges.
  Authors and judges must come from different vendors.
- A run needs the owner only when an author asks a question. It shows in
  `status.md` and in the Recorder, marked in rust.

### Scoring and comparing (planned, 0.2)

```text
pcons score <run> [--version V1]
pcons compare <variant-a> <variant-b>             # items gained and lost, judge noise, cost, turns, time
pcons decide keep|revert "<hypothesis>" --because "…"
```

- **Never read, copy or quote the answer key** (`<bench>/case-*/key/`) while you are
  an author or reviewer. Runs that touch it are marked contaminated and thrown away.
- Never edit a case's `inputs/`: runs refuse to start when an input hash changes.
- Compare against the previous best variant's scorecard, never from memory.
  A difference smaller than the printed judge noise is no difference.

### Reading a run

Open `record/record.html` (works offline). Timeline: one lane per actor, a bar per
turn. Record: every prompt and reply verbatim. Document: each row's history.
Scorecard: the measured numbers. Rust means a fault or a question still waiting.

## Part 2: working on this repository

- Design: [docs/DESIGN.md](docs/DESIGN.md). Plan: [PLAN.md](PLAN.md), written through
  the PowerPlan MCP when it is available. Change the design document when you change
  a decision it records.
- Planned layout: `powerconsensus/` (Python 3.10+ package, CLI `pcons`), `recorder/`
  (the single-file Recorder template), `programs/`, `templates/`, `tests/`, `site/`.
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
  framed like the app's diagrams, checked in light and dark. Until 0.1 ships the page
  shows a clearly labelled design mock. Tool hue: olive `#62700f` (dark `#b8c95a`).
  Rust `#B4552D` marks faults and things that need the owner, nothing else.
  `site/` deploys to GitHub Pages on push to `main` (`.github/workflows/pages.yml`).
- Commit messages: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`.
