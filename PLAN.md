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
- [x] Preflight against real PowerSpawn: Claude CLI answers and resumes

## v0.2 — Bench

### v0.2.0 — Baselines and the first answer
**Goal:** B0 ×3, B1 ×3 and a full run in log.md on one key version, with a one-page answer.
- [ ] Programs with one author (B0, B1: author, reviewer, revise); today a run needs two authors
- [ ] `pcons case freeze`, `key draft`, `key approve`, `import`
- [ ] `pcons score`: the nine scorecard fields plus turns, size; judge noise; canary scan
- [ ] `pcons compare`, `pcons decide`, `log.md`

## v0.3 — Measure the layers

### v0.3.0 — Keep or drop each layer
**Goal:** L1 to L4 each have a scorecard and a keep/drop line; log.md states where the procedure ends.
- [ ] Every tagged version scored; `--extend` runs
- [ ] Planted-defect fixture; errors introduced split by origin

## v0.4 — Control

### v0.4.0 — Stop, rulings
**Goal:** a run can be stopped cleanly, and authors can ask the owner.
- [ ] `terminate_agent` in PowerSpawn; `pcons stop`
- [ ] Questions and rulings (`pcons rule`), shown in the Recorder
- [ ] Recorder: row history with proposals, ballots, apply and checks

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
| v0.2.0 | Baselines and the first answer | todo |
| v0.3.0 | Keep or drop each layer | todo |
| v0.4.0 | Stop, rulings | todo |
| v0.5.0 | Second case and promotion | todo |
