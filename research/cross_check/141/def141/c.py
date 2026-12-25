import csv,random
R='r/results/' 
import os
if not os.path.isdir(R): R='r/'
W=lambda n,w:[int(l.split()[-1]) for l in open(f'{R}f{n}-{w}.txt')][:100]
ex={(int(r[1]),int(r[0])):int(r[3]) for r in csv.reader(open(R+'exact.csv'))}
S=[int(l.split()[0]) for l in open(R+'e10.in')][:100]
random.seed(3)
m={n:{i:W(n,3000)[i]-ex[n,s] for i,s in enumerate(S) if ex.get((n,s),0)>0} for n in(6,8,10,12)}
c=[i for i in range(100) if all(i in m[n] for n in(6,8,10))]
N=len(c);print('common',N)
def st(v,f):
  b=sorted(f([random.choice(v) for _ in v]) for _ in range(20000));return round(f(v),3),round(b[500],3),round(b[19499],3), 'P<=0',sum(x<=0 for x in b)/20000
for nm,g in(('loss',lambda x:x),('rate',lambda x:int(x>0))):
  T=[tuple(g(m[n][i]) for n in(6,8,10)) for i in c]
  print(nm,[sum(t[k] for t in T)/N for k in range(3)])
  mean=lambda v,k:sum(t[k] for t in v)/len(v)
  print(' slope change per hole',st(T,lambda v:(mean(v,2)-2*mean(v,1)+mean(v,0))/2))
  print(' slope 8-10 per hole',st(T,lambda v:(mean(v,2)-mean(v,1))/2), ' 6-10',st(T,lambda v:(mean(v,2)-mean(v,0))/4))
# unpaired all finished; slope 8->10 implied 100-hole miss
def boot():
  r=random.choices(range(100),k=100);a=[m[8][i] for i in r if i in m[8]];b=[m[10][i] for i in r if i in m[10]]
  x,y=sum(a)/len(a),sum(b)/len(b);return y+45*(y-x)
b=sorted(boot() for _ in range(10000));print('extrap',b[250],b[5000],b[9749])
for n in(10,12,14):
  a,z=W(n,3000),W(n,30000);print(n,'3000>30000',sum(x>y for x,y in zip(a,z)),'mean gap',sum(x-y for x,y in zip(a,z))/100,'30000 worse',sum(x<y for x,y in zip(a,z)))
  if n==10:
    f=[i in m[10] for i in range(100)]
    print(' fin',sum(a[i]>z[i] for i in range(100) if f[i]),sum(f),'unf',sum(a[i]>z[i] for i in range(100) if not f[i]),'mean gap',sum(a[i]-z[i] for i in range(100) if f[i])/85,sum(a[i]-z[i] for i in range(100) if not f[i])/15)
    for w in(60,600):
      q=W(n,w);print(' width',w,'vs30000 fin',sum(q[i]>z[i] for i in range(100) if f[i])/85,'unf',sum(q[i]>z[i] for i in range(100) if not f[i])/15,'mean',sum(q[i]-z[i] for i in range(100) if f[i])/85,sum(q[i]-z[i] for i in range(100) if not f[i])/15)
    print(' known losses finished',sum(v>0 for v in m[10].values()))
    # harder games among finished: by difficulty (boards)
bd={int(r[0]):int(r[4]) for r in csv.reader(open(R+'exact.csv')) if r[1]=='10'}
o=sorted(m[10],key=lambda i:bd[S[i]])
for k in range(0,85,17):print('board-quintile loss',[sum(m[10][i]>0 for i in o[k:k+17]),sum(m[10][i] for i in o[k:k+17])])
