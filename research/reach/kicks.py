"""Draw the first valid clockwise S kick on the matched 112/110 board."""
import argparse
import csv
import gzip
import json
from pathlib import Path

from jstris_replay.simulator import PIECE_DEFS, get_occupied_cells

from access import ID, check


def diagram(folder):
    with (folder/'matched.csv').open() as f:
        cases=list(csv.DictReader(f))
    with gzip.open(folder/'consequences.jsonl.gz') as f:
        rows=list(map(json.loads,f))
    case=next(v for r,v in zip(cases,rows,strict=True) if (r['i'],r['t'])==('112','110'))
    o=case[1]['path'][0]['observation']
    assert o['current']==o['hold']=='S' and not check(o)
    board=o['rows'][o['garbage_rows']-1:]
    pid=ID['S']
    # Origin (0, 6), positive y up, y=0 immediately above the top garbage row.
    def form(rot,x,y):
        return [(x+c,y-r) for r,c in get_occupied_cells(pid,rot,0,0)]
    def fits(cells):
        return all(0<=x<10 and y>=-1 and board[y+1] & (1<<x)==0 for x,y in cells)
    start=form(0,0,6)
    assert fits(start) and not fits(form(0,0,5))
    tests=[form(1,x,6+y) for x,y in PIECE_DEFS[pid]['kicks'][0][1]]
    assert list(map(fits,tests))==[False,False,True,False,True]
    assert [fits(c) and max(y for x,y in c)<6 for c in tests]==[False]*4+[True]
    descent=[[(x,y-d) for x,y in tests[4]] for d in (1,2)]
    assert all(map(fits,descent)) and (1,-1) in descent[-1]
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 367" width="960" height="367">',
         '<title>The third kick fits. The fifth would give a false dig.</title>',
         '<rect width="960" height="367" fill="#f8fafc"/>',
         '<g font-family="DejaVu Sans, sans-serif" fill="#172c45">']
    def label(x,y,text,size=14,bold=False):
        weight='bold' if bold else 'normal'
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}">{text}</text>')
    label(25,30,'Why the search expected a dig',22,True)
    label(25,55,'The dashed line marks the six-row search limit. The board continues above it.',15)
    panels=[('Clockwise S rotation',start,'#02796f','The first two kicks collide.'),
            ('Kick 3 fits',tests[2],'#02796f','One cell is above the limit.'),
            ('Kick 5 is skipped',tests[4],'#bd4b2d','Only this path reaches the hole.')]
    for k,(title,piece,color,caption) in enumerate(panels):
        x0=26+315*k
        label(x0,88,title,17,True)
        label(x0,344,caption,14)
        def rect(x,y,fill):
            svg.append(f'<rect x="{x0+26*x}" y="{98+26*(6-y)}" width="25" height="25" rx="2" fill="{fill}"/>')
        for y in range(-1,7):
            for x in range(10):
                rect(x,y,('#586a80' if y>=0 else '#939eaf') if board[y+1]&(1<<x) else '#e1e8ef')
        rect(1,-1,'#ffde8c')
        for x,y in piece:
            rect(x,y,color)
        svg.append(f'<path d="M{x0-5} 123.5 h270" stroke="#172c45" stroke-width="2" stroke-dasharray="6 4"/>')
        if k==2:
            svg.append(f'<path d="M{x0+38} 260 v33 m-6 -7 l6 7 6 -7" stroke="{color}" stroke-width="3" fill="none"/>')
    svg.append('</g></svg>')
    (folder/'kicks.svg').write_text('\n'.join(svg)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    diagram(**vars(p.parse_args()))
