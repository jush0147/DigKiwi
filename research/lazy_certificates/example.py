"""A conditional two-event illustration from the independent key replays."""
import json,sys
from pathlib import Path
d=Path(sys.argv[1])
e=json.loads((d/'dev/two.json').read_bytes())
assert e['by']=={'3/1/0/-1':['L173','L153'],'1/0/5/1':['L173'],'1/0/6/1':['L153']}
assert e['o']['a']==[1020,516,512]
# S has rows 2,3,1. Its first two rows clear with the top garbage
# and first ordinary row. The surviving cap is [516|1,512].
cap=[e['o']['a'][1]|1,e['o']['a'][2]]
v=['<svg xmlns="http://www.w3.org/2000/svg" width="840" height="402" viewBox="0 0 840 402">',
   '<title>One first move, two incompatible next moves</title>',
   '<rect width="840" height="402" rx="14" fill="#f2f6fa"/>',
   '<g font-family="DejaVu Sans, sans-serif">']
def label(x,y,s,sz=15,col='#193047',w=400,align='start'):
    v.append(f'<text x="{x}" y="{y}" fill="{col}" font-size="{sz}" font-weight="{w}" text-anchor="{align}">{s}</text>')
def board(x,col):
    size=24
    for y,mask in enumerate([1023^(1<<1),1023^(1<<8),1023^(1<<3),*cap]):
        for j in range(10):
            c='#314967' if y>=3 else '#95a8bc'
            if not (mask>>j&1):c='#e3eaf2'
            if y>=3 and j in (col,col+1):c='#f1af23'
            if y==3 and j==0:c='#10856c'
            v.append(f'<rect x="{x+j*size}" y="{143+(4-y)*size}" width="22" height="22" rx="2" fill="{c}"/>')
    for j in range(10):label(x+11+j*size,280,j,12,align='middle')
label(34,40,'One opening can defend either objective',26,w=700)
label(34,70,'After S at 0, both possible wins show the same letter L and the same new hole 1.')
for x,col,h in [(70,5,7),(530,6,5)]:
    label(x,122,f'Place O at {col}',20,w=700)
    board(x,col)
    label(x,312,f'Wins with new holes 1, {h}, 3',16,w=700)
label(420,206,'OR',20,'#526578',700,'middle')
label(420,230,'Choose now',14,'#526578',400,'middle')
label(34,352,'The next hole is still hidden. Choose the route using its payoff, never the hidden draw.',16,w=700)
label(34,379,'Development panel  /  Game 88  /  129 locks  /  Active columns numbered from 0',14,'#526578')
v.append('</g></svg>')
(d/'two.svg').write_text('\n'.join(v)+'\n')
