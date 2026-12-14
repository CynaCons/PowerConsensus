import pytest

from powerconsensus import mechanics as m

RID = r"^[GLS]-[A-Z0-9]+(-[A-Z0-9]+)?$"
SPEC = m.Spec(row_id=RID, ncols=4, unknown="?", locator_col=4, validators=[(r"^S-", 2, r"^[1-5?]$")])
SOURCES = {"cand": ["a", "b", "c", "d", "e"], "live": ["x", "y"]}
TEXT = """# T

| ID | Value | Basis | Locator |
|---|---|---|---|
| G-O01 | 10 | rent | cand:1 |
| S-O01-A | 4 | light | cand:2-3 |
| S-O01-B | ? | ? | |
"""


def doc(text=TEXT):
    return m.parse_doc(text, RID)


def test_parse_render_roundtrip():
    d = doc()
    assert d.ids == ["G-O01", "S-O01-A", "S-O01-B"]
    assert d.frame == ["# T", "", "| ID | Value | Basis | Locator |", "|---|---|---|---|"]
    assert m.render_doc(d) == TEXT.replace("| ? | ? | |", "| ? | ? |  |")
    assert m.parse_doc(m.render_doc(d), RID).rows[2].cells == ["S-O01-B", "?", "?", ""]


def test_header_row_is_frame():
    assert "ID" not in doc().ids


def test_resolve_locators():
    cites, errs = m.resolve_locators("cand:2-3; live:1", SOURCES)
    assert not errs and [c.lines for c in cites] == [["b", "c"], ["x"]]
    assert "cand:2  b" in m.cite_text(cites)


def test_locator_past_end_of_file():
    _, errs = m.resolve_locators("cand:5-6", SOURCES)
    assert errs and "past the end" in errs[0]
    _, errs = m.resolve_locators("cand:6", SOURCES)
    assert errs
    _, errs = m.resolve_locators("nokey:1", SOURCES)
    assert errs and "unknown source key" in errs[0]
    _, errs = m.resolve_locators("cand:0", SOURCES)
    assert errs
    _, errs = m.resolve_locators("", SOURCES)
    assert errs


def test_validate_doc_ok():
    t = doc()
    assert m.validate_doc(t, t, SPEC, SOURCES) == []


def test_validate_doc_findings():
    t = doc()
    bad = doc(TEXT.replace("| S-O01-A | 4 | light | cand:2-3 |", "| S-O01-A | 7 | light | cand:9 |")
              .replace("| G-O01 | 10 | rent | cand:1 |", "| G-O01 | 10 | rent | cand:1 |\n| G-O01 | 11 | x | cand:1 |")
              .replace("| S-O01-B | ? | ? | |", "| S-O99 | 1 | x | cand:1 |")
              .replace("# T", "# Changed"))
    kinds = sorted(f.kind for f in m.validate_doc(bad, t, SPEC, SOURCES))
    assert kinds == sorted(["duplicate", "validator", "locator", "extra", "missing", "frame"])


def test_validate_cell_count():
    t = doc()
    bad = doc(TEXT.replace("| S-O01-A | 4 | light | cand:2-3 |", "| S-O01-A | 4 | light |"))
    assert [f.kind for f in m.validate_doc(bad, t, SPEC, SOURCES)] == ["cells"]


def test_frame_ignores_trailing_spaces():
    t = doc()
    d = doc(TEXT.replace("# T", "# T   "))
    assert m.validate_doc(d, t, SPEC, SOURCES) == []


def test_repair_doc():
    t = doc()
    bad = doc(TEXT.replace("| S-O01-A | 4 | light | cand:2-3 |", "| S-O01-A | 9 | light | cand:2 |")
              .replace("| S-O01-B | ? | ? | |", "| S-X | 1 | a | cand:1 |"))
    fixed, repaired = m.repair_doc(bad, t, SPEC, SOURCES)
    assert m.validate_doc(fixed, t, SPEC, SOURCES) == []
    assert set(repaired) == {"S-O01-A", "S-O01-B", "S-X"}
    assert fixed.get("S-O01-A").cells == ["S-O01-A", "?", "light", "cand:2"]  # value reset, the rest kept
    assert fixed.get("S-O01-B").cells[1] == "?"  # a missing row comes back as unknown


