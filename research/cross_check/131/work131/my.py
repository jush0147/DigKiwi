import csv,random,statistics as s,os
W=os.path.dirname(os.path.abspath(__file__))
D={}
for n in "3000-0 3000-1 3000-2 3000-3 600-0 600-1 600-2 600-3 loose".split():
    D[n]={tuple("-".join(r[:-1]).split("-")):int(r[-1]) for r in csv.reader(open(f"{W}/{n}.csv"))}
K=sorted(D['loose']); print(len(K),K[0],K[-1],all(set(d)==set(K) for d in D.values()),max(max(d.values()) for d in D.values()))
for n in D: print(n,s.mean(D[n].values()),min(D[n].values()),max(D[n].values()))
rng=random.Random(5)
I=[[rng.randrange(200) for _ in K] for _ in range(4000)]
def ci(f):
    v=sorted(f(i) for i in I); return round(v[100],3),round(v[3899],3)
for w in ('600','3000'):
    L=[f'{w}-{i}' for i in range(4)]+['loose']
    tot=[D[L[0]][k]-D['loose'][k] for k in K]
    print(w,'gap',s.mean(tot))
    for a,b in zip(L,L[1:]):
        d=[D[a][k]-D[b][k] for k in K]; m=s.mean(d); h=1.96*s.stdev(d)/200**.5
        print(a,b,round(m,3),(round(m-h,3),round(m+h,3)),'boot',ci(lambda i:sum(d[j] for j in i)/200),'share',round(m/s.mean(tot),4),ci(lambda i:sum(d[j] for j in i)/sum(tot[j] for j in i)),'neg',sum(x<0 for x in d))
for i in range(4):
    d=[D[f'600-{i}'][k]-D[f'3000-{i}'][k] for k in K]; m=s.mean(d);h=1.96*s.stdev(d)/200**.5
    print('width',i,m,(m-h,m+h),'worse',sum(x<0 for x in d))
