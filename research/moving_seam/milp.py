"""Cross-check raw incidence, without variable elimination or the width solver."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.optimize import milp, Bounds, LinearConstraint
from game import Game
from roots_mid import read


def verify(g,at,p,levels,r,s):
    # 0-1 variables for each physical exit, obligation, partial node and action.
    # Each row requires sum(successors) >= selected.
    num=len(p)
    names={e:i for i,e in enumerate(p)}
    name={k:i for i,k in enumerate(at+list(g.rule),num)}
    n=len(name)+num
    ind=[]
    col=[]
    val=[]
    rows=0

    def force(i,targets):
        nonlocal rows
        ind.append(rows)
        col.append(i)
        val.append(-1.)
        for j in targets:
            ind.append(rows)
            col.append(j)
            val.append(1.)
        rows+=1

    for i,w in at:
        force(name[i,w],(names[e] for e,m in g.labels[i].items() if m&w))
    for key,choices in g.rule.items():
        ids=[]
        for branch in choices.values():
            ids.append(n)
            for u in branch:force(n,[name[u]])
            n+=1
        force(name[key],ids)
    mat=coo_matrix((val,(ind,col)),shape=(rows,n)).tocsc()
    cost=np.zeros(n)
    cost[:num]=1
    conditions=LinearConstraint(mat,0,np.inf)
    for h,depth in enumerate(levels):
        hi=np.ones(n)
        hi[:num]=[int(g.states[e][1] in depth) for e in p]
        for protect,expected in [(False,r[h][0]),(True,s[h])]:
            lo=np.zeros(n)
            lo[name[0,g.all]]=1
            if protect:lo[num:num+len(at)]=1
            result=milp(cost,integrality=1,bounds=Bounds(lo,hi),constraints=conditions,
                        options={'mip_rel_gap':0.0})
            assert result.success and abs(result.fun-len(expected))<1e-6
            assert all(hi[names[e]]==1 for e in expected)
            # Test the submitted assignment separately.
            ok={k:any(e in expected and mask&k[1] for e,mask in g.labels[k[0]].items())
                for k in at}
            if protect:assert all(ok.values())
            for u,B in g.rule.items():
                ok[u]=any(all(ok[v] for v in branch) for branch in B.values())
            assert ok[0,g.all]


if __name__=='__main__':
    count=0
    for i,(x,t,r,s) in enumerate(zip(read('input'),read('input.graph'),read('analysis'),
                                    read('strong'),strict=True)):
        if not r:continue
        g=Game(x,t)
        g.score()
        g.compile()
        a,p=g.pattern()
        k=g.g
        verify(g,a,p,[(k-2,),(k-1,),(k,),(k-1,k),(k-2,k-1,k)],r[-1],s[0])
        count+=10
    print('checked optima',count)
