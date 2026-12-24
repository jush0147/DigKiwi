import subprocess,json,numpy as np
from scipy import stats
def sh(ref): return subprocess.run(['git','-C','/home/user/digkiwi','show',ref],capture_output=True,text=True,check=True).stdout
P={}
for ref in('d30fa914:research/info_horizon/results.jsonl','d358c7fc:research/info_horizon/suffix_ablation.jsonl'):
    for l in sh(ref).splitlines():
        r=json.loads(l);P.setdefault(r['arm'],{})[r['seed']]=r
S=sorted(P['legal']);X={a:np.array([P[a][s]['pieces'] for s in S],float) for a in P if len(P[a])==128}
print({a:len(P[a]) for a in P})
def t(n,v):
    m=v.mean();se=v.std(ddof=1)/len(v)**.5;q=stats.t.ppf([.975,.95],len(v)-1)
    print(f'{n:24s}{m:7.3f} se {se:.3f} 95%[{m-q[0]*se:.3f},{m+q[0]*se:.3f}] 90%[{m-q[1]*se:.3f},{m+q[1]*se:.3f}]')
    return m,se
L=X['legal']
i=X['both']-X['hole_inf']-X['piece']+L
m,se=t('interaction',i);T=stats.t(127)
print('TOST ±1 p',max(T.cdf((m-1)/se),T.sf((m+1)/se)));
print('smallest passing equivalence margin',max(abs(m-T.ppf(.95)*se),abs(m+T.ppf(.95)*se)),'MDE80',(T.ppf(.975)+T.ppf(.8))*se)
for k in(-1,-1.258,-2,-2.5,-3):print('P-value reject I<=',k,T.sf((m-k)/se))
t('both-legal',X['both']-L);t('hole9-legal',X['hole9']-L);t('both-piece',X['both']-X['piece'])
if 'both_s6' in X:t('s6-legal',X['both_s6']-L);t('s6-both',X['both_s6']-X['both'])
v=X['hole9']-L;print('p hole9 tax >=1 fewer: reject gain>=1',T.cdf((-1-v.mean())/v.std(ddof=1)*128**.5))
# interaction in ratio terms
r=np.random.default_rng(7);I=r.integers(0,128,(20000,128));add=(X['hole_inf']-L)+(X['piece']-L);b=add[I].mean(1)/(X['both']-L)[I].mean(1)
print('additive share',add.mean()/(X['both']-L).mean(),np.quantile(b,[.025,.975]))
g=np.array([P['legal'][s]['mean_g'] for s in S]);print('g vs pieces corr',np.corrcoef(g,L))
