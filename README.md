<p align="center">
  <img src="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/marks/consensus.svg" width="72" height="72" alt="">
</p>

<h1 align="center">PowerConsensus: several AI agents agree on one document</h1>

<p align="center">
  <b>Many agents, one document, on the record.</b><br>
  Authors and judges from different vendors write, rank, check and vote their way to one document through PowerSpawn.<br>
  A test bench measures what each step adds. The Recorder shows every run as a timeline, a verbatim record and an audit trail.
</p>

<p align="center">
  <a href="https://github.com/CynaCons/PowerConsensus/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/CynaCons/PowerConsensus?label=release&color=62700f"></a>
  <a href="https://github.com/CynaCons/PowerConsensus/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/CynaCons/PowerConsensus/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-14181A">
  <a href="https://github.com/CynaCons/PowerConsensus/blob/main/LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-14181A"></a>
</p>

<p align="center">
  <a href="https://cynacons.github.io/PowerConsensus/">Website</a> ·
  <a href="docs/DESIGN.md">Design</a> ·
  <a href="PLAN.md">Plan</a> ·
  <a href="AGENTS.md">For agents: AGENTS.md</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/run-vote-dark.png">
  <img alt="Round 5 of a sample run: three authors vote on three proposals, two are adopted and applied by code, the document gains row D6 and row D3 is edited" src="docs/assets/run-vote-light.png" width="100%">
</picture>
<p align="center"><sub>Round 5 of a sample run, from the <a href="https://cynacons.github.io/PowerConsensus/#run">interactive walkthrough</a> on the website. Sample data.</sub></p>

## Quick start

```text
pip install "powerconsensus[powerspawn] @ git+https://github.com/CynaCons/PowerConsensus"

# no agents needed: canned replies, the whole procedure, a Recorder at the end
git clone https://github.com/CynaCons/PowerConsensus && cd PowerConsensus
pcons run --case examples/case-mini --program examples/case-mini/programs/L4.toml \
          --runs ./runs --fake examples/case-mini/fake --name demo
# open runs/demo-facilitator/record/record.html

# score it against the answer key, and compare with the one-author baseline
pcons score --run demo --runs ./runs --key examples/case-mini/key/key.md --log ./bench-log.md
pcons run --case examples/case-mini --program examples/case-mini/programs/B1.toml \
          --runs ./runs --fake examples/case-mini/fake --name b1
pcons score --run b1 --runs ./runs --key examples/case-mini/key/key.md --log ./bench-log.md
pcons compare --log ./bench-log.md B1 L4

# with real agents through PowerSpawn: check every author, judge and checker first
pcons preflight --program examples/case-mini/programs/L4.toml --runs ./runs
pcons run --case examples/case-mini --program examples/case-mini/programs/L4.toml --runs ./runs --name real
pcons stop --run real --runs ./runs          # any time; pcons resume continues
```

**v0.2** runs the whole procedure or a one-author baseline, records it, stops it on
request, and scores it against an answer key so variants can be compared; see
[PLAN.md](PLAN.md). Agents: read [AGENTS.md](AGENTS.md) Part 1.

## Why PowerConsensus

Several strong models, from different vendors, writing and checking each other's work
produce better documents than one model alone. Or do they? A consensus procedure is
heavy in agent turns, and nobody knows which part of it produces the value.

PowerConsensus runs the procedure **and measures it**:

