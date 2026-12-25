import csv,random,math,collections
d=collections.defaultdict(dict)
for r in csv.reader(open('look.csv')): d[r[0]][int(r[1])]=int(r[3])
p={int(l.split(',')[0]):int(l.split(',')[2]) for l in open('../r142/p1900.csv')}
rng=random.Random(3)
def ci(n,x):
    q=sorted(sum(rng.choices(x,k=len(x)))/len(x) for _ in range(4000));print(n,len(x),'%+.2f [%+.2f,%+.2f]'%(sum(x)/len(x),q[100],q[3899]),sum(v<0 for v in x),sum(v>0 for v in x))
L=d['look4-750'];ci('look750-plain1900',[L[s]-p[s] for s in p]);ci('p1900-p3000',[p[s]-d['plain-3000'][s] for s in p])
f=.671;ci('interp clean',[L[s]-(1-f)*d['plain-750'][s]-f*d['plain-3000'][s] for s in p])
