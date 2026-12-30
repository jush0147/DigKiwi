"""Draw the six-row construction from checked landing cells and kick tests."""
import json,sys
from pathlib import Path
a,b=json.loads((Path(sys.argv[1])/'twins.json').read_bytes())[4]
assert a['k']==b['k']==6 and a['kick']==3 and b['kick']==4
assert a['o']['rows'][:15]==b['o']['rows'][:15]
assert b['tests'][2]==[[15,7]]
ink='#132c45'
slate='#46617a'
teal='#007567'
brick='#ab402e'
violet='#6341b2'
gold='#ffcd45'
def rect(x,y,w,h,color,r=0,attr=''):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" rx="{r}" {attr}/>')
def label(x,y,s,size=16,color=ink,bold=False,anchor='start'):
    wt=700 if bold else 400
    print(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{anchor}" font-weight="{wt}">{s}</text>')
def line(x,y,r,s,color):
    print(f'<path d="M{x} {y}L{r} {s}" fill="none" stroke="{color}" stroke-width="2" stroke-dasharray="5 4"/>')
print('<svg xmlns="http://www.w3.org/2000/svg" width="1020" height="560" viewBox="0 0 1020 560" font-family="DejaVu Sans,sans-serif">')
print('<title>Two legal placements of J with identical lower six rows. The right one enables a Z dig.</title>')
rect(0,0,1020,560,'#f2f6fa',15)
label(30,42,'One column changes which kick succeeds',27,ink,True)
label(30,73,'Same I and T   /   Hold empty   /   Current Z   /   Next O S L I T   /   Top garbage hole in column 8',17,slate)
for i,e in enumerate((a,b)):
    x=24+494*i
    rect(x,97,478,377,'white',12)
    color=teal if i else brick
    label(x+18,133,('A    J starts in column 4','B    J starts in column 5')[i],19,ink,True)
    X=x+18
    Y=165
    for j in range(10):
        label(X+j*26+12,Y-5,j,12,slate,False,'middle')
    for r in range(8,18):
        for c in range(10):
            y=Y+26*(17-r)
            u=X+26*c
            occupied=e['o']['rows'][r]>>c&1
            cell=('#75899b' if r==8 else ink) if occupied else '#e7eef4'
            if [r,c]in e['steps'][-1]['cells']:cell=violet
            if [r,c]in b['afterDrop']:cell=teal if i else '#fae0d9'
            rect(u,y,24,24,cell,3)
            if [r,c]in b['afterDrop']and not i:
                rect(u+1,y+1,22,22,'none',3,'stroke="#b74635" stroke-width="1.8" stroke-dasharray="4 2"')
            if r==15 and c==7:
                print(f'<circle cx="{u+12}" cy="{y+12}" r="8" stroke="{ink}" stroke-width="1" fill="{gold}"/>')
    line(X-2,Y+77,X+261,Y+77,'#1388a1')
    label(X+272,Y+82,'Six rows below',15,'#00617b',True)
    label(X+272,Y+104,'are identical.',15,slate)
    label(X+272,Y+148,'Kick '+str(e['kick'])+' succeeds',15,color,True)
    for j,t in enumerate((['Z stays above','the opening.'],['Z can descend','into the hole.'])[i]):
        label(X+272,Y+173+21*j,t,15,slate)
    label(X,Y+288,('No input path to the outlined Z.','One clockwise turn opens the path.')[i],16,color,True)
rect(31,495,15,15,violet,3)
label(57,508,'Third piece (J)',15)
print(f'<circle cx="229" cy="502" r="8" fill="{gold}" stroke="{ink}"/>')
label(249,508,'Cell tested by kick 3',15)
label(475,508,'Only the top garbage row is shown.',15,slate)
label(30,540,'Inputs for Z on board B     Right × 4    ·    Soft drop to contact    ·    Clockwise    ·    Hard drop',16,ink,True)
print('</svg>')