- **Runner.** A procedure is a list of steps. Authors work in one resumed
  [PowerSpawn](https://powerspawn.com/) session each. Everything mechanical
  (relabelling, Borda tally, applying adopted edits word for word, checking that no row,
  ID or number was lost, opening every source locator) is code, so the facilitator
  cannot introduce errors. One git repository per run, one tag per step.
- **Bench.** One frozen test case, an answer key that you approve and authors never
  see, a scorecard with the same fields every time (coverage, claim support, errors
  carried and introduced, blind preference, cost, duration, your time), and a log with
  one row per measured output.
- **Recorder.** One self-contained `record.html` per run, in the Power tools design.
  Timeline as lanes (one per author, judge and you), the verbatim prompts and replies,
  the history of every row of the final document, and the scorecard. It reloads itself
  while a run is live and is the frozen audit record once it ends.

## A run, round by round

| Round | Who acts | What happens | Document |
|---|---|---|---|
| 0 Setup | code | one git repo per run; each author gets a folder with the inputs only | none |
| 1 Draft | each author | three authors from three vendors write the whole document, blind to each other | 3 drafts |
| 2 Rank | each author, code | code strips names and relabels the drafts; each author ranks all three; the Borda winner is the base | V0 |
| 3 Source check | judge, code, base author | code opens every cited source, a judge reads each claim against its line, unsupported rows go back once | V0r |
| 4 Proposals | the other authors | one round of whole-row proposals: add, edit, remove | ballot |
| 5 Vote | each author, code | one vote each; code applies adopted proposals word for word and checks nothing else changed | V1 |
| 6 Outside check | checker from an unused vendor | looks for regressions the vote let through | findings |
| 7 Approve, repair | each author, code | one repair vote; code applies it | V2 |
| 8 Handover | code, you | final document, open items for you, scorecard, frozen record | final |

## The Recorder

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/recorder-timeline-dark.png">
  <img alt="Recorder Timeline: one lane per author, judge and checker, step columns from setup to handover" src="docs/assets/recorder-timeline-light.png" width="100%">
</picture>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/recorder-record-dark.png">
  <img alt="Recorder Record: every turn by step, with the selected turn's prompt and reply verbatim" src="docs/assets/recorder-record-light.png" width="100%">
</picture>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/recorder-document-dark.png">
  <img alt="Recorder Document: versions V0 to V2 and the rows each changed" src="docs/assets/recorder-document-light.png" width="100%">
</picture>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/recorder-key-dark.png">
  <img alt="Recorder Scorecard against the answer key: 15 of 15 correct, and per version the rows each step fixed" src="docs/assets/recorder-key-light.png" width="100%">
</picture>
<p align="center"><sub>Captured from the Recorder of the bundled example run (fake spawner, so times and costs are zero): Timeline, Record, Document, and the Scorecard after <code>pcons score</code>.</sub></p>

## The procedure, in layers

| | Adds | Question it answers |
|---|---|---|
| **B0** | One author writes once | Baseline |
| **B1** | One author, one reviewer from another vendor, the author applies the review | Is the cheap alternative enough? |
| **B2** | A previous full run, imported | Already paid for |
| **L1** | 3–5 independent drafts, relabelled, blind Borda ranking | Does picking the best of several drafts beat B0 or B1? |
| **L2** | Every locator opened; unsupported claims go back once | Does a mechanical source check close most of the gap cheaply? |
| **L3** | Inventory, whole-unit proposals, one vote, applied by script | Does the vote add coverage without losing source fidelity? |
| **L4** | Outside check, approval vote, one repair | Does the outside check catch what the vote let through? |

Each layer is kept only if it improves coverage, claim support or errors by more than
it costs. Differences smaller than the measured judge noise count as no difference, and
ties go to the cheaper variant.

## Roadmap

| Release | You get |
|---|---|
| **0.1 Run and record** (released) | The whole procedure (L1 to L4) from one command, crash resume, preflight, and the Recorder with Timeline, Record, Document and Scorecard |
| **0.2 Bench and stop** (released) | Baselines with one author (B0, B1), `pcons stop`, answer keys with a canary, `pcons score`, `compare`, `decide`, the bench log, scores in the Recorder |
| 0.3 Measure the layers | Real runs on a real case: B0, B1 and L4 ×3 each, a keep or drop line for each layer, the answer to "is B1 enough?" |
| 0.4 Ask the owner | Questions and rulings, judge-read claim support, planted-defect fixture |
| 0.5 The loop | Second case, promotion of kept changes, real runs feeding the bench, MCP server |

## Part of Power Tools for AI agents

PowerConsensus is one of nine local-first tools for working with coding agents. Each works on its
own; together they cover the request, plan, work, talk, review and
agreement.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/power-tools-dark.svg">
  <img alt="How Power Tools for AI agents fit together: PowerFlow works out what you mean and guides the work from your words to the answer. PowerPlan holds the plan in PLAN.md and kicks it off to the Agent Board, in a PowerScroll notebook or standalone PowerBoard, and ticks flow back. PowerSpawn starts the agents and puts each one on the board. PowerChannel carries agent conversations, PowerRoadmap presents the plan as a Gantt chart, and PowerConsensus has agents agree on one document, and PowerGit is where you review what the agents changed." src="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/power-tools-light.svg" width="100%">
</picture>

| Tool | What it is | With PowerConsensus |
|---|---|---|
| <img src="https://raw.githubusercontent.com/CynaCons/PowerFlow/main/site/family/marks/flow.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerFlow">PowerFlow</a> | Helps your agent work out what you mean, and remember what it learns. [Website](https://cynacons.github.io/PowerFlow/) | — |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/marks/plan.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/powerplan">PowerPlan</a> | Your `PLAN.md` as an editor for you and an MCP API for your agents. [Website](https://cynacons.github.io/powerplan/) | — |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/marks/board.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerBoard">PowerBoard</a> | A task board for people and agents, in one editable HTML file. [Website](https://cynacons.github.io/PowerBoard/) | Each author's turn can appear on the Agent Board; the Recorder's timeline is its Lanes view on a time axis. |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/marks/spawn.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerSpawn">PowerSpawn</a> | Starts Claude, Codex, Gemini and other coding agents, and keeps a paper trail. [Website](https://powerspawn.com/) | Its authors and judges are PowerSpawn workers. PowerSpawn fans one agent out into many; PowerConsensus brings many back to one. |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/marks/channel.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerChannel">PowerChannel</a> | Named channels where the agents you have open talk to each other. [Website](https://cynacons.github.io/PowerChannel/) | Not used: authors must not talk to each other. |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/marks/scroll.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerScroll">PowerScroll</a> | A visual notebook in one HTML file, with an Agent Board and plan pages. [Website](https://cynacons.github.io/PowerScroll/) | Each turn can show on a notebook's Agent Board too. |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/marks/roadmap.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/powerroadmap">PowerRoadmap</a> | Calendar-true Gantt charts you can present, in one HTML file. [Website](https://cynacons.github.io/powerroadmap/) | — |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/marks/consensus.svg" width="22" height="22" alt=""><br>**PowerConsensus** | Agents from different vendors agree on one document, measured and recorded. [Website](https://cynacons.github.io/PowerConsensus/) | *This repository.* |
| <img src="https://raw.githubusercontent.com/CynaCons/PowerConsensus/main/site/family/marks/git.svg" width="22" height="22" alt=""><br><a href="https://github.com/CynaCons/PowerGit">PowerGit</a> | A desktop git client where your coding agents bring their work for your review. [Website](https://cynacons.github.io/PowerGit/) | — |

## License

MIT
