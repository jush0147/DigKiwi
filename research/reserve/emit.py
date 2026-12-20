"""Emit all dig templates using the normalized orientation tables."""
import json
from pathlib import Path

d=json.loads((Path(__file__).resolve().parents[2]/'support/test/srs-shape-table.json').read_bytes())
for p,shape in d['shapes'].items():
    for rotation in shape['rs']:
        form=d['matrices'][rotation['m']]
        rows=[sum(1<<j for j,x in enumerate(r) if x=='x') for r in form['data'].split()]
        if rows[0].bit_count()!=1:
            continue
        for x in range(11-form['cols']):
            print(p,x+rows[0].bit_length()-1,sum(m<<(10*i+x) for i,m in enumerate(rows[1:])))
