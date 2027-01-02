"""Compile supports to branch certificates, independently of the cost-only DP."""
from collections import defaultdict
from cases import *
from stream import NAMES

def trim(entries):
    # (cost, mask) -> {world: ((input label, action), ...)}
    keep={}
    for k,m in sorted(entries,key=lambda t:(t[0],-t[1].bit_count(),t[1])):
        if all(m&y!=m for _,y in keep):keep[k,m]=entries[k,m]
    return keep

def compile_routes(paths,mode,M,keep=15):
    # Variables at each path edge: dig, true refill and post-hand action.
    # Public top changes only on a dig.
    def visit(sub,d=0,cap=1,t=0):
        if d==4:
            m=union(sub.values())
            return {(1,m):{xy:()for xy in bits(m)}}
        # The third dig reveals x. Same labels may be reused across public signals.
        if d==3:
            separate=defaultdict(dict)
            for path,mask in sub.items():
                for x in {i//10 for i in bits(mask)}:
                    separate[x][path]=mask & (1023<<(10*x))
            if len(separate)>1:
                now={(0,0):{}}
                for child in separate.values():
                    take=visit(child,d,cap,t)
                    now=trim({(max(k,l),m|n):h|g for (k,m),h in now.items()
                              for (l,n),g in take.items()})
                return now
        children=defaultdict(dict)
        for path,m in sub.items():
            a=path[0]
            children[a][path[1:]]=children[a].get(path[1:],0)|m
        tab={(0,0):{}}
        for (a,dig,refill),child in children.items():
            wipe=((refill and mode in ('reload','both'))or
                  (dig and d==2 and mode in ('erase','both')))
            take=visit(child,d+dig,1 if wipe or not (keep>>t&1) else M,t+1)
            nxt=tab.copy()
            for (k,m),plans in tab.items():
                for (l,n),ways in take.items():
                    if k+l>2*cap or not n&~m:continue
                    ext={w:(((k+(seq[0][0]if seq else 0))//2,a),)+seq
                         for w,seq in ways.items()if not m>>w&1}
                    nxt[k+l,m|n]=plans|ext
            tab=trim(nxt)
        del tab[0,0]
        return trim({((k+1)//2,m):p for (k,m),p in tab.items()})
    return {m:p for (k,m),p in visit(paths).items()}

def convert(data,initial):
    out={}
    for (p,at),mask in data.items():
        edges=[]
        prev=initial
        for j,a in enumerate(p):
            nd=j!=at
            z=not nd and 0<j and mass(a)==prev+4
            edges.append((a,nd,z))
            prev=mass(a)
        assert sum(d for a,d,z in edges)==4
        out[tuple(edges)]=mask
    return out

def check(program,data,init,mode,M,keep=15):
    nodes=defaultdict(set)
    for w,seq in program.items():
        p=tuple(a for label,a in seq)
        at,=[t for (path,t),m in data.items()if path==p and m>>w&1]
        d=0
        prev=init
        assert seq[0][0]==0
        for j,(label,a)in enumerate(seq):
            assert 0<=label<M
            next_label=seq[j+1][0] if j+1<len(seq)else 0
            if not (keep>>j&1):assert next_label==0
            public=(p[:j],w//10 if d==3 else None)
            nodes[public,label].add((a,next_label))
            if j==at:
                if j and mass(a)==prev+4 and mode in ('reload','both'):assert next_label==0
            else:
                d+=1
                if d==3 and mode in ('erase','both'):assert next_label==0
            prev=mass(a)
        assert d==4
    assert all(len(ways)<=2 for ways in nodes.values())

def analyze(tag,row):
    families=[]
    scripts=[]
    all_z=defaultdict(list)
    focus=CASES[tag][-1]
    for key,data in jobs([row]):
        z=key[2]
        tree=Tree(data)
        init=sum(t.bit_count()for t in row[3][z][2])
        paths=convert(data,init)
        scores=[]
        for mode in NAMES:
            triple=[]
            for M in (1,2,8):
                f=tree.solve(M,mode)
                triple.append(f)
                all_z[mode,M].extend(f)
                if mode!='old' and M!=8:
                    programs=compile_routes(paths,mode,M)
                    assert set(f)==set(programs),(tag,z,mode,M)
                    for m,plan in programs.items():
                        assert m==sum(1<<i for i in plan)
                        check(plan,data,init,mode,M)
                        scripts.append([z,mode,M,hex(m),sorted(plan.items())])
            assert triple[1]==triple[2]
            scores.append([sizes(f)[0]for f in triple])
            families.append([z,mode,[[hex(x)for x in f]for f in triple]])
        print(tag,z,'available',tree.total.bit_count(),'scores',scores)
    save(tag+'-families',families)
    save(tag+'-plans',scripts)
    total={k:maximal(f)for k,f in all_z.items()}
    save(tag+'-global',([mode,M,[hex(m)for m in total[mode,M]]]for mode,M in total))
    print('global',tag,[(mode,sizes(total[mode,8])[0],len(total[mode,8]))for mode in NAMES],
          'certificates',len(scripts),'worlds',sum(len(p[-1])for p in scripts))

if __name__=='__main__':
    for tag,row in zip(CASES,read('fast'),strict=True):analyze(tag,row)
