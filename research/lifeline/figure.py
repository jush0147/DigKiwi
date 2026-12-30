"""Two geometric first choices, the exact winning sets and the observed reveals."""
from pathlib import Path
import json,sys
from reference import poses
d=Path(sys.argv[1])
c=json.loads((d/'cases.json').read_bytes())
w=c[0]
a=json.loads((d/'summary.json').read_bytes())['endings']['Wide147']['arms']
navy='#132c45'
gray='#485f73'
teal='#006b61'
blue='#3556aa'
red='#9e421c'
print('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="532" viewBox="0 0 960 532" font-family="DejaVu Sans,sans-serif">')
print('<title>At lock 147 two S landings cover disjoint subsets of the 5,040 possible bag orders.</title>')
def box(x,y,b,h,fill,r=2):
    print(f'<rect x="{x}" y="{y}" width="{b}" height="{h}" rx="{r}" fill="{fill}"/>')
def text(x,y,label,color=navy,size=15,bold=False,anchor='start'):
    weight='bold'if bold else 'normal'
    print(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{label}</text>')
box(0,0,960,532,'#f5f8fc',12)
text(26,36,'One commitment before the next bag',navy,24,True)
text(26,63,'147 locks   /   9 lines left   /   12 locks to finish in 159   /   Hold J   /   Current S   /   Next Z I T L O',gray,16)
for j,(x,ink,title)in enumerate([(26,teal,'S left   ·   Wide'),(490,blue,'S right   ·   Optimal')]):
    box(x,84,444,238,'#ffffff',10)
    text(x+15,113,title,ink,18,True)
    p,r,left,y=map(int,a[j]['first'].split('/'))
    form=dict(poses())[p,r,left]
    for i in range(-1,5):
        row=w['o']['rows'][9+i]
        m=form[i-y] if 0<=i-y<len(form)else 0
        assert not row&m
        for col in range(10):
            bit=1<<col
            color=ink if m&bit else ('#697d8e'if i<0 else navy)if row&bit else '#fac655'if i<0 else '#e9eff6'
            box(x+15+20*col,130+20*(4-i),18,18,color)
    text(x+232,148,'Winning orders',gray,14)
    text(x+232,184,str(a[j]['capacity'])+' / 5,040',ink,24,True)
    text(x+232,216,'First reveal',gray,14)
    text(x+232,241,'J  (80)' if not j else 'T  (80)   S  (1)   L  (1)',ink,15,True)
    text(x+15,281,'Only the top garbage row is shown.'if not j else 'The two extra winning prefixes are',navy,15)
    text(x+15,303,'The actual next reveal was J.'if not j else 'SLJZTI and LSJZTI.',navy,15,True)
text(26,360,'Along the recorded Wide path',navy,19,True)
text(26,384,'Best possible legal chance after each reveal, with the historical moves already fixed.',gray,15)
for j,(o,label)in enumerate(zip(c,['Before reveal','J','J I','J I S'])):
    x=26+230*j
    ink=teal if j<3 else red
    box(x,404,214,88,'#ffffff',8)
    text(x+12,430,label,gray,14,True)
    text(x+12,461,f"{o['best']} / {o['worlds']:,}",ink,19,True)
    text(x+202,461,f"{100*o['best']/o['worlds']:.2f}%",ink,15,False,'end')
    box(x+12,475,190,5,'#e5ebf3')
    box(x+12,475,round(190*o['best']/o['worlds']*9,2),5,ink)
text(26,517,'Conditional on a selected position. Bar lengths are relative to the highest chance shown (11.11%).',gray,14)
print('</svg>')
