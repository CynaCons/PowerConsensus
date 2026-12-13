<h1 align="center">PowerConsensus</h1>

<p align="center">
  <b>Many agents, one document, on the record.</b><br>
  Authors and judges from different vendors write, rank, check and vote their way to one document through PowerSpawn.<br>
  A test bench measures what each step of the procedure adds. The Recorder shows every run as a timeline, a verbatim record and an audit trail.
</p>

<p align="center">
  <img alt="Status: in design" src="https://img.shields.io/badge/status-in%20design-62700f">
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-14181A"></a>
</p>

<p align="center">
  <a href="https://cynacons.github.io/PowerConsensus/">Website</a> ·
  <a href="docs/DESIGN.md">Design</a> ·
  <a href="PLAN.md">Plan</a> ·
  <a href="AGENTS.md">AGENTS.md</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/run-vote-dark.png">
  <img alt="Round 5 of a sample run: three authors vote on three proposals, two are adopted and applied by code, the document gains row D6 and row D3 is edited" src="docs/assets/run-vote-light.png" width="100%">
</picture>
<p align="center"><sub>Round 5 of a sample run, from the <a href="https://cynacons.github.io/PowerConsensus/#run">interactive walkthrough</a> on the website. Sample data.</sub></p>

> **Status: in design.** There is nothing to install yet. The design is in
> [docs/DESIGN.md](docs/DESIGN.md) and the release plan in [PLAN.md](PLAN.md).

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
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/recorder-mock-dark.png">
  <img alt="Design mock of the Recorder: one lane per author, judge and you on a time axis, with the selected turn's prompt and reply below" src="docs/assets/recorder-mock-light.png" width="100%">
</picture>
<p align="center"><sub>Design mock with sample data. The Recorder ships in 0.1; this image will be replaced by a capture from a real run.</sub></p>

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
| 0.1 Run and record | A B1 run from one command; the Recorder with Timeline and Record |
| 0.2 Bench | Answer key, scorecards, bench log, the answer to "is B1 enough?"; Document and Scorecard views |
| 0.3 L1 and L2 | Independent drafts, blind ranking, source check |
| 0.4 L3 and L4 | Proposals, votes, mechanical apply, outside check; the full row-by-row audit trail |
| 0.5 The loop | Second case, promotion of kept changes, real runs feeding the bench, MCP server |

## Part of the Power tools

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/power-tools-dark.svg">
  <img alt="How the Power tools fit together" src="docs/assets/power-tools-light.svg" width="100%">
</picture>

PowerSpawn fans one agent out into many. PowerConsensus brings many back to one.
Its authors and judges are PowerSpawn workers, each turn can appear on the
[Agent Board](https://cynacons.github.io/PowerBoard/), and the Recorder's timeline is the
Board's Lanes view on a time axis.
[PowerPlan](https://cynacons.github.io/powerplan/) ·
[PowerBoard](https://cynacons.github.io/PowerBoard/) ·
[PowerSpawn](https://powerspawn.com/) ·
[PowerChannel](https://cynacons.github.io/PowerChannel/) ·
[PowerScroll](https://cynacons.github.io/PowerScroll/) ·
[PowerRoadmap](https://cynacons.github.io/powerroadmap/)

## License

MIT
