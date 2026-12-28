"""Draw exact cells from the two examples as an inline GitHub diagram."""
import gzip
import json
from pathlib import Path

here = Path(__file__).resolve().parent
k = json.loads((here / "evidence/examples.json").read_text())["kick"]
with gzip.open(here.parent / "shape_credit/blind/22.jsonl.gz", "rt") as f:
    rows = [json.loads(line) for line in f]
u, v = [rows[i]["observation"] for i in (58, 59)]
assert u["rows"][8] == v["rows"][8] == 1007
assert (rows[58]["decision"]["piece"], rows[59]["decision"]["piece"]) == ("O", "J")
print('''<svg xmlns="http://www.w3.org/2000/svg" width="936" height="649" viewBox="0 0 936 649">
<title>Two kinds of blocked dig</title>
<desc>Adding I forces the fourth kick and opens an S dig. Five placements under a different roof all require a line clear. O clears that roof before J digs.</desc>
<rect width="936" height="649" rx="14" fill="#f2f6f8"/>
<g font-family="DejaVu Sans, sans-serif" fill="#132e42">''')


def text(x, y, s, size=15, weight=400):
    print(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}">{s}</text>')


def panel(i, j, title, a, accent, cells, detail, mark=None):
    x, y = 34 + 302 * i, 89 + 310 * j
    text(x, y - 14, title, 16, 600)
    for b in range(-1, 5):
        for c in range(10):
            px, py = x + c * 26, y + (4 - b) * 26
            color = "#e1e9ed"
            if b == -1:
                color = "#405465" if c != 4 else "#fee9bf"
            elif b < len(a) and a[b] >> c & 1:
                color = "#8b6bc3" if not j else "#68849a"
                if not j and b == 2:
                    color = "#0584a1"
            if [b, c] in cells:
                color = accent
            print(f'<rect x="{px}" y="{py}" width="24" height="24" rx="3" fill="{color}"/>')
            if [b, c] == mark:
                print(f'<path d="M{px+5} {py+5}l14 14m0 -14l-14 14" stroke="#fff" stroke-width="3"/>')
    text(x, y+183, detail, 14)


text(34, 38, "01    A new obstacle changes which kick fires", 21, 700)
a = k["before"]["cap"]
b = k["trace"][1]["cap"]
panel(0, 0, "T alone", a, "#099361", k["tests"][0][2]["pts"], "Test 3 succeeds above the hole.")
panel(1, 0, "T plus I", b, "#9eceb3", [[2, 3], [2, 4], [3, 4], [3, 5]],
      "I blocks test 3 at column 5.", [2, 5])
panel(2, 0, "S after the turn", b, "#099361", k["tests"][1][3]["pts"], "Test 4 reaches the hole.")
print('<path d="M34 304H902" stroke="#b8cbd4"/>')
text(34, 348, "02    Some roofs have to be cleared", 21, 700)
panel(0, 1, "Game 22, after 58 locks", u["rows"][9:], "", [], "Five shapes fit. None can enter.")
panel(1, 1, "O completes the fourth row", u["rows"][9:], "#df9d16",
      [[3, 8], [3, 9], [4, 8], [4, 9]], "The first three rows stay in place.")
panel(2, 1, "J on the next lock", v["rows"][9:], "#305bc2",
      [[-1, 4], [0, 4], [1, 4], [1, 5]], "One preparation is sufficient.")
text(34, 624, "Columns 0 to 9 from left. Dark cells are garbage. Diagrams show the landing before line removal.", 15)
print('</g></svg>')
