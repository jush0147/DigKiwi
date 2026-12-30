"""Draw the t=100 public caps and the paired conditional intervals from source data."""
from pathlib import Path
import sys,json,math
p=Path(sys.argv[1])
root=json.loads((p/'choices.json').read_bytes())[1]
stats=json.loads((p/'stats.json').read_bytes())
navy='#162841'
teal='#00695f'
orange='#a53d14'
slate='#455d73'
print('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 950 392" font-family="system-ui, sans-serif" fill="'+navy+'">')
print('<title>Two ways to dig once after lock 100 and the extra cost of a two-lock commitment in four positions</title>')
def rect(x,y,w,h,c,r=3):
    print(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" rx="{r}"/>')
def line(x,y,u,v,c,s=2):
    print(f'<path d="M{x} {y} L{u} {v}" stroke="{c}" stroke-width="{s}" stroke-linecap="round"/>')
def label(x,y,s,z=14,c=navy,w=450,a='start'):
    print(f'<text x="{x}" y="{y}" font-size="{z}" fill="{c}" font-weight="{w}" text-anchor="{a}">{s}</text>')
rect(0,0,950,392,'#f7f9fc',12)
label(22,33,'Lock 100  ·  after two moves',19,navy,700)
label(22,57,'Both dig once and leave S in Hold.',15,slate)
for i,a in enumerate(root['arms']):
    d,g,h,*rows=a['end'].split('/')
    hole=int(math.log2(1023^root['o']['rows'][8-int(d)]))
    assert h=='S'and hole==3
    rows=list(map(int,rows))
    y=93+147*i
    c=[teal,orange][i]
    label(22,y-10,['P0    Open column 3','G     Three separate gaps'][i],15,c,700)
    for j,mask in enumerate([1023^(1<<hole)]+rows):
        for x in range(10):
            fill=(c if j else '#61798e') if mask>>x&1 else '#e1e7f0'
            if x==hole and not mask>>x&1:fill='#fdcf60'
            rect(22+25*x,y+(3-j)*25,23,23,fill)
    label(286,y+91,'hole 3',14,slate)
    label(286,y+65,'cap',14,slate)
label(22,370,'Top garbage row shown in grey.',14,slate)
line(355,18,355,374,'#dce2eb',1)
label(378,33,'Extra pieces to finish on the same futures',19,navy,700)
label(378,57,'Positive values favor the historical choice.',15,slate)
for x,c,s in [(382,orange,'Fix two moves'),(558,teal,'Fix first move only')]:
    line(x,82,x+20,82,c,3)
    label(x+29,87,s,14,c,650)
def pos(x):return round(494+48*x,2)
for x in range(0,9,2):
    line(pos(x),110,pos(x),333,'#9caab8'if not x else '#dce2eb',1)
    label(pos(x),107,str(x),13,slate,500,'middle')
for j,t in enumerate(['88','100','114','133','All four']):
    y=132+45*j
    label(378,y+5,t,15,navy,700)
    if j==4:line(377,288,924,288,'#c9d2dc',1)
    for mode,c,dy in [('primary',orange,-9),('free',teal,9)]:
        info=stats[mode]['pieces']
        m,lo,hi=info['total']if j==4 else info['windows'][t]
        line(pos(lo),y+dy,pos(hi),y+dy,c,3)
        print(f'<circle cx="{pos(m)}" cy="{y+dy}" r="5" fill="{c}"/>')
        label(pos(hi)+8,y+dy+5,f'{m:.2f}',13,c,650)
label(378,354,'95% block bootstrap intervals. Four fixed historical states,',14,slate)
label(378,374,'16 independent blocks per state. No new game starts.',14,slate)
print('</svg>')
