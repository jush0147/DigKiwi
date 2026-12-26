"""Plot cumulative row differences on the same scale for both paired experiments."""
from pathlib import Path
import csv,json,sys
src,dst=map(Path,sys.argv[1:])
data=list(csv.DictReader((src/'results/shape_progress.csv').open()))
blind=json.loads((src/'blind/summary.json').read_bytes())['changed']
curves=[[(int(v['delta'])/int(v['n']),(-int(v['area'])-int(v['delta']))/10/int(v['n'])) for v in data],
        [(blind['d'+str(j)]['mean'],blind['c'+str(j)]['mean']) for j in range(12)]]
charts=['A   Fixed eighth dig','B   One change to Wide']
notes=['65 changed states, nine continuations each',f"{blind['n']} changed starts from the fresh sample"]
out=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1040 456" width="1040" height="456" role="img">
<title>Ordinary clears and garbage digs after a change of board shape</title>
<desc>Mean cumulative difference for changed cases. Counts of ordinary clears and garbage digs are shown separately for both studies.</desc>
<rect width="1040" height="456" fill="#fbfaf6"/>
<g font-family="DejaVu Sans,Arial,sans-serif" fill="#20313a">''']
def label(a,b,msg,size=15,weight='normal',color='#273744',anchor='start'):
    out.append(f'<text x="{a}" y="{b}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{msg}</text>')
def line(a,b,c,d,color,width=1):
    out.append(f'<path d="M{a} {b}L{c} {d}" stroke="{color}" stroke-width="{width}"/>')
colors=['#05786c','#bb5423']
label(40,39,'What changes after a different landing?',23,'bold')
label(40,70,'Mean difference in cumulative rows cleared on changed paths',16)
for i,name in enumerate(['Garbage','Ordinary']):
    x=740+140*i
    line(x,63,x+30,63,colors[i],4)
    label(x+37,68,name,15,'bold',colors[i])
for i,curve in enumerate(curves):
    left=85+505*i
    label(left-34,116,charts[i],18,'bold')
    label(left-34,140,notes[i],14)
    def x(t):return left+36*t
    def y(z):return round(222-z*80,2)
    for z in [-1.5,-1,-.5,0,.5]:
        line(x(0),y(z),x(11),y(z),'#516471' if not z else '#c9d6d8',1.5 if not z else 1)
        label(left-9,y(z)+5,f'{z:+.1f}' if z else '0',14,anchor='end')
    for j in range(0,12,2):
        label(x(j),395,str(j),14,anchor='middle')
    for a,color in enumerate(colors):
        pts=' '.join(f'{x(j)},{y(z[a])}' for j,z in enumerate(curve))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="3.3" stroke-linejoin="round"/>')
        for j,z in enumerate(curve):
            assert 148<y(z[a])<380
            out.append(f'<circle cx="{x(j)}" cy="{y(z[a])}" r="3.4" fill="{color}"/>')
label(520,435,'Locks after the selected landing',15,anchor='middle')
out.append('</g></svg>')
(dst/'delay.svg').write_text('\n'.join(out)+'\n')
