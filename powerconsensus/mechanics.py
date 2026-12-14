"""Pure functions for the document model: parse, render, validate, relabel, tally, apply, check, diff.

A document is one Markdown file. A row is a table line whose first cell matches the case's row id
pattern; every other line is a frame line and is never changed after the template. Nothing here
touches the disk or an agent: the facilitator is code, and this is the code that must be right.
"""
from __future__ import annotations

import random
import re
import string
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------------------------
# The document model


@dataclass
class Row:
    id: str
    cells: list

    def render(self) -> str:
        return "| " + " | ".join(self.cells) + " |"


@dataclass
class Doc:
    items: list = field(default_factory=list)  # str (frame line) or Row

    @property
    def rows(self) -> list:
        return [i for i in self.items if isinstance(i, Row)]

    @property
    def ids(self) -> list:
        return [r.id for r in self.rows]

    @property
    def frame(self) -> list:
        return [i.rstrip() for i in self.items if isinstance(i, str)]

    def get(self, row_id: str):
        for r in self.rows:
            if r.id == row_id:
                return r
        return None

    def copy(self) -> "Doc":
        return Doc([Row(i.id, list(i.cells)) if isinstance(i, Row) else i for i in self.items])


@dataclass
class Spec:
    """What mechanics needs to know about a case."""
    row_id: str
    ncols: int
    unknown: str = "?"
    locator_col: int = 0  # 1-based; 0 = no locator column
    validators: list = field(default_factory=list)  # (rows regex, column 1-based, pattern regex)

    @property
    def id_re(self):
        return re.compile(self.row_id)


@dataclass
class Finding:
    row: str  # row id, or "" for the document as a whole
    kind: str
    message: str

    def text(self) -> str:
        return f"{self.row}: {self.message}" if self.row else self.message


def split_cells(line: str) -> list:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def parse_doc(text: str, row_id: str) -> Doc:
    pat = re.compile(row_id)
    items: list = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.strip().startswith("|"):
            cells = split_cells(line)
            if cells and pat.match(cells[0]):
                items.append(Row(cells[0], cells))
                continue
        items.append(line)
    while items and isinstance(items[-1], str) and items[-1].strip() == "":
        items.pop()
    return Doc(items)


def render_doc(doc: Doc) -> str:
    out = [i.render() if isinstance(i, Row) else i.rstrip() for i in doc.items]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------------------------
# Locators

_LOC = re.compile(r"^([A-Za-z0-9_.\-]+):(\d+)(?:-(\d+))?$")


@dataclass
class Cite:
    key: str
    start: int
    end: int
    lines: list  # the cited lines, without prefix


def resolve_locators(cell: str, sources: dict):
    """-> (cites, errors). A locator is key:line or key:line-line, several separated by ';'.

    It resolves when the key exists and the lines exist (1-based, inclusive)."""
    cites: list = []
    errors: list = []
    parts = [p.strip().strip("`").strip() for p in re.split(r"[;,]", cell) if p.strip().strip("`").strip()]
    if not parts:
        return cites, ["no locator"]
    for part in parts:
        m = _LOC.match(part)
        if not m:
            errors.append(f"not a locator: {part!r}")
            continue
        key, a, b = m.group(1), int(m.group(2)), m.group(3)
        end = int(b) if b else a
        if key not in sources:
            errors.append(f"unknown source key {key!r} in {part!r}")
            continue
        n = len(sources[key])
        if a < 1 or end < a:
            errors.append(f"bad line range in {part!r}")
        elif end > n:
            errors.append(f"{part!r} is past the end of {key} ({n} lines)")
        else:
            cites.append(Cite(key, a, end, sources[key][a - 1:end]))
    return cites, errors


def cite_text(cites: list) -> str:
    out = []
    for c in cites:
        for i, line in enumerate(c.lines):
            out.append(f"{c.key}:{c.start + i}  {line}")
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------
# Validation


def validate_row(row: Row, spec: Spec, sources: dict) -> list:
    out: list = []
    if len(row.cells) != spec.ncols:
        out.append(Finding(row.id, "cells", f"has {len(row.cells)} cells, expected {spec.ncols}"))
        return out
    for rows_re, col, pattern in spec.validators:
        if re.search(rows_re, row.id) and not re.search(pattern, row.cells[col - 1]):
            out.append(Finding(row.id, "validator",
                               f"cell {col} is {row.cells[col - 1]!r}, must match {pattern}"))
    if spec.locator_col and len(row.cells) > 1 and row.cells[1] != spec.unknown:
        _, errs = resolve_locators(row.cells[spec.locator_col - 1], sources)
        for e in errs:
            out.append(Finding(row.id, "locator", f"cell {spec.locator_col}: {e}"))
    return out


