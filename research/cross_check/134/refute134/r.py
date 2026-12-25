import csv,numpy as np,collections
D='/tmp/claude-0/s/894924487635/scratchpad/verify/work134/'
rd=lambda f:{int(l.split(',')[0]):int(l.split(',')[2]) for l in open(D+f)}
r6,r3=rd('real-600.csv'),rd('real-3000.csv')
O=collections.defaultdict(dict)
for l in open(D+'order.csv'): v=l.split(',');O[v[0]][int(v[1])]=int(v[3])
b=np.random.default_rng(0)
def ci(x):
    x=np.array(x,float);m=x[b.integers(0,len(x),(4000,len(x)))].mean(1);return '%.2f [%.2f %.2f] n=%d'%(x.mean(),*np.percentile(m,[2.5,97.5]),len(x))
for f,r in [('noO.csv',r6),('noOSZ.csv',r6),('new.csv',r6),('mix.csv',r6),('unif.csv',r6),('w3.csv',r3),('bagfix.csv',r6),('freefix.csv',r6)]:
    a=rd(f);w='3000' if r is r3 else '600';K=sorted(a);
    print(f,'mean',np.mean([a[k] for k in K]),'saves',ci([r[k]-a[k] for k in K]),'| vs hold1',ci([O['hold1-'+w][k]-a[k] for k in K]),'| bag saves',ci([r[k]-O['bag-'+w][k] for k in K]),'free',ci([r[k]-O['free-'+w][k] for k in K]),'free-below-mix',ci([a[k]-O['free-'+w][k] for k in K]))
print('bagfix-bag',ci([O['bag-600'][k]-v for k,v in rd('bagfix.csv').items()]))
for r in ['hold0','hold1','hold2','hold3','hold4','bag','free']: print(r,ci([O[r+'-600'][k]-O[r+'-3000'][k] for k in r3]))
print('real',ci([r6[k]-r3[k] for k in r3]))
for w,r in((600,r6),(3000,r3)):
    d=np.array([O[f'hold4-{w}'][k]-O[f'bag-{w}'][k] for k in r]);print('hold4-bag',w,ci(d),'sd',d.std(),'max',abs(d).max(),'corr',np.corrcoef([O[f'hold4-{w}'][k] for k in r],[O[f'bag-{w}'][k] for k in r])[0,1])
    print('share hold1 base',w,sum(O[f'hold1-{w}'][k]-O[f'bag-{w}'][k] for k in r)/sum(O[f'hold1-{w}'][k]-O[f'free-{w}'][k] for k in r))
