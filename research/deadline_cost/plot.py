"""Generate the schedule diagram directly from the checked paths and bounds."""
import csv,json,sys
from pathlib import Path
from xml.sax.saxutils import escape
folder=Path(sys.argv[1])
v=json.load(open(folder/'example.json'))
data=list(csv.DictReader((folder/'heights.csv').open()))
out=['<svg xmlns="http://www.w3.org/2000/svg" width="952" height="492" viewBox="0 0 952 492" role="img">',
     '<title>Two paths from the same T landing and the effect of new previews on 24 bag endings</title>',
     '<rect width="952" height="492" fill="#f7fafc"/>']
blue='#123452'
green='#006957'
orange='#9a4123'
def text(x,y,s,size=16,color=blue,bold=False,align='start'):
    out.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" text-anchor="{align}" font-family="DejaVu Sans, sans-serif" fill="{color}">{escape(str(s))}</text>')
def box(x,y,w,h,col):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{col}"/>')
text(26,36,'When the fifth dig has to wait',25,bold=True)
text(26,64,'Same first T placement. Numbers show cumulative digs after each lock.',16)
for j in range(10):text(230+j*69,98,'Lock '+str(j+1),13,align='middle')
for k,name in enumerate(['short','long']):
    prefix={tuple(int(m.endswith(',-1')) for m in w) for w in v[name].values()}
    hits,=prefix
    y=111+54*k
    text(26,y+27,['Five by seven','Seven by ten'][k],17,[orange,green][k],True)
    n=0
    for j,b in enumerate(hits):
        x=230+j*69
        n+=b
        box(x-31,y,62,40,[orange,green][k] if b else '#dce5eb')
        text(x,y+27,n,19,'#ffffff' if b else blue,True,'middle')
text(748,137,'Cannot reach 7',15,orange,True)
text(26,232,'Color marks a dig. After the early fifth dig, even perfect foresight cannot recover.',15)
box(24,253,899,1,'#b7c9d4')
text(26,289,'How many of the 24 endings allow seven digs by lock ten?',20,bold=True)
text(26,317,'Maximum ordinary stack height',15)
for x,h in zip((472,590,708,826),range(5,9)):
    text(x,317,str(h)+' rows',15,bold=True,align='middle')
for j,(k,s) in enumerate([(1,'Full Next-5'),(2,'First two moves fixed'),(3,'First three moves fixed'),(6,'First six moves fixed')]):
    y=330+j*37
    text(26,y+22,s,16)
    for x,h in zip((472,590,708,826),range(5,9)):
        r,=[a for a in data if int(a['height'])==h and int(a['fixed'])==k]
        n=int(r['constructive'])
        box(x-56,y,112,31,green if n==24 else '#e0e9ed')
        text(x,y+22,n,17,'#ffffff' if n==24 else blue,True,'middle')
out.append('</svg>')
(folder/'timing.svg').write_text('\n'.join(out)+'\n')
