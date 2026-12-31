"""differ.py     The last six rows of 400 whole games: exact price of the moves of the wider beams minus that of the shipped player, only at the positions where they differ. Run at the root of the repository."""
import gzip
R="research/leak/results/"
import random,statistics as S,collections
P={l.split()[0]:l.split()[2:-1] for l in gzip.open(R+'differ.o.gz','rt')}
price={}
for l in gzip.open(R+'differ.t.gz','rt'):
  a=l.split();p=P.get(a[0])
  if p and p[0]!='-': price[tuple(a[1:9])]=dict(zip(a[9:],map(float,p[1:])))
games=[l.strip() for l in open(R+'end400.seeds')]; d=[collections.defaultdict(float) for _ in 'ab']; no=0;tot=0
for l in gzip.open(R+'differ.walk.gz','rt'):
  a=l.split();k=tuple(a[1:9]);tot+=1
  if k not in price: no+=1;continue
  for i in(0,1): d[i][a[1]]+=price[k][a[10+i]]-price[k][a[9]]
r=random.Random(1);print(tot,'positions',no,'without price')
for i in(0,1):
  v=[d[i][g] for g in games];b=sorted(S.mean(r.choices(v,k=400)) for _ in range(10000));print(['x4','x16'][i],round(S.mean(v),4),[round(b[250],4),round(b[9750],4)],'games better/worse',sum(x<-1e-7 for x in v),sum(x>1e-7 for x in v))
