"""Recompute each first move in isolation, no equivalence reduction, from a fresh native pass."""
import json,subprocess
from itertools import combinations
from data import records,expand
from analysis import clock
from front import frontier
from digits import dense

def run():
    i=1105
    a=list(map(json.loads,open('target/roots')))[i]
    with open('target/four','w') as out:
        for key,B,t,f in records():
            if key not in [(i,3,5,'L'),(i,1,5,'I')]:continue
            _,x,y,q=key
            print('condition',key,B,t,flush=True)
            z=subprocess.run(['target/release/old-deadline','native','2','quiet',str(x),str(y),q],
                             input=json.dumps(a),text=True,check=True,capture_output=True)
            last,live,r=expand(a,json.loads(z.stdout),clock(a,'11'),{(x,q):[y]})
            paths=r[x,y,q]
            F,M=frontier(last,live,paths,q,3)
            assert tuple(F)==f and M==t[:-1]
            n=B[0]
            v=dense(f,n)
            scores={}
            assert v[0]>0
            budgets=(0,30,45,60) if q=='L' else (0,12,48,60)
            top=[[] for k in budgets]
            for action in sorted({h[0] for h in paths}):
                sub={h:g for h,g in paths.items() if h[0]==action}
                row,_=frontier(last,live,sub,q,3)
                values=dense(row,n)
                if (q,(action,)) not in live:values=(-1,)*n+values[-1:]
                scores[action]=values
                for j,c in enumerate(budgets):
                    if values[c]==v[c]:top[j].append(action)
                print(action,[values[c] for c in budgets])
            assert all(top) and len(set().union(*top))==sum(map(len,top))
            assert tuple(map(max,zip(*scores.values())))==v
            wins=[]
            for arms in combinations(scores,4):
                if tuple(map(max,zip(*(scores[h] for h in arms))))==v:wins.append(arms)
            assert wins
            print('disjoint',budgets,top,'minimal covers',len(wins))
            print(json.dumps([key,scores,wins,json.loads(z.stdout)],separators=(',',':')),file=out)
if __name__=='__main__':run()
