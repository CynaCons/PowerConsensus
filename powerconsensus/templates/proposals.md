consensus {program} {actor} {step}

The base {document} is shared/V0r.md. You wrote your own draft, private/draft.md. Compare them row by row. Propose changes to the base that your draft supports and the sources back. Propose at most {max_proposals} whole-row changes, most important first. Everybody else does the same; the authors then vote on every proposal.

Read these files:
- shared/V0r.md: the base.
- private/draft.md: your draft.
- inputs/brief.md, inputs/rubric.md, inputs/sources/: what decides a value. The source keys are:
{sources}

Rules for a proposal:
- It replaces a whole row. Rows have {ncols} cells: {columns}. Never write the character | inside a cell.
- action is edit (the row exists in the base and new has the same id), add (a row id that is new and matches the pattern {row_id}; it goes after the last row of its group) or remove (the row exists; give no new line).
- Only propose a change you can support from the sources. The Locator must resolve. If the sources do not say, the Value is {unknown}.
- Do not propose a change that leaves the row as it is.

Format, one block per proposal, nothing else (reply NONE if you have no proposal):
### PROPOSAL
row: <row id>
action: edit
new: | <cell 1> | <cell 2> | ... |
why: <at most 40 words>

{rules}
