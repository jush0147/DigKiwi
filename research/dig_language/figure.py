"""Render the critical decision and the later I/J entry from saved cells."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

data = json.loads((Path(__file__).parent / "evidence/twins.json").read_text())
a, b = data["rescue"][0]
assert (a["special"]["word"], b["special"]["word"]) == ("OLZTSI", "OLZTSJ")
left, right = a["special"]["steps"], b["special"]["steps"]
common = a["common"]["steps"]
root = left[3]["cap"]
print('''<svg xmlns="http://www.w3.org/2000/svg" width="924" height="651" viewBox="0 0 924 651">
<title>One visible prefix, two hidden draws</title>
<desc>Two placements of Z preserve the same bottom five rows. After five shared digs, only the left path admits I and only the middle path admits J. A different T placement covers both.</desc>
<rect width="924" height="651" rx="14" fill="#f5f7fa"/>
<g font-family="DejaVu Sans, sans-serif" fill="#163143">''')


def label(x, y, text, size=16, weight=400):
    print(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}">{escape(text)}</text>')


def board(x, y, cap, hole, step, g, high):
    occupied = {(i-g, j) for i, j in step["cells"]}
    assert len(occupied) == 4 and all(-1 <= i < high for i, j in occupied)
    for r in range(-1, high):
        for c in range(10):
            px, py = x + c*25, y + (high-1-r)*25
            fill = "#718699" if r < len(cap) and (cap[r] >> c) & 1 else "#e0e8ec"
            if r == -1:
                fill = "#364f60" if c != hole else "#ffdc8a"
            if (r, c) in occupied:
                assert fill in ("#e0e8ec", "#ffdc8a")
                fill = dict(I="#009bb2", J="#265fce", T="#8852b2", Z="#cb454e")[step["piece"]]
            print(f'<rect x="{px}" y="{py}" width="23" height="23" rx="3" fill="{fill}"/>')


label(30, 36, "Lock 5     Current T     Hold Z     Next O L Z T S", 23, 700)
for j, (title, steps) in enumerate([("A    Horizontal Z", left), ("B    Vertical Z", right), ("C    Dig with T", common)]):
    x = 30 + 302*j
    label(x, 75, title, 18, 700)
    board(x, 91, root, 8, steps[4], 8, 8)
label(30, 346, "Lock 11     After T L Z T S on paths A and B", 21, 700)
for j, (title, steps) in enumerate([("I can enter, J cannot", left), ("J can enter, I cannot", right)]):
    x = 30 + 302*j
    label(x, 380, title, 17, 600)
    board(x, 398, steps[9]["cap"], 5, steps[10], 4, 6)
label(633, 380, "Which choice works?", 17, 700)
for row, values in enumerate([("Last draw", "I", "J"), ("A", "Yes", "No"), ("B", "No", "Yes"), ("C", "Yes", "Yes")]):
    for x, text in zip([633, 772, 843], values):
        label(x, 422+row*40, text, 17, 600 if not row or row == 3 else 400)
label(30, 619, "The last draw appears only after lock 5. Each diagram shows the landing before any lines clear.", 16)
print('</g></svg>')
