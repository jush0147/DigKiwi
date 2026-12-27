"""Exploratory exact example. Vary only the preview newly revealed at lock 72."""
from proof import upper
from factor import *

def show(b,d):
    rows=[json.loads(z) for z in gzip.open(ROOT/'delay/blind/47.jsonl.gz')][:-1]
    o=rows[72]['observation']
    prev=rows[71]['observation']
    assert prev['hold']=='O' and prev['next']==list('LJTIL')
    assert sorted(pool(prev))==sorted('IOTSZJ')
    assert o['current']+''.join(o['next'])=='LJTILZ' and o['hold']=='O'
    assert o['garbage_rows']==6 and holes(o)=='612676' and cap(o)==[952,784]
    assert rows[72]['decision']['inputs']==['CCW','Right','Right','HD']
    words=['LJTIL'+q for q in pool(prev)]
    queries=[('6126',w,'O',2,952,784) for w in words]
    request=(47,72,('6126','LJTILZ','O',sum(code(q[-2:]) for q in words),6,2,952,784))
    line,=batch(b,[request])
    assert '/' not in line
    m,u=parse(line)
    assert u.bit_count()==5 and len(m)==2 and all(v.bit_count()==4 for v in m.values())
    out={}
    for w,(n,ground),(k,sky) in zip(words,upper(b,queries,False),upper(b,queries,True),strict=True):
        viable={a for a,v in m.items() if v&code(w[-2:])}
        assert {p[0] for p in sky}=={p[0] for p in ground}==viable
        obs=dict(o,next=list(w[1:]))
        paths={}
        for p,(steps,ng,held) in zip(sky,check([(obs,'',p) for p in sky]),strict=True):
            assert sum(v['digs'] for v in steps)==4 and len(steps)<=6
            paths[p[0]]=dict(route=p,keys=[step['keys'] for step in steps])
        out[w[-1]]=dict(ground_nodes=n,sky_nodes=k,paths=paths)
    assert list(out['S']['paths'])==['6,3,5,-1']
    assert list(out['Z']['paths'])==['6,3,4,1']
    assert not out['O']['paths']
    (d/'last.json').write_text(json.dumps(dict(observation=o,prior=prev,final=out),indent=1)+'\n')
if __name__=='__main__':show(*map(Path,sys.argv[1:]))
