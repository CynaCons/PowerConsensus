consensus {program} {actor} {step}

Your draft in private/draft.md has problems. A program checked it against inputs/template.md and the sources.

Findings (up to 40 are listed):
{findings}

Do this:
1. Open private/draft.md and inputs/template.md.
2. Rewrite the whole {document} to private/draft.md with every finding fixed. Keep the template's frame lines exactly. Every template row must appear exactly once and no other row. Every row has {ncols} cells: {columns}. Never write the character | inside a cell.
3. Locators are key:line or key:line-line (lines of the source file counted from 1, several separated by ;). Keys:
{sources}
4. If the sources do not say, write {unknown} in cell 2 and leave the locator empty.

Reply with exactly this line, then your ASSUMED line if you need one:
done fix

{rules}
