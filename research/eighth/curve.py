"""Render directly from the recorded paired trajectories."""
from pathlib import Path
import sys,csv

folder=Path(sys.argv[1])
rows=list(csv.DictReader((folder/'press.csv').open()))
out=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 494" width="960" height="494" role="img">
<title>By lock 15, all four short-term advantages have disappeared</title>
<desc>Difference from Wide in mean cumulative digs across 333 reused conditional probes. All policies use the same three opening moves.</desc>
<rect width="960" height="494" fill="#fbfaf6"/>
<g font-family="DejaVu Sans,Arial,sans-serif" fill="#19313a">
<text x="44" y="44" font-size="24" font-weight="bold">The lead disappears by lock 15</text>
<text x="44" y="73" font-size="16">Mean cumulative digs relative to Wide  ·  333 selected probes from 47 games</text>''']
def label(x,y,msg,color='#375766',size=15,anchor='start'):
    out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{anchor}">{msg}</text>')
def line(a,b,x,y,color='#ced8d5',width=1):
    out.append(f'<path d="M{a} {b}L{x} {y}" stroke="{color}" stroke-width="{width}"/>')
def x(j):return 86+42*(j-8)
def y(v):return round(226-93*v,2)
for n in [-2,-1,0,1]:
    line(86,y(n),758,y(n),'#496069' if n==0 else '#ced8d5',2 if n==0 else 1)
    label(67,y(n)+5,f'{n:+d}' if n else '0',anchor='end')
for j in range(8,25,2):
    label(x(j),454,j,anchor='middle')
label(790,454,'Lock')
label(792,231,'Wide   0.00')
for j in [10,12,15]:
    out.append(f'<path d="M{x(j)} 108V431" stroke="#b9c5c6" stroke-dasharray="3 5"/>')
for key,color,offset in [('first','#775598',0),('press','#c44f27',0),('clean','#007769',-13),('cover','#2755a0',16)]:
    values=[sum(int(a[f'{key}_d{j}'])-int(a[f'wide_d{j}']) for a in rows)/len(rows) for j in range(8,25)]
    pts=' '.join(f'{x(j)},{y(v)}' for j,v in enumerate(values,8))
    dash='stroke-dasharray="6 4"' if key=='clean' else ''
    out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="3.4" stroke-linejoin="round" {dash}/>')
    for j in [12,15,24]:
        out.append(f'<circle cx="{x(j)}" cy="{y(values[j-8])}" r="4" fill="{color}"/>')
    a=y(values[-1])
    line(763,a,783,a+offset,color,1.5)
    label(792,a+offset+5,key.title(),color)
    label(922,a+offset+5,f'{values[-1]:.2f}',color,anchor='end')
out.append('</g></svg>')
(folder/'curve.svg').write_text('\n'.join(out)+'\n')
