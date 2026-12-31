"""luckfill.py PRICES PICKS-NET PICKS-LUCK LUCKY_EXAM_DIR: does Luck, whose own futures hide the holes, already fill up first where V2 Wide's word is blind to it? Not registered."""
import json,sys,os,numpy as np
D=sys.argv[4]; src=open(os.path.join(D,'exam.py')).read(); sys.path.insert(0,D); exec(src[src.index('import gzip'):src.index('E, P, ms = ')])
C={}
for l in open(sys.argv[1]):
    v=l.rstrip('\n').split('\t'); C[v[0],int(v[1])]=[np.array([float(y) for y in x.split(';')[4].split(',')])/1000 for x in v[4:]] if len(v)>5 else []
price=lambda c,h:-np.log(np.mean(np.exp(-h*(c-c.mean()))))/h+c.mean() if h else c.mean()
pc=lambda x:bin(x).count('1'); B={}
for f in sys.argv[2:4]:
    for l in open(f):
        s,t,v,o,*arms=l.rstrip('\n').split('\t'); k=(s,int(t)); o=json.loads(o); v=[x.split(',') for x in v.split(';')]; w=[float(x[3]) for x in v]; v=[tuple(map(int,x[:3])) for x in v]
        b=B.setdefault(k,(o,v,w,{}))
        for a in arms:
            n,r=a.split('=',1); p=np.zeros(len(v))
            for q in r.split(' ',1)[1].split('|'):
                i,d=q.split('*',1); z=after(o,json.loads(d))
                if z in v: p[v.index(z)]+=int(i)
            b[3][n]=p/p.sum()
seeds=sorted({k[0] for k in C}); n=len(seeds); N=np.bincount([seeds.index(k[0]) for k in C],minlength=n); W=np.random.default_rng(3).multinomial(n,np.ones(n)/n,20000)
def ci(x):
    a=np.zeros(n)
    for s,y in x: a[seeds.index(s)]+=y
    a=a/.00535; q=(W@a)/(W@N); return '%+.3f%% [%+.3f, %+.3f]'%(a.sum()/N.sum(),*np.percentile(q,[2.5,97.5]))
MOST={3:.07,4:.07,5:.07,6:.04,7:.01}
tab={}; gains={}
for k,(o,v,w,arms) in B.items():
    g=o['garbage_rows']; n0=sum(pc(r) for r in o['rows'][g:]); put=[not x[2] and pc(x[0])==n0+4 for x in v]; c=C[k]
    if not any(put) or all(put): continue
    i=min((j for j in range(len(v)) if put[j]),key=lambda j:w[j]); j=min((j for j in range(len(v)) if not put[j]),key=lambda j:w[j]); gap=w[i]-w[j]
    m=min(len(c[i]),len(c[j]))
    for a,p in arms.items():
        if abs(gap)<=.1:
            t=tab.setdefault((a,'3-5' if g<6 else str(g)),[]); t.append((p[np.array(put)].sum(),))
        for h in (0,1.35):
            # the rule on top: where the player took the best lock that clears a row (or for Luck any that does), take the best that clears nothing
            y=0.
            if g in MOST and gap<=MOST[g] : y=p[j]*(price(c[j][:m],h)-price(c[i][:m],h))
            gains.setdefault((a,h),[]).append((k[0],y))
            if h==1.35 and g in MOST and gap<=MOST[g]: gains.setdefault((a,'changed'),[]).append(p[j])
for a in ('r48','lr','le'):
    print(a,'plays a lock that clears nothing where the best of both kinds are within 0.1:',', '.join('%s rows in view %.0f%% of %d'%(g,100*np.mean([x[0] for x in tab[a,g]]),len(tab[a,g])) for g in ('3-5','6','7','8','9')))
    print('   the rule on top of it: changes %.1f of %d boards; T 0 %s, T 1.35 %s'%(sum(gains[a,'changed']),N.sum(),ci(gains[a,0]),ci(gains[a,1.35])))
