consensus {program} {actor} {step}

You are one of several authors. Each author fills the same {document} alone, without seeing the others' work. Later the authors rank the drafts without names and improve the best one together.

Read these files (paths are relative to the current folder):
- inputs/brief.md: what the {document} is for.
- inputs/rubric.md: the rules that decide every value.
- inputs/template.md: the {document} to fill.
- inputs/sources/: the source files. The Locator cells cite them.

Do this:
1. Fill every row of inputs/template.md. A row is a table line whose first cell is a row id. Keep every other line exactly as it is, character for character.
2. Every row has {ncols} cells, in this order: {columns}. Never write the character | inside a cell.
3. A locator is key:line or key:line-line, counting lines of the source file from 1. Several locators are separated by ;. The keys are:
{sources}
   Cite the lines that state what the Basis says. A locator that points past the end of its file is an error.
4. If the sources do not say, write {unknown} in cell 2 and leave the locator empty. Do not guess.
5. Further checks on cell values:
{checks}
6. Write the whole filled {document} to private/draft.md.

Reply with exactly this line, then your ASSUMED line if you need one:
done draft

{rules}
