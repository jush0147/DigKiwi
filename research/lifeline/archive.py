"""Recover the observed trajectories for all 64 Wide tails at the #375 root."""
import sys,gzip,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'shortfall'))
from verify import advance,OUT

def games():
    case=json.loads((OUT/'manifest.json').read_bytes())['cases'][2]
    assert case['root']['t']==114
    for j in range(0,16,2):
        by={(v['i'],v['arm']):v for v in json.load(gzip.open(OUT/f'114-{j:02}.json.gz'))}
        for i,tape in enumerate(sum(case['runs'][j:j+2],[])):
            world=j*4+i
            q,h=tape['q'],tape['h']
            w=by[i,'W']
            assert all(w['trace']==by[i,k]['trace']for k in ('P0','F0'))
            o=case['root']['o']
            observations=[]
            for k,keys in enumerate(w['trace']):
                observations.append(o)
                o=advance(o,keys,q[k:],h[30-o['remaining']:])
            assert o==w['final']and not o['remaining']
            yield dict(world=world,q=q,h=h,score=o['locked'],obs=observations,trace=w['trace'])

if __name__=='__main__':
    g=list(games())
    assert [x['world']for x in g if x['score']==160]==[34]
    print(json.dumps(g[34]))
