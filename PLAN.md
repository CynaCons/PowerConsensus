# PowerConsensus — Implementation Plan

**Goal:** Run the multi-agent consensus workflow, measure what each part of it adds,
and record every run. See [docs/DESIGN.md](docs/DESIGN.md).

**First question:** would one author plus one reviewer (B1) have done as well as the
full procedure, for less?

**Stack:** Python 3.11+, PowerSpawn (its public MCP tools), git, a single-file HTML
Recorder. No heavy dependencies.

---

## v0.0 — Repository and design

### v0.0.1 — Design, repository, site
**Goal:** the tool exists in the family before code does.
- [x] Design reviewed twice (docs/DESIGN.md)
- [x] Repository with README, AGENTS.md (Part 1/Part 2), CLAUDE.md shim, PLAN.md, MIT
- [x] Pages site on the shared Power tools system; PowerConsensus added to the family on all seven sites

## v0.1 — Run and record

### v0.1.0 — Runner, ledger, Recorder
**Goal:** the whole procedure runs from one command, without the owner, and its record.html opens offline showing every turn, prompt and reply.
- [x] Spawner interface: PowerSpawn (stdio MCP, public tools, resumed sessions) and fake (canned replies)
- [x] Kit: run repository, per-author working folders, status.md, models.md, git tag per step
- [x] Mechanics as code with tests: relabel, Borda, apply edits word for word, document checks, locators, row diff
- [x] Steps: setup, draft, rank, check, return, proposals, ballot, outside, repair, hook:<name>, poll, handover
- [x] Ledger (`events.jsonl`), cost (reported, else estimated and marked ~), budget stops, crash resume
- [x] `pcons run | resume | status | preflight | selftest`; synthetic example `examples/case-mini`
- [x] Recorder: header, Timeline, Record, Document, Scorecard; live by reload; light and dark; final state after handover
- [x] Templates and Recorder shipped as package data, so a git install works outside a clone
- [x] CI green on the fake spawner (Linux and Windows); release on merge
- [x] Preflight against real PowerSpawn (corrected in 0.2: the CLI here was not signed in)

## v0.2 — Bench and stop

### v0.2.0 — Baselines, stop, scoring
**Goal:** B0, B1 and the full procedure can be run, stopped, scored against an answer key and compared from the command line.
- [x] One-author programs (B0: draft; B1: draft, source check by another vendor, one revision); group steps refused with one author
- [x] `terminate_agent` in PowerSpawn (1.17.0); `pcons stop`, state `stopped`, `resume` re-runs the interrupted turns
- [x] Answer key format (value, accepted alternatives, canary) outside `inputs/`; a key inside the run is refused
- [x] `pcons score`: coverage, correct, wrong, unknown, missing, claim support (locators), fixed/broke per version, cost, turns, time; contamination by canary
- [x] `pcons compare` (mean and spread per variant, differences inside the spread are none), `pcons decide`, `log.md`
- [x] Recorder: "Against the answer key" in the Scorecard; state `stopped`
- [x] Preflight counts an actor as working only when it gives the requested answer

## v0.3 — Measure the layers

### v0.3.0 — Real runs and the first answer
**Goal:** B0 ×3, B1 ×3 and L4 ×3 on a real case and one key version, with a one-page answer to "is B1 enough?" and a keep/drop line per layer.
- [ ] Real runs on the owner's machine (needs signed-in CLIs)
- [ ] L1, L2, L3 programs; every tagged version scored; `--extend` runs

## v0.4 — Ask the owner

### v0.4.0 — Questions, rulings, judged support
**Goal:** authors can ask the owner, and claim support is read by a judge as well as resolved by code.
- [ ] Questions and rulings (`pcons rule`), shown in the Recorder
- [ ] Judge-read claim support with judge noise; blind preference
- [ ] Planted-defect fixture; Recorder row history with proposals, ballots, apply and checks

## v0.5 — The loop

### v0.5.0 — Second case and promotion
**Goal:** one kept change promoted after holding on the second case.
- [ ] Second case (a table-heavy second case)
- [ ] `pcons promote`, `pcons rescore`, real runs imported
- [ ] MCP server for a coordinator agent

---

## Status

| Version | Title | Status |
|---|---|---|
| v0.0.1 | Design, repository, site | done |
| v0.1.0 | Runner, ledger, Recorder | done |
| v0.2.0 | Baselines, stop, scoring | done |
| v0.3.0 | Real runs and the first answer | todo |
| v0.4.0 | Questions, rulings, judged support | todo |
| v0.5.0 | Second case and promotion | todo |
