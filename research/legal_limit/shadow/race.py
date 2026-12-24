"""race.py races.txt   Pieces per 100 rows of the shadow race. Rows per lock are averaged over seeds, the spread over seeds is printed too."""
import re, sys, math
L=[l.split(' ',1) for l in open(sys.argv[1])]
def read(n):
    r={}
    for k,t in L:
        if k.rsplit('-',1)[0]!=n: continue
        s=int(k.rsplit('-',1)[1])
        r[s]=(float(re.search(r'rows/lock (\S+) se (\S+)',t)[1]),float(re.search(r'rows/lock (\S+) se (\S+)',t)[2]))
    return r
def pace(r):
    m=sum(a for a,_ in r.values())/len(r); e=math.sqrt(sum(b*b for _,b in r.values()))/len(r)
    return 100/m, 100/m/m*e
for base,ns in (('whole-cel4',['whole-sha4','whole-cel2','whole-sha2']),('leaky-DENS',['leaky-SHA4','leaky-CEL2','leaky-SHA2']),('whole-cel4',['whole-cov4']),('whole-cel2',['whole-cov2','whole-sha2']),('whole-cel4',['blind-cov4','blind-sha4']),('whole-cov4',['blind-cov4']),('whole-cel4',['own-sha4','ownblind-sha4']),('whole-sha4',['own-sha4']),('whole-cel4',['own-cel4']),('whole-cel4',['mix-cel4','more-cel4']),('more-cel4',['mix-cel4'])):
    b=read(base)
    if not b: continue
    p,e=pace(b); print(f'{base:11} seeds {len(b)}  {p:.2f} ± {e:.2f}')
    for n in ns:
        x=read(n)
        if not x: continue
        q,f=pace(x); se=math.hypot(e,f)
        d=[100/x[s][0]-100/b[s][0] for s in x if s in b]
        print(f'{n:11} seeds {len(x)}  {q:.2f} ± {f:.2f}  more {q-p:+.2f} [{q-p-1.96*se:+.2f}, {q-p+1.96*se:+.2f}]  by seed',' '.join(f'{v:+.2f}' for v in d))
