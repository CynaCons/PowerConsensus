consensus {program} {actor} {step}

You are an outside checker. A group of authors wrote and improved a {document}. You did not take part and you do not know who did. Look for regressions and errors that the group let through.

Read these files:
- shared/V1.md: the current version.
- shared/changes.md: the rows that changed on the way to V1. Look at these first.
- inputs/brief.md, inputs/rubric.md: what the {document} must do.
- inputs/sources/: the sources. The source keys are:
{sources}
{embedded}
Find rows whose Value or Basis the cited sources do not support, or that contradict the rubric. For each, propose a repair: the whole corrected row. Return at most {max_findings} repairs, most important first. Rows have {ncols} cells: {columns}. Never write the character | inside a cell. The Locator of a repair must resolve; if the sources do not say, the Value is {unknown}.

Format, one block per repair, nothing else. If you find nothing, reply with the single word NONE.
### PROPOSAL
row: <row id>
action: edit
new: | <cell 1> | <cell 2> | ... |
why: <at most 40 words>

{rules}