def validate_doc(doc: Doc, template: Doc, spec: Spec, sources: dict) -> list:
    out: list = []
    seen: dict = {}
    for r in doc.rows:
        seen[r.id] = seen.get(r.id, 0) + 1
    for rid in template.ids:
        if rid not in seen:
            out.append(Finding(rid, "missing", "row is missing"))
        elif seen[rid] > 1:
            out.append(Finding(rid, "duplicate", f"row appears {seen[rid]} times"))
    tids = set(template.ids)
    for rid in seen:
        if rid not in tids:
            out.append(Finding(rid, "extra", "row id is not in the template"))
    done: set = set()
    for r in doc.rows:
        if r.id in tids and r.id not in done:
            done.add(r.id)
            out.extend(validate_row(r, spec, sources))
    tf, df = template.frame, doc.frame
    if tf != df:
        n = next((i for i in range(min(len(tf), len(df))) if tf[i] != df[i]), min(len(tf), len(df)))
        want = tf[n] if n < len(tf) else "(end)"
        got = df[n] if n < len(df) else "(end)"
        out.append(Finding("", "frame", f"frame line {n + 1} changed: expected {want!r}, found {got!r}"))
    return out


def repair_doc(doc: Doc, template: Doc, spec: Spec, sources: dict):
    """Code repair of a draft that is still invalid after the fix turn.

    A missing row, or one with the wrong number of cells, becomes the template row with the
    unknown value. A row whose value fails a validator keeps its other cells and gets the unknown
    value. A row whose only problem is a locator that does not resolve is kept as written: the
    source check fails it later, so it is not counted as repaired. Unknown and duplicate rows are
    dropped, frame lines come from the template.
    -> (repaired doc, list of repaired row ids)."""
    first: dict = {}
    for r in doc.rows:
        first.setdefault(r.id, r)
    repaired: list = []
    items: list = []
    for it in template.items:
        if isinstance(it, str):
            items.append(it)
            continue
        cur = first.get(it.id)
        finds = validate_row(cur, spec, sources) if cur is not None else []
        kinds = {f.kind for f in finds}
        if cur is None or "cells" in kinds:
            items.append(unknown_row(it, spec))
            repaired.append(it.id)
        elif "validator" in kinds:
            cells = list(cur.cells)
            cells[1] = spec.unknown
            items.append(Row(cur.id, cells))
            repaired.append(it.id)
        else:
            items.append(Row(cur.id, list(cur.cells)))
    tids = set(template.ids)
    extra = [rid for rid in dict.fromkeys(doc.ids) if rid not in tids]
    dupes = [rid for rid in dict.fromkeys(doc.ids) if rid in tids and doc.ids.count(rid) > 1]
    for rid in extra + dupes:
        if rid not in repaired:
            repaired.append(rid)
    return Doc(items), repaired


def unknown_row(template_row: Row, spec: Spec) -> Row:
    cells = list(template_row.cells)
    cells[1] = spec.unknown
    return Row(template_row.id, cells)


# ---------------------------------------------------------------------------------------------
# Relabel and Borda


def relabel(drafts: dict, seed) -> tuple:
    """Blind labels. drafts: author -> Doc. -> (labels: letter -> author, texts: letter -> text).

    Every draft goes through the one table renderer, so style gives away less."""
    authors = sorted(drafts)
    random.Random(f"{seed}:relabel").shuffle(authors)
    labels = {string.ascii_uppercase[i]: a for i, a in enumerate(authors)}
    texts = {letter: render_doc(drafts[a]) for letter, a in labels.items()}
    return labels, texts


def borda(rankings: dict, labels: list, seed) -> dict:
    """rankings: voter -> ordered list of labels (a permutation of `labels`).

    n-1 points for first place down to 0. Ties: fewer last places, then seeded random order."""
    labels = sorted(labels)
    n = len(labels)
    points = {l: 0 for l in labels}
    last = {l: 0 for l in labels}
    for voter, rank in rankings.items():
        if sorted(rank) != labels:
            raise ValueError(f"ranking of {voter} is not a permutation of {labels}")
        for pos, l in enumerate(rank):
            points[l] += n - 1 - pos
        last[rank[-1]] += 1
    order_rng = random.Random(f"{seed}:borda")
    tie = labels[:]
    order_rng.shuffle(tie)
    pos = {l: i for i, l in enumerate(tie)}
    order = sorted(labels, key=lambda l: (-points[l], last[l], pos[l]))
    return {"points": points, "last": last, "order": order, "winner": order[0] if order else None}


