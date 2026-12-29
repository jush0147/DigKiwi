"""Compile exact tables. Validate every read count against independent lower bounds."""
from formula import *
from compose import evaluate

def compile_program(t,i):
    sizes=[len(set(w[:d] for w in t.words)) for d in range(3)]
    omit=set(OMIT.get(i,()))
    def walk(u):
        if not u.routes:return None
        if not u.actions:
            return None if u.routes[0] in omit else t.labels[u.routes[0]]
        W,H=sizes[u.w],9**u.h
        options=[]
        for child in u.actions.values():
            sub=walk(child)
            if sub is None:continue
            if isinstance(sub,list) and sub[:2]==[W,H]:
                options.extend(sub[2])
            else:options.append(sub)
        if not options:return None
        if len(options)==1:return options[0]
        return [W,H,options]
    return walk(t.root)

def stats(code):
    if code is None:return 0,0,0
    if isinstance(code,int):return 1,0,1
    w,h,sub=code
    a,b,c=zip(*(stats(v) for v in sub))
    return sum(a),sum(b)+1,max(c)+1

def main():
    results=list(csv.DictReader(open('target/roots.csv')))
    counts=Counter()
    depth=0
    with open('target/programs','w') as out:
        for i,c,n,r in rows():
            t=Tree(c,r)
            p=compile_program(t,i)
            holes=[f'{z:02}' for z in hole_pairs(t)]
            row=[c[0],t.words,holes,list(t.exits),p]
            s=json.dumps(row,separators=(',',':'))
            print(s,file=out)
            if not r:continue
            _,_,_,exits,program=json.loads(s)
            d=results[i]
            leaves,nodes,k=stats(program)
            assert leaves*len(t.words)*81==int(d['minimum'])
            assert evaluate(program,payoff(t).reshape(len(t.ids),len(t.words),81))==int(d['live'])
            # An arbitrary exit-dependent continuation with scores at most 30.
            a=np.arange(len(t.ids)*len(t.words)*81,dtype=np.int64).reshape(len(t.ids),-1)
            a=((a*137+13*i)^(a>>3))%31
            assert evaluate(program,a.reshape(len(t.ids),len(t.words),81))==value(t,a)
            if i<3517:
                counts.update(leaves=leaves,nodes=nodes,programs=1,expanded=int(d['minimum']))
                depth=max(depth,k)
    print('stored and expanded',sorted(counts.items()),'max depth including leaf',depth)

if __name__=='__main__':main()
