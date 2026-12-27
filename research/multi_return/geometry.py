"""Upper bound via grounded shapes with unrestricted movement and height, all future draws known."""
import sys,json
from collections import Counter
sys.path.insert(0,'../double_return')
from ceiling import move,trim,choose
from pair import words

def relax(z,j,k):
    m=max(0,j-5)
    universe=words(z['bag'],m)
    holes=tuple(map(int,z['holes']))
    branches=[('',{(trim(z['pile']),z['hold'],0,0)})]
    done={p:set() for p in 'ABJ'}
    states=0
    for n in range(j+1):
        new=[]
        for q,S in branches:
            states+=len(S)
            draw=[z['tape'][n]] if n<6 else sorted({w[len(q)] for w in universe if w.startswith(q)})
            for p in draw:
                suffix=q+p if n>=6 else ''
                todo=set()
                for b,h,d,r in S:
                    for u,v in choose(p,h):
                        for c in move(b,holes[d],u,True):
                            if d+1==k and not r:done['A'].add(suffix)
                            if d+1==j:
                                done['B'].add(suffix)
                                if r==0 or r>k:done['J'].add(suffix)
                            else:todo.add((c,v,d+1,r))
                        if not r:
                            for c in move(b,holes[d],u,False):todo.add((c,v,d,d+1))
                if todo:new.append((suffix,todo))
        branches=new
    return states,[sorted(w for w in universe if any(w.startswith(e) for e in done[x])) for x in 'ABJ']

def run():
    roots=list(map(json.loads,open('target/roots')))
    s=Counter()
    ex=[]
    heights=Counter()
    with open('target/relaxed','w') as out:
        for i,mode,j,k,N,f,both,arms,oracle,omn in map(json.loads,open('target/pairs')):
            if mode!='strict' and i!=2277:continue
            size,goal=relax(roots[i],j,k)
            a,b,h=map(len,goal)
            shared=len(set(goal[0])&set(goal[1]))-h
            ceiling=[[a-r,b-shared+r] for r in range(shared+1)]
            assert omn<=h and f[0][0]<=a and f[-1][1]<=b and max(u+v for u,v in f)<=a+b-shared
            assert i!=6801 or (a,b,h)==(7,7,0)
            if mode=='strict':
                s.update(roots=1,nodes=size,curve=ceiling==f,oracle=ceiling==oracle,joint=both==h)
                H=roots[i]['height']
                heights[H]+=1
                # A direct dig only reaches ordinary row 3. A single non-dig
                # can add at most four rows. Otherwise require a tight upper bound.
                if ceiling!=f or both!=h:
                    assert max(H,3)+4<=9
                    ex.append(i)
            if i in [2277,6768,6801,6857]:print('case',i,a,b,h,'of',N)
            print(json.dumps([i,size,goal],separators=(',',':')),file=out)
    print(dict(s))
    print('not tight',ex)
    print('height',sorted(heights.items()),'loose heights', [roots[i]['height'] for i in ex])
if __name__=='__main__':run()
