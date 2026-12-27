"""Certificate of equality via one common opening and a choice at full relevant information."""
from pair import words
from replay import prefix,games,run,dump
from collections import Counter,defaultdict
import json,subprocess

def solve(z,paths,j,k):
    m=max(0,j-5)
    U=words(z['bag'],m)
    whole={w:set() for w in U}
    by_action=defaultdict(dict)
    for (h,q,d,p),hist in paths:
        if d==k and p==9:kind='A'
        elif d==j:kind='J' if p>=k else 'B'
        else:continue
        for w in U:
            if w.startswith(q):
                whole[w].add(kind)
                by_action[tuple(h)].setdefault((w,kind),[c for u,c in hist])
    # For a word with a joint path only that path is needed.
    needed={(w,c) for w,options in whole.items() for c in (['J'] if 'J' in options else options)}
    for h in sorted(by_action):
        witnesses={key:v for t,rows in by_action.items() if h[:len(t)]==t
                   for key,v in rows.items() if key in needed}
        if set(witnesses)==needed:
            plans=[[w,c,v] for (w,c),v in sorted(witnesses.items())]
            break
    else:raise AssertionError(z)
    assert all(len(v)>=m or k<m and c=='A' for w,c,v in plans)
    common=max((v[:m] for w,c,v in plans),key=len)
    assert all(v[:m]==common[:len(v)] for w,c,v in plans)
    a=sum('A' in cs or 'J' in cs for cs in whole.values())
    b=sum('B' in cs or 'J' in cs for cs in whole.values())
    joint=sum('J' in cs for cs in whole.values())
    split=sum('B' in cs and 'A' in cs and 'J' not in cs for cs in whole.values())
    return common,plans,joint,[[a-t,b-split+t] for t in range(split+1)]

def check():
    roots=list(map(json.loads,open('target/roots')))
    events=list(map(json.loads,open('target/paths')))
    stream={(s,i):g for s,i,g in games()}
    stats=Counter()
    with open('target/certs','w') as out:
        for i,mode,j,k,N,f,both,arms,oracle,omn in map(json.loads,open('target/pairs')):
            if mode!='strict':continue
            assert f==oracle and both==omn
            z=roots[i]
            marks=[x for x in events[i] if x[2]==j or (x[2]==k and x[3]==9)]
            if not marks:
                assert f==[[0,0]]
                stats['empty']+=1
                continue
            paths=subprocess.run(['target/release/multi-return','trace'],input=json.dumps(z),
                                 capture_output=True,text=True,check=True)
            assert json.loads(paths.stdout)==events[i]
            raw=list(map(json.loads,paths.stderr.splitlines()))
            common,plans,joint,points=solve(z,raw,j,k)
            assert joint==both and points==f
            name,num,t=z['id']
            g=stream[name,num]
            stats.update(positive=1,words=N,paths=len(plans),common_locks=len(common))
            cases=[prefix(name,num,g,t,w+c,w,p) for w,c,p in plans]
            replays=run(cases)
            for w,c,p in plans:
                path=replays[w+c]
                assert path[t][:5]==[100-z['left'],9,z['pile'],z['hold'],z['tape'][0]]
                assert ''.join(path[t][5])==z['tape'][1:]
                got=''.join('D' if row[8] else 'P' for row in path[t:-1])
                A=got.startswith('D'*k)
                B=got.count('D')==j and got.count('P')<=1
                assert (A,B)==(c in 'AJ',c in 'BJ')
                stats.update(prefix=t,locks=len(p))
            dump(out,[i,common,plans])
    print(dict(stats))

if __name__=='__main__':check()
