import json,gzip,subprocess,numpy as np
b=subprocess.run(['git','show','4a4f2182:research/next5_gap/results/boards_64.jsonl.gz'],capture_output=True).stdout
R=[json.loads(l) for l in gzip.decompress(b).decode().splitlines()]; r=np.random.default_rng(2); D=[];O=[];Q=[]
for x in R:
    a,c=np.array(x['costs_a'])/1000,np.array(x['costs_b'])/1000; j,k=a.mean(0).argmin(),c.mean(0).argmin(); D.append(((c[:,0]-c[:,j]).mean()+(a[:,0]-a[:,k]).mean())/2); z=np.vstack([a,c]); O.append((z[:,0]-z.min(1)).mean())
    Q.append(np.mean([ (z[:,0]-z[:,j2]).mean() for j2 in [z.mean(0).argmin()]]))
D,O,Q=map(np.array,(D,O,Q)); I=r.integers(0,64,(20000,64)); p=.83/.535*100
for t,v in (('decision error, split half',D),('knowing everything, one lock',O)): m=v[I].mean(1); print(t,'%.4f rows [%.4f, %.4f] = %.2f%% [%.2f, %.2f] of pace'%(v.mean(),*np.percentile(m,[2.5,97.5]),v.mean()*p,*(np.percentile(m,[2.5,97.5])*p)))
print('share %.1f%%'%(100*D.mean()/O.mean()), 'sum of one-lock clairvoyant gains per 100 rows: %.1f pieces (whole gap to clairvoyant 159: %.1f)'%(183.05*(1-1/(1+O.mean()*p/100)),183.05-158.8))
