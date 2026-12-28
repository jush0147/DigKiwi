"""Draw directly from the checked public position and prefix masks."""
import json,sys
from pathlib import Path
from html import escape
p=Path(sys.argv[1])
case=json.loads((p/'examples.json').read_bytes())['six']
out=['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="582" viewBox="0 0 1080 582" role="img" aria-labelledby="title desc">',
     '<title id="title">Any five can be covered. All six cannot.</title>',
     '<desc id="desc">For a fixed first new hole in column two, each of six different public plans covers five possible second holes and misses a different one.</desc>']
def row(s):out.append(s)
ink='#122f44'
muted='#435c70'
teal='#087565'
red='#a34026'
def box(x,y,w,h,c,r=0):
    row(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
def text(x,y,v,size=18,c=ink,b=400,anchor='start'):
    row(f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{b}" text-anchor="{anchor}" xml:space="preserve" font-family="DejaVu Sans, sans-serif">{escape(str(v))}</text>')
box(0,0,1080,582,'#f6f8f9',15)
text(36,43,'DIGKIWI    /    100L CHEESE RACE                              PUBLIC INFORMATION    •    DEVELOPMENT CASE 47',15,teal,700)
text(34,91,'Any five can be covered. All six cannot.',36,ink,700)
text(36,127,'Dig five lines in six locks. Fix the first new hole at column 2 and vary the second hole.',20,muted)
box(32,158,355,344,'#e5edf1',12)
text(56,199,'BEFORE THE FIRST LOCK',16,muted,700)
text(56,236,'Current   S      Hold   L',20,ink,700)
text(56,267,'Next        J   I   L   T   I',20)
for j in range(10):
    text(72+30*j,311,j,16,muted,700,'middle')
    for k,v in enumerate(case['initial']['rows'][:4]):
        c='#d08a17' if k==3 else '#536d82'
        box(58+30*j,411-30*k,28,28,c if v>>j&1 else '#fff',3)
text(56,479,'Three visible holes, then R, S.',17,muted)
text(425,187,'MOVES BEFORE S APPEARS',15,muted,700)
text(863,187,'SECOND HOLE S',15,muted,700,'middle')
text(425,221,'Piece and left column',17,muted)
for j,x in enumerate(case['columns']):
    text(719+j*58,221,x,18,ink,700,'middle')
for i,v in enumerate(case['proper']):
    y=234+i*45
    box(414,y,633,41,'#fff' if i%2==0 else '#edf2f4',5)
    def name(k):
        p,r,x,h=map(int,k.split('/'))
        return 'IOTSZJL'[p]+str(x)+(' dig' if h<0 else ' prep')
    text(426,y+28,' → '.join(map(name,v['pre'])),18,ink,600)
    for j,x in enumerate(case['columns']):
        ok=v['mask']>>x&1
        assert ok==(v['excluded']!=x)
        col=719+j*58
        if ok:row(f'<circle cx="{col}" cy="{y+21}" r="9" fill="{teal}"/>')
        else:
            box(col-22,y+4,44,33,'#ffe0d5',6)
            text(col,y+29,'×',24,red,700,'middle')
text(36,551,'Each row fixes one plan until S is visible.',18,ink,600)
text(681,551,'●  Can finish',18,teal,700)
text(870,551,'×  Cannot finish',18,red,700)
row('</svg>')
(p/'six.svg').write_text('\n'.join(out)+'\n')
