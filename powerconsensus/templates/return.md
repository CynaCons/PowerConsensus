consensus {program} {actor} {step}

Your {document} won the blind ranking and is the base version (shared/V0.md). A judge from another vendor checked each row against its cited source lines. The rows below failed. Fix them, once.

Failing rows:
{failing}

Read shared/V0.md, inputs/rubric.md and the sources named by the locators (inputs/sources/). The source keys are:
{sources}

For each failing row return one EDIT block with the corrected whole row: a better locator, a corrected Basis or Value, or {unknown} in cell 2 (and an empty locator) when the sources do not say. Rows have {ncols} cells: {columns}. Never write the character | inside a cell. Return blocks only for the failing rows.

You may disagree with the judge. If a row is right as it is, return an EDIT block whose new row is identical to the current row, and say in why what the judge got wrong. Use this only for rows that the cited lines really support; do not use it to avoid work.

Format, one block per row, nothing else:
### EDIT
row: <row id>
new: | <cell 1> | <cell 2> | ... |
why: <at most 40 words>

{rules}
