import csv,itertools,numpy as np
d={}
for r in csv.DictReader(open('d/old/g.csv')):d.setdefault(r['strategy'],{})[r['seed']]=(float(r['pieces']),r['status'])
s=sorted(set.intersection(*map(set,d.values())));s=[q for q in s if all(d[k][q][1]=='finish' for k in d)];print(len(s))
for a,b in itertools.combinations(d,2):
  x,y=[np.array([d[k][q][0] for q in s]) for k in(a,b)];r=np.corrcoef(x,y)[0,1];print(a,b,round(r,3),x.mean().round(2),y.mean().round(2))
