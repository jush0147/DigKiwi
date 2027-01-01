"""Use a separate engine and its shape generator for keys and independent bounds."""
from report import games,missing
import sys,json
from collections import Counter
from itertools import permutations
sys.path.insert(0,'../o_choice')
from witness import holes,advance,TYPES,landings
from make import emit
sys.path.insert(0,'../late_branch')
from second_check import replay

def ready(a):
    g=a['garbage_rows']
    return any(c[0][0]==g-1 and cost<=39
               for c,cost in landings(tuple(a['rows']),g,a['hold'],False).items())

def selected(path,stats):
    f=iter(map(json.loads,open(path)))
    for i,s,tr,end,data in games():
        q,gar={},{}
        stats['wideLocks']+=replay([(v['observation'],v['decision']['inputs'])for v in tr],100-end['cleared'],q,gar)
        assert all(len(set(q[t] for t in range(k,min(k+7,len(q)))))==min(7,len(q)-k) for k in range(0,len(q),7))
        assert all(gar[j]!=gar[j-1] for j in range(1,len(gar)))
        for v in data:
            if v['m']!=3:continue
            for h in missing(v,0):
                item=next(f)
                assert (item['i'],item['t'],item['h'])==(i,v['t'],h)
                o=tr[v['t']]['observation']
                yield o,v,item
    assert next(f,None) is None

def jobs(path):
    for n,(o,v,item)in enumerate(selected(path,Counter())):
        a=o['rows'][o['garbage_rows']:]
        while a and not a[-1]:a.pop()
        q=o['current']+''.join(o['next'])
        for j,x in enumerate(item['answers']):
            yield str(n)+'_'+str(j),o['hold'],a,holes(o)[:8],q+x['word']

def check(path):
    stats=Counter()
    for o,v,item in selected(path,stats):
        h=item['h']
        stats['targets']+=1
        stats['clean']+=item['clean']
        coords=holes(o)
        by_prefix={}
        allw=set()
        ends=set()
        for x in item['answers']:
            assert x['word'][0]==h and x['word']in x['keys']
            for w,inputs in x['keys'].items():
                assert w not in allw and w.replace(h,'')==x['word'][1:]
                allw.add(w)
                assert len(inputs)==9
                q=o['current']+''.join(o['next'])+w+TYPES
                a=o
                for j,keys in enumerate(inputs):
                    # Same keys for every equal observable history.
                    assert by_prefix.setdefault((j,w[:j]),keys)==keys
                    p=a['hold'] if keys[0]=='Hold' else a['current']
                    assert TYPES[x['path'][j][0]]==p
                    a=advance(a,keys,q[j:],coords[o['remaining']-a['remaining']:])
                    stats['replayedLocks']+=1
                assert a['hold']==h and o['remaining']-a['remaining']==7
                if item['clean']:assert ready(a)
                g=a['garbage_rows']
                cap=a['rows'][g:]
                while cap and not cap[-1]:cap.pop()
                assert ','.join(map(str,[h,g,*cap]))==x['end']
                ends.add(x['end'])
        assert len(ends)==2 and allw==set(map(''.join,permutations(v['pool'])))
        stats['orders']+=len(allw)
    return stats

if __name__=='__main__':
    if sys.argv[1]=='input':emit(jobs(sys.argv[2]))
    else:print(json.dumps(check(sys.argv[2]),indent=2))
