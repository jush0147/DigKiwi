"""Exploratory case and aggregate chart after the test."""
from twins import *
b,d=map(Path,sys.argv[1:3])
s=DIR/'blind'
z=R.read(s/'chosen.gz')[7]
o=tape(s,7)[z['t']]['observation']
assert o['current']=='J' and o['hold']=='L' and z['t']==82
assert z['q']=='OJILT' and z['mask']==24 and z['h']=='46713'
a,v=z['opts']
assert a['cap']==[815,775,516,768,512,512] and v['cap']==[815,775,516,6,4,4]
raw=subprocess.check_output([b/'case7'],input=encode(list(rules())[162:]),text=True)
assert [line for line in raw.splitlines() if line.startswith('@')]==['@ 0 S 49 0','@ 0 Z 0 0','@ 1 S 83 76','@ 1 Z 38 36']
assert all(row.split()[0]=='6' and row.split()[-1]=='S,-1,1051650'for row in raw.splitlines()[:49])
(d/'landings.txt').write_text(raw)

ink='#1a3245';teal='#007569';brick='#ac471e'
def start(title,height):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 980 {height}" font-family="DejaVu Sans, sans-serif"><title>{title}</title>',
            '<rect width="100%" height="100%" fill="#ffffff"/>']
def txt(x,y,words,size=16,col=ink,anchor='start',weight=400):
    a.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{col}" font-weight="{weight}">{words}</text>')
def rect(x,y,w,h,c,rad=0):
    a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" rx="{rad}"/>')
def done(name):
    (d/name).write_text('\n'.join(a+['</svg>','']))
case,=[row for row in R.read(d/'transport.gz') if row[0]==7 and row[2]==24]
a=start('The same three landings carry a difference forward',516)
txt(32,41,'The next three placements can be identical',26,weight=700)
txt(32,73,'Start 07   ·   82 locks played   ·   Current J   ·   Hold L   ·   Next O J I L T   ·   Bag tail S or Z',16)
for col,(label,ix) in enumerate([('After J',0),('After the same L, J, I',3)]):
    for side in range(2):
        x0=50+col*456+side*222
        txt(x0+99,112,label,16,ink,'middle',600)
        c=case[4+side][ix];op=case[5-side][ix]
        for y in range(-3,6):
            for j in range(10):
                if y<0:
                    color='#9aacba' if j!=int(z['h'][(-y-1)+(0 if ix==0 else 2)])else '#ffffff'
                elif y>=len(c) or not c[y]>>j&1:color='#eef2f5'
                elif op[y]>>j&1:color=ink
                else:color=(teal,brick)[side]
                rect(x0+20*j,130+20*(5-y),18,18,color,1.6)
        txt(x0+99,341,('Hi','Lo')[side],17,(teal,brick)[side],'middle',700)
        txt(x0+99,368,('4 routes' if not ix else ['S or Z works','Neither works'][side]),16,ink,'middle')
txt(490,416,'The colored J cells survive the ordinary clear. Their row indices change together.',17,ink,'middle',600)
txt(490,448,'Each cycle uses three locks, digs two lines and clears one ordinary row.',16,ink,'middle')
txt(490,480,'Only the top three garbage rows are shown. The boards show one feasible route. Wide can choose other moves.',14,ink,'middle')
done('case.svg')
r=json.loads((s/'stats.json').read_bytes())
a=start('Difference in progress after one matched placement',450)
txt(32,41,'The difference persists after Wide takes over',26,weight=700)
txt(32,72,'Hi minus Lo   ·   Cumulative extra garbage lines dug   ·   64 paired starts, 31 interventions',16)
data=[r['d'+str(k)]for k in range(1,25)]
def x(i):return 86+34*(i-1)
def y(z):return round(324-z*209,2)
for k in [0,.25,.5,.75,1]:
    txt(68,y(k)+5,f'{k:.2f}',14,ink,'end')
    rect(x(1),y(k),x(24)-x(1),1,'#d8e2e8')
def line(fun):return [f'{x(i)},{y(fun(z))}'for i,z in enumerate(data,1)]
band=' '.join(line(lambda z:z['ci'][0])+line(lambda z:z['ci'][1])[::-1])
a.append(f'<polygon points="{band}" fill="#d0ebe5"/>')
rect(x(1),y(0),x(24)-x(1),1.5,'#748999')
path=' '.join(line(lambda z:z['mean']))
a.append(f'<polyline points="{path}" fill="none" stroke="{teal}" stroke-width="3"/>')
for j in [1,3,6,9,12,15,18,21,24]:
    txt(x(j),371,j,15,ink,'middle')
for j in [12,24]:
    v=data[j-1]['mean']
    a.append(f'<circle cx="{x(j)}" cy="{y(v)}" r="6" fill="{ink}" stroke="white" stroke-width="2"/>')
    txt(x(j)+11,y(v)-9,f'{v:+.3f}',16,ink,'start',700)
txt(490,402,'Locks after the alternative placement',17,ink,'middle',600)
txt(490,431,'Shading shows pointwise 95% bootstrap intervals. Lock 12 was the primary endpoint.',14,ink,'middle')
done('curve.svg')

# Post hoc groups overlap. Keep all denominators and the unmodified control.
with (s/'paired.csv').open() as handle:
    rows=[{k:int(v) for k,v in r.items() if k not in ('chance','unseen') and not k.endswith('_status')}
          for r in csv.DictReader(handle) if int(r['active'])]
def full(r):
    return r['hi_mask'].bit_count()==r['n'] and not r['lo_mask']
result=[]
for name,keep in [
    ('all_matches',lambda r:True),
    ('all_vs_none',full),
    ('all_vs_none_nonforced',lambda r:full(r) and r['n']>1),
    ('partial',lambda r:not full(r)),
    ('extra_revealed',lambda r:r['revealed_gain']),
    ('other_revealed',lambda r:not r['revealed_gain']),
    ('neither_repeated',lambda r:not (r['hi_both'] or r['lo_both'])),
]:
    group=list(filter(keep,rows))
    r=dict(group=name,count=len(group),wins12=sum(v['d12']>0 for v in group),
           losses12=sum(v['d12']<0 for v in group))
    for k in ['wide12','hi12','lo12','d12','d24','saved','vswide','hi_both','lo_both']:
        r[k]=sum(v[k] for v in group)
    result.append(r)
table(d/'groups.csv',result)
