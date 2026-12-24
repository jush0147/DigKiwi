import csv,glob,sys,numpy as np
for D,arms in(('research/leaf',('stock','plain','narrow','more')),('research/dense_leaf',('plain','narrow','dense'))):
    for k in arms:
        R=[r for f in glob.glob(f'{D}/results/{k}-*.csv') for r in csv.reader(open(f))]
        if not R: continue
        v=np.array([[float(x) for x in r[1:]] for r in R]); c=v[:,3:]
        print(D,k,len(v),'t',np.round(c.mean(0)/(c.std(0)/len(v)**.5),1),'mean',c.mean(0).round(3),'tot',c[:,::2].sum(1).mean().round(3),c[:,1::2].sum(1).mean().round(3))
