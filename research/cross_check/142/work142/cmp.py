import csv,random,collections,glob
d=collections.defaultdict(dict)
for r in csv.reader(open('look.csv')): d[r[0]][r[1]]=int(r[3])
for f in glob.glob('out/*.csv'):
    for l in open(f):
        r=l.strip().split(',')
        if len(r)>2:d['my_'+f[4:-4]][r[0]]=int(r[2])
rng=random.Random(5)
def c(a,b,n):
    k=sorted(set(a)&set(b))
    if len(k)<2:return
    x=[a[s]-b[s] for s in k];q=sorted(sum(rng.choices(x,k=len(x)))/len(x) for _ in range(4000));print(n,len(k),round(sum(x)/len(x),2),round(q[100],2),round(q[3899],2))
for a,b in(('my_l750','look4-750'),('my_p3000','plain-3000'),('my_p750','plain-750')):print(a,sum(d[a][s]!=d[b][s] for s in d[a]),'differ of',len(d[a]))
N=[d[f'my_n1_{i}'] for i in(1,2,3,4)];k=set.intersection(*map(set,N));m={s:min(n[s] for n in N) for s in k}
c(m,d['plain-3000'],'best4 sd.1 w750 - p3000');c(N[0],d['plain-750'],'one sd.1 w750 - p750')
c(d['my_look2_1500'],d['plain-3000'],'look2 w1500 - p3000');c({s:v for s,v in d['look4-750'].items() if s in d['my_look2_1500']},d['plain-3000'],'look4 w750 - p3000 same seeds')
c(d['look4-750'],d['my_p2000'],'look4 750 - p2000')
