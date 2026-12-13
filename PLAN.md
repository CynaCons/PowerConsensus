# PowerConsensus — Implementation Plan

**Goal:** Run the multi-agent consensus workflow, measure what each part of it adds,
and record every run. See [docs/DESIGN.md](docs/DESIGN.md).

**First question:** would one author plus one reviewer (B1) have done as well as the
full the earlier run procedure (B2), for less?

**Stack:** Python 3.10+, PowerSpawn (its public MCP tools), git, a single-file HTML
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
**Goal:** a real B1 run on the first bench case finishes without the owner, and its record.html opens offline showing every turn, prompt and reply.
- [ ] Spawner interface: PowerSpawn (subprocess, public tools) and fake (canned replies)
- [ ] Kit: run folder, per-author working folders, status.md, models.md, git tag per step
- [ ] Templates: setup, draft, review, revise; programs B0 and B1
- [ ] Ledger (`events.jsonl`), row diff, cost (reported, else turn time × rate, marked ~)
- [ ] Questions and rulings (`pcons rule`), crash resume (`pcons resume`)
- [ ] Recorder: header, Timeline, Record; live by reload; light and dark
- [ ] CI green on the fake spawner; live check: one Agent Board card per turn

## v0.2 — Bench

### v0.2.0 — Bench and the first answer
**Goal:** B0 ×3, B1 ×3 and B2 in log.md on one key version, with a one-page answer.
- [ ] `pcons case freeze`, `key draft`, `key approve`, `import`
- [ ] `pcons score`: the recipe's nine fields plus turns, size; judge noise; canary scan
- [ ] `pcons compare`, `pcons decide`, `log.md`
- [ ] Recorder: Document and Scorecard views; site screenshots from real runs

## v0.3 — Layers L1 and L2

### v0.3.0 — Drafts, ranking, source check
**Goal:** L1 and L2 each have a scorecard and a keep/drop line in log.md.
- [ ] Templates rank and return; relabel, Borda, base, locator check
- [ ] `--extend` runs; every tagged version scored

## v0.4 — Layers L3 and L4

### v0.4.0 — Proposals, votes, outside check
**Goal:** L3 and L4 each have a scorecard and a keep/drop line; log.md states where the procedure ends.
- [ ] Port the owner's `apply_cells.py` and `check_doc.py` with their tests
- [ ] Templates inventory, proposals, ballot, approval, repair; outside check
- [ ] Planted-defect fixture; errors introduced split by origin
- [ ] `terminate_agent` in PowerSpawn; `pcons stop`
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
| v0.1.0 | Runner, ledger, Recorder | todo |
| v0.2.0 | Bench and the first answer | todo |
| v0.3.0 | Drafts, ranking, source check | todo |
| v0.4.0 | Proposals, votes, outside check | todo |
| v0.5.0 | Second case and promotion | todo |
