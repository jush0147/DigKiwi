import csv,random
W=lambda n,w:[int(l.split()[-1]) for l in open(f'f{n}-{w}.txt')][:100]
ex={}
for r in csv.reader(open('exact.csv')): ex[int(r[1]),int(r[0])]=(int(r[2]),int(r[3]),int(r[4]))
seeds=[int(l.split()[0]) for l in open('e10.in')][:100]
random.seed(1)
def ci(v):
    b=sorted(sum(random.choices(v,k=len(v)))/len(v) for _ in range(4000)); return f'{sum(v)/len(v):.3f} [{b[100]:.3f},{b[3899]:.3f}]'
for n in (6,8,10,12):
    done=[i for i,s in enumerate(seeds) if ex.get((n,s),(0,0,0))[1]>0]
    ran=sum((n,s) in ex for s in seeds)
    print('holes',n,'ran',ran,'finished',len(done), 'mean fewest',sum(ex[n,seeds[i]][1] for i in done)/max(1,len(done)))
    for w in (60,600,3000,30000):
        try: f=W(n,w)
        except FileNotFoundError: continue
        d=[f[i]-ex[n,seeds[i]][1] for i in done]
        assert min(d)>=0
        print('  width',w,'optimal %.1f%%'%(100*sum(x==0 for x in d)/len(d)),'missed',ci(d),'max',max(d))
