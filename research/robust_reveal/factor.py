"""Post hoc resolution of the board over the registered diagram budget.
Check one fixed opening before taking the product over the first new letter.
"""
from reprice import memo
import family
family.cache=memo
from compile_tree import build,FULL,DEFER
from cuts import choose,rule,code
from audit import atoms,history,scalar,tables,partitions
import sys,json,gc

def resolve(z,dual):
    root=8704
    blocks=[]
    cuts=[]
    proof=[]
    values=[0,0]
    counts=[1,1]
    witnesses=[]
    for letter in sorted({x['w'][0]for x in z['items']}):
        items=[x for x in z['items'] if x['w'][0]==letter]
        f,keys,solve=build(5,items,1500000,dual)
        j=keys.index(root)
        exact,delayed=solve(FULL),solve(DEFER)
        a,b=exact[j],delayed[j]
        assert all(f.either(b,x)==b for i,x in enumerate(exact)if i!=j)
        mass=lambda x:1 if x in (0,9)else 2
        weights=[272*mass(r)*mass(s)//(18-mass(r)) for w,r,s,e in f.worlds]
        for index,x in enumerate([b,a]):
            values[index]+=f.score(x,weights)
            counts[index]*=f.count(x)
        n,mask=f.gap(a,b)
        if mask:witnesses.append(f.pieces(mask))
        info=dict(letter=letter,atoms=len(f.worlds),moves=keys,size=0 if not mask else n)
        blocks.append((info,items,f,solve,j,a,b))
    for k in range(1,11):
        while (candidate:=choose(1,cuts,1,k)):
            p=candidate[0]
            for info,items,f,solve,j,a,b in blocks:
                v=solve(p)[j]
                if v==a:continue
                w=f.pieces(f.gap(a,v)[1])
                edges=rule(w,p)
                assert edges and (edges,0)not in cuts
                cuts.append((edges,0))
                proof.append([code(p),w])
                break
            else:break
        if candidate:break
    labels=code(candidate[0])
    for alt in partitions(k-1):
        assert any(all(alt[x]==alt[y] for x,y in edges)for edges,_ in cuts)
    infos=[]
    for info,items,f,solve,j,a,b in blocks:
        info['nodes']=len(f.nodes)
        verify_block(info,items,f,a,b,dual,root,labels,proof)
        infos.append(info)
        f.free()
        gc.collect()
    return dict(mode='both' if dual else 'loose',opening=root,labels=labels,k=k,values=values,
                counts=list(map(str,counts)),witness=min(witnesses,key=len,default=[]),cuts=proof,blocks=infos)

def verify_block(info,items,f,a,b,dual,root,labels,proof):
    W=atoms(items,dual)
    make=history(items,5,W)
    build,count,gap=tables()
    u=make('0123456789')
    v=make('0000000000')
    A=build({root:u[root]})
    B=build({root:v[root]})
    assert A==build({root:make(labels)[root]})
    assert (count(A),count(B))==(f.count(a),f.count(b))
    assert (gap(A,B)if A!=B else 0)==info['size']
    u[root]=v[root]
    assert build(u)==B
    for p,w in proof:
        if w[0][0][0]!=info['letter']:continue
        mask=sum(1<<W.index(x)for x in w)
        assert scalar(make('0123456789',mask))==len(w)>scalar(make(p,mask))

if __name__=='__main__':
    rows=[json.loads(x)for x in sys.stdin if x.startswith('{"i":50,"t":35,')]
    assert len(rows)==1
    print(json.dumps([resolve(rows[0],d)for d in (False,True)],indent=2))
