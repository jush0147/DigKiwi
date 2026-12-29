"""Draw the two-signal decision directly from the forward check."""
import json,sys
from pathlib import Path
source,dest=map(Path,sys.argv[1:])
z=json.loads((source/'examples.json').read_bytes())['together']
case=json.loads((source/'covers.json').read_bytes())['together']
a,b=sorted(z['ends'].values(),key=lambda r:-len(r['cell']))
assert case['scores']==[11,11,11,13] and set(b['cell'])=={'I5','I6'}
assert not set(a['cell'])&set(b['cell'])
svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 774 454" width="774" height="454">',
     '<title>Thirteen winning pairs among 36 possible continuations</title>',
     '<rect width="774" height="454" fill="#f5f8fc"/>',
     '<g font-family="DejaVu Sans, sans-serif" fill="#122b40">']
def text(x,y,msg,size=16,anchor='start',weight=400,color='#122b40'):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{color}">{msg}</text>')
def tile(x,y,c):
    svg.append(f'<rect x="{x-31}" y="{y-26}" width="62" height="46" rx="6" fill="{c}"/>')
text(32,45,'Two clues change the last L placement',27,weight=700)
text(32,77,'Game 35  /  98 locks   •   First new hole 8, second 4   •   Columns start at 0')
text(32,126,'Piece',15,weight=700)
text(112,110,'Third new hole',14,color='#425c74')
for j,h in enumerate(h for h in range(10) if h!=case['s']):
    x=142+j*71
    text(x,136,h,17,'middle',700)
    for i,p in enumerate(case['pool']):
        y=172+i*53
        if j==0:text(54,y+4,p,21,'middle',700)
        cell=p+str(h)
        v='A' if cell in a['cell'] else 'B' if cell in b['cell'] else ''
        tile(x,y,{'A':'#16657a','B':'#bb4a18','':'#e2eaf3'}[v])
        text(x,y+4,v,20,'middle',700,'white')
text(32,392,'A',21,weight=700,color='#16657a')
text(60,392,'11 pairs',17)
text(190,392,'B',21,weight=700,color='#bb4a18')
text(218,392,'2 more pairs',17)
text(390,392,'Blank cells miss the deadline',16,color='#425c74')
text(32,431,'With either clue alone, at most 11 pairs win. With both, 13 win.',18,weight=700)
svg.append('</g></svg>')
(dest/'signals.svg').write_text('\n'.join(svg)+'\n')