# ---------------------------------------------------------------------------------------------
# Reply parsing


@dataclass
class Block:
    kind: str  # PROPOSAL | EDIT
    row: str = ""
    action: str = ""
    new: str = ""
    why: str = ""

    @property
    def new_cells(self):
        return split_cells(self.new) if self.new.strip().startswith("|") else None


_BLOCK_HEAD = re.compile(r"^\s*#{3}\s*(PROPOSAL|EDIT)\s*$", re.I)
_BLOCK_KEY = re.compile(r"^\s*(row|action|new|why)\s*:\s*(.*)$", re.I)


def parse_blocks(text: str) -> list:
    """The only accepted format for proposals and edits; anything else in the reply is ignored."""
    blocks: list = []
    cur = None
    for line in text.replace("\r\n", "\n").split("\n"):
        m = _BLOCK_HEAD.match(line)
        if m:
            cur = Block(kind=m.group(1).upper(), action="edit" if m.group(1).upper() == "EDIT" else "")
            blocks.append(cur)
            continue
        if line.lstrip().startswith("#"):
            cur = None
            continue
        if cur is None:
            continue
        k = _BLOCK_KEY.match(line)
        if k:
            key, val = k.group(1).lower(), k.group(2).strip()
            if key == "action" and cur.kind == "EDIT":
                continue  # implied
            if not getattr(cur, key):
                setattr(cur, key, val.lower() if key == "action" else val)
    return blocks


_VOTE = re.compile(r"^\W*([A-Za-z]\d{2,})\s*:\s*(adopt|reject)\b\s*(?:[-–—:]\s*(.*))?$", re.I)


def parse_votes(text: str, ids) -> dict:
    """One line per proposal: `P01: adopt` or `P01: reject - reason`. -> id -> (vote, reason)."""
    ids = set(ids)
    out: dict = {}
    for line in text.replace("\r\n", "\n").split("\n"):
        m = _VOTE.match(line.strip())
        if m and m.group(1).upper() in ids:
            out[m.group(1).upper()] = (m.group(2).lower(), (m.group(3) or "").strip())
    return out


_APPROVE = re.compile(r"^\W*APPROVE\s*:\s*(yes|no)\b\s*(?:[-–—:]\s*(.*))?$", re.I)


def parse_approve(text: str):
    """-> (True|False|None, reason). The last APPROVE line wins."""
    res = (None, "")
    for line in text.replace("\r\n", "\n").split("\n"):
        m = _APPROVE.match(line.strip())
        if m:
            res = (m.group(1).lower() == "yes", (m.group(2) or "").strip())
    return res


def parse_ranking(text: str, labels):
    """`RANKING: X > Z > Y` and `REASONS: ...` -> (ranking, reasons) or None if unusable."""
    labels = sorted(labels)
    m = re.search(r"^\W*RANKING\s*:\s*(.+)$", text, re.I | re.M)
    if not m:
        return None
    rank = [p.strip().strip("`*").upper() for p in m.group(1).split(">")]
    if sorted(rank) != labels:
        return None
    r = re.search(r"^\W*REASONS\s*:\s*(.*)$", text, re.I | re.M | re.S)
    reasons = " ".join(r.group(1).split()[:120]) if r else ""
    return rank, reasons


def parse_judge(text: str, row_ids):
    """-> (items [(id, kind, reason)], unknown_count, none_flag, matched_any)."""
    ids = set(row_ids)
    items: list = []
    unknown = 0
    none = False
    for line in text.replace("\r\n", "\n").split("\n"):
        s = line.strip().lstrip("-*` ").rstrip("` ")
        if s.upper() == "NONE":
            none = True
            continue
        parts = [p.strip() for p in s.split("|")]
        if len(parts) >= 3 and parts[1].lower() in ("unsupported", "inconsistent"):
            if parts[0] in ids:
                items.append((parts[0], parts[1].lower(), " ".join(" | ".join(parts[2:]).split()[:25])))
            else:
                unknown += 1
    return items, unknown, none and not items, bool(items) or none


