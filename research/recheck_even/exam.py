"""exam.py DIR(research/even)   The exam of #400 again from the raw picks and prices, written without looking up exam.py's estimator beyond the file formats. Mean price of the picks, first price as zero; walks resampled."""
import gzip,json,sys,numpy as np
D=sys.argv[1]; CUT=len(sys.argv)>2; T='IOTSZJL'
B={'I':'....XXXX........','O':'.....XX..XX.....'}
def forms(p):
    base={'I':[(0,0),(0,1),(0,2),(0,3)],'O':[(0,0),(0,1),(1,0),(1,1)],'T':[(0,0),(0,1),(0,2),(1,1)],'S':[(0,0),(0,1),(1,1),(1,2)],'Z':[(1,0),(1,1),(0,1),(0,2)],'J':[(0,0),(0,1),(0,2),(1,0)],'L':[(0,0),(0,1),(0,2),(1,2)]}[p]
    r=[base]
    for _ in range(3): r.append([(-x,y) for y,x in r[-1]])   # clockwise, y up
    return [[(y-min(a for a,_ in c),x-min(b for _,b in c)) for y,x in c] for c in r]
F={p:forms(p) for p in T}
price={}
for l in gzip.open(D+'/exam/prices.csv.gz','rt'):
    h,*r=l.split('|')[0].strip().split(';'); s,t=h.split(',')[:2]; price[s,int(t)]=[list(map(float,x.split(',')[1:])) for x in r]
rows=[]; bad=0; lost=0; tot=0
G={}
for l in gzip.open(D+'/results/picks.tsv.gz','rt'):
    s,t,v,o,*arms=l.rstrip('\n').split('\t'); o=json.loads(o); g=o['garbage_rows']
    v=[tuple(map(int,x.split(',')[:3])) for x in v.split(';')]; p=price[s,int(t)]
    if CUT: k=min(map(len,p)); m=[sum(x[:k])/k/1000 for x in p]   # the replays that every lock has
    else: m=[sum(b-a for a,b in zip(p[0],x))/min(len(p[0]),len(x))/1000 for x in p]   # each lock against the first one, on all replays both have
    rec={}
    for a in arms:
        name,rest=a.split('=',1); val=n=0
        for q in rest.split(' ',1)[1].split('|'):
            c,d=q.split('*',1); c=int(c); d=json.loads(d); w=list(o['rows'])+[0]*4
            for y,x in F[d['piece']][d['rotation']]:
                bit=1<<(x+d['column']); bad+=bool(w[y+d['row']]&bit); w[y+d['row']]|=bit
            hold=o['current'] if d['inputs'][0]=='Hold' else o['hold']
            key=(sum(r<<10*i for i,r in enumerate(r for r in w[g:] if r!=1023)),T.index(hold),int(any(r==1023 for r in w[:g])))
            tot+=c
            if key in v: val+=c*(m[v.index(key)]-m[0]); n+=c
            else: lost+=c; n+=c
        rec[name]=-val/n
    G[s,int(t)]=(rec,o)
print('overlapping cells',bad,'; picks without a price',lost,'of',tot)
walks=sorted({k[0] for k in price}); W={w:i for i,w in enumerate(walks)}
num={k for k in price}; cnt=np.zeros(len(walks)); 
for k in num: cnt[W[k[0]]]+=1
print(len(num),'boards',len(G),'with a choice',len(walks),'walks')
rng=np.random.default_rng(20261231); pick=rng.integers(0,len(walks),(20000,len(walks)))
def line(a,b,keep=lambda o:True,only=False):
    x=np.zeros(len(walks)); c=np.zeros(len(walks))
    for k,(r,o) in G.items():
        if keep(o): x[W[k[0]]]+=(r[a]-r[b])*100/.535; c[W[k[0]]]+=1
    if not only: c=cnt
    q=x[pick].sum(1)/c[pick].sum(1); return '%+.3f%% [%+.3f, %+.3f] of %d boards'%(x.sum()/c.sum(),*np.percentile(q,[2.5,97.5]),c.sum())
for a,b in (('e12','r12'),('e48','r48'),('e192','r192'),('r192','r48'),('e48','r192')): print(a,'minus',b,line(a,b))
print('e48 minus r48 by kind of board (only those with a choice):')
def high(o): return sum(r!=0 for r in o['rows'][o['garbage_rows']:])
def left(o): # pieces of the bag still unseen
    n=7-(o['locked']+1+6)%7; return n
for n,f in [(f'stack {h} rows',lambda o,h=h:high(o)==h) for h in range(7)]+[(f'{b} unseen in the bag',lambda o,b=b:left(o)==b) for b in range(1,8)]+[(f'{g} garbage rows',lambda o,g=g:o['garbage_rows']==g) for g in range(1,10)]:
    if sum(f(o) for _,o in G.values())>30: print('  ',n,line('e48','r48',f,True))
