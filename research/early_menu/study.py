"""Compare every action with #205's repaired Bellman tables. No solver calls here."""
import json,lzma,sys
from collections import Counter,defaultdict
from itertools import combinations,zip_longest
from fractions import Fraction as F
from pathlib import Path
W=[1]+[2]*8+[1]
ZERO=[0]*10
out=Path('evidence')
out.mkdir(exist_ok=True)
save='--save' in sys.argv
def record(name,data):
    if save:(out/name).write_bytes(lzma.compress(data))
    assert lzma.open(out/name).read()==data,name
def pairs(keys):
    return list(combinations(keys,2)) if len(keys)>1 else [(keys[0],keys[0])]
def strength(u,v):
    return sum(w*max(a,b) for w,a,b in zip(W,u,v))
def strip(path):
    return b''.join(json.dumps(json.loads(s)[1:],separators=(',',':')).encode()+b'\n' for s in open(path))
def data(key):
    if '--archive' in sys.argv:
        return map(json.loads,lzma.open(out/(key+'.xz')))
    name='target/'+({'bounds':'interval','full':'full.bench','prune':'prune.bench','act':'act.bench'}[key])
    b=strip(name)
    record(key+'.xz',b)
    return map(json.loads,b.splitlines())
def evaluate(plan,cells):
    ok={}
    seen=set()
    for j,v,b,c,mask in plan:
        assert j not in seen and 0<=mask<1024
        seen.add(j)
        got=sum(W[y]*cells[j].get(c if mask>>y&1 else b,ZERO)[y] for y in range(10))
        assert v==got or v==-1
        if got:ok[j]=got
    return ok

def verify():
    totals=Counter()
    per=Counter()
    loss=Counter()
    bad=set()
    witnesses=[]
    def stream():
        with lzma.open('corrected/rows.xz') as rows,lzma.open('corrected/menus.xz') as menus:
            yield from zip_longest(map(json.loads,rows),menus,data('bounds'),data('full'),data('prune'),data('act'))
    for idx,(z,menu,(ground,raw),(base,(b_cnt,_,base_policy)),(run,(c,stage,new_policy)),(act,(less,stage2,actions))) in enumerate(stream()):
        assert stage==ground and base['rows']==c['baseline']==b_cnt['baseline']
        assert run['rows']==c['baseline']+c['rescans']
        totals.update(c)
        for pre,st in [('full',base),('prune',run),('stage',stage)]:
            totals.update({pre+'_'+k:v for k,v in st.items()})
        truth=defaultdict(dict)
        for q,rows in z['data'].items():
            for b,arr in rows.items():
                for x,s in arr:
                    truth[z['q'].index(q)*10+x][b]=s
        must=evaluate(base_policy,truth)
        assert evaluate(new_policy,truth)==evaluate(actions,truth)==must
        assert stage==stage2 and c['menus']==less['menus']
        assert all(v>0 for _,v,*_ in new_policy+base_policy)
        totals.update({'act_'+k:v for k,v in act.items()})
        totals.update({'act_'+k:less[k] for k in ('rescans','requests')})
        cells=defaultdict(dict)
        for b,j,l,h in raw:
            t=truth[j].get(b,ZERO)
            assert all(u<=v<=w for u,v,w in zip(l,t,h))
            cells[j][b]=l,h,t
        assert all(set(v)<=cells[j].keys() for j,v in truth.items())
        assert len(cells)==c['positive_upper']
        for j,_,b,e,_ in base_policy+new_policy+actions:
            assert b in cells[j] and e in cells[j]
        assert all(list(d)==sorted(d,key=lambda b:int(b,16)) for d in cells.values())
        assert set(must)=={j for j in truth if truth[j]}
        per.update(root=1,positive=len(must),num=9*len(z['q']),roots_with_rescan=int(bool(c['rescans'])))
        a=list(map(int,menu.split()))
        assert idx==a[0] and a[2]==z['n']*len(z['q'])*272*(18-W[z['h']])
        score=Counter()
        for j,d in cells.items():
            x=j%10
            assert x!=z['h']
            mult=W[x]*(272//(18-W[x]))
            best=[(-1,-1,-1),(-1,-1,-1)]
            choice=[None,None]
            value=0
            for b,e in pairs(list(d)):
                lo,hi,real=(strength(p,q) for p,q in zip(d[b],d[e]))
                value=max(value,real)
                for k,key in enumerate([(lo,hi),(hi,lo)]):
                    if key>best[k][:2]:
                        best[k]=key+(real,)
                        choice[k]=(b,e)
            assert value==must.get(j,0),(idx,j)
            score['true']+=mult*value
            score['floor']+=mult*best[0][0]
            score['ceiling']+=mult*best[1][0]
            for k,u in enumerate(['low','high']):
                score[u]+=mult*best[k][2]
                if best[k][2]!=value:
                    loss[u]+=1
                    bad.add((u,idx))
                    if len(d)<=4 and k==0:
                        witnesses.append((idx,j,z['q'][j//10],best,choice,value,d))
        assert score['true']==a[4]
        if idx==229:
            assert z['n']==120
            assert must[34]==120 and must[44]==136
        if idx==1608:
            assert z['n']==120 and must[53]==465
        for key,v in score.items():per[key]+=F(v,a[2])
        per['blind']+=F(a[3],a[2])
        per['all']+=F(a[-1],a[2])
    assert per['root']==1842
    print('roots, groups, positive, roots requesting exact follow-up',per['root'],per['num'],per['positive'],per['roots_with_rescan'])
    print('group, row and query totals',dict(totals))
    for k in ('floor','low','high','blind','true','all','ceiling'):
        print(k, f"{float(100*per[k]/per['root']):.8f}", (f'loss in {loss[k]} groups, {sum(v==k for v,i in bad)} roots' if k in ('low','high') else '') or '-')
    print('low / high menu loss (chosen rows evaluated exactly, in percentage points)',*[float(100*(per['true']-per[k])/per['root']) for k in ['low','high']])
    print('small counterexample',json.dumps(min(witnesses,key=lambda a:len(a[-1])),separators=(',',':')))
if __name__=='__main__':verify()