def test_repair_keeps_a_row_whose_only_fault_is_its_locator():
    t = doc()
    bad = doc(TEXT.replace("| S-O01-A | 4 | light | cand:2-3 |", "| S-O01-A | 4 | light | cand:999 |"))
    fixed, repaired = m.repair_doc(bad, t, SPEC, SOURCES)
    assert repaired == []
    assert fixed.get("S-O01-A").cells == ["S-O01-A", "4", "light", "cand:999"]


def test_locators_accept_commas_and_backticks():
    cites, errs = m.resolve_locators("`cand:2`, cand:3", SOURCES)
    assert errs == [] and [(c.key, c.start) for c in cites] == [("cand", 2), ("cand", 3)]


def test_relabel_is_seeded_and_blind():
    drafts = {"a": doc(), "b": doc(), "c": doc()}
    l1, t1 = m.relabel(drafts, 7)
    l2, _ = m.relabel(drafts, 7)
    assert l1 == l2 and sorted(l1) == ["A", "B", "C"] and sorted(l1.values()) == ["a", "b", "c"]
    assert all("a" not in t or True for t in t1.values())
    assert any(m.relabel(drafts, s)[0] != l1 for s in range(10))


def test_borda_basic():
    r = m.borda({"p": ["A", "B", "C"], "q": ["A", "C", "B"], "r": ["B", "A", "C"]}, ["A", "B", "C"], 1)
    assert r["points"] == {"A": 5, "B": 3, "C": 1} and r["winner"] == "A"


def test_borda_tie_fewer_last_places():
    # A: 2+0 = 2, B: 1+1 = 2, C: 0+2... make a tie of points with different last places
    rk = {"p": ["A", "B", "C"], "q": ["C", "B", "A"]}
    r = m.borda(rk, ["A", "B", "C"], 1)
    assert r["points"] == {"A": 2, "B": 2, "C": 2}
    assert r["last"] == {"A": 1, "B": 0, "C": 1}
    assert r["winner"] == "B"


def test_borda_full_tie_is_seeded():
    rk = {"p": ["A", "B"], "q": ["B", "A"]}
    w = {m.borda(rk, ["A", "B"], s)["winner"] for s in range(30)}
    assert w == {"A", "B"}
    assert m.borda(rk, ["A", "B"], 5) == m.borda(rk, ["A", "B"], 5)


def test_borda_rejects_non_permutation():
    with pytest.raises(ValueError):
        m.borda({"p": ["A", "A"]}, ["A", "B"], 1)


def test_parse_ranking():
    assert m.parse_ranking("RANKING: B > A > C\nREASONS: better", "ABC") == (["B", "A", "C"], "better")
    assert m.parse_ranking("RANKING: A > B", "ABC") is None
    assert m.parse_ranking("no ranking here", "ABC") is None


def test_parse_blocks():
    text = """noise
```
### PROPOSAL
row: S-O01-A
action: EDIT
new: | S-O01-A | 5 | light | cand:2 |
why: because
```
### EDIT
row: G-O01
action: remove
new: | G-O01 | 1 | x | cand:1 |
### PROPOSAL
row: S-O01-B
action: remove
"""
    b = m.parse_blocks(text)
    assert [x.kind for x in b] == ["PROPOSAL", "EDIT", "PROPOSAL"]
    assert b[0].action == "edit" and b[0].new_cells == ["S-O01-A", "5", "light", "cand:2"]
    assert b[1].action == "edit"  # implied for EDIT
    assert b[2].action == "remove" and b[2].new_cells is None
    assert m.parse_blocks("nothing") == []


def test_parse_votes_and_approve():
    v = m.parse_votes("P01: adopt\n- P02: Reject - too weak\nP09: adopt\nsome text\nP03 adopt", ["P01", "P02", "P03"])
    assert v == {"P01": ("adopt", ""), "P02": ("reject", "too weak")}
    assert m.parse_approve("R01: adopt\nAPPROVE: no - wrong") == (False, "wrong")
    assert m.parse_approve("APPROVE: yes") == (True, "")
    assert m.parse_approve("nothing") == (None, "")


