"""Construct all Pareto vertices from explicit histories, skipping pruning across stages for the final union."""
from itertools import permutations
import subprocess,json
from witness import replay
from score import readlines,P,X

def keep(candidates):
    out={}
    highest=-1
    for k in sorted(candidates,reverse=True):
        if k[1]>highest:
            out[k]=candidates[k]
            highest=k[1]
    return out

def build(tree,left):
    if not left:
        return {(1,tree['goal']==2):[tree]}
    by_action={}
    for action,draws in tree.items():
        partial={(0,0):[]}
        for child in draws.values():
            choices=build(child,left-1)
            partial={(i+k,j+l):r+t for (i,j),r in partial.items() for (k,l),t in choices.items()}
        by_action.update(partial)
    return keep(by_action)

def compute(a,x,y,q,mode):
    m=len(a['holes'])-2
    assert len(a['q'])==7 and m==3
    p=subprocess.run(['target/release/second-hole',mode,'2','trace',str(x),str(y),q],
                     input=json.dumps(a),text=True,capture_output=True,check=True)
    tree={}
    tails=[''.join(t) for t in permutations(P.replace(q,''),3)]
    for l in p.stderr.splitlines():
        (hx,*draws),mask,path=json.loads(l)
        assert hx==x
        pre=''.join(P[j] for j in draws if j!=7)
        assert mask==X or mask>>y&1
        goal=1 if mask==X else 2
        for tail in tails:
            if not (q+tail).startswith(pre):continue
            node=tree
            for action,letter in zip(path,tail):
                node=node.setdefault(tuple(action),{}).setdefault(letter,{})
            if goal>node.get('goal',0):
                node.update(goal=goal,path=path,tail=q+tail)
    return build(tree,3)

data=list(readlines('roots'))
all_paths=[]
for x,y,q in [(8,1,'I'),(8,5,'I'),(8,1,'J')]:
    results={}
    for mode in ['lazy','force','raw','free','drop']:
        results[mode]=compute(data[30],x,y,q,mode)
        print(x,y,q,mode,list(results[mode]))
    assert results['lazy'].keys()==results['raw'].keys()==results['force'].keys()
    for (i,j),rows in results['lazy'].items():
        assert i==len({r['tail'] for r in rows})==len(rows) and j==sum(r['goal']==2 for r in rows)
        all_paths.extend(dict(data[30],idx=30,x=x,y=y,policy=f'{q}-{i}-{j}',**r) for r in rows)
replay(all_paths)
