"""Discovery, outside the blind diagnostic. Try scripts ending on nonidentical old boards."""
from construct import *
from collections import defaultdict
@lru_cache(100000)
def reach(b,p):
    return {x for a,x,c,m in digs(b) if a==p}
def generate():
    for b,path in itertools.islice(prefixes(),500):
        if sum(x.bit_count() for x in b)!=8: continue
        f,hs,cmd=first(b,path)
        for x in range(9):
            row=3<<x
            if any(v&row for v in b):continue
            c=(row|b[0],row|b[1],b[2])
            if 1023 in c:continue
            paths=defaultdict(set)
            for p1,h1,c1,m1 in digs(c):
                if h1==path[-1][1]:continue
                for p2,h2,c2,m2 in digs(c1):
                    if p2==p1 or h2==h1:continue
                    for p3,h3,c3,m3 in digs(c2):
                        if p3 in (p1,p2) or h2==h3:continue
                        paths[(str(h1)+str(h2)+str(h3),p1+p2+p3)].add(c3)
            group=defaultdict(set)
            for (holes,a),states in paths.items():
                for u in sorted(set(f)-set(a)-{'O'}):
                    # Source orders producing the same three played types with residue u.
                    for word in reverse(a,u):
                        for b3 in states:group[holes,word].add((u,b3))
            for (holes,word),states in group.items():
                if len(states)<2:continue
                for v in sorted(set(f)-set(word)-{'O'}):
                    masks=[(reach(s,u)|reach(s,v))-{int(holes[-1])} for u,s in states]
                    if len(set().union(*masks))==9 and max(map(len,masks))<9:
                        tail=word+v+''.join(sorted(set(f)-set(word+v)))
                        yield (b,f,hs,cmd,x,holes,tail)
@lru_cache(None)
def reverse(a,u):
    if not a:return [u]
    return [z+y for x,y in [(a[-1],u),(u,a[-1])] for z in reverse(a[:-1],x)]
def test():
    import subprocess,analyze
    for j,ex in enumerate(generate()):
        b,f,hs,cmd,x,holes,tail=ex
        root=dict(id='adaptive',holes=holes,pile=list(b)+[0,0],tape='O'+tail[:6],q=tail[6])
        out=json.loads(subprocess.check_output(['target/release/solve'],input=json.dumps(root).encode()))
        r=analyze.calc(root,out)
        if r['live']==r['den']>r['fixed']:
            print('found',j,ex,r)
            print(json.dumps(root))
            print(json.dumps(out))
            return
        if j>=500:break
if __name__=='__main__':test()
