"""Monitor all live strict-return obligations. Entries are digits of a monotone tuple."""
from collections import Counter
from itertools import combinations_with_replacement
from math import comb
import json

def advance(r,w,d,p):
    assert 1<=d and 1<=p
    # r contains only previously unfinished goals, and not the fresh one.
    # Append the current w and discard obligations already over budget.
    b=len(r)
    if p>b:return (0,)*b
    floor=r[p-1]
    return tuple(max(0,v-d) if v>floor else 0 for v in r[p:]+(w,)*p)

def unpack(r):
    return tuple((v,s) for s,v in enumerate(r) if v and (s==0 or v>r[s-1]))

def direct(s,starts,t,w,b):
    older=[]
    for u in starts:
        if u>=t:break
        d=s[u:t].count('D')
        p=t-u-d
        if d<w and p<=b:older.append((w-d,b-p))
    return tuple(older)

def build(r,w):
    state=(0,)*len(r)
    goals=unpack(r)+((w,len(r)),)
    if len(goals)==1:return advance(state,w,w,1)
    for (a,p),(z,q) in zip(goals,goals[1:]):
        state=advance(state,w,z-a,q-p)
    return state

def tests(w,b):
    states=list(combinations_with_replacement(range(w),b))
    assert len(states)==comb(w+b-1,b)
    seen=set()
    for r in states:
        assert build(r,w)==r
        # Outcomes of D^a C^(j+1) D^(w-a) on the previously pending windows.
        fingerprint=tuple(all(a>=n or j<s for n,s in unpack(r)) for j in range(b) for a in range(w))
        assert fingerprint==tuple(a>=r[j] for j in range(b) for a in range(w))
        assert fingerprint not in seen
        seen.add(fingerprint)
    return len(seen)

def actual(b):
    all_states=Counter()
    counts=Counter()
    hits=Counter()
    num=Counter()
    proofs={}
    for name,i,s,starts,_ in map(json.loads,open('target/games')):
        r=(0,)*b
        total=0
        for k,t in enumerate(starts):
            got=s[t:t+9+b].count('D')>=9
            num[got]+=1
            total+=got
            if not k:continue
            d=s[starts[k-1]:t].count('D')
            r=advance(r,9,d,t-starts[k-1]-d)
            assert unpack(r)==direct(s,starts,t,9,b)
            all_states[r]+=1
            counts[len(unpack(r))]+=1
            if b==2:proofs.setdefault(r,(name,i,t))
        hits[total]+=1
    print('allow',b,'hit',num[True],'of',sum(num.values()),'games_without_hits',hits[0],
          'states',len(all_states),'of',comb(8+b,b),'active',sorted(counts.items()))
    return all_states,proofs

if __name__=='__main__':
    for w in range(2,10):
        print('checked',w,[tests(w,b) for b in range(6)])
    for b in [1,2,3,4,5,6,7,8,9,10,12,15]:
        states,examples=actual(b)
        if b==2:
            missing=set(combinations_with_replacement(range(9),b))-set(states)
            assert missing=={(1,6),(1,8)}
            with open('target/states','w') as f:
                for x in combinations_with_replacement(range(9),b):
                    print(json.dumps([x,states[x],examples.get(x)],separators=(',',':')),file=f)
