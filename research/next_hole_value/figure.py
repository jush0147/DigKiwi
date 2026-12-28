"""Render lock geometry and the paired success sets for one witness policy."""
import gzip
import json
from pathlib import Path

root = Path(__file__).resolve().parent / 'evidence'
data = json.load(gzip.open(root/'swap.json.gz'))
proofs = json.loads(gzip.open(root/'orders.jsonl.gz').read())['witnesses']
ink, gray, teal, blue, gold = '#112f41', '#4b6171', '#00766b', '#3564c7', '#ba6900'
print('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="818" viewBox="0 0 960 818">')
print('<title>Identical winning placements, different information</title>')


def box(x, y, w, h, fill, r=0):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>')


def text(x, y, value, size=16, fill=ink, bold=False, center=False):
    anchor = 'middle' if center else 'start'
    weight = 700 if bold else 400
    print(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{fill}" '
          f'font-family="DejaVu Sans,sans-serif" text-anchor="{anchor}">{value}</text>')


box(0, 0, 960, 818, '#f6fafb')
text(36, 45, 'Same two placements. A different time to see the next hole.', 25, ink, True)
text(36, 77, 'Current O     /     Hold J     /     Next S L J I T     /     Old holes 7 8 9 3 2     /     Columns start at 0', 16)
for i, (key, title, explain, color) in enumerate([
        ('left', 'O then J', 'O clears nothing. Four new holes appear.', teal),
        ('right', 'J then O', 'Both moves clear rows. No new hole yet.', blue)]):
    x = 36+i*464
    text(x, 124, title, 22, color, True)
    text(x, 152, explain, 16)
    states = data[key]
    for j in range(2):
        b = x+j*226
        text(b, 182, f'Before lock {j+1}', 14, gray, True)
        a = states[j]['a']
        h = int(states[j]['remaining'][0])
        piece = 'O' if i == j else 'J'
        block = [(0, 5), (0, 6), (1, 5), (1, 6)] if piece == 'O' else [(-1,7), (0,7), (1,7), (1,8)]
        for r in range(-1, 3):
            for col in range(10):
                fill = '#dfe9f0'
                if r == -1:
                    fill = '#8fa1ac' if col != h else '#fff'
                elif r < len(a) and a[r] >> col & 1:
                    fill = ink
                if (r,col) in block:
                    fill = '#efae33' if piece == 'O' else blue
                box(b+col*20, 194+(2-r)*20, 18, 18, fill, 2)
    text(x, 309, 'After both locks', 15, gray, True)
    for col in range(10):
        box(x+20*col, 326, 18, 18, ink if states[2]['a'][0]>>col & 1 else '#dfe9f0', 2)
    text(x+214, 341, 'Hold S   /   old holes 8 9 3 2', 14)
    text(x, 379, str(states[2]['g'])+' garbage rows. Hole 10 '+('is visible.' if not i else 'is hidden.'), 18, color, True)
box(36, 404, 888, 1, '#becdd7')
text(36, 445, 'Which tenth holes can one legal policy handle?', 22, ink, True)
text(36, 476, 'Each row fixes the final two draws. Filled cells are wins. Column 2 is excluded by the hole rule.', 16, gray)
for j, w in enumerate(proofs):
    x = 36+464*j
    color = teal if not j else blue
    text(x, 518, ('O J' if not j else 'J O'), 17, color, True)
    for n, z in enumerate([0,1,3,4,5,6,7,8,9]):
        text(x+74+36*n, 518, z, 15, gray, True, True)
    total = 0
    for i, packet in enumerate(data['pairs']):
        y = 531+i*32
        text(x, y+19, packet['xy'], 15, ink, True)
        wins = [z for a,b,z,_,r in w['plans'] if a+b == packet['xy'] and r == 10]
        assert len(wins) == len(packet['later' if j else 'early'])
        for n, z in enumerate([0,1,3,4,5,6,7,8,9]):
            box(x+58+36*n, y, 32, 26, color if z in wins else '#e1eaf0', 4)
        text(x+395, y+19, len(wins), 16, color, True)
        total += len(wins)
    text(x, 756, f'{total} of 54', 23, color, True)
text(36, 796, 'Conditional model for one position. Either order can physically reach the same 44 outcomes.', 15, gray)
print('</svg>')
