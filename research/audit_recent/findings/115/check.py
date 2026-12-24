import json,os
import numpy as np
from scipy import stats
D=os.path.dirname(os.path.abspath(__file__))
seeds=[l.strip() for l in open(D+'/blind_seeds_128.txt') if l.strip()]
R={}
n=0
for f in('results.jsonl','suffix_ablation.jsonl'):
    for l in open(D+'/'+f):
        r=json.loads(l);k=(r['seed'],r['arm']);assert k not in R;R[k]=r;n+=1
        if f[0]=='r': base=n
arms=sorted({a for _,a in R});print('rows',n,'base',base,'uniq seeds',len(set(seeds)),{a:sum(k[1]==a for k in R) for a in arms})
X={a:np.array([R[s,a]['pieces'] for s in seeds],float) for a in arms}
P={a:{p:np.array([R[s,a][p] for s in seeds],float) for p in('pcs_early','pcs_mid','pcs_end')} for a in arms}
for a in arms:
    x=X[a];rs=[R[s,a] for s in seeds]
    print(a,x.mean().round(3),x.std(ddof=1).round(2),x.min(),(x<=170).sum(),(x<=175).sum(),'g',np.mean([r['mean_g'] for r in rs]).round(3),np.mean([r['pct_g_le_4'] for r in rs]).round(2),'ms',np.mean([r['wall_ms'] for r in rs]).round(),{r['status'] for r in rs},{r['cleared'] for r in rs},all(r['pcs_early']+r['pcs_mid']+r['pcs_end']==r['pieces'] for r in rs))
b5=['legal','hole9','hole_inf','piece','both']
print('locks',sum(X[a].sum() for a in b5),'cpu s',sum(R[s,a]['wall_ms'] for s in seeds for a in b5)/1e3)
rng=np.random.default_rng(1);I=rng.integers(0,128,(20000,128))
def rep(nm,v):
    b=v[I].mean(1);se=v.std(ddof=1)/128**.5
    w=stats.wilcoxon(v[v!=0]).pvalue
    print(f'{nm:28s}{v.mean():8.3f} se {se:.3f} CI [{np.quantile(b,.025):.3f},{np.quantile(b,.975):.3f}] t-p {stats.ttest_1samp(v,0).pvalue:.4g} wil {w:.3g} W/T/L {(v<0).sum()}/{(v==0).sum()}/{(v>0).sum()} MDE80 {2.802*se:.2f}')
    return b
x=X;L=x['legal']
rep('both-legal',x['both']-L);bp=rep('piece-legal',x['piece']-L);bh=rep('hole_inf-legal',x['hole_inf']-L)
rep('hole9-legal',x['hole9']-L);rep('hinf-h9',x['hole_inf']-x['hole9']);rep('both-piece',x['both']-x['piece']);rep('both-hinf',x['both']-x['hole_inf'])
inter=x['both']-x['hole_inf']-x['piece']+L
bi=rep('interaction',inter);bt=(x['both']-L)[I].mean(1)
rep('hole main effect',(x['both']-x['piece']+x['hole_inf']-L)/2);mp=rep('piece main',(x['both']-x['hole_inf']+x['piece']-L)/2)
rep('piece-hinf',x['piece']-x['hole_inf'])
print('interaction 90% CI',np.quantile(bi,[.05,.95]),'share of total 95%',np.quantile(bi/bt,[.025,.975]))
print('piece/total',np.quantile(bp/bt,[.025,.5,.975]),'ratio piece/hole',np.quantile(bp/bh,[.025,.5,.975]),'P(hole>=0)',(bh>=0).mean())
mh=((x['both']-x['piece']+x['hole_inf']-L)/2)[I].mean(1);print('main ratio',np.quantile(mp/mh,[.025,.5,.975]))
for p in('pcs_early','pcs_mid','pcs_end'):
    for a in('hole9','hole_inf','piece','both'): rep(p+' '+a,P[a][p]-P['legal'][p])
pl=P['hole_inf'];rep('hole early+mid',pl['pcs_early']+pl['pcs_mid']-P['legal']['pcs_early']-P['legal']['pcs_mid'])
for a in('both_p0','both_s6'):
    rep(a+'-legal',x[a]-L);rep(a+'-both',x[a]-x['both'])
print('--- extra')
rep('piece-hole9',x['piece']-x['hole9'])
se=inter.std(ddof=1)/128**.5
print('TOST interaction within ±1: p=',max(stats.norm.cdf((-1-inter.mean())/se),stats.norm.sf((1-inter.mean())/se)*1),'one-sided: reject I<=-1 p',stats.norm.sf((inter.mean()+1)/se),'reject I<=-2 p',stats.norm.sf((inter.mean()+2)/se))
G={}
for a in('k6','k6d9','k10'):
    d={}
    for l in open(f'{D}/{a}.csv'):
        t=l.strip().split(',')
        if t[0].isdigit(): d[t[0]]=float(t[1])
    G[a]=np.array([d[s] for s in seeds]);print(a,G[a].mean())
rep('#120 hole9-legal',G['k6d9']-G['k6']);rep('#120 Next9-legal',G['k10']-G['k6'])
rep('hole9 effect #115 minus #120',(x['hole9']-L)-(G['k6d9']-G['k6']))
rep('both_s6 - #120Next9',x['both_s6']-G['k10'])
a=(x['both']-x['both_s6'])[I].mean(1);b=(x['both']-G['k10'])[I].mean(1)
print('share explained',((x['both']-x['both_s6']).mean()/(x['both']-G['k10']).mean()).round(3),np.quantile(a/b,[.025,.975]).round(3))
