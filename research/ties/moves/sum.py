import sys,collections
R=[l.rstrip('\n').split(' ',3) for l in open(sys.argv[1])]; N=int(sys.argv[2]) if len(sys.argv)>2 else 400
c=collections.defaultdict(lambda:[0,0,0.,0]); bad=0; types=collections.Counter(); w=collections.Counter()
for r in R:
    a=r[2].split(','); left=int(a[1])
    if len(a)<5: bad+=1; continue
    if a[2]=='-': c[left][3]+=1; continue
    d=float(a[4]); x=c[left]; x[0]+=1; x[1]+=d>1e-6; x[2]+=d
    if d>1e-6:
        L=[y.split(':') for y in r[3].split()]; me=next(y for y in L if y[0][0]=='*'); low=min(float(y[2]) for y in L); t='sees the future' if float(me[2])<low+1e-4 else 'other'; types[t]+=1; w[t]+=d
print(len(R),'decisions read,',bad,'odd lines or locks the solver does not have')
for k in sorted(c): print(f'{k} holes left: {c[k][0]} decisions, {c[k][1]} wrong, {c[k][2]/N:.4f} locks a game; too large {c[k][3]}')
print('all',sum(x[2] for x in c.values())/N,dict(types),{k:v/N for k,v in w.items()})
