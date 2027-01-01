"""Verify every policy using a second simulator and an unrelated lower garbage stream."""
from report import games
from collections import Counter
from itertools import permutations
import json,sys
sys.path.insert(0,'../o_choice')
from witness import holes,advance,TYPES
from make import poses
sys.path.insert(0,'../late_branch')
from second_check import replay

shapes=dict(poses())
def checkstep(a,b,s,keys):
    p,rot,x,y=s>>12,(s>>9)&3,(s>>5)&15,(s&31)-1
    g=a['garbage_rows']
    assert TYPES[p]==(a['hold']if keys[0]=='Hold'else a['current'])
    assert a['remaining']-b['remaining']==int(y==-1)
    cap=a['rows'][g:]
    for l,m in enumerate(shapes[p,rot,x]):
        if y+l==-1:assert m^1023==a['rows'][g-1]
        else:
            assert not cap[y+l]&m
            cap[y+l]|=m
    cap=[v for v in cap if v!=1023]
    while cap and cap[-1]==0:cap.pop()
    want=b['rows'][b['garbage_rows']:]
    while want and want[-1]==0:want.pop()
    assert cap==want
    return cap

def check(o,w,h,r,keysets,stats):
    coords=holes(o)
    assert set(keysets)==set(r['scripts'])=={'base','patch','keep','exact','full'}
    expected=dict(base=r['start'],patch=r['lock'][-1],keep=r['keep'],full=r['best'],exact=r['best'])
    won={}
    for name,pol in r['scripts'].items():
        prefix={}
        wins=set()
        assert len(pol)==24
        for j,letters in enumerate(permutations(w)):
            word=''.join(letters)
            assert len(pol[j])==7
            for l,c in enumerate(TYPES):
                route=pol[j][l]
                keys=keysets[name][j][l]
                if name=='patch':assert keys[:5]==keysets['base'][j][l][:5]
                path=route['path']
                assert len(keys)==len(path) in (10,11)
                actual=word+c
                q=o['current']+''.join(o['next'])+actual+TYPES.replace(c,'')+TYPES
                a=o
                tail=''
                for n,(step,code)in enumerate(zip(keys,path,strict=True)):
                    assert prefix.setdefault((n,actual[:n]),step)==step
                    if n==6:reserve=a['hold']
                    if 6<=n<10:tail+=TYPES[code>>12]
                    b=advance(a,step,q[n:],coords[o['remaining']-a['remaining']:])
                    cap=checkstep(a,b,code,step)
                    a=b
                    stats['locks']+=1
                    if n==9:
                        assert a['hold']==h and o['remaining']-a['remaining']==8
                        assert route['k']==tail.index(reserve)+1
                        if name=='base':assert route['k']==1
                        assert route['end']==','.join(map(str,[h,a['garbage_rows'],*cap]))
                    if n==10:
                        assert o['remaining']-a['remaining']==9
                        wins.add(actual)
                stats['scripts']+=1
        assert len(wins)==expected[name]
        won[name]=wins
    assert won['base']<=won['patch'] and won['base']<=won['keep']

def main(files):
    keys={}
    for filename in files:
        for r in map(json.loads,open(filename)):
            k=(r['i'],r['t'],r['h'])
            assert k not in keys
            keys[k]=r['keys']
    stats=Counter()
    for i,s,tr,end,data in games():
        q,gar={},{}
        stats['wideLocks']+=replay([(v['observation'],v['decision']['inputs'])for v in tr],100-end['cleared'],q,gar)
        assert all(len(set(q[t] for t in range(k,min(k+7,len(q)))))==min(7,len(q)-k)for k in range(0,len(q),7))
        assert all(gar[j]!=gar[j-1] for j in range(1,len(gar)))
        for v in data:
            for h,r in v['choices'].items():
                stats['targets']+=1
                check(tr[v['t']]['observation'],v['pool'],h,r,keys.pop((i,v['t'],h)),stats)
    assert not keys
    print(json.dumps(stats,indent=2))
if __name__=='__main__':main(sys.argv[1:])
