"""Checks outside the primary score comparison."""
import json,sys
from pathlib import Path
from itertools import permutations
from order import allowed,forms
from cover import bounds
from verify import advance,OUT

def check(path):
    def read(k):return json.loads((path/(k+'.json')).read_bytes())
    roots=read('choices')
    root=roots[2]
    assert root['t']==114
    o=root['o']
    commute=read('commute')
    assert sorted(w['xy']for w in commute)==sorted(''.join(x)for x in permutations(root['pool'],2))
    h=[(1023^r).bit_length()-1 for r in reversed(o['rows'][:9])]
    routes=set()
    for w in commute:
        q=o['current']+''.join(o['next'])+w['xy']+next(x for x in root['pool']if x not in w['xy'])
        assert w['fixedKeys'][:2]==root['arms'][2]['keys']
        assert w['fixedKeys'][0]==w['freeKeys'][0]
        for a in ['fixed','free']:
            s=o
            used=''
            for k,keys in enumerate(w[a+'Keys']):
                used+=s['hold']if keys[0]=='Hold'else s['current']
                s=advance(s,keys,q[k:],h[o['remaining']-s['remaining']:])
                if k==1:assert s==w[a]
            assert used==('LIT'if a=='fixed'else 'LTI')
            s['next'][-1]=None
            assert s==w['end']
            routes.add((a,str(w[a+'Keys'])))
    cycle=read('cycle')
    assert cycle['i']==12 and cycle['t']==39
    s=cycle['o']
    h=[(1023^r).bit_length()-1 for r in reversed(s['rows'][:9])]
    h.append((h[-1]+1)%10)
    for k,keys in enumerate(cycle['keys']):
        s=advance(s,keys,('ISJTZLIO'[k:]),h[81-s['remaining']:])
    assert s['remaining']==80 and s['hold']=='I'and s['garbage_rows']==9
    assert s['rows'][9:13]==[991,1013,775,514] and s['rows'][8]==1019
    assert (2,2,2,2)in forms and (8,24,8)in forms and (32,224)in forms
    assert bounds([991,1013,775])==[8,2,3,3,3]
    assert not allowed((991,1013,775),3) and allowed((991,1013,775),4)
    assert bounds([809])==[5,2,3,3,3]
    assert bounds([391,4,4])==[23,6,6,6,6]
    assert bounds([879,951])==[4,1,2,2,4]
    stats=read('stats')
    assert stats['status']=={'finish':1664}and stats['locks']==106781
    assert min(v['best'] for g in stats['arms'].values()for v in g.values())==160
    assert read('handoff')['scoreDifferences']['change']['mean']==2.0703125
    # The sampled previews and garbage must be crossed, not four IID draws.
    m=json.loads((OUT/'manifest.json').read_bytes())
    assert len(list(OUT.glob('*.json.gz')))==32
    for c in m['cases']:
        assert len(c['runs'])==16
        for a,b,c1,d in c['runs']:
            assert a['q']==b['q']and c1['q']==d['q']and a['h']==c1['h']and b['h']==d['h']
    print('Additional witness locks',6*len(commute)+2,'distinct scripts at 114',len(routes))

if __name__=='__main__':check(Path(sys.argv[1]))