def parse_fields(text: str, fields) -> dict:
    out: dict = {}
    for line in text.replace("\r\n", "\n").split("\n"):
        m = re.match(r"^\W*([A-Za-z][A-Za-z0-9_\-]*)\s*:\s*(.*)$", line.strip())
        if m:
            for f in fields:
                if m.group(1).upper() == f.upper() and f not in out:
                    out[f] = m.group(2).strip()
    return out


def parse_assumed(text: str) -> list:
    return [m.group(1).strip() for m in re.finditer(r"^\W*ASSUMED\s*:\s*(.+)$", text, re.I | re.M)]


# ---------------------------------------------------------------------------------------------
# Applying changes


@dataclass
class Change:
    row: str
    action: str  # edit | add | remove
    new: list = None  # cells
    ref: str = ""  # proposal id, for the record
    why: str = ""


def apply_rows(doc: Doc, changes: list, row_id: str):
    """Apply whole-row changes word for word, addressed by row id, or refuse each one.

    -> (new doc, applied [Change], refused [(Change, reason)]). The input doc is not modified."""
    pat = re.compile(row_id)
    work = doc.copy()
    applied: list = []
    refused: list = []
    for ch in changes:
        existing = work.get(ch.row)
        if ch.action == "edit":
            if existing is None:
                refused.append((ch, f"row {ch.row} does not exist")); continue
            if not ch.new or ch.new[0] != ch.row:
                refused.append((ch, "the new row has another id")); continue
            existing.cells = list(ch.new)
        elif ch.action == "add":
            if not pat.match(ch.row):
                refused.append((ch, f"{ch.row} does not match the row id pattern")); continue
            if existing is not None:
                refused.append((ch, f"row {ch.row} already exists")); continue
            if not ch.new or ch.new[0] != ch.row:
                refused.append((ch, "the new row has another id")); continue
            prefix = ch.row.rpartition("-")[0]
            idx = None
            for i, it in enumerate(work.items):
                if isinstance(it, Row) and it.id.rpartition("-")[0] == prefix:
                    idx = i
            if idx is None:
                idx = max([i for i, it in enumerate(work.items) if isinstance(it, Row)], default=len(work.items) - 1)
            work.items.insert(idx + 1, Row(ch.row, list(ch.new)))
        elif ch.action == "remove":
            if existing is None:
                refused.append((ch, f"row {ch.row} does not exist")); continue
            work.items.remove(existing)
        else:
            refused.append((ch, f"unknown action {ch.action!r}")); continue
        applied.append(ch)
    return work, applied, refused


def check_doc(before: Doc, after: Doc, allowed=()) -> list:
    """What changed that nobody was told to change. -> [(kind, row, detail)].

    Kinds: duplicate, lost, new, changed, frame."""
    allowed = set(allowed)
    out: list = []
    seen: set = set()
    for rid in after.ids:
        if rid in seen:
            out.append(("duplicate", rid, "row id appears more than once"))
        seen.add(rid)
    b = {r.id: r for r in before.rows}
    a = {}
    for r in after.rows:
        a.setdefault(r.id, r)
    for rid, r in b.items():
        if rid not in a:
            if rid not in allowed:
                out.append(("lost", rid, f"row lost: {r.render()}"))
        elif a[rid].cells != r.cells and rid not in allowed:
            out.append(("changed", rid, f"{r.render()} -> {a[rid].render()}"))
    for rid in a:
        if rid not in b and rid not in allowed:
            out.append(("new", rid, f"row not in the base: {a[rid].render()}"))
    if before.frame != after.frame:
        out.append(("frame", "", "frame lines changed"))
    return out


def row_diff(a: Doc, b: Doc) -> list:
    """Compare two versions by row id. -> [{row, change (added|edited|removed), before, after}]."""
    ra = {r.id: r for r in a.rows}
    rb = {r.id: r for r in b.rows}
    out: list = []
    for rid, r in ra.items():
        if rid not in rb:
            out.append({"row": rid, "change": "removed", "before": r.render(), "after": None})
        elif rb[rid].cells != r.cells:
            out.append({"row": rid, "change": "edited", "before": r.render(), "after": rb[rid].render()})
    for rid, r in rb.items():
        if rid not in ra:
            out.append({"row": rid, "change": "added", "before": None, "after": r.render()})
    return out
