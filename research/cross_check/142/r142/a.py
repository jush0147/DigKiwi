import csv,random,math,collections
d=collections.defaultdict(dict);S=collections.defaultdict(dict)
for r in csv.reader(open('../work142/look.csv')):
    d[r[0]][int(r[1])]=int(r[3]);S[r[0]][int(r[1])]=float(r[4])
k=sorted(d['plain-750']);t=lambda n,k=k:sum(S[n][s] for s in k)/len(k)
for n in S:
    v=sorted(S[n].values());print(n,len(v),'mean60 %.2f'%t(n),'min/med/max',v[0],v[len(v)//2],v[-1],'per lock %.4f'%(sum(S[n].values())/sum(d[n].values())), [round(t(n,k[i:i+20]),1) for i in(0,20,40)])
rng=random.Random(3)
def ci(x):
    q=sorted(sum(rng.choices(x,k=len(x)))/len(x) for _ in range(4000));return '%+.2f [%+.2f,%+.2f]'%(sum(x)/len(x),q[100],q[3899])
for L,a,b in(('look4-750','plain-750','plain-3000'),('look4-3000','plain-3000','plain-12000')):
    for nm,f in(('log',math.log(t(L)/t(a))/math.log(t(b)/t(a))),('lin',(t(L)-t(a))/(t(b)-t(a)))):
        print(L,nm,'f=%.2f'%f,ci([d[L][s]-(1-f)*d[a][s]-f*d[b][s] for s in k]))
    for sc in(.8,.9,1.1,1.2):
        f=math.log(sc*t(L)/t(a))/math.log(t(b)/t(a));print('  look time x',sc,ci([d[L][s]-(1-f)*d[a][s]-f*d[b][s] for s in k]))
# quadratic in log width through three widths
import statistics as st
m=[st.mean(d['plain-%d'%w][s] for s in k) for w in(750,3000,12000)];print('plain means',m)
print('ratio look/plain3000 same seed first200',sum(S['look4-750'].values())/sum(S['plain-3000'].values()), 'first60',t('look4-750')/t('plain-3000'), t('look4-3000')/t('plain-12000'))
x=[d['look4-3000'][s]-d['plain-12000'][s] for s in k];print('l3000-p12000',ci(x))
