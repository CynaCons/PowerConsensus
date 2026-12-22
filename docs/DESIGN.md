# PowerConsensus — design (v2)

> Status: design, 2026-12-13. A sketch, then two reviews by Fable 5.2, the second
> a line-by-line check against the owner's recipe and against the PowerSpawn 1.16.2 code.
> Built since: v0.1.0 (runner, ledger, Recorder) and v0.2.0 (B0/B1, `pcons stop`, bench),
> both 2026-12-14. [PLAN.md](../PLAN.md) says what is done and what is next.
> Details of the private bench case are left out of this public copy.
>
> Not read for this draft, because they are on the owner's machine: the scripts
> `apply_cells.py`, `check_doc.py`, `record/update.py`, the procedure
> `skill-v7-draft.md`, and `references/research.md`. Everything said about them
> here comes from the recipe's description of them.

## 1. In one paragraph

PowerConsensus runs the multi-agent consensus workflow, measures what each part
of it adds, and records everything that happened. It has three parts. The
**runner** takes a procedure written as a list of steps and drives authors and
judges from different vendors through it with PowerSpawn, one resumed session
per author. The **bench** holds one frozen test case, an answer key the owner
approved, a fixed scorecard and a log, so that every change is judged by
numbers and not by preference. The **Recorder** is the visual record of a run:
who did what and when, the exact prompts and replies, and how each row of the
final document came to be.

PowerSpawn fans one agent out into many. PowerConsensus brings many back to one.

