"""Illustrate the two I landings before clears and all winning replies."""
import json,sys
from html import escape
from pathlib import Path
d=Path(sys.argv[1])
o=json.loads((d/'fork.json').read_text())['o']
coverage=json.loads((d/'conflict.json').read_text())
out=['''<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="668" viewBox="0 0 1080 668">
<title>Equal hindsight coverage, different causal values</title>
<desc>Start 0 after 139 locks. A vertical I at column 4 digs immediately, but no single S reply handles all six possible wins. At column 5 two replies can each handle all six.</desc>
<rect width="1080" height="668" fill="#f5f7fa"/>
<g font-family="DejaVu Sans, sans-serif">''']
def label(x,y,s,size=16,color='#182d45',bold=False,anchor='start'):
    out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(s)}</text>')
def box(x,y,w,h,c,r=3):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def circle(x,y,r,c):
    out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')
muted='#485d76'
label(36,38,'DIGKIWI    /    START 00    /    139 LOCKS',14,'#08685f',True)
label(36,88,'Six possible wins. How many can one plan keep?',34,bold=True)
label(36,124,'Dig 6 in 8 locks.   Current S    ·    Hold I    ·    Next T I J L Z    ·    O forced    ·    New bag unknown',18,muted)
for x,top,first,title in [(4,151,-1,'Dig now'),(5,367,1,'Prepare first')]:
    box(28,top,1024,204,'#ffffff',12)
    box(44,top+14,194,176,'#11263c',6)
    for r in range(-3,6):
        mask=o['rows'][o['garbage_rows']+r]
        for c in range(10):
            color='#1d3851'
            if mask>>c&1:color='#738599' if r<0 else '#e1e9f1'
            if c==x and first<=r<first+4:
                assert not mask>>c&1
                color='#17d7eb'
            box(51+18*c,top+21+18*(5-r),16,16,color,2)
    m=coverage[str(x)]
    label(260,top+48,title,24,bold=True)
    label(260,top+77,'Vertical I at x = '+str(x),16,muted)
    label(260,top+124,str(m['best'])+' / 7',32,'#08685f',True)
    label(260,top+153,'Best shared reply',16,muted)
    label(533,top+27,'S reply',14,muted,True,'middle')
    for j,p in enumerate('IOTSZJL'):
        label(633+57*j,top+27,p,16,muted,True,'middle')
    for k,(a,wins) in enumerate(m['legal'].items()):
        _,r,col,y=a.split()
        base=top+51+(6-len(m['legal']))*12+24*k
        best=len(wins)==m['best']
        if best:box(465,base-11,550,22,'#e3f5ef')
        label(533,base+5,('flat' if r=='0' else 'up')+'   x = '+col,14,muted,best,'middle')
        for j,p in enumerate('IOTSZJL'):
            circle(633+57*j,base,7 if p in wins else 3.5,'#087766' if p in wins else '#c6d1dd')
label(38,608,'Each green dot is a replayable win for that first letter of the new bag.',17,bold=True)
label(38,637,'Choose the S row before the letter appears. Boards show the I before clears. Columns start at zero.',16,muted)
print('\n'.join(out+['</g></svg>']))
