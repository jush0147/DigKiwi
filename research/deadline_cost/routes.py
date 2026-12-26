"""Replay the public success set after Pick's first action, including unrealized words."""
from witness import *

def audit(src,build,dst):
    panel=json.loads(gzip.decompress((dst/'atlas.gz').read_bytes()))
    picks=list(csv.DictReader((dst/'picks.csv').open()))
    history=dict(tapes(src))
    cases=[];jobs=[]
    for item in panel:
        i=item['i']
        p=picks[i]
        t=int(p['t'])
        o=history[i][t]['observation']
        event=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))['first']
        tok=event['move' if int(p['select']) else 'wide']
        query=packet(o,7,choices=[tok])
        result,=parse10(compute(build,[query],['proof']))
        assert result.actions.get(tok)==item['masks']['free'].get(tok)
        words=suffix(pool(o))
        mask=result.actions.get(tok,[0])[0]
        plans=result.paths.get(tok,{})
        assert set(plans)=={w for j,w in enumerate(words) if mask>>j&1}
        compatible(plans)
        cases.append(dict(i=i,first=tok,plans=plans,keys={}))
        jobs.extend((o,w,r) for w,r in plans.items())
    def chunks():
        for j in range(0,len(jobs),256):yield from check(jobs[j:j+256])
    replay=chunks()
    locks=0
    for case in cases:
        for word,route in case['plans'].items():
            steps,g,h=next(replay)
            assert len(steps)==len(route)<=10 and sum(x['digs'] for x in steps)==7
            case['keys'][word]=[s['keys'] for s in steps]
            locks+=len(steps)
        compatible(case['keys'])
    assert next(replay,None) is None
    dump(dst/'pick_paths.gz',json.dumps(cases,separators=(',',':')).encode())
    print('Public Pick continuations',len(cases),len(jobs),locks,flush=True)

if __name__=='__main__':audit(*map(Path,sys.argv[1:]))
