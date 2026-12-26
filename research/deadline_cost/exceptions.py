"""Tight exception probability and a concrete conflict before the second reveal."""
from witness import *
from math import log2

def test(build,dst):
    words=suffix('ISJL')
    masks=defaultdict(dict)
    for line in (dst/'prefixes.txt').read_text().splitlines():
        r,l,m1,m2,m3,b=line.split()
        masks[int(r),int(l)][m2,m3]=int(b)
    # At five rows these failures have different causes. For the latter two
    # the sets of viable second moves are disjoint before source eight.
    for r in range(4,9):
        assert masks[r,1]==masks[r,2]
    second={w:sorted({a for (a,b),f in masks[5,1].items() if f>>j&1}) for j,w in enumerate(words)}
    assert [w for w,x in second.items() if not x]==['JSIL']
    assert second['JISL']==['4,1,4,1'] and second['JSLI']==['4,1,0,2']
    for h in (6,7):
        assert max(v.bit_count() for v in masks[h,1].values())==20
    i,o,d,c=next(v for v in old() if v[0]==60)
    a=packet(o,7,choices=[c['move']])
    req=(*a[:10],6,6,*a[10:])
    raw=subprocess.check_output([build/'rare','proof','full'],text=True,input=encode([*rules(),req]))
    result,=parse10(raw)
    v=result.paths[c['move']]
    assert set(v)==set(words)
    compatible(v)
    templates=json.loads((dst/'bit.json').read_text())['prefix']
    cover={}
    for name,route in templates.items():
        m=masks[6,1][tuple(route[1:3])]
        cover[name]=[w for j,w in enumerate(words) if not m>>j&1]
    # With these first two actions, this is the only partition by the first
    # new source that works. The second new source permits a 20/4 split.
    assert {w[0] for w in cover['IJ']}==set('SL')
    assert {w[0] for w in cover['SL']}==set('IJ')
    assert {c for (b,c) in masks[6,1] if b==templates['IJ'][1]}=={t[2] for t in templates.values()}
    assert cover['IJ']==[w for w in words if w[:2] in ('SL','LS')]
    keys={}
    jobs=[(o,w,r) for w,r in v.items()]
    for (_,w,r),(steps,g,h) in zip(jobs,check(jobs),strict=True):
        assert r[:6]==templates['SL' if w[:2] in ('SL','LS') else 'IJ']
        assert len(r)==10 and sum(x['digs'] for x in steps)==7 and all(len(x['cap'])<=6 for x in steps)
        keys[w]=[x['keys'] for x in steps]
    compatible(keys)
    counts=sorted(Counter(tuple(r[:6]) for r in v.values()).values())
    assert counts==[4,20]
    out=dict(second_at_five=second,excluded_at_six=cover,counts=counts,
             entropy_bits=-sum(n/24*log2(n/24) for n in counts),routes=v,keys=keys)
    (dst/'exceptions.json').write_text(json.dumps(out,indent=2)+'\n')
    print(cover,counts,out['entropy_bits'])

if __name__=='__main__':test(*map(Path,sys.argv[1:]))
