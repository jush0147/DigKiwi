# own brute force of the 3-row model, first 7 digs, one lock at a time
T={'I':[(0,0),(0,1),(0,2),(0,3)],'S':[(0,0),(1,0),(1,1),(2,1)],'Z':[(0,1),(1,1),(1,0),(2,0)],'T':[(0,0),(1,0),(2,0),(1,1)],'L':[(0,0),(1,0),(2,0),(2,1)],'J':[(0,0),(1,0),(2,0),(0,1)]}
tm={h:set() for h in range(10)}
for p,c in T.items():
    for _ in range(4):
        c=[(y,-x) for x,y in c]; my=min(y for x,y in c); low=[x for x,y in c if y==my]
        if len(low)!=1: continue
        for h in range(10):
            q=[(x-low[0]+h,y-my-1) for x,y in c if y>my]
            if all(0<=x<10 for x,y in q): tm[h].add((p,sum(1<<(10*y+x) for x,y in q)))
print('templates',sum(map(len,tm.values())))
def subs(s,c):
    out={(s,c)};st=[(s,c)]
    while st:
        s,c=st.pop()
        for y in range(3):
            r=(s&((1<<10*y)-1))|(s>>(10*y+10)<<(10*y))
            if s>>(10*y) and (r,c+1) not in out: out.add((r,c+1));st.append((r,c+1))
    return out
def solve(src,holes):
    best={};S={(src[0],0,0,0)};i=0
    while len(best)<len(holes):
        N=set()
        for h,s,c,d in S:
            for p,k in {(h,src[i+1]),(src[i+1],h)}:
                N.add((k,s,c,d))
                if d<len(holes):
                    for s2,c2 in subs(s,c):
                        if 10*c2+bin(s2).count('1')+d<=4*i:
                            for q,m in tm[holes[d]]:
                                if q==p and not m&s2: N.add((k,s2|m,c2,d+1)); best.setdefault(d+1,i+1)
        S={x for x in N if x[3]>=i-3-1 and x[3]<len(holes)}; i+=1
    return best
ref={}
for l in open('lo.csv'): a,b,c=l.split(',');ref[a,int(b)]=int(c)
bad=n=0
for l in list(open('s300.txt'))[:12]:
    a,p,h=l.split();b=solve(p,[int(x) for x in h[:6]])
    for d,t in b.items(): n+=1;bad+=ref[a,d]!=t
print('prefix checks',n,'mismatch',bad)
