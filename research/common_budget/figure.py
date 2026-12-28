"""Render the two second placements and six exact commitment curves."""
import gzip
import json
from pathlib import Path

root = Path(__file__).resolve().parent
rows = list(map(json.loads, gzip.open(root / "evidence/proofs.jsonl.gz")))
eg = rows[1]
s, j = [eg["paths"][i] for i in eg["byLength"][1]]
assert s["x"] == "S" and j["x"] == "J" and s["steps"][0] == j["steps"][0]
ink, gray, teal, orange = "#132f40", "#475f70", "#007064", "#ad4134"
print('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 738" width="920" height="738">')
print('<title>The next reveal can matter five moves before the piece can enter</title>')


def rect(x, y, w, h, color, r=0):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" rx="{r}"/>')


def label(x, y, text, size=16, color=ink, bold=False, center=False):
    anchor = "middle" if center else "start"
    weight = 700 if bold else 400
    print(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" font-size="{size}" '
          f'font-family="DejaVu Sans, sans-serif" font-weight="{weight}">{text}</text>')


rect(0, 0, 920, 738, "#f7fafb")
label(36, 43, "One shared move, then two different plans", 26, ink, True)
label(36, 75, "Goal   6 digs in 7 locks     /     Current S     /     Hold Z     /     Next O T L Z I     /     Last draw S or J", 16)
for n, (p, i, title, caption, accent) in enumerate([
        (s, 0, "1    Before the reveal", "Both paths dig with S", teal),
        (s, 1, "2    S revealed", "Place O above the cap", "#ad6900"),
        (j, 1, "2    J revealed", "Swap O for Z and dig", orange)]):
    x = 36 + 300*n
    label(x, 118, title, 19, ink, True)
    g = eg["obs"]["g"] - i
    cap = p["steps"][0]["cap"] if i else eg["obs"]["a"]
    h = eg["obs"]["h"][i:]
    cells = {tuple(c) for c in p["steps"][i]["cells"]}
    for r in range(-2, 5):
        for col in range(10):
            color = "#e3ebf0"
            if r < 0:
                color = "#8396a3" if col != int(h[-1-r]) else "#fff"
            elif r < len(cap) and (cap[r] >> col) & 1:
                color = ink
            if (r+g, col) in cells:
                color = accent
            rect(x+25*col, 134+25*(4-r), 23, 23, color, 3)
    label(x, 335, caption, 16, accent, True)
    label(x, 361, "Locks    " + "    ".join(step["piece"] for step in p["steps"]) if i else
          "Dig column 1 (zero-based)", 15, gray)
rect(36, 391, 848, 1, "#b5c9d0")
label(36, 427, "How many last draws can still be covered?", 21, ink, True)
label(36, 454, "Fix the first c placements before using the draw. Every possible point of loss occurs.", 16, gray)
label(37, 488, "Case", 14, gray, True)
label(124, 488, "Possible", 14, gray, True)
for c in range(7):
    label(270+93*c, 488, "Oracle" if c == 0 else f"c = {c}", 14, gray, True, True)
for i, item in enumerate(rows[:6]):
    y = 515+i*33
    v = item["up"]["values"]
    assert v[i] > v[i+1]
    label(37, y, item["id"], 16, ink, True)
    label(124, y, item["obs"]["last"], 15, gray)
    for c, n in enumerate(v):
        x = 270+93*c
        rect(x-44, y-20, 88, 28, orange if c == i+1 else "#e0f1ed" if c <= i else "#e8eef1", 4)
        label(x, y, n, 17, "white" if c == i+1 else teal if c <= i else gray, True, True)
label(36, 724, "Only c ≥ 1 is legal. Red marks the first loss. The final placement may always react to the draw.", 15, gray)
print('</svg>')
