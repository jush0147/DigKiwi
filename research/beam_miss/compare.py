import collections,random
d=collections.defaultdict(dict); sec=collections.defaultdict(list)
for l in open('look.csv'):
    v=l.strip().split(','); d[v[0]][v[1]]=int(v[3]); sec[v[0]].append(float(v[4]))
random.seed(1)
def cmp(a,b,name):
    k=[s for s in a if s in b]
    if not k: return
    x=[a[s]-b[s] for s in k]; q=sorted(sum(random.choices(x,k=len(x)))/len(x) for _ in range(4000))
    print(f'{name}: n={len(k)} {sum(a[s] for s in k)/len(k):.2f} vs {sum(b[s] for s in k)/len(k):.2f} diff {sum(x)/len(x):+.2f} [{q[100]:+.2f},{q[3899]:+.2f}] better {sum(v<0 for v in x)} worse {sum(v>0 for v in x)}')
cmp(d['look4-750'],d['plain-3000'],'look 750 - plain 3000')
cmp(d['look4-750'],d['plain-750'],'look 750 - plain 750')
cmp(d['look4-3000'],d['plain-12000'],'look 3000 - plain 12000')
cmp(d['plain-12000'],d['plain-3000'],'plain 12000 - plain 3000')
cmp(d['noise1-3000'],d['plain-3000'],'one noisy - plain 3000')
N=[d[f'noise{i}-3000'] for i in (1,2,3,4)]; best={s:min(n[s] for n in N) for s in N[0] if all(s in n for n in N)}
cmp(best,d['plain-12000'],'best of 4 noisy - plain 12000')
for k,v in sec.items(): print(k,'seconds',round(sum(v)/len(v),1),len(v))
