"""Writes a small ranking of the options from the final document: the sum of the S- scores."""
import argparse
import re
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--run", required=True)
ap.add_argument("--facilitator", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
run = Path(a.run)
doc = next((run / "shared" / f"{v}.md" for v in ("V2", "V1", "V0r", "V0") if (run / "shared" / f"{v}.md").exists()))
totals = {}
for line in doc.read_text(encoding="utf-8").splitlines():
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    m = re.match(r"^S-(O\d\d)-[A-Z]$", cells[0]) if cells else None
    if m and cells[1].isdigit():
        totals[m.group(1)] = totals.get(m.group(1), 0) + int(cells[1])
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
rows = sorted(totals.items(), key=lambda kv: -kv[1])
(out / "ranking.md").write_text("# Ranking\n\n" + "\n".join(f"- {k}: {v}" for k, v in rows) + "\n",
                                encoding="utf-8", newline="\n")
print("ranking written", rows)
