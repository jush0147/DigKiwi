import csv,random,math,collections
R='/home/user/wt/v142/research/beam_miss/results/'
d=collections.defaultdict(dict);S=collections.defaultdict(dict)
for r in csv.reader(open(R+'look.csv')):
    assert r[1] not in d[r[0]] and int(r[2])==int(r[1])+1000
    d[r[0]][r[1]]=int(r[3]);S[r[0]][r[1]]=float(r[4])
print({k:(len(v),min(v),max(v),max(v.values())) for k,v in d.items()})
rng=random.Random(777)
def c(a,b,n):
    k=sorted(set(a)&set(b));x=[a[s]-b[s] for s in k];m=sum(x)/len(x)
    sd=(sum((y-m)**2 for y in x)/(len(x)-1))**.5/len(x)**.5
    q=sorted(sum(rng.choices(x,k=len(x)))/len(x) for _ in range(5000))
    print(f'{n}: n={len(k)} {m:+.3f} boot[{q[125]:+.2f},{q[4874]:+.2f}] normal[{m-1.96*sd:+.2f},{m+1.96*sd:+.2f}]')
P={w:d['plain-%d'%w] for w in(750,3000,12000)};L=d['look4-750'];L3=d['look4-3000']
c(L,P[3000],'look750-p3000');first={k:v for k,v in L.items() if int(k)<=986060}
c(first,P[3000],' first60');c({k:v for k,v in L.items() if int(k)>986060},P[3000],' last140')
c(L3,P[12000],'look3000-p12000');c(L,P[750],'look750-p750');c(P[12000],P[3000],'p12000-p3000');c(P[3000],P[750],'p3000-p750')
c(L3,P[3000],'look3000-p3000')
N=[d[f'noise{i}-3000'] for i in(1,2,3,4)]
for i,n in enumerate(N):c(n,P[3000],f'noise{i+1}-p3000')
mn=lambda *a:{k:min(x[k] for x in a) for k in a[0] if all(k in x for x in a)}
c(mn(*N),P[12000],'best4-p12000');c(mn(*N),P[3000],'best4-p3000')
c(mn(P[3000],*N[:3]),P[12000],'plain+3noise - p12000')
c(mn(P[750],L),P[3000],'best(p750,look750)-p3000')
k=sorted(P[750]);t=lambda n:sum(S[n][s] for s in k)/60
for n in S:print(n,round(t(n),2),'s on the first 60')
# equal seconds: interpolate plain game by game, linear in log seconds
for lk,a,b in(('look4-750','plain-750','plain-3000'),('look4-3000','plain-3000','plain-12000')):
    f=math.log(t(lk)/t(a))/math.log(t(b)/t(a))
    c(d[lk],{s:(1-f)*d[a][s]+f*d[b][s] for s in k},f'{lk} minus plain at equal seconds (f={f:.2f})')
rows=list(csv.reader(open(R+'diag.csv')))[1:]
g=[r for r in rows if len(r)>5];print(len(rows),len(g),collections.Counter(r[4] for r in g))
w=[r for r in g if r[4]=='width'];rk=sorted(int(r[5]) for r in w);m=sorted(float(r[7]) for r in w);print(rk[0],rk[-1],m[0],m[-1],(m[5]+m[6])/2)
print('back',sum(0<int(r[9])<=3000 for r in w),'not',sum(int(r[9])>3000 for r in w),'zero',sum(r[9]=='0' for r in w))
