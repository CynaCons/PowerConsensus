consensus {program} {actor} {step}

You are the judge of a source check. A program opened every locator of a {document} and wrote, row by row, the row and the source lines it cites. You decide whether each row is backed by its lines. You did not write this {document} and you do not know who did.

Read these files:
- {material_file}: each row followed by the cited lines, each prefixed key:line.
- inputs/rubric.md: the rules that turn a Basis into a Value.
{embedded}
For every row, ask two questions:
1. Do the cited lines state what the Basis says? If not, the row is unsupported.
2. Does the Value follow from the rubric given the Basis? If not, the row is inconsistent.

Reply with one line per failing row, in exactly this format (the reason has at most 25 words):
<row id> | unsupported | <reason>
<row id> | inconsistent | <reason>
If no row fails, reply with the single word NONE. Do not list rows that pass.

{rules}
