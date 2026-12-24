"""After the fact: every target from 157 to 161, and the spread of single games. Usage: tilt_more.py   (reads tilt/*.csv beside it)"""
import os,numpy as np
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'tilt'); rng=np.random.default_rng(1)
p={k:{int(l.split(',')[0]):[float(v) for v in l.split(',')[1:]] for l in open(f'{D}/tail-{k}.csv')} for k in (0,1,2,4)}
seeds=sorted(p[0]); q={k:np.array([p[k][s] for s in seeds])[:,4:] for k in p}
for t in range(157,162):
    i=t-161+20; a={k:v[:,i] for k,v in q.items()}
    out=[]
    for k in (1,2,4):
        n=len(seeds); A=a[k][rng.integers(n,size=(20000,n))].mean(1)/a[0][rng.integers(n,size=(20000,n))].mean(1); lo,hi=np.percentile(A,[2.5,97.5]); lt=a[k].mean()/a[0].mean(); out.append(f'{lt:.2f} [{lo:.2f},{hi:.2f}]')
    print(t,f'base {a[0].mean():.2e}','  '.join(out),' corr of systems 0/1',round(np.corrcoef(a[0],a[1])[0,1],2))
for k in (0,1,2,4):
    x=np.sort(q[k][:,-1])[::-1]; print(k,'<=161 systems, top 6',['%.1e'%v for v in x[:6]],'median %.1e'%np.median(x),'without the largest %.2e'%x[1:].mean(),' <=160 without largest %.2e'%np.sort(q[k][:,-2])[:-1].mean(), 'exactly 161: %.2e, 160: %.2e, 159: %.2e'%tuple((q[k][:,i]-q[k][:,i-1]).mean() for i in (-1,-2,-3)))
g={k:{int(l.split(',')[0]):float(l.split(',')[1]) for l in open(f'{D}/mean-{k}.csv')} for k in (0,1,2,4)}
for k in g:
    x=np.array(list(g[k].values())); print(k,'games',len(x),'mean %.2f sd %.2f'%(x.mean(),x.std(ddof=1)),'<=175',(x<=175).sum(),'<=172',(x<=172).sum(),'<=170',(x<=170).sum(),'min',x.min(), 'quantile 1%% %.1f 5%% %.1f'%tuple(np.percentile(x,[1,5])))
