"""End states from independent forward DFS on development game 34."""
from pathlib import Path
import json,sys
s,d=map(Path,sys.argv[1:])
arms=json.loads((s/'case34.json').read_bytes())['arms']
o=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 626" width="1080" height="626" role="img" aria-labelledby="title description">',
   '<title id="title">One column changes which piece can dig next</title>',
   '<desc id="description">After identical moves through new holes 4 and 8, the left O placement allows I or J to dig 7. The right one allows only I at 5. The larger set of second-hole wins gives fewer third-hole wins.</desc>']
ink='#192f44'
sub='#415d72'
teal='#007264'
gold='#f4bc4a'
def text(x,y,v,n=18,c=ink,w=400,a='start'):
    o.append(f'<text x="{x}" y="{y}" font-family="DejaVu Sans,sans-serif" font-size="{n}" font-weight="{w}" fill="{c}" text-anchor="{a}">{v}</text>')
def box(x,y,w,h,c,r=0):
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>')
box(0,0,1080,626,'#f1f5f8',16)
text(34,40,'DIGKIWI     /     GAME 34     /     AFTER 142 LOCKS',16,teal,700)
text(32,85,'What survives the next five digs?',35,ink,700)
text(34,122,'Play O from Hold, then dig columns 4, 1, 0, 4, 8 with S, Z, J, L, Z. Both routes keep O in Hold.',20,sub)
path=None
for x,col,h,caption in [(32,5,7,'I or J can dig column 7'),(552,6,5,'Only I can dig column 5')]:
    arm=arms[f'1/0/{col}/2']
    z,=[e for e in arm['ends']if e['pair']=='48']
    assert z['u']=='O' and z['g']==4
    assert set(z['hits'])==({'I7','J7'}if h==7 else {'I5'})
    if path is not None:assert path==z['path'][1:]
    path=z['path'][1:]
    box(x,148,496,341,'#ffffff',12)
    text(x+24,187,f'O starts in columns {col} and {col+1}',22,ink,700)
    text(x+24,219,caption,19,teal,700)
    for i in range(10):
        text(x+47+i*44,254,i,17,teal if i==h else sub,700 if i==h else 400,'middle')
        for j,m in enumerate([1023^(1<<h)]+z['a']):
            c='#e5ecf0'
            if m>>i&1:c='#7790a2' if j==0 else ink
            if i in (col,col+1) and j in (2,3):
                assert m>>i&1
                c=gold
            if i==h:
                assert not (m>>i&1)
                c=teal if j==0 else '#c2f1e4'
            box(x+26+i*44,397-44*j,42,42,c,3)
    text(x+24,470,'New hole shown at '+str(h)+'    •    Columns start at 0',17,sub)
    box(x,506,496,88,ink,10)
    text(x+22,539,f"Second hole     {len(arm['S'])} of 81 pairs",19,'#d2e1ea',500)
    text(x+22,574,f"Third hole          {len(arm['T'])} of 3,645 futures",21,'#ffffff',700)
o.append('</svg>')
(d/'shift.svg').write_text('\n'.join(o)+'\n')