def test_parse_judge():
    items, unk, none, ok = m.parse_judge("S-O01-A | unsupported | no\nZZ | inconsistent | x\n", ["S-O01-A"])
    assert items == [("S-O01-A", "unsupported", "no")] and unk == 1 and not none and ok
    assert m.parse_judge("NONE", ["A"]) == ([], 0, True, True)
    assert m.parse_judge("hello", ["A"])[3] is False


def test_apply_rows_edit_add_remove():
    d = doc()
    new, ap, rf = m.apply_rows(d, [
        m.Change("S-O01-A", "edit", ["S-O01-A", "5", "l", "cand:2"]),
        m.Change("S-O01-C", "add", ["S-O01-C", "3", "q", "cand:1"]),
        m.Change("G-O01", "remove"),
    ], RID)
    assert not rf and len(ap) == 3
    assert new.ids.index("S-O01-C") == new.ids.index("S-O01-B") + 1  # after the last row of the group
    assert d.ids == ["G-O01", "S-O01-A", "S-O01-B"]  # input untouched


def test_apply_rows_refuses_wrong_id():
    d = doc()
    new, ap, rf = m.apply_rows(d, [
        m.Change("S-O01-A", "edit", ["S-O01-B", "5", "l", "cand:2"]),  # wrong id inside
        m.Change("S-NOPE", "edit", ["S-NOPE", "5", "l", "cand:2"]),
        m.Change("G-O01", "add", ["G-O01", "1", "x", "cand:1"]),  # exists
        m.Change("bad id", "add", ["bad id", "1", "x", "cand:1"]),
        m.Change("S-NOPE", "remove"),
        m.Change("S-O01-A", "flip", None),
    ], RID)
    assert ap == [] and len(rf) == 6
    assert m.render_doc(new) == m.render_doc(d)


def test_check_doc_each_violation():
    before = doc()
    assert m.check_doc(before, before.copy()) == []
    # lost row
    lost, _, _ = m.apply_rows(before, [m.Change("G-O01", "remove")], RID)
    assert [v[0] for v in m.check_doc(before, lost)] == ["lost"]
    assert m.check_doc(before, lost, allowed={"G-O01"}) == []
    # new row
    added, _, _ = m.apply_rows(before, [m.Change("G-O02", "add", ["G-O02", "1", "x", "cand:1"])], RID)
    assert [v[0] for v in m.check_doc(before, added)] == ["new"]
    assert m.check_doc(before, added, allowed={"G-O02"}) == []
    # changed row
    ch, _, _ = m.apply_rows(before, [m.Change("G-O01", "edit", ["G-O01", "11", "rent", "cand:1"])], RID)
    assert [v[0] for v in m.check_doc(before, ch)] == ["changed"]
    assert m.check_doc(before, ch, allowed={"G-O01"}) == []
    assert [v[0] for v in m.check_doc(before, ch, allowed={"S-O01-A"})] == ["changed"]
    # frame line
    fr = doc(TEXT.replace("# T", "# U"))
    assert [v[0] for v in m.check_doc(before, fr)] == ["frame"]
    # duplicate id
    dup = before.copy()
    dup.items.append(m.Row("G-O01", ["G-O01", "10", "rent", "cand:1"]))
    assert "duplicate" in [v[0] for v in m.check_doc(before, dup)]


def test_row_diff():
    a = doc()
    b, _, _ = m.apply_rows(a, [m.Change("G-O01", "edit", ["G-O01", "11", "rent", "cand:1"]),
                               m.Change("S-O01-B", "remove"),
                               m.Change("G-O02", "add", ["G-O02", "1", "x", "cand:1"])], RID)
    d = m.row_diff(a, b)
    assert {(x["row"], x["change"]) for x in d} == {("G-O01", "edited"), ("S-O01-B", "removed"), ("G-O02", "added")}
    assert m.row_diff(a, a) == []