**First question to answer** (the recipe's own): would one author plus one
reviewer (B1) have done as well as the full procedure of the earlier run (B2), for less?

## 2. What you get, in order

> This was the plan before building started. 0.1 and 0.2 shipped the full procedure (L4) and
> the one-author baselines (B0, B1) first, so the release order changed: see [PLAN.md](../PLAN.md)
> for what is done and what comes next. The design below still describes the procedure.

| Release | You get | Done when |
|---|---|---|
| **0.1 Run and record** | A B1 run from one command, and the Recorder (Timeline and Record views) | A real B1 run on the first bench case finishes without you, and its `record.html` opens offline showing every turn, prompt and reply |
| **0.2 Bench** | Answer key, scorecards, bench log, the answer to the first question; Recorder gains Document and Scorecard views; the site goes up | B0 ×3, B1 ×3 and B2 are in `log.md` on one key version, with a one-page answer |
| **0.3 Layers L1 and L2** | Independent drafts, blind ranking, source check | L1 and L2 each have a scorecard and a keep/drop line in `log.md` |
| **0.4 Layers L3 and L4** | Proposals, votes, mechanical apply, outside check; the full row-by-row audit trail | L3 and L4 each have a scorecard and a keep/drop line; the procedure's end point is decided |
| **0.5 Loop** | Second case, promotion of kept changes, real runs feeding the bench, MCP server | One kept change has been promoted after holding on the second case |

Details per release are in section 13.

## 2a. A run, round by round

The site's walkthrough shows this with a sample run. A full run (L1 to L4) with
three authors:

| Round | Layer | Who acts | What happens | Document after |
|---|---|---|---|---|
| 0 Setup | all | code | run folder, one working folder per author with the inputs only, `status.md` | none |
| 1 Draft | L1 | each author, in parallel | each writes the whole document, blind to the others | three private drafts |
| 2 Rank | L1 | each author; code | code strips names and relabels the drafts X, Y, Z; each author ranks all three; Borda winner becomes the base | V0 |
| 3 Source check | L2 | code, one judge, the base author | code opens every cited source; a judge from another vendor reads each claim against its line; unsupported rows go back to the base author once | V0r |
| 4 Proposals | L3 | the other authors | they list what their drafts had that the base lacks and propose whole-row adds, edits and removals, one round | V0r + ballot |
| 5 Vote | L3 | each author; code | one vote per proposal; code applies adopted ones word for word (`apply_cells`) and checks nothing else changed (`check_doc`) | V1 |
| 6 Outside check | L4 | a checker from an unused vendor | reads V1 against the sources for regressions the vote let through | V1 + findings |
| 7 Approve and repair | L4 | each author; code | approve, or one repair vote; code applies the repair | V2 |
| 8 Handover | all | code; you | final document, open items for you, scorecard, frozen `record.html` | final |

A variant stops earlier: B1 is rounds 0 and 1 with one author, then a review and
a revision; L2 stops after round 3.

## 3. The recipe, line by line

"As asked" means the design follows the recipe. Departures are listed again in
section 14 so they can be vetoed in one place.

| Recipe | In this design | Status |
|---|---|---|
| Authors and judges from different vendors (Claude, Codex, Cursor, Gemini, Grok), checked with `verify_providers_availability` | §5, §7 | As asked |
| One resumed session per author | §7.3 | As asked |
| `terminate_agent` | §7.4 | **Does not exist in PowerSpawn 1.16.2.** Small PowerSpawn addition needed |
| Turn log with cost in `.powerspawn/IAC.md` | §5.1 | Departure: read from `result`, not from IAC.md |
| One git repository per run, one tag per step | §6 | As asked |
| `apply_cells.py`, `check_doc.py`, run their built-in tests once before use | §8 | As asked (ported, 0.4) |
| `record/update.py`: verbatim record and timeline from PowerSpawn's log | §9, §12 | Departure: replaced by the ledger and the Recorder |
| Run folder script: `status.md`, `inputs/`, `private/<author>/`, `shared/`, git; `record/` and `models.md` outside | §6 | As asked, with one departure: authors work in a folder of their own |
| Prompt templates with the fixed first line and the fixed rules | §7.2 | As asked |
| Status template: step, deadline, authors still in, check output, cost against budget | §7.2 | As asked |
| Two PowerSpawn behaviours to test first | §7.4 | One answered from code, one blocked on `terminate_agent` |
| Test case: the first bench case (a real, private analysis run), tag `inputs`; inputs copied and never edited | §10.1 | As asked |
| Answer key: required items from the 24 items (D01–D24), known errors, planted defects; approved by you; authors never see it | §10.2 | As asked |
| Nine metrics, fixed before the first measurement | §10.3 | As asked; three fields added |
| Cost in USD, estimated from turn time where the CLI reports none | §10.4 | As asked (v1 had dropped it; restored) |
| Blind preference: 3 judges from 3 vendors, against the named baseline | §10.3 | As asked |
| Baselines B0, B1, B2; B0 and B1 three times each with different models | §11.1 | As asked, with one departure: B1 continues the B0 run |
| Layers L1–L4, one at a time, each compared with the layer below | §11.2 | As asked, with one departure: a layer extends the run below it |
| "If L3 does not beat L2, the procedure ends at L2, plus L4's outside check" | §11.2 | As asked (v1 had no such end point; restored) |
| Bench log: one file `log.md`, one row per measured output | §10.5 | As asked |
| Iteration loop: one change, one-line hypothesis, twice if small, compare with previous best, keep or revert, promote after the second case, feed from real runs | §11.3 | As asked |
| Recorder: visual, coherent with the Power tools; record, timeline, audit | §12 | As asked; first version in 0.1 |
| A new Power tool: repository, page, "the full Power stuff" | §13, §15 | As asked |

## 4. Principles

1. **Judgment goes to agents, mechanics go to code.** Relabelling, tallying,
   applying edits, opening locators, comparing versions and writing the status
   are code. In an earlier run the facilitator made 3 script errors; here the
   facilitator is code and `check_doc` proves after each step that it changed
   nothing it was not told to.
2. **Bench before procedure.** No change to the procedure without a scorecard.
3. **One change at a time.**
4. **Simple wins ties.** If a difference cannot be told from noise, the cheaper
   variant stays.
5. **Everything is recorded once.** Every action is one line in the run's
   ledger; the status file, the record, the Recorder and the scorecard read
   from it.
6. **Unattended by default.** A run needs you only when an author asks a
   question. Nothing asks for a password or a confirmation.
7. **Same family.** Python package, single-file HTML, local files, like
   PowerSpawn, PowerPlan and PowerBoard.

## 5. Architecture

```
 you ── rulings ──┐
                  ▼
 pcons (CLI) ─▶ powerconsensus (Python)
                 ├─ runner        steps of a program; resumes from the ledger after a crash
                 ├─ kit           run folder, prompt templates, status.md, models.md
                 ├─ mechanics     relabel, Borda tally, apply_cells, check_doc, locators, row diff
                 ├─ ledger        events.jsonl ─▶ record/ and record.html (the Recorder)
                 ├─ bench         case, answer key, scorecards, log.md
                 └─ spawner
                      ├─ powerspawn ─▶ PowerSpawn server ─▶ Claude / Codex / Cursor / Gemini / Grok CLIs
                      └─ fake       ─▶ canned replies (tests, CI, Recorder demo)
```

### 5.1 How it talks to PowerSpawn

PowerConsensus starts its own PowerSpawn server as a subprocess and calls the
public tools: `spawn_*`, `resume`, `result`, `verify_providers_availability`.
These are the tools the earlier runs were driven with by hand.

- Each turn's full reply, cost, token usage, session id and turn number come
  from `result(agent_id)` and are written to the ledger at once. IAC.md is not
  used as the source: it keeps 200 entries and cuts a reply longer than 50 000
  characters to its first and last 25 000, so it is not verbatim.
- Per run, `POWERSPAWN_STATE_DIR` points into the run's facilitator folder, so
  PowerSpawn's own `sessions.json` and IAC.md are kept with the run.
- The **fake spawner** returns canned replies from a folder. It makes the
  runner, the ledger, scoring and the Recorder testable in CI, where no CLI is
  logged in, and gives the site a demo run.

### 5.2 Host

Runs happen on the owner's Windows machine, where the CLIs are logged in.
Three rules follow: `pathlib` and UTF-8 everywhere; every repository the tool
creates sets `core.autocrlf=false` (a line-ending rewrite would break
word-for-word apply and the input hashes); short ASCII run names.

## 6. Folders

Paths follow the recipe (`~temp` in the transcription is read as `~/temp/`).

```
~/temp/<date>_consensus-bench/          the bench
  case-a/
    inputs/                             frozen: brief, rubric, template, sources. Never edited.
    case.toml                           input hashes, row-ID scheme, baseline names
    key/                                answer key (key.md, approved.toml). Authors never see it.
    fixtures/                           copy of the approved text with the 5 planted defects (0.4)
    outputs/                            documents measured without a run (B2 = the approved text)
  scores/<run>/                         scorecard.md, scorecard.json, judge material
  rates.toml                            USD per minute per model, for estimated cost
  log.md                                one row per measured output

~/temp/<date>_<program>/                run folder: one git repository, one tag per step
  status.md  inputs/  shared/  private/<author>/

~/temp/<date>_<program>-facilitator/    outside the run folder, as in the recipe
  record/                               events.jsonl, prompts/, replies/, record.html
  models.md                             actor, vendor, exact model id, session id
  powerspawn/                           PowerSpawn's state for this run

%LOCALAPPDATA%\powerconsensus\work\<run>\<author>\     where an author actually works
  inputs/  shared/  status.md  private/
```

**Why authors do not work inside the run folder.** PowerSpawn starts the CLIs
with their permission checks off, and with the run folder as working directory
every other author's `private/` folder is one listing away. So each author gets
a plain working folder holding only what the step allows. Code copies files in
before a turn and copies `private/` back into the run folder after it, then
commits. The run folder still has exactly the recipe's layout, and the rule in
the prompt ("open only `inputs/`, `shared/`, `status.md` and your own private
folder") now describes everything the author can see without going looking.

This is separation by structure, not a sandbox: an agent that searches the disk
can still find other folders. Section 10.2 says what is done about the key.

## 7. Running a procedure

### 7.1 Steps

A **program** is a list of steps in a TOML file. A **variant** is a named
program (`B0-claude`, `B1-claude`, `L1`, `L3+single-vote`). A **run** is one
execution of a variant on a case.

| Step | Who | Writes | Used by |
|---|---|---|---|
| setup | code | run folder, working folders, status.md, models.md | all |
| draft | each author, in parallel | `private/<author>/draft.md` | all |
| review | one reviewer from another vendor | `private/<reviewer>/review.md` | B1 |
| revise | the draft's author (resumed) | `private/<author>/draft.md` | B1 |
| relabel | code | `shared/drafts/A.md` … with a label map kept in the facilitator folder | L1 |
| rank | each author | blind Borda ranking | L1 |
| base | code | `shared/V0.md`: the Borda winner | L1 |
| check | code, plus one judge | every locator of V0 opened; unsupported claims listed | L2 |
| return | the base author (resumed), once | `shared/V0r.md` | L2 |
| inventory | each other author | what their draft has that the base lacks | L3 |
| proposals | each author | whole-unit proposals, one round | L3 |
| ballot | each author | one vote | L3 |
| apply | code (`apply_cells`, `check_doc`) | `shared/V1.md` | L3 |
| outside check | a judge from a vendor not among the authors | check report | L4 |
| approval | each author | approve or repair | L4 |
| repair | code, after one repair vote | `shared/V2.md` | L4 |
| handover | code | final document, open items for you | all |

The mapping of layers to the procedure's sections (L1 §3–§5, L2 §10, L3 §6,
L4 §7–§8) is the recipe's; the step details must be checked against
`skill-v7-draft.md` when it is available.

### 7.2 Prompt templates and status

One template per step, as in the recipe (setup, draft, rank, proposals, ballot,
approval, repair), plus the four the baselines and layers need (review, revise,
return, inventory). Each holds:

- first line `consensus <program> <author> <step-id>`, which becomes the title
  of the turn's card on the devlog board;
- the task, the files to read, the file to write, the deadline;
- the fixed rules: devlog board rules switched off for the run; reply only
  `done <step>` or the text of a question; open only `inputs/`, `shared/`,
  `status.md` and your own private folder.

PowerSpawn normally puts the project's AGENTS.md in front of every prompt. It
is switched off for these workers (`POWERSPAWN_NO_AGENTS_CONTEXT=1`), so the
prompt in the record is exactly the prompt the worker got, and every vendor gets
the same one.

`status.md` is rewritten by code after every event: current step, deadline,
authors still in, the last check output, cost against the budget. The budget is
a cap on USD, turns and wall time; reaching any of them pauses the run.

A template is part of the variant. Changing one is a change like any other.

### 7.3 Sessions and questions

- Each author is one PowerSpawn worker, named `<run prefix>-<author>`, resumed
  for every later step with `resume`. It remembers its earlier turns.
- A PowerSpawn CLI worker is one process per turn: it exits when it has
  replied. Between steps nothing is running, so nothing has to be stopped.
- Each turn has a timeout taken from the step's deadline. PowerSpawn kills the
  whole process tree when it expires.
- Judges are always new sessions and never authors.
- A reply that is not `done <step>` is a question. The run pauses for that
  author, the question goes to `status.md` and to the Recorder in rust, and
  `pcons rule <run> "<answer>"` resumes it. The minutes between question and
  ruling are "your time".
- After a crash, `pcons resume <run>` reads the ledger and continues from the
  last finished step.

### 7.4 The two PowerSpawn behaviours the recipe says to test first

1. **Can a worker stopped with `terminate_agent` still be resumed?**
   PowerSpawn 1.16.2 has no `terminate_agent`. Its 17 tools are the ten
   `spawn_*`, `kickoff_plan`, `sync_plan`, `resume`, `list`, `result`,
   `wait_for_agents` and `verify_providers_availability`; the word "terminate"
   appears nowhere in the code. The only way to stop a running worker today is
   the per-turn timeout. If the local install has the tool, it is newer than the
   code read here.
   What is needed: a small PowerSpawn addition, `terminate_agent(agent_id)`,
   that kills the worker's process tree (the function exists in `proc.py`) and
   stores the session so `resume` still works. PowerConsensus needs it for one
   thing: `pcons stop <run>`, to end a turn you no longer want without waiting
   for its timeout. It does not block 0.1.
   Expected answer to the test, from the code: resumable for Claude and Gemini
   CLI (PowerSpawn chooses their session id before the start), uncertain for
   Codex, Cursor and Grok (the CLI reports the id during or after the run). To
   be run live on a throwaway worker once the tool exists.
2. **Does a resume turn open its own devlog card?** From the code: yes.
   `resume` carries `board` and `board_port` over from the first turn and has
   no `board_card` argument, so each turn makes a new card. That fits the
   recipe's title, which contains the step id: one card per author per step.
   To be confirmed live in 0.1.

## 8. Mechanics

All code, all with tests; `pcons selftest` runs them on the bench before first
use, as the recipe asks.

- **relabel**: random letters A–E; documents put through one table renderer and
  author names stripped first, so style gives away less.
- **borda**: tally of the rankings; the tie rule is written in the variant.
- **apply_cells** (port of the owner's script): applies adopted edits word for
  word, addressed by row ID, or refuses.
- **check_doc** (port): base against applied text: lost rows, lost IDs and
  numbers, changes nobody adopted. Run after every code step that writes a
  document.
- **locators**: opens every `path:line` locator and extracts the cited lines
  for the judge. A locator that does not resolve fails without a judge.
- **row diff**: compares two document versions by row ID and records each row
  added, edited or removed. This is what the audit trail is built from.

Row IDs are the template's own (D01, D02, …). Code checks at the base step
that every row has one.

## 9. The ledger

`record/events.jsonl`: one JSON line per action, appended by the runner only.

```json
{"seq":41,"t":"2026-12-14T09:02:11Z","run":"2026-12-14_a-B1-claude",
 "step":"draft","kind":"turn.start","actor":"author-a","cause":38, …}
```

`seq` gives the order (parallel turns end in the same second). `cause` is the
`seq` of the event this one follows from; the audit trail is a walk along it.

| Kind | Carries |
|---|---|
| `run.start`, `run.end` | case, input hashes, variant, template hashes, PowerSpawn version |
| `step.start`, `step.end` | step, git tag |
| `turn.start` | actor, vendor, exact model id, agent id, session id, prompt file |
| `turn.end` | ok or error, reply file, duration, cost reported, token usage |
| `doc.version` | version name, file, row count |
| `row.change` | row ID, added / edited / removed, before and after text |
| `rank`, `proposal`, `vote`, `tally`, `apply`, `refuse` | as cast; the reason when refused |
| `check` | tool, findings by row ID |
| `question`, `ruling` | text, minutes |
| `score` | measured output, scorecard file, key version |
| `fault` | timeout, budget reached, canary hit, hash mismatch |

**Verbatim** means the text sent and the text returned: the prompt file is what
was handed to PowerSpawn, the reply file is the full `result` text. Each file's
hash is in its event.

## 10. The bench

### 10.1 Test case

The first bench case is a real, earlier analysis run, kept private and outside this
repository. Its git tag `inputs` holds the brief, the rubric, the template and the
source tree, frozen at one commit. `pcons case
freeze` copies it into `case-a/inputs/` and records a hash per file. Every
run checks the hashes at start and refuses on a mismatch.

A second case of a different kind (a table-heavy list from another real run) is
added before any change goes into the procedure (0.5).

### 10.2 Answer key

Built once, approved by you with `pcons key approve`, kept in `case-a/key/`.

- **Required items**: one line each with its source locator. `pcons key draft`
  starts from the 24 items (D01–D24) of the approved text, marks the items the mechanical check
  or the blind judges showed to be unsupported, and lists what the judges said
  was missing. You remove, add and approve.
- **Known errors**: one line each, what is wrong and the locator that shows it:
  the 4 rows whose cited line does not state the fact
  (`shared/phase3/mechanical-check.md`) and the defects the blind judges listed
  (`shared/phase3/blind-judge-*.md`).
- **Planted defects** (optional, 0.4): 5 false statements written into a copy
  of the approved text, each contradicted by a named source line. The copy lives in
  `fixtures/`; it tests the checker (L2), the outside check (L4) and the B1
  reviewer.

Each key has a version. A scorecard carries the key version it was scored on,
and two scorecards are compared only on the same version. When the key grows
(section 11.3, step 6), `pcons rescore` brings the stored outputs up to it.

**Keeping the key from authors.** Three things, none of which needs you:

1. The key is never copied into a run folder or a working folder, and
   scorecards in `log.md` hold counts and item numbers, not item text.
2. The prompt rule limits what an author may open.
3. The key carries a marker string and its own item numbers (`K-017`). After
   every author turn, code searches the reply and the files written for both.
   A hit is a `fault`, the run is marked contaminated in `log.md` and left out
   of comparisons.

This detects a key that was used. It does not prevent a key from being read:
the CLIs run with permissions off. If a canary ever fires, the next step is to
run authors where the rest of the disk does not exist (a container or WSL).
The same holds for the earlier run folders, which contain the approved text.

### 10.3 Scorecard

One scorecard per **measured output**: a run's final document, a tagged
intermediate version of a run, or an imported document such as the approved text.
Same fields every time. The first nine are the recipe's.

| Field | How it is measured |
|---|---|
| Coverage | required items present / required items. A new judge session matches each item and quotes the passage; code checks the quote is in the output |
| Claim support | locators that state their claim / locators checked. Code opens every locator; a judge reads the claim and the cited lines |
| Known errors carried | known errors still in the output, with the quoted passage |
| Errors introduced | new unsupported or wrong statements, by origin: author draft, adopted proposal, facilitator applying the text (`check_doc` findings) |
| Blind preference | rubric criteria and overall, against the named baseline. 3 judges from 3 vendors, each pair shown in both orders; a verdict that flips with the order is a tie |
| Open items | items left for you to decide |
| Cost | USD (section 10.4) |
| Duration | wall time from first spawn to handover |
| Your time | minutes between questions and rulings |
| *Turns* | agent turns used (added: always known, comparable across vendors) |
| *Size* | rows and words (added: shows when "better" only means "longer") |
| *Planted defects caught* | caught / planted, when run on the fixture (added, 0.4) |

`pcons score` prepares the judge's material, starts the judge sessions,
collects the answers and writes `scorecard.md`. Judges are pinned to exact
model ids. The coverage and claim-support judge for a single-author output
comes from a different vendor than the author.

**Judge noise.** The first output scored is scored twice. The number of item
verdicts that differ between the two scorings is printed on every comparison:
a difference smaller than that is not a difference.

### 10.4 Cost

The recipe's rule: USD from PowerSpawn, estimated from turn time where the CLI
reports none. Read from the PowerSpawn providers: the Claude and Grok CLIs
report USD; Codex reports tokens only; Cursor and Gemini CLI report neither.

- Reported cost is used as is.
- Otherwise cost = turn minutes × the model's rate in `rates.toml`. A rate
  starts as the median USD per minute of the bench's reported turns and can be
  set by hand.
- An estimated amount is always shown with `~`, and a total says how much of it
  is estimated: `$6.10 (~$2.40 estimated)`.

Token usage is kept in the ledger where a CLI gives it, so a rate can be
checked later.

### 10.5 Bench log

`log.md`, one row per measured output, columns as in the recipe: date, case,
variant, coverage, claim support, errors introduced (author, proposal,
facilitator), blind vs baseline, cost, duration, your time. Decisions are rows
too: the hypothesis in one line, then keep or revert with the reason. Rows are
appended by `pcons score` and `pcons decide`; the numbers behind a row are in
`scores/<run>/scorecard.json`.

## 11. Baselines, layers, loop

### 11.1 Baselines

- **B0**: one strong model writes the document once from the inputs and the
  template. Three runs with three different author models (`B0-claude`,
  `B0-codex`, …).
- **B1**: the B0 author writes; a model from another vendor reviews against the
  sources; the first author applies the review. Run as a continuation of each
  B0 run (two more turns in the same session), so three runs give three B0
  outputs and three B1 outputs, and B1 minus B0 is exactly what the review
  added.
- **B2**: the approved text from the earlier run, imported with `pcons import` and scored
  once. Already paid for.

**Reading the first answer.** The key starts from the approved text, so B2's coverage
is close to full and it carries the known errors by construction. Two metrics
do not depend on the key: claim support and blind preference. The answer is
therefore read as: how much of the key B1 covers, how B1's claim support and
error counts compare with B2's, which document three blind judges prefer, and
what each cost in USD, turns and your time.

| Result | Reading |
|---|---|
| Every B1 is level with B2 or better, within judge noise | On this case the the earlier run procedure added nothing measurable over B1. Build a layer only against a weakness B1 shows |
| B2 is better than the best B1 by more than judge noise | The procedure adds something. Build L1 to L4 to find which layer |
| Mixed | Build L1 and L2, the cheap ones, and look again |

Limits to state with the answer: B2 is one run, of procedure v6, and it
included your rulings.

### 11.2 Layers

| Layer | Adds | Question |
|---|---|---|
| L1 | 3–5 independent drafts, relabelled; blind Borda ranking; base V0 | Does picking the best of several drafts beat B0 or B1? |
| L2 | every locator of V0 opened; unsupported claims back to the base author once | Does a mechanical source check close most of the gap cheaply? |
| L3 | inventory, one round of whole-unit proposals, one vote, applied by script | Does the vote add coverage without losing source fidelity? |
| L4 | outside check, approval vote, one repair vote | Does the outside check catch regressions the vote let through, and does the repair fix them? |

Per layer, as in the recipe: write that layer's prompts only; run it on the
bench case; score it with its own cost and duration; compare L1 with B0 and B1
and each later layer with the one below; write one line in `log.md` before
building the next. **Keep a layer only if it improves coverage, claim support
or errors by more than it costs.** If L3 does not beat L2, the procedure ends
at L2 plus L4's outside check (variant `L2+outside-check`).

Each layer ends in a document version at a git tag (V0, V0r, V1, V2). A new
layer is run as an extension of the run below it (`pcons run L2 --extend
<L1 run>`) and each tagged version is scored. L2 minus L1 is then the effect of
the source check on that same base, at the cost of the new steps only.

### 11.3 The iteration loop

```
pcons run <variant> [--extend <run>]
pcons score <run> [--version V1]
pcons compare <a> <b>                   items gained and lost, judge noise, cost / turns / time
pcons decide keep|revert "<hypothesis>" --because "…"
pcons promote <variant>                 refuses unless the change also held on the second case
pcons import <document or run>          B2, and later every real run
```

1. One change. The hypothesis in one line: what changes, which metrics should
   move, by how much.
2. Same bench, same inputs. Twice if the change is small.
3. `compare` against the previous best variant. It lists the key items gained
   and lost (`+2: K-017, K-031; −0`), not averages.
4. Keep a change only if it moves its metric without making another worse by
   more than it gains. A difference inside judge noise, or inside the spread of
   two runs, counts as no difference and the simpler variant stays.
5. Promote: a dated entry in the procedure's change record (v7 §14), only after
   the change also holds on the second case.
6. After each real run, its scorecard joins `log.md`, and any new failure it
   shows (a dropped row, a leaked vote, a wrong locator) becomes a known error
   or a planted defect in the key.

## 12. The Recorder

One HTML file per run, `record/record.html`, in the family design. It is a view
of the ledger and the files the ledger points to, embedded in the page, so the
file opens offline and can be archived or sent as the audit record of the run.

The Agent Board shows who is working now. The Recorder shows what happened in
one run, from first spawn to handover.

### 12.1 Layout

A header band, then four views as tabs.

**Header.** Run name in mono; case and variant; a state chip (*running*,
*waiting for you*, *done*, *fault*); four totals: turns, wall time, cost (with
`~` when part is estimated), your time. The family theme switch (Auto, Light,
Dark) on the right.

**1. Timeline** (0.1). The Agent Board's Lanes view turned into a time axis.

- One lane per actor, top to bottom: Facilitator (code), each author, the
  reviewer or judges, You.
- Time runs left to right. Steps are vertical bands with the step name and its
  git tag in mono at the top.
- A turn is a bar in its actor's lane: length is duration; inside, the step id
  and the duration; at its right end, the cost.
- Code steps (relabel, tally, apply, check) are ticks on the Facilitator lane.
- A question is a rust marker on the author's lane, joined to the You lane; the
  ruling closes it, and the stretch between them is hatched: that is your time.
- A fault (timeout, refused apply, check finding, canary hit) is a rust marker
  on the lane where it happened.
- "Fit" and "Compress idle time" buttons; idle gaps collapse to a thin break
  mark, so a run with a two-hour wait for a ruling stays readable.
- Click a bar: a side panel opens with the turn's model id, session, cost, the
  files it wrote, and its prompt and reply. Left and right arrow keys move
  between turns. Click a step band: the Record view opens at that step.

**2. Record** (0.1). The verbatim record.

- Left: the steps, each with its turns.
- Right: the prompt and the reply of the selected turn, in mono, each with its
  file name, hash and a copy button. Raw by default, a toggle for rendered
  Markdown.
- A step with several authors shows their replies in columns side by side.
- Search across all prompts and replies.

**3. Document** (0.2; the audit trail, completed in 0.4).

- The document's table at a chosen version (V0, V0r, V1, V2: the git tags). A
  mark in the gutter of each row changed at that version.
- Click a row for its history, newest first: each change with a word-level
  before and after, and what caused it. In 0.2 the cause is a turn (B1: the
  revise turn, linked to the review it answered). In 0.4 a cause can be a
  proposal, shown with its author, the ballots as cast, the tally and the
  apply, followed by the check and locator verdicts on that row.
- Every cause links to its turn in the Record view.

**4. Scorecard** (0.2). The run's scorecards, one column per measured version,
next to the baselines; items gained and lost against the previous version.
Counts and item numbers only: key text stays in the bench.

### 12.2 Live and replay

There is one file and one page for both.

- **Live.** The runner rewrites `record.html` after every event. While the run
  is open the page reloads itself every few seconds and keeps the selected
  view, turn and scroll position in the address. A running turn's bar grows,
  and its leading edge pulses; nothing rotates, as on the Agent Board.
- **Replay.** Once the run has ended the page stops reloading. The same file is
  the frozen record. Nothing needs a server at any point.

`pcons record <run>` rebuilds the file from the ledger at any time, so a run
made before a Recorder feature existed opens in the newer Recorder.

### 12.3 Look

- Family tokens: ground TINT `#EEF1F0`, text INK `#14181A`, hairlines RULE
  `#C3CBC9`; in dark the ground is INK and text and rules take the family's
  dark values. Recursive for titles and mono, Inter for text, inlined in the
  file.
- Each view sits in a frame like the app's diagrams: title band, hairline, mono
  badge (run, step, tag).
- Lane colours are the Agent Board's lane palette, which leaves out orange so
  that nothing is mistaken for a fault.
- The tool hue marks the chrome only: active tab, step labels, links.
- **Rust `#B4552D` marks only what needs you and faults**: questions waiting,
  the *waiting for you* chip, timeouts, refused applies, check findings, canary
  hits. A finished ruling goes back to ink.
- Both themes are rendered and checked before each release.

### 12.4 Shipping order

| Release | Recorder |
|---|---|
| 0.1 | Header, Timeline, Record; live by reload; built first against a fake-spawner run so it exists before the first real run |
| 0.2 | Document view (versions, row history with turn causes), Scorecard view |
| 0.3 | Ranking shown on the Timeline (relabel map, Borda tally); bench page over `log.md` |
| 0.4 | Row history with proposals, ballots, apply and checks |

## 13. Releases

**0.1 Run and record**
- Repository `CynaCons/PowerConsensus` with README, AGENTS.md (Part 1 using it,
  Part 2 working on it), CLAUDE.md shim, PLAN.md, a small synthetic example
  case.
- Kit: run folder script, templates for setup, draft, review and revise,
  status.md, models.md. Spawner (powerspawn, fake). Programs B0 and B1.
- Ledger, row diff, `pcons record`, Recorder with Timeline and Record.
- Live checks: one card per turn on the devlog board; resume after a timeout.
- Done when: a real B1 run on the first bench case finishes without you, and its
  `record.html` opens offline showing every turn, prompt and reply; CI is green
  on the fake spawner.

**0.2 Bench**
- `pcons case freeze`, `pcons key draft` and `approve`, `pcons import`,
  `pcons score` (coverage, claim support, known errors, blind preference, open
  items, cost, duration, your time, turns, size), judge noise, `pcons compare`,
  `pcons decide`, `log.md`, canary scan.
- Recorder: Document and Scorecard views.
- Site in the family design, with screenshots of the Recorder taken from real
  runs.
- Done when: B0 ×3, B1 ×3 and B2 are in `log.md` on one key version, and a
  one-page answer to the first question exists.

**0.3 Layers L1 and L2** (in the order section 11.1's reading suggests)
- Templates rank and return; relabel, Borda, base, locator check; `--extend`;
  per-version scoring.
- Done when: L1 and L2 each have a scorecard and a keep/drop line in `log.md`.

**0.4 Layers L3 and L4**
- `apply_cells` and `check_doc` ported with their tests; templates inventory,
  proposals, ballot, approval, repair; outside check; planted-defect fixture;
  errors introduced split by origin.
- `terminate_agent` in PowerSpawn and `pcons stop`, with the recipe's resume
  test.
- Done when: L3 and L4 each have a scorecard and a keep/drop line, and `log.md`
  states where the procedure ends.

**0.5 Loop**
- Second case; `pcons promote`; real runs imported; `pcons rescore`; MCP server
  so a coordinator agent can start and follow runs.
- Done when: one kept change has been promoted after holding on the second
  case.

## 14. Decisions you may want to veto

Departures from the recipe first, then choices the recipe leaves open.

1. **Authors work in a folder of their own**, not inside the run folder; code
   copies files in and out. Reason: with permissions off, the other authors'
   drafts would otherwise be one listing away.
2. **Turn data comes from PowerSpawn's `result`, not IAC.md**, and the ledger
   replaces `record/update.py`. Reason: IAC.md shortens long replies and keeps
   200 entries.
3. **B1 continues the B0 run.** Reason: three runs instead of six, and the
   review's effect is measured on the same draft.
4. **A layer extends the run below it** and each tagged version is scored.
   Reason: one run instead of four, and layers are compared on the same base.
5. **Three scorecard fields added** to the recipe's nine: turns, size, planted
   defects caught. Reason: turns are known for every vendor; size exposes
   padding.
6. **The first output is scored twice** to measure judge noise. Reason: without
   it, a two-item difference cannot be told from the judge changing its mind.
   Cost: one extra scoring.
7. **The key is a plain folder with a canary check**, not encrypted. Reason: an
   encrypted key needs a typed passphrase at every scoring, and runs should not
   wait for you. Veto this if you want prevention over detection.
8. **One devlog card per turn**, as PowerSpawn does today, not one per author.
9. **`terminate_agent` is added to PowerSpawn in 0.4**, not before. Reason:
   nothing runs between steps, and a timeout covers a stuck turn.
   *(Overtaken: PowerSpawn 1.17.0 added it, and `pcons stop` uses it since 0.2.0.)*
10. **Tool hue olive** (`#62700f`, lighter in dark) and command name `pcons`.
    The other hues are teal, green, violet, amber, blue, rose and PowerGit's deep blue.

## 15. Repository, site, family

- `CynaCons/PowerConsensus`: `powerconsensus/` (package), `recorder/` (the page
  template), `templates/`, `programs/`, `tests/`, `site/`, and the documents
  listed in 0.1. The bench is not in the repository: the case sources and the
  key stay on the owner's machine.
- Site: family components, `data-tool="consensus"`, screenshots from the
  running Recorder in light and dark, framed with title band, hairline and
  badge. Mark: three dots converging into one, the mirror of PowerSpawn's.
- A new tool means adding its hue, mark and family-bar entry to `site/family/`
  and copying that folder to every other Power tools repository (nine tools
  since PowerFlow joined on 2026-12-22; PowerGit's copy is `website/public/family/`).
- PowerSpawn: authors and judges are its workers; `board_port` puts each turn
  on the devlog board. PowerPlan: the tool's own PLAN.md. PowerChannel: not
  used, because authors must not talk to each other.

## 16. Risks

| Risk | Handling |
|---|---|
| An author reads the key or an earlier output | §10.2: structure, canary, contaminated runs left out; container if a canary fires |
| A decision made on noise | Judge noise measured first; items gained and lost shown; ties go to the simpler variant |
| The procedure fitted to one case | Nothing is promoted before it holds on the second case |
| A vendor updates a judge model | Model ids pinned and written on the scorecard; a change means rescoring |
| A CLI changes its flags or output | Spawner interface, fake spawner in CI, a short live check before each release |
| Cursor resume was written from documentation and never run live | Live check before Cursor is used as an author |
| Estimated cost is far off | Shown with `~` and its share of the total; turns and time always shown |
| A turn hangs | Per-turn timeout; `fault` in the ledger and the Recorder; one retry, recorded |

## 17. Open questions

1. **Folder access.** The three scripts, `skill-v7-draft.md` and
   `references/research.md` have to be read from your machine before 0.3. Until
   then the step details and the research basis are taken from the recipe alone.
2. **Models.** Which three author models for B0 and B1, and which reviewer
   vendor for each?
3. ~~**`terminate_agent`.**~~ Answered: added to PowerSpawn in 1.17.0.
4. **Budget.** A cap per run (USD, turns, hours), and for the first answer as a
   whole.
5. ~~**Hue and mark.**~~ Answered: olive and "three dots into one" are on the family sites.
