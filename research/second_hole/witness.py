"""Recompute one information set from explicit paths. Each witness respects Next-5."""
from collections import defaultdict
import subprocess, json
from score import P,X,domain,readlines,solve

def witness(idx,a,x,y,q,mode='lazy'):
    m=len(a['holes'])-2
    p=subprocess.run(['target/release/second-hole',mode,'2','trace',str(x),str(y),q],
                     input=json.dumps(a),capture_output=True,text=True,check=True)
    z=json.loads(p.stdout)
    check,=[v for v in solve(a,z,True) if v[:3]==(x,y,q)]
    last=domain(a['q'],m)[0]
    tails=[''.join(P[i] for i in t+(k,)) for t,ks in last.items() for k in ks if P[t[0]]==q]
    tree={}
    for line in p.stderr.splitlines():
        (h,*d),mask,path=json.loads(line)
        assert h==x
        typ=1 if mask==X else 2
        if typ==2:assert mask>>y&1
        pre=''.join(P[i] for i in d if i!=7)
        for tail in tails:
            if not tail.startswith(pre):continue
            node=tree
            for j in range(m):
                node=node.setdefault(tuple(path[j]),{}).setdefault(tail[j+1],{})
            if typ>node.get('goal',0):node.update(goal=typ,path=path,tail=tail)
    def counts(rows):
        return (len(rows),sum(r['goal']==2 for r in rows))
    def choose(node,j,order):
        if j==m:return [node]
        def cost(rows):
            u,v=counts(rows)
            return [(u,v),(v,u),(u+v,u)][order]
        groups=[[r for child in children.values() for r in choose(child,j+1,order)]
                for b,children in node.items()]
        return max(groups,key=cost,default=[])
    chosen=[choose(tree,0,k) for k in range(3)]
    assert [counts(r) for r in chosen[:2]]==[(check[3],check[5]),(check[6],check[4])]
    assert sum(counts(chosen[2]))==check[8]
    print(idx,x,y,q,mode,'out of',len(tails),'X,Y,Y|X,X|Y,immediate,max_sum',*check[3:])
    if mode=='lazy':
        for key,rows in zip(['X','Y'],chosen):
            for r in rows:
                yield dict(a,idx=idx,x=x,y=y,policy=key,**r)

def replay(items):
    data=''.join(json.dumps(v)+'\n' for v in items)
    p=subprocess.run(['target/release/replay'],input=data,text=True,capture_output=True)
    assert p.returncode==0,p.stderr
    seen={}
    n=steps=0
    with open('target/replay','w') as f:
        for a,line in zip(items,p.stdout.splitlines(),strict=True):
            i,k,x,y,t,actions=json.loads(line)
            assert (i,k,x,y,t)==(a['idx'],a['policy'],a['x'],a['y'],a['tail'])
            for j,row in enumerate(actions):
                obs=(i,) if j==0 else (i,k,x,y,t[:j],j)
                assert seen.setdefault(obs,row)==row
            n+=1
            steps+=len(actions)
            f.write(line+'\n')
            if i==92:print(k,t,' '.join(p+':'+word for p,word,*_ in actions))
    print(n,'paths',steps,'locks')

if __name__=='__main__':
    roots=list(readlines('roots'))
    paths=[]
    for i,x,y,q in [(92,5,8,'O'),(73,7,4,'O'),(3,1,3,'L'),(30,7,1,'I'),(1536,5,1,'O')]:
        for mode in ['lazy','drop','free','force']:
            paths.extend(witness(i,roots[i],x,y,q,mode))
    replay(paths)
