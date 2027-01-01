"""Extract distinct budget-sensitive decisions from the shortened games.

This is a post hoc diagnostic. The input file never contains future labels.
"""
from collections import defaultdict
import json,subprocess,sys
from pathlib import Path
from records import games
sys.path.insert(0,'../hidden_price')
from validate import weight,holes,advance,replay,TYPES,checkmove,words
from sixth import controls
from fractions import Fraction

def labels(route,s,j):
    return (route['w'][:j],route['R']if j>=route['jR']else None,s if j>=route['jS']else None)
def mass(r,s):
    return 272*weight(r)*weight(s)//(18-weight(r))
def tree(items):
    root={}
    for route in items:
        for s in range(10):
            if not(route['mask']>>s&1):continue
            d=root
            for j in range(1,max(route['jS'],len(route['w']))+1):
                d=d.setdefault(route['stem'][j-1],{}).setdefault(labels(route,s,j),{})
            e=route['early']>>s&1
            w=mass(route['R'],s)
            d[None]=max(d.get(None,(0,0,0)),(w*e,w,w*(1+e)))
    def solve(d):
        if None in d:
            assert len(d)==1
            return d[None]
        d['scores']={m:tuple(map(sum,zip(*(solve(child)for child in branches.values()))))
                     for m,branches in d.items()}
        d['best']=tuple(map(max,zip(*d['scores'].values())))
        return d['best']
    solve(root)
    return root

def fork(d):
    path=[]
    while True:
        e,l,z=d['best']
        assert e+l>z
        same=sorted(k for k,x in d['scores'].items()if x[:2]==(e,l))
        if not same:return d,path
        # Select one common maximizer then one observation where the
        # remaining trade-off is largest in unnormalized probability mass.
        k=same[0]
        states=[(x['best'][0]+x['best'][1]-x['best'][2],obs,x)
                for obs,x in d[k].items()if 'best'in x]
        loss,obs,d=max(states,key=lambda a:(a[0],str(a[1])))
        assert loss>0
        path.append((k,obs))

def prefixes(o,obs):
    discarded=o['remaining']-(o['garbage_rows']+2)
    prefix=[({**a,'remaining':a['remaining']-discarded},k)for a,k in obs[:o['locked']]]
    return prefix,{**o,'remaining':o['remaining']-discarded}
def question(i,obs,a,trial,number):
    t=a['t']
    orig=obs[t][0]
    prefix,o=prefixes(orig,obs)
    assert o['remaining']==o['garbage_rows']+2 and words(o)==trial['bag']
    root=tree(trial['items'])
    assert {k:(v[0],v[2],v[-1])for k,v in trial['head']}==root['scores']
    if sum(root['best'][:2])==root['best'][2]:return None
    d,path=fork(root)
    q=o['current']+''.join(o['next'])
    g=o['garbage_rows']
    H=holes(o)[:g]
    known,r,s=path[-1][1]if path else ('',None,None)
    # Conditional mass includes failures and unknown columns, even if
    # they occur in none of the successful routes.
    U=sum(mass(x,y)for x in range(10)for y in range(10)
          if x!=H[-1]and x!=y and r in [x,None] and s in [y,None])
    U*=sum(w.startswith(known)for w in trial['bag'])
    q+=known
    while len(q)<6+len(path):
        phase=(t+1+len(q))%7
        q+=next(c for c in TYPES if not phase or c not in q[-phase:])
    for v in (r,s):H.append((H[-1]+1)%10 if v is None else v)
    actions=[]
    for j,(k,(w,x,y)) in enumerate(path):
        keys=(['Hold']if TYPES[k>>12]!=o['current']else [])+controls(tuple(o['rows']),o['garbage_rows'],k)
        prefix.append((o,keys))
        after=advance(o,keys,q[j:],H[j:])
        checkmove(o,after,keys,k)
        assert after['remaining']==o['remaining']-1
        jseen=j+1+after['garbage_rows']-g
        assert (x is not None)==(jseen>=1)and(y is not None)==(jseen>=2)
        actions.append(keys)
        o=after
    # Include a legal early move to verify the transition into the question.
    early,late,z=d['best']
    assert 0<early<=late<=U
    key=min(k for k,v in d['scores'].items()if v[0]==early)
    last=(['Hold']if TYPES[key>>12]!=o['current']else [])+controls(tuple(o['rows']),o['garbage_rows'],key)
    Q,h={},{}
    assert replay(prefix+[(o,last)],o['remaining']-1,Q,h)==o['locked']+1
    assert all(len(set(Q[k]for k in range(j,min(j+7,len(Q)))))==min(7,len(Q)-j)for j in range(0,len(Q),7))
    assert all(h[j]!=h[j-1]for j in sorted(h)[1:])
    moves=[dict(key=k,piece=TYPES[k>>12],rotation=k>>9&3,x=k>>5&15,y=(k&31)-1,
                early=v[0],late=v[1])for k,v in sorted(d['scores'].items())]
    e=[m['key']for m in moves if m['early']==early]
    l=[m['key']for m in moves if m['late']==late]
    assert not set(e)&set(l)
    gap=early+late-max(m['early']+m['late']for m in moves)
    assert gap>0
    rem=o['remaining']
    return dict(id=number,observation=o,budgets=[rem,rem+1]),dict(id=number,i=i,t=t,
        level=100-orig['remaining']+g+2,common=actions,unit=U,early=e,late=l,moves=moves,
        rootUnchanged=a['head']==trial['head'],loss=str(Fraction(gap,2*U)))

if __name__=='__main__':
    selected=[]
    for i,end,obs,rows in games():
        for row in rows:
            a=row['joint']
            if not a['head']:continue
            best=list(map(max,zip(*(v for k,v in a['head']))))
            if best[0]+best[2]>best[-1]:selected.append((i,obs,a))
    lines=subprocess.check_output(['node','finish.mjs'],input=json.dumps(
        [obs[a['t']][0]for _,obs,a in selected]).encode()).splitlines()
    questions,answers=[],[]
    seen={}
    for (i,obs,a),line in zip(selected,lines,strict=True):
        pair=question(i,obs,a,json.loads(line),len(questions))
        if not pair:continue
        tag=json.dumps(pair[0]['observation'],sort_keys=True)
        if tag in seen:
            old=answers[seen[tag]]
            assert old['moves']==pair[1]['moves'] and old['unit']==pair[1]['unit']
            old.setdefault('aliases',[]).append({k:pair[1][k]for k in ('i','t','common','rootUnchanged')})
            continue
        seen[tag]=len(questions)
        questions.append(pair[0])
        answers.append(pair[1])
    assert len(answers)==18
    assert len(answers)+sum(len(v.get('aliases',()))for v in answers)==21
    for name,data in [('questions',questions),('answers',answers)]:
        with open(Path(sys.argv[1])/(name+'.json'),'w')as f:print(json.dumps(data,indent=2),file=f)
    print('finite tasks',len(questions),'distinct public states',len(set(json.dumps(x['observation'])for x in questions)),
          'unchanged scores',sum(x['rootUnchanged']for x in answers))
