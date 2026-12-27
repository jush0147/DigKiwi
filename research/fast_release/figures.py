"""Deterministic vector plots derived from registered totals and case 03."""
from pathlib import Path
import gzip,json
import sys
src=Path(__file__).resolve().parent
s=src/'blind'
out=Path(sys.argv[1])
ink='#173247'
accent='#126f69'
orange='#af4824'
def start(title):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 920 460" font-family="DejaVu Sans, sans-serif"><title>{title}</title>',
            '<rect width="920" height="460" fill="white"/>']
def text(x,y,words,size=16,color=ink,anchor='start',bold=400):
    a.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{anchor}" font-weight="{bold}">{words}</text>')
def finish(path):
    (out/path).write_text('\n'.join(a+['</svg>','']))
def rect(x,y,w,h,c):
    a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" rx="2"/>')
r=json.loads((s/'report.json').read_bytes())
a=start('Average extra garbage lines dug, relative to V2 Wide')
text(32,39,'The lead was gone three locks after the target',26,ink,bold=700)
text(32,71,'Mean extra garbage lines dug relative to V2 Wide   ·   64 paired starts',17)
def x(t):return 93+(t-1)*32
def y(z):return round(193-146*z,2)
data=[r['delta'+str(t)]for t in range(1,25)]
for val in [0.5,0,-0.5,-1]:
    text(73,y(val)+6,f'{val:+.1f}'if val else '0',15,anchor='end')
    rect(x(1),y(val),x(24)-x(1),1,'#d4e1e7')
def pts(key):
    return [f'{x(t)},{y(key(z))}' for t,z in enumerate(data,1)]
band=' '.join(pts(lambda z:z['ci'][0])+pts(lambda z:z['ci'][1])[::-1])
a.append(f'<polygon points="{band}" fill="#cae4ec" opacity=".74"/>')
rect(x(1),y(0),x(24)-x(1),1.4,'#657e8e')
line=' '.join(pts(lambda z:z['mean']))
a.append(f'<polyline points="{line}" stroke="{ink}" stroke-width="3.4" fill="none"/>')
for t in [1,3,6,9,12,15,18,21,24]:
    text(x(t),385,t,15,anchor='middle')
for t,col in [(9,accent),(24,orange)]:
    v=data[t-1]['mean']
    a.append(f'<circle cx="{x(t)}" cy="{y(v)}" r="6" fill="{col}" stroke="white" stroke-width="2"/>')
    text(x(t)+12,y(v)+5,f'{v:+.3f}',17,col,bold=700)
text(460,410,'Locks since the first decision',16,anchor='middle',bold=600)
text(32,440,'Shading shows pointwise 95% paired bootstrap intervals. Lock 24 was the primary endpoint.',14)
finish('paired.svg')

def load(f):
    return json.loads(gzip.decompress(f.read_bytes()))
a=start('Two legal I placements at position 03')
ev=load(s/'events.gz')[3]
o=json.loads(gzip.open(s/'03.jsonl.gz').readlines()[ev['t']])['observation']
z=dict(load(src/'extra/alternative.gz'))[3]
term={(i,w,tuple(p)):c for i,w,p,c,b in load(src/'extra/terminations.gz')}
assert o['current']=='I' and o['hold']=='Z' and o['garbage_rows']==7
text(32,37,'One I piece, two different objectives',26,bold=700)
text(32,68,'Start 03   ·   16 locks played   ·   Hold Z   ·   Next O J L I J   ·   60 possible extensions',16)
for arm,(col,x0) in enumerate([(orange,142),(accent,561)]):
    center=x0+109
    paths=z[arm]
    actions={p[0] for _,w,p,_ in paths}
    assert actions==[{'0,1,5,-1'},{'0,1,9,0'}][arm]
    p,r,c,b=map(int,next(iter(actions)).split(','))
    text(center,104,['Maximize six digs','Require no extra cells'][arm],19,col,'middle',700)
    for u in range(-5,5):
        for j in range(10):
            filled=(o['rows'][7+u]>>j)&1
            marked=c==j and b<=u<b+4
            assert not (filled and marked)
            color=col if marked else ('#98a9b3' if u<0 else ink) if filled else '#eef3f5'
            rect(x0+j*22,120+22*(4-u),20,20,color)
    cells={term[3,w[:len(p)-6],tuple(p)]for _,w,p,_ in paths}
    assert len(cells)==1 and len({len(p)for _,w,p,_ in paths})==1
    text(center,371,f'{len(paths)} / 60 successful extensions',18,col,'middle',700)
    text(center,398,f'{cells.pop()} ordinary cells left on each win',16,ink,'middle')
text(460,437,'Before line clear. Five garbage rows shown. Both plans start with five ordinary cells.',15,ink,'middle')
finish('first.svg')
